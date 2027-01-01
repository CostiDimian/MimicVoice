"""Speech engine: loads OmniVoice with a small memory footprint and generates speech.

The step loop in ``_FastOmniVoice._generate_iterative`` follows the algorithm of
OmniVoice (Apache-2.0, https://github.com/k2-fsa/OmniVoice). It gives the same
kind of result with much less work:

* the two guidance passes run separately, so the short one is not padded;
* the fixed part of the input (texts and voice sample) goes through the model only
  once, or every few passes for the best quality, instead of every time;
* output scores are computed only for the audio being generated;
* no key/value cache is built, because it would never be reused.
"""
import contextlib
import gc
import json
import logging
import math
import os
import time
import warnings
from pathlib import Path
from types import SimpleNamespace

# Must be set before transformers is imported: never go online while running, and do
# not fetch its optional GPU add-ons (they need extra packages and newer cards).
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["USE_HUB_KERNELS"] = "NO"
# pydub (used by OmniVoice to trim silence) looks for ffmpeg when imported. It is only
# needed for reading MP3 and similar files, which this app never does with pydub.
warnings.filterwarnings("ignore", message="Couldn't find ff", category=RuntimeWarning)

import numpy as np
import torch
from safetensors import safe_open
from transformers import (AutoConfig, AutoFeatureExtractor, AutoTokenizer,
                          HiggsAudioV2TokenizerModel)
from transformers.modeling_utils import AttentionInterface
from transformers.utils import logging as hf_logging

from omnivoice import OmniVoice, VoiceClonePrompt
from omnivoice.models import omnivoice as ov
from omnivoice.utils.duration import RuleDurationEstimator

log = logging.getLogger("mimicvoice")
hf_logging.disable_progress_bar()
MIB = 2**20


class _Attention:
    """Attention used by the language model, with two shortcuts.

    ``full_precision``: older cards are many times slower at half-precision attention.
    ``mode``: the voice sample and the texts (the prefix) hardly change from pass to pass.
    "keep" stores their keys and values; "reuse" attends to the stored ones, so that only
    the audio being generated has to go through the model.
    """
    full_precision = False
    mode, prefix = None, 0

    @classmethod
    def run(cls, module, query, key, value, attention_mask, dropout=0.0, scaling=None, **_):
        dtype = query.dtype
        if cls.full_precision:
            query, key, value = query.float(), key.float(), value.float()
        if cls.mode == "keep":
            module.kept = key[:, :, :cls.prefix].clone(), value[:, :, :cls.prefix].clone()
        elif cls.mode == "reuse":
            key, value = torch.cat([module.kept[0], key], 2), torch.cat([module.kept[1], value], 2)
        groups = module.num_key_value_groups
        if groups > 1:
            key, value = key.repeat_interleave(groups, 1), value.repeat_interleave(groups, 1)
        # No mask: every position may see every other one.
        out = torch.nn.functional.scaled_dot_product_attention(query, key, value, scale=scaling)
        return out.transpose(1, 2).contiguous().to(dtype), None


AttentionInterface.register("mimicvoice", _Attention.run)


class _FastOmniVoice(OmniVoice):
    run_device = torch.device("cpu")
    refresh_every = 1  # recompute the prefix every this many passes
    on_progress = None  # called with a value from 0 to 1
    _chunk, _chunks = 0, 1

    @property
    def device(self):
        return self.run_device

    def _generate_chunked(self, task, cfg):
        per_char = task.target_lens[0] / len(task.texts[0])
        size = int(cfg.audio_chunk_duration * self.audio_tokenizer.config.frame_rate / per_char)
        self._chunks = max(1, len(ov.chunk_text_punctuation(text=task.texts[0], chunk_len=size, min_chunk_len=3)))
        return super()._generate_chunked(task, cfg)

    def _generate_iterative(self, task, cfg):
        assert task.batch_size == 1
        dev, books, mask_id = self.device, self.config.num_audio_codebook, self.config.audio_mask_id
        length = task.target_lens[0]
        inputs = self._prepare_inference_inputs(
            task.texts[0], length, task.ref_texts[0], task.ref_audio_tokens[0],
            task.langs[0], task.instructs[0], cfg.denoise)
        prefix = self._prepare_embed_inputs(inputs["input_ids"][..., :-length], inputs["audio_mask"][..., :-length])
        # An explicit mask, or the language model would build a causal one. Our attention ignores it.
        no_mask = torch.ones(1, 1, 1, 1, dtype=torch.bool, device=dev)
        tokens = torch.full((1, books, length), mask_id, dtype=torch.long, device=dev)
        offsets = self.codebook_layer_offsets.view(1, -1, 1)
        penalty = torch.arange(books, device=dev).view(1, -1, 1) * cfg.layer_penalty_factor

        def scores_for(embeds, start=0, mode=None):
            _Attention.mode, _Attention.prefix = mode, prefix.shape[1]
            hidden = self.llm(inputs_embeds=embeds, attention_mask=no_mask,
                              position_ids=torch.arange(start, start + embeds.shape[1], device=dev)[None],
                              use_cache=False, return_dict=True)[0][:, -length:]
            return self.audio_heads(hidden).view(1, length, books, -1).permute(0, 2, 1, 3).float()

        times = ov._get_time_steps(t_start=0.0, t_end=1.0, num_step=cfg.num_step, t_shift=cfg.t_shift).tolist()
        remaining = books * length
        for step in range(cfg.num_step):
            count = remaining if step == cfg.num_step - 1 else min(
                math.ceil(books * length * (times[step + 1] - times[step])), remaining)
            remaining -= count
            if count > 0:
                target = self.audio_embeddings(tokens + offsets).sum(dim=1)
                if step % self.refresh_every == 0:
                    with_voice = scores_for(torch.cat([prefix, target.to(prefix.dtype)], dim=1),
                                            mode="keep" if self.refresh_every > 1 else None)
                else:
                    with_voice = scores_for(target, start=prefix.shape[1], mode="reuse")
                without = scores_for(target)
                picked, score = self._predict_tokens_with_scoring(with_voice, without, cfg)
                score = score - penalty
                if cfg.position_temperature > 0:
                    score = ov._gumbel_sample(score, cfg.position_temperature)
                score = score.masked_fill(tokens != mask_id, -float("inf"))
                best = torch.topk(score.flatten(), count).indices
                flat = tokens.flatten()
                flat[best] = picked.flatten()[best]
                tokens = flat.view_as(tokens)
            if self.on_progress:
                if dev.type == "cuda":
                    torch.cuda.synchronize()
                self.on_progress((self._chunk + (step + 1) / cfg.num_step) / self._chunks)
        self._chunk += 1
        return [tokens[0]]


class _WordTable(torch.nn.Module):
    """The table of word vectors, read from disk. It is 300 MB, and a clip needs only a few rows, once."""

    def __init__(self, path, name, device, dtype):
        super().__init__()
        with open(path, "rb") as f:
            size = int.from_bytes(f.read(8), "little")
            info = json.loads(f.read(size))[name]
        kinds = {"F16": np.float16, "F32": np.float32}
        self.rows = np.memmap(path, kinds[info["dtype"]], "r", 8 + size + info["data_offsets"][0], tuple(info["shape"]))
        self.device, self.dtype = device, dtype

    def forward(self, ids):
        return torch.from_numpy(self.rows[ids.cpu().numpy()]).to(self.device, self.dtype)


def _load_decoder(path):
    """Load only the decoding half of the audio model (the encoder is far larger)."""
    unused = ("acoustic_encoder", "encoder_semantic", "decoder_semantic", "semantic_model", "fc", "fc1")
    with torch.device("meta"):
        model = HiggsAudioV2TokenizerModel(AutoConfig.from_pretrained(path))
    for name in unused:
        setattr(model, name, None)
    wanted = set(model.state_dict())
    with safe_open(str(Path(path) / "model.safetensors"), framework="pt") as f:
        # .clone() lets go of the memory-mapped file
        state = {k: f.get_tensor(k).clone() for k in f.keys() if k in wanted}
    model.load_state_dict(state, strict=True, assign=True)
    if any(t.is_meta for t in [*model.parameters(), *model.buffers()]):
        raise RuntimeError("audio decoder was not fully loaded")
    return model.float().eval()


class Engine:
    """Lives in its own process, see worker.py."""

    def __init__(self, model_dir):
        self.dir = Path(model_dir)
        self.model = None

    def load(self):
        """Load the model and return the name of the device it runs on."""
        if torch.cuda.is_available():
            try:
                self.model = self._load(torch.device("cuda"))
                self._self_test()
                return torch.cuda.get_device_name()
            except Exception as e:  # too little memory, unsupported card, driver trouble
                log.warning("Graphics card not usable, using the processor instead: %s", str(e)[:300])
                self.model = None
                gc.collect()
                with contextlib.suppress(Exception):
                    torch.cuda.empty_cache()
        self.model = self._load(torch.device("cpu"))
        return "Processor"

    def _load(self, device):
        gpu = device.type == "cuda"
        dtype = torch.float16 if gpu else torch.float32
        path = str(self.dir / "model.safetensors")
        config = OmniVoice.config_class.from_pretrained(str(self.dir))
        config._attn_implementation = "sdpa"
        with torch.device("meta"):
            model = _FastOmniVoice(config)
        model.llm.embed_tokens = _WordTable(path, "llm.embed_tokens.weight", device, dtype)
        # Straight from the file to where each weight is used, one at a time, to keep the peak low.
        with safe_open(path, framework="pt", device=str(device)) as f:
            state = {k: f.get_tensor(k) for k in f.keys() if k != "llm.embed_tokens.weight"}
            state = {k: v.to(dtype) if v.is_floating_point() else v.clone() for k, v in state.items()}
        model.load_state_dict(state, strict=False, assign=True)
        del state
        model.codebook_layer_offsets = (
            torch.arange(config.num_audio_codebook, device=device) * config.audio_vocab_size)
        model.llm.rotary_emb = type(model.llm.rotary_emb)(model.llm.config).to(device)
        missing = [n for n, t in [*model.named_parameters(), *model.named_buffers()] if t.is_meta]
        if missing:
            raise RuntimeError(f"the voice model file is incomplete ({missing[0]})")
        model.run_device = device
        model.llm.set_attn_implementation("mimicvoice")
        audio = self.dir / "audio_tokenizer"
        model.text_tokenizer = AutoTokenizer.from_pretrained(str(self.dir))
        model.audio_tokenizer = _load_decoder(str(audio))
        if gpu and torch.cuda.mem_get_info()[0] / MIB > 1500:
            model.audio_tokenizer.to(device)  # small cards need the space for speaking
        model.feature_extractor = AutoFeatureExtractor.from_pretrained(str(audio))
        model.sampling_rate = model.feature_extractor.sampling_rate
        model.duration_estimator = RuleDurationEstimator()
        return model.eval()

    def _self_test(self):
        """Fail early if the card cannot run the model, and pick its faster kind of attention."""
        x = torch.randn(1, 16, 160, 128, device="cuda")

        def seconds(q):
            for repeat in range(4):
                if repeat == 1:  # the first run only warms up
                    torch.cuda.synchronize()
                    start = time.perf_counter()
                torch.nn.functional.scaled_dot_product_attention(q, q, q)
            torch.cuda.synchronize()
            return time.perf_counter() - start

        with torch.inference_mode():
            _Attention.full_precision = seconds(x) * 1.2 < seconds(x.half())
            y = torch.zeros(1, 4, self.model.config.llm_config.hidden_size, device="cuda", dtype=torch.float16)
            _Attention.mode = None
            self.model.llm(inputs_embeds=y, attention_mask=torch.ones(1, 1, 1, 1, dtype=torch.bool, device="cuda"),
                           use_cache=False)[0].sum().item()

    def encode_voice(self, wav_path, words, save_to):
        """Turn a voice sample into a small reusable file. Does not need the speech model."""
        audio = str(self.dir / "audio_tokenizer")
        encoder = SimpleNamespace(
            audio_tokenizer=HiggsAudioV2TokenizerModel.from_pretrained(audio, device_map="cpu"),
            sampling_rate=AutoFeatureExtractor.from_pretrained(audio).sampling_rate)
        with torch.inference_mode():
            prompt = OmniVoice.create_voice_clone_prompt(encoder, str(wav_path), words)
        partial = Path(save_to).with_suffix(".tmp")
        prompt.save(str(partial))
        partial.replace(save_to)

    def speak(self, prompt_path, text, language, speed=1.0, steps=16, seed=None, on_progress=None):
        """Return (audio as a float array, sampling rate)."""
        model = self.model
        prompt = VoiceClonePrompt.load(str(prompt_path))
        model.on_progress = on_progress
        # Measured on 40 clips: words and voice match stay as good as when recomputing every time.
        model.refresh_every = 4 if steps > 16 else steps
        model._chunk, model._chunks = 0, 1
        torch.manual_seed(int(time.time() * 1000) % 2**31 if seed is None else seed)
        try:
            audio = model.generate(text=text, language=language, voice_clone_prompt=prompt, speed=speed,
                                   num_step=steps, audio_chunk_threshold=20.0, audio_chunk_duration=12.0)[0]
        finally:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        return audio, model.sampling_rate
