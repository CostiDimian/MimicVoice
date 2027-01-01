"""Voices, clips and pronunciation rules on disk. Files are only ever replaced whole."""
import io
import json
import logging
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path

import numpy as np
import soundfile as sf
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MIMICVOICE_DATA", ROOT))
VOICES, OUTPUT = DATA / "voices", DATA / "output"
RULES = DATA / "pronunciations.json"
COMMENT = "AI-generated speech (MimicVoice)"
PART = ".mv-part"  # a file still being written
lock = threading.RLock()  # held while files or the job list are changed or read together
log = logging.getLogger("mimicvoice")

for folder in (VOICES, OUTPUT):
    folder.mkdir(parents=True, exist_ok=True)


def error(code, text, **params):
    return {"code": code, **params, "text": text}


def fail(status, code, text, **params):
    return HTTPException(status, error(code, text, **params))


# ---------- files ----------

def move(source, target):
    """os.replace, waiting a moment if Windows says the file or folder is still open."""
    for attempt in range(10):
        try:
            return os.replace(source, target)
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.1)


def temporary(path):
    return path.with_name(f".{uuid.uuid4().hex[:8]}{PART}")


def read_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_json(path, data):
    part = temporary(path)
    try:
        part.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        move(part, path)
    finally:
        part.unlink(missing_ok=True)


def peaks(audio, n=120):
    parts = np.array_split(np.abs(audio), n)
    p = np.array([float(x.max()) if len(x) else 0.0 for x in parts])
    return [round(float(v), 3) for v in p / (p.max() or 1)]


def describe(wav, meta_path):
    """Length and waveform of a file, remembered in a small JSON file next to it."""
    meta = read_json(meta_path)
    if "peaks" not in meta:
        audio, rate = sf.read(str(wav), always_2d=True)
        meta.update(seconds=round(len(audio) / rate, 2), peaks=peaks(audio.mean(axis=1)))
        write_json(meta_path, meta)
    return meta


def cleanup():
    """Remove what an interrupted run left behind."""
    for part in [*DATA.glob(f"*{PART}"), *OUTPUT.glob(f"*{PART}"), *OUTPUT.glob(f".*{PART}"),
                 *VOICES.glob(f"*/*{PART}")]:
        part.unlink(missing_ok=True)
    for folder in VOICES.glob(".*"):
        original = VOICES / folder.name[len(".old-"):]
        # A voice moved aside by an edit that never finished is put back.
        if folder.name.startswith(".old-") and (folder / "text.txt").is_file() and not original.exists():
            move(folder, original)
        else:
            shutil.rmtree(folder, ignore_errors=True)


# ---------- voices ----------

def voice_folders():
    return [p for p in VOICES.iterdir() if p.is_dir() and not p.name.startswith(".")]


def words_of(folder):
    return (folder / "text.txt").read_text(encoding="utf-8").strip()


def list_voices():
    out = []
    for folder in sorted(voice_folders(), key=lambda p: p.name.lower()):
        if (folder / "sample.wav").is_file() and (folder / "text.txt").is_file():
            try:
                meta = describe(folder / "sample.wav", folder / "meta.json")
                words = words_of(folder)
            except Exception:
                continue
            out.append({"name": folder.name, "seconds": meta["seconds"], "peaks": meta["peaks"], "words": words,
                        "language": meta.get("language") or None, "ready": (folder / "voice.pt").is_file()})
    return out


def voice_folder(name):
    # Compare with the real folder names, so a crafted name can never leave the voices folder.
    for folder in voice_folders():
        if folder.name == name and (folder / "sample.wav").is_file():
            return folder
    raise fail(404, "voice_gone", "This voice no longer exists.")


def clean_name(name):
    name = re.sub(r"[^\w \-]", "", name).strip()
    if not name or re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", name):
        raise fail(400, "bad_name", "Choose another name.")
    return name


def name_taken(name, own=None):
    return any(p.name.lower() == name.lower() and p.name != own for p in VOICES.iterdir())


def read_sample(file):
    try:
        audio, rate = sf.read(file, always_2d=True)
    except Exception:
        raise fail(400, "unreadable_audio", "This audio file could not be read.")
    return audio.mean(axis=1), rate


def checked_sample(file):
    audio, rate = read_sample(file)
    seconds = len(audio) / rate
    if not 2 <= seconds <= 20:
        raise fail(400, "sample_length", f"The sample is {seconds:.1f} s long. Use 3 to 20 s; 5 to 10 s is best.",
                   seconds=round(seconds, 1))
    if float(np.abs(audio).max()) < 0.01:
        raise fail(400, "sample_silent", "The sample is silent. Check your microphone.")
    return audio, rate


def new_folder():
    folder = VOICES / f".new-{uuid.uuid4().hex[:8]}"
    folder.mkdir()
    return folder


def swap_voice(old, new, name):
    """Put the folder ``new`` in place of the voice ``old``, under ``name``."""
    backup = VOICES / f".old-{old.name}"
    shutil.rmtree(backup, ignore_errors=True)
    move(old, backup)
    try:
        move(new, VOICES / name)
    except OSError:
        move(backup, old)
        raise
    discard(backup)


def discard(folder):
    """Delete a folder that was moved aside. Without text.txt it is never restored."""
    try:
        (folder / "text.txt").unlink(missing_ok=True)
    except OSError:
        pass
    shutil.rmtree(folder, ignore_errors=True)


def delete_voice(folder):
    aside = VOICES / f".del-{uuid.uuid4().hex[:8]}"
    move(folder, aside)  # fails as a whole if a file is open, so no half-deleted voice
    discard(aside)


def rename_in_clips(old, new):
    for path in OUTPUT.glob("*.json"):
        meta = read_json(path)
        if meta.get("voice") == old:
            try:
                write_json(path, {**meta, "voice": new})
            except OSError:
                log.warning("A clip kept the old voice name")


# ---------- clips ----------

def list_clips():
    out = []
    for wav in sorted(OUTPUT.glob("*.wav"), key=lambda p: p.stat().st_mtime, reverse=True)[:200]:
        try:
            meta = describe(wav, wav.with_suffix(".json"))
        except Exception:
            continue
        text = meta.get("text") or re.sub(r"^\d{8}[_-]\d{6}[_-]", "", wav.stem).replace("_", " ")
        out.append({"id": wav.stem, "created": wav.stat().st_mtime, "text": text, "voice": meta.get("voice", ""),
                    "language": meta.get("language"), "quality": meta.get("quality"), "speed": meta.get("speed", 1.0),
                    "seconds": meta["seconds"], "peaks": meta["peaks"], "took": meta.get("took"),
                    "group": meta.get("group"), "take": meta.get("take"), "parts": meta.get("parts", [])})
    return out


def clip_file(clip_id):
    for wav in OUTPUT.glob("*.wav"):
        if wav.stem == clip_id:
            return wav
    raise fail(404, "clip_gone", "This clip no longer exists.")


def clip_path(text):
    """A file name for a new clip that is not in use yet."""
    slug = re.sub(r"[^\w]+", "-", text)[:40].strip("-") or "clip"
    stem = f"{time.strftime('%Y%m%d-%H%M%S')}-{slug}"
    wav, n = OUTPUT / f"{stem}.wav", 1
    while wav.exists() or wav.with_suffix(".json").exists():
        n += 1
        wav = OUTPUT / f"{stem}-{n}.wav"
    return wav


def save_clip(wav, audio, rate, meta):
    """Write the sound and its JSON, or neither. An existing clip stays as it was on failure."""
    meta_path = wav.with_suffix(".json")
    old = meta_path.read_bytes() if meta_path.exists() else None
    modified = wav.stat().st_mtime if wav.exists() else None
    sound, info = temporary(wav), temporary(wav)
    try:
        with sf.SoundFile(str(sound), "w", rate, 1, "PCM_16", format="WAV") as f:
            f.comment = COMMENT
            f.write(audio)
        if modified:  # keep its place in the list, but not the very same time stamp
            os.utime(sound, (modified + 0.001, modified + 0.001))
        info.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        move(info, meta_path)
        try:
            move(sound, wav)
        except OSError:
            if old is None:
                meta_path.unlink()
            else:
                info.write_bytes(old)
                move(info, meta_path)
            raise
    finally:
        sound.unlink(missing_ok=True)
        info.unlink(missing_ok=True)


def delete_clip(wav):
    wav.unlink()  # first: if it is open, both files stay
    wav.with_suffix(".json").unlink(missing_ok=True)


def keep_clip(wav):
    """Delete the other takes made together with this one. Returns their group."""
    meta = describe(wav, wav.with_suffix(".json"))
    group = meta.get("group")
    if group:
        for other in OUTPUT.glob("*.wav"):
            if other != wav and read_json(other.with_suffix(".json")).get("group") == group:
                delete_clip(other)
        write_json(wav.with_suffix(".json"), {**meta, "group": None, "take": None})
    return group


def ogg(wav):
    """The clip as OGG/Opus, made in memory."""
    out = io.BytesIO()
    with sf.SoundFile(str(wav)) as source:
        with sf.SoundFile(out, "w", source.samplerate, 1, "OPUS", format="OGG") as target:
            target.comment = COMMENT
            # Small blocks: writing it all in one go can crash libsndfile.
            for block in source.blocks(blocksize=source.samplerate // 5, dtype="float32", always_2d=True):
                target.write(block.mean(axis=1))
    return out.getvalue()


# ---------- pronunciations ----------

def read_rules():
    rules = read_json(RULES).get("rules")
    return rules if isinstance(rules, list) else []
