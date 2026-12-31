"""Speech engine: loads OmniVoice with a small memory footprint and generates speech.

The step loop in ``_FastOmniVoice._generate_iterative`` follows the algorithm of
OmniVoice (Apache-2.0, https://github.com/k2-fsa/OmniVoice). It gives the same
kind of result with less work:

* the two guidance passes run separately, so the short one is not padded;
* the fixed part of the input (texts and voice sample) is embedded only once;
* output scores are computed only for the audio being generated;
* no key/value cache is built, because it would never be reused.
"""
import contextlib
import gc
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

import torch
from accelerate.hooks import remove_hook_from_submodules
from safetensors import safe_open
from transformers import (AutoConfig, AutoFeatureExtractor, AutoTokenizer,
                          HiggsAudioV2TokenizerModel)
from transformers.utils import logging as hf_logging

from omnivoice import OmniVoice, VoiceClonePrompt
from omnivoice.models import omnivoice as ov
from omnivoice.utils.duration import RuleDurationEstimator

log = logging.getLogger("mimicvoice")
logging.getLogger("accelerate").setLevel(logging.ERROR)
hf_logging.disable_progress_bar()
MIB = 2**20


class _FastOmniVoice(OmniVoice):
    run_device = torch.device("cpu")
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
        total = prefix.shape[1] + length
        # An explicit all-true mask: without one the language model would be causal.
        full_mask = torch.ones(1, 1, total, total, dtype=torch.bool, device=dev)
        tokens = torch.full((1, books, length), mask_id, dtype=torch.long, device=dev)
        offsets = self.codebook_layer_offsets.view(1, -1, 1)
        penalty = torch.arange(books, device=dev).view(1, -1, 1) * cfg.layer_penalty_factor

        def scores_for(embeds):
            n = embeds.shape[1]
            hidden = self.llm(inputs_embeds=embeds, attention_mask=full_mask[..., :n, :n],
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
                with_voice = scores_for(torch.cat([prefix, target.to(prefix.dtype)], dim=1))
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
        free = torch.cuda.mem_get_info()[0] / MIB if gpu else 0
        # Small cards: keep the word table (about 300 MiB, used once per clip) in normal RAM.
        roomy = free > 2600
        parts = {"": device}
        if gpu and not roomy:
            parts["llm.embed_tokens"] = "cpu"
            parts = {k: parts[k] for k in ("llm.embed_tokens", "")}
            parts.update({k: device for k in ("llm.layers", "llm.norm", "llm.rotary_emb", "audio_embeddings",
                                              "audio_heads", "codebook_layer_offsets")})
            del parts[""]
        # train=True only means "do not load the audio models"; we load a smaller one below.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = _FastOmniVoice.from_pretrained(
                str(self.dir), train=True, device_map=parts, dtype=torch.float16 if gpu else torch.float32)
        remove_hook_from_submodules(model)
        model.run_device = device
        if gpu and not roomy:
            table = model.llm.embed_tokens
            lookup = table.forward
            table.forward = lambda ids: lookup(ids.to(table.weight.device)).to(device)
        audio = self.dir / "audio_tokenizer"
        model.text_tokenizer = AutoTokenizer.from_pretrained(str(self.dir))
        model.audio_tokenizer = _load_decoder(str(audio))
        if roomy:
            model.audio_tokenizer.to(device)
        model.feature_extractor = AutoFeatureExtractor.from_pretrained(str(audio))
        model.sampling_rate = model.feature_extractor.sampling_rate
        model.duration_estimator = RuleDurationEstimator()
        return model.eval()

    def _self_test(self):
        m = self.model
        with torch.inference_mode():
            x = torch.zeros(1, 4, m.config.llm_config.hidden_size, device=m.device, dtype=torch.float16)
            m.llm(inputs_embeds=x, use_cache=False)[0].sum().item()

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
        model._chunk, model._chunks = 0, 1
        torch.manual_seed(int(time.time() * 1000) % 2**31 if seed is None else seed)
        try:
            audio = model.generate(text=text, language=language, voice_clone_prompt=prompt, speed=speed,
                                   num_step=steps, audio_chunk_threshold=20.0, audio_chunk_duration=12.0)[0]
        finally:
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        return audio, model.sampling_rate
