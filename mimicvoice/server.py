"""Local web server for MimicVoice. Listens on this computer only."""
import logging
import os
import queue
import random
import re
import shutil
import threading
import time
import traceback
import uuid
from pathlib import Path
from typing import Annotated
from urllib.parse import quote, urlsplit

import numpy as np
import soundfile as sf
from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, library, spelling
from .library import error, fail, lock
from .text import apply_pronunciations, normalize, parse, suggest_diacritics
from .worker import Cancelled, EngineProcess

MODEL = Path(os.environ.get("MIMICVOICE_MODEL", library.ROOT / "model"))
IDLE_MINUTES = float(os.environ.get("MIMICVOICE_IDLE_MINUTES", 10))
STEPS = {"fast": 16, "best": 32}
MAX_UPLOAD = 25 * 2**20
GAP = 0.25  # seconds of silence between sentences
LANGUAGE = r"^[a-z]{2,3}$"
log = logging.getLogger("mimicvoice")


# ---------- engine, loaded in the background so the page opens at once ----------

class Status:
    engine = None
    phase = "starting"  # starting, loading, ready, sleeping, error
    error = None


def make_engine():
    with lock:
        if Status.engine is None:
            Status.engine = EngineProcess(MODEL)
    return Status.engine


def problem(e):
    """What to tell the page about an exception."""
    if isinstance(e, HTTPException):
        return e.detail
    message = str(e)
    if "voice engine stopped" in message:
        return error("engine_stopped", "The voice engine stopped, probably because the computer ran out of memory. "
                                       "Close other programs and try again.")
    if isinstance(e, MemoryError) or "out of memory" in message.lower():
        return error("out_of_memory", "Not enough memory. Close other programs or use a shorter text.")
    return error("failed", f"Something went wrong: {message}"[:300], detail=message[:300])


def log_failure(what, e):
    # No exception message: it may quote the user's text.
    log.error("%s (%s)\n%s", what, type(e).__name__, "".join(traceback.format_tb(e.__traceback__)))


def get_engine():
    engine = make_engine()
    if not engine.loaded:
        Status.phase = "loading"
        try:
            engine.load()
        except Exception as e:
            log_failure("Loading failed", e)
            Status.error = (problem(e) if (MODEL / "model.safetensors").exists() else
                            error("model_missing", "The voice model is missing. Run the installer again."))
            Status.phase = "error"
            raise HTTPException(500, Status.error)
    Status.phase, Status.error = "ready", None
    return engine


def alone(call):
    """Run something that needs the memory of the speech model, then have that loaded again."""
    Status.phase = "loading"
    try:
        return call(make_engine())
    finally:
        Status.phase = "sleeping"
        waiting.put(WAKE)


def encode_voice(folder):
    alone(lambda engine: engine.encode_voice(folder / "sample.wav", library.words_of(folder), folder / "voice.pt"))


# ---------- jobs: one worker, so memory use stays flat ----------

class Job:
    def __init__(self, kind, work, cleanup=None, **info):
        self.id, self.kind, self.work, self.info = uuid.uuid4().hex[:12], kind, work, info
        self.state, self.progress, self.error, self.result = "queued", 0.0, None, None
        self.stage, self.cancelled, self.cleanup, self.group = None, False, cleanup, None

    def step(self, value):
        self.progress = value
        if self.cancelled:
            raise Cancelled

    def view(self):
        return {"id": self.id, "kind": self.kind, "state": self.state, "progress": round(self.progress, 3),
                "stage": self.stage, "error": self.error, "result": self.result, **self.info}


jobs, waiting = {}, queue.Queue()
WAKE = object()  # queued to load the speech model without a job


def active():
    return [j for j in list(jobs.values()) if j.state in ("queued", "running")]


def room():
    if len(active()) >= 20:
        raise fail(429, "busy", "Too many clips are waiting. Let some finish first.")


def submit(job):
    with lock:
        room()
        for old in [j.id for j in jobs.values() if j.state in ("done", "failed", "cancelled")][:-20]:
            jobs.pop(old, None)
        jobs[job.id] = job
        waiting.put(job)
        return job.view()


def run(job):
    with lock:
        if not job.cancelled:
            job.state = "running"
    try:
        if job.cancelled:
            raise Cancelled
        job.result = job.work(job)
        state = "done"
    except Cancelled:
        state = "cancelled"
    except Exception as e:
        if not isinstance(e, HTTPException):
            log_failure("Job failed", e)
        job.error, state = problem(e), "failed"
        if Status.phase == "ready" and not Status.engine.loaded:
            Status.phase = "sleeping"
    try:
        if job.cleanup:
            job.cleanup()
    except Exception as e:
        log_failure("Cleaning up failed", e)
    # Last, so whoever sees the end of a job also finds its temporary files gone.
    job.stage = None
    if state == "done":
        job.progress = 1.0
    job.state = state


def worker():
    try:
        get_engine()
    except Exception:
        pass  # logged, and shown by /api/status
    while True:
        try:
            job = waiting.get(timeout=15)
        except queue.Empty:
            engine = Status.engine
            if engine and engine.loaded and IDLE_MINUTES > 0 and time.time() - engine.last_used > IDLE_MINUTES * 60:
                engine.stop()
                Status.phase = "sleeping"
            continue
        if job is WAKE:
            try:
                get_engine()
            except Exception:
                pass
        else:
            run(job)


# ---------- speaking ----------

def speakable(items):
    if not any(kind == "say" and re.search(r"\w", value) for kind, value in items):
        raise fail(400, "no_text", "Type a text first.")
    return items


def render(job, folder, items, language, speed, quality, done=0, total=None):
    """Speak the sentences one by one and join them.

    Returns (audio, rate, parts), the parts as (sentence, first sample, end sample).
    """
    job.stage = "preparing_voice"
    prompt = folder / "voice.pt"
    if not prompt.exists():
        encode_voice(folder)
    job.stage = "loading"
    job.step(job.progress)
    engine = get_engine()
    job.stage = "speaking"
    rules = [{"word": normalize(r["word"], language), "say": r["say"]} for r in library.read_rules()]
    total = total or sum(len(value) for kind, value in items if kind == "say")
    pieces, pause = [], None  # (sentence or None, silence before it in seconds, audio)
    for kind, value in items:
        if kind == "pause":
            pause = (pause or 0) + value
            continue
        job.step(done / total)
        audio, rate = engine.speak(
            prompt, apply_pronunciations(value, rules), language, speed, STEPS[quality], random.randrange(2**31),
            on_progress=lambda p: job.step((done + p * len(value)) / total))
        audio = np.asarray(audio, dtype=np.float32)
        if len(audio) == 0:
            raise fail(500, "no_sound", "The model returned no sound. Try again or use a longer text.")
        pieces.append((value, pause if pause is not None else (GAP if pieces else 0), audio))
        done, pause = done + len(value), None
    out, parts, position = [], [], 0
    for sentence, silence, audio in pieces:
        out += [np.zeros(round(silence * rate), np.float32), audio]
        position += len(out[-2])
        parts.append((sentence, position, position + len(audio)))
        position += len(audio)
    out.append(np.zeros(round((pause or 0) * rate), np.float32))
    return np.concatenate(out), rate, parts


def timed(text, start, end, rate):
    return {"text": text, "start": round(start / rate, 6), "end": round(end / rate, 6)}


def replace_sentence(text, parts, n, new):
    """The clip's text with sentence ``n`` changed, keeping pause markers and line breaks."""
    end = 0
    for i, part in enumerate(parts[:n + 1]):
        found = re.compile(r"\s+".join(map(re.escape, part["text"].split()))).search(text, end)
        if not found:
            return " ".join(new if j == n else p["text"] for j, p in enumerate(parts))
        end = found.end()
    return text[:found.start()] + new + text[end:]


# ---------- web ----------

app = FastAPI(title="MimicVoice", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
LOCAL = {"127.0.0.1", "localhost"}


def too_large():
    return error("too_large", "This file is too large.")


@app.middleware("http")
async def local_only(request: Request, call_next):
    """Other websites open in the same browser must not be able to use this server."""
    origin = request.headers.get("origin")
    host = urlsplit("//" + request.headers.get("host", ""))
    if host.hostname not in LOCAL or (origin and urlsplit(origin).netloc != host.netloc):
        return JSONResponse({"detail": error("local_only", "Only available on this computer.")}, 403)
    if int(request.headers.get("content-length") or 0) > MAX_UPLOAD:
        return JSONResponse({"detail": too_large()}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'")
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, e):
    return JSONResponse({"detail": error("invalid", "Something in the form is not valid.")}, 422)


@app.exception_handler(OSError)
async def disk_error(request, e):
    log_failure("File error", e)
    reason = e.strerror or type(e).__name__
    return JSONResponse({"detail": error("failed", f"Something went wrong: {reason}", detail=reason)}, 500)


@app.get("/api/status")
def status():
    engine = make_engine()
    return {"app": "MimicVoice", "version": __version__, "phase": Status.phase, "error": Status.error,
            "device": engine.device_name, "jobs": [j.view() for j in active()],
            "transcriber": "ready" if engine.transcriber_ready() else "missing"}


@app.post("/api/wake")
def wake():
    with lock:
        if Status.phase == "sleeping" and not active():
            Status.phase = "loading"
            waiting.put(WAKE)
    return {"ok": True}


@app.post("/api/sleep")
def sleep():
    """Free the memory now. The model loads again when it is next needed."""
    with lock:
        if active():
            raise fail(409, "engine_busy", "Wait for the current clip to finish.")
        if Status.phase == "ready":
            Status.engine.stop()
            Status.phase = "sleeping"
    return {"ok": True}


@app.get("/api/library")
def get_library():
    with lock:
        return {"voices": library.list_voices(), "clips": library.list_clips(),
                "pronunciations": library.read_rules()}


class SpeakRequest(BaseModel):
    voice: str
    text: str = Field(max_length=5000)
    language: str = Field("en", pattern=LANGUAGE)
    speed: float = Field(1.0, ge=0.7, le=1.3)
    quality: str = Field("fast", pattern="^(fast|best)$")
    takes: int = Field(1, ge=1, le=3)


def check_not_renaming(name):
    if any(j.info.get("voice") == name and j.info.get("new_name") for j in active()):
        raise fail(409, "voice_in_use", "This voice is being changed. Wait for that to finish.")


@app.post("/api/speak")
def speak(body: SpeakRequest):
    text = normalize(body.text, body.language).strip()
    items = speakable(parse(text))
    length = sum(len(value) for kind, value in items if kind == "say")
    group = uuid.uuid4().hex[:12] if body.takes > 1 else None

    def work(job):
        folder = library.voice_folder(body.voice)
        job.result = ids = []  # takes already saved stay listed if the job is cancelled
        for take in range(body.takes):
            start = time.time()
            job.info["take"] = take + 1
            audio, rate, parts = render(job, folder, items, body.language, body.speed, body.quality,
                                        take * length, body.takes * length)
            gain = 0.9 / max(float(np.abs(audio).max()), 1e-6)
            audio *= gain
            with lock:
                if job.cancelled:
                    raise Cancelled
                wav = library.clip_path(text)
                library.save_clip(wav, audio, rate, {
                    "text": text, "voice": folder.name, "language": body.language, "quality": body.quality,
                    "speed": body.speed, "seconds": round(len(audio) / rate, 2),
                    "took": round(time.time() - start, 1), "peaks": library.peaks(audio), "gain": gain,
                    "group": group, "take": take + 1 if group else None,
                    "parts": [timed(*part, rate) for part in parts]})
            ids.append(wav.stem)
        return ids

    with lock:
        library.voice_folder(body.voice)
        check_not_renaming(body.voice)
        job = Job("speak", work, text=text[:200], voice=body.voice, take=1, takes=body.takes)
        job.group = group
        return submit(job)


class RedoRequest(BaseModel):
    text: str | None = Field(None, max_length=5000)


@app.post("/api/clips/{clip_id}/parts/{n}/redo")
def redo(clip_id: str, n: int, body: RedoRequest | None = None):
    def load():
        wav = library.clip_file(clip_id)
        meta = library.describe(wav, wav.with_suffix(".json"))
        if not 0 <= n < len(meta.get("parts") or []):
            raise fail(400, "not_redoable", "This sentence cannot be made again.")
        return wav, meta

    def work(job):
        with lock:
            wav, meta = load()
            audio, rate = sf.read(str(wav), dtype="int16")
        folder = library.voice_folder(meta["voice"])
        new, new_rate, _ = render(job, folder, items, meta["language"], meta.get("speed", 1.0), meta["quality"])
        if new_rate != rate:
            raise RuntimeError("the clip has a different sampling rate")
        new *= meta.get("gain") or 0.9 / max(float(np.abs(new).max()), 1e-6)
        new *= min(1.0, 0.98 / max(float(np.abs(new).max()), 1e-6))
        new = np.round(new * 32767).astype(np.int16)  # 16-bit, so the other sentences stay sample-exact
        with lock:
            job.step(job.progress)
            wav, meta = load()  # it may have been deleted or kept meanwhile
            parts = meta["parts"]
            start, end = (round(parts[n][key] * rate) for key in ("start", "end"))
            audio = np.concatenate([audio[:start], new, audio[end:]])
            shift = (len(new) - (end - start)) / rate
            later = [{**p, "start": round(p["start"] + shift, 6), "end": round(p["end"] + shift, 6)}
                     for p in parts[n + 1:]]
            library.save_clip(wav, audio, rate, {
                **meta, "text": replace_sentence(meta["text"], parts, n, sentence),
                "parts": parts[:n] + [timed(sentence, start, start + len(new), rate)] + later,
                "seconds": round(len(audio) / rate, 2), "peaks": library.peaks(audio.astype(np.float32))})
        return [clip_id]

    with lock:
        _, meta = load()
        library.voice_folder(meta.get("voice"))
        check_not_renaming(meta["voice"])
        sentence = meta["parts"][n]["text"]
        if body and body.text is not None:
            sentence = normalize(body.text, meta["language"]).strip()
        items = speakable(parse(sentence))
        return submit(Job("redo", work, voice=meta["voice"], clip=clip_id))


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    if job_id not in jobs:
        raise fail(404, "unknown_job", "Unknown job.")
    return jobs[job_id].view()


@app.delete("/api/jobs/{job_id}")
def cancel(job_id: str):
    with lock:
        job = jobs.get(job_id)
        if job:
            job.cancelled = True
            if job.state == "queued":
                job.state = "cancelled"
    return {"ok": True}


# ---------- voices ----------

def check_size(sample):
    if (sample.size or 0) > MAX_UPLOAD:  # also covers requests sent without a length
        raise HTTPException(413, too_large())


def check_permission(permission):
    if not permission:
        raise fail(400, "no_permission", "Only add your own voice or one you have permission to use.")


def check_name_free(name, own=None):
    pending = [j.info.get("new_name") or "" for j in active()]
    if library.name_taken(name, own) or name.lower() in (p.lower() for p in pending):
        raise fail(409, "name_taken", "A voice with this name already exists.")


def check_not_in_use(name):
    if any(j.info.get("voice") == name for j in active()):
        raise fail(409, "voice_in_use", "This voice is in use. Wait for its clips to finish.")


def write_voice(folder, audio, rate, words, language):
    sf.write(str(folder / "sample.wav"), audio, rate, format="WAV")
    (folder / "text.txt").write_text(words, encoding="utf-8")
    library.write_json(folder / "meta.json", {"language": language})


def in_use_error():
    return fail(409, "voice_in_use", "This voice is open somewhere. Stop playing it and try again.")


@app.post("/api/voices")
def add_voice(name: str = Form("", max_length=60), words: str = Form("", max_length=1000),
              permission: bool = Form(False), sample: UploadFile = File(),
              language: str = Form("", pattern=r"^([a-z]{2,3})?$")):
    words = normalize(words, language or "ro").strip()
    if not name.strip() or not words:
        raise fail(400, "name_words_missing", "Fill in the name and the exact words.")
    name = library.clean_name(name)
    check_permission(permission)
    check_size(sample)

    def work(job):
        job.stage = "preparing_voice"
        encode_voice(library.voice_folder(name))
        return name

    with lock:
        room()
        check_name_free(name)
        audio, rate = library.checked_sample(sample.file)
        folder = library.new_folder()
        try:
            write_voice(folder, audio, rate, words, language or None)
            library.move(folder, library.VOICES / name)
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        return submit(Job("voice", work, voice=name))


@app.post("/api/voices/{name}")
def edit_voice(name: str, new_name: str | None = Form(None, max_length=60),
               words: str | None = Form(None, max_length=1000),
               language: str | None = Form(None, pattern=LANGUAGE), permission: bool = Form(False),
               sample: UploadFile | None = File(None)):
    if sample:
        check_permission(permission)
        check_size(sample)
    with lock:
        folder = library.voice_folder(name)
        check_not_in_use(name)
        target = name if new_name is None else library.clean_name(new_name)
        check_name_free(target, own=name)
        meta = library.read_json(folder / "meta.json")
        language = language or meta.get("language")
        old_words = library.words_of(folder)
        if words is not None:
            words = normalize(words, language or "ro").strip()
            if not words:
                raise fail(400, "name_words_missing", "Fill in the name and the exact words.")

        if not sample and words in (None, old_words):
            if language != meta.get("language"):
                library.write_json(folder / "meta.json", {**meta, "language": language})
            if target != name:
                try:
                    library.move(folder, library.VOICES / target)
                except PermissionError:
                    raise in_use_error()
                library.rename_in_clips(name, target)
            return {"renamed": target}

        room()
        audio, rate = library.checked_sample(sample.file) if sample else library.read_sample(folder / "sample.wav")
        new = library.new_folder()
        try:
            if sample:
                write_voice(new, audio, rate, words or old_words, language)
            else:  # the sample stays byte for byte
                shutil.copyfile(folder / "sample.wav", new / "sample.wav")
                (new / "text.txt").write_text(words, encoding="utf-8")
                library.write_json(new / "meta.json", {**meta, "language": language})
        except BaseException:
            shutil.rmtree(new, ignore_errors=True)
            raise

        def work(job):
            job.stage = "preparing_voice"
            encode_voice(new)
            with lock:
                job.step(job.progress)  # cancelled: the old voice stays
                old = library.voice_folder(name)
                try:
                    library.swap_voice(old, new, target)
                except PermissionError:
                    raise in_use_error()
                if target != name:
                    library.rename_in_clips(name, target)
            return target

        info = {"new_name": target} if target != name else {}
        return submit(Job("voice", work, lambda: shutil.rmtree(new, ignore_errors=True), voice=name, **info))


@app.get("/api/voices/{name}/sample")
def voice_sample(name: str):
    return FileResponse(library.voice_folder(name) / "sample.wav", media_type="audio/wav")


@app.delete("/api/voices/{name}")
def delete_voice(name: str):
    with lock:
        check_not_in_use(name)
        try:
            library.delete_voice(library.voice_folder(name))
        except PermissionError:
            raise in_use_error()
    return {"ok": True}


# ---------- transcription ----------

@app.post("/api/transcribe")
def transcribe(sample: UploadFile = File()):
    check_size(sample)
    if not make_engine().transcriber_ready():
        raise fail(409, "transcriber_missing", "The transcription model is not downloaded yet.")
    with lock:
        room()
        audio, rate = library.read_sample(sample.file)
        folder = library.new_folder()
        path = folder / "sample.wav"

        def work(job):
            job.stage = "transcribing"
            found = alone(lambda engine: engine.transcribe(path))
            return {"text": normalize(found["text"], found["language"] or "").strip(), "language": found["language"]}

        sf.write(str(path), audio, rate)
        return submit(Job("transcribe", work, lambda: shutil.rmtree(folder, ignore_errors=True)))


@app.post("/api/transcriber")
def download_transcriber():
    def work(job):
        job.stage = "downloading"
        engine = make_engine()
        try:
            engine.download_transcriber(on_progress=job.step)
        except Cancelled:
            raise
        except Exception as e:
            log_failure("Download failed", e)
            raise fail(500, "download_failed", "The download failed. Check the connection and try again.")
        finally:
            if not engine.loaded:
                Status.phase = "sleeping"

    with lock:
        for job in active():
            if job.kind == "download" and not job.cancelled:
                return job.view()
        return submit(Job("download", work))


# ---------- text help ----------

class SuggestRequest(BaseModel):
    text: str = Field(max_length=5000)
    language: str = Field("en", pattern=LANGUAGE)


@app.post("/api/suggest")
def suggest(body: SuggestRequest):
    return {"suggestion": suggest_diacritics(body.text) if body.language == "ro" else None}


class SpellingRequest(SuggestRequest):
    ignore: list[Annotated[str, Field(max_length=100)]] = Field([], max_length=1000)


@app.post("/api/spelling")
def check_spelling(body: SpellingRequest):
    with lock:
        said = [part for rule in library.read_rules() for part in rule["word"].split()]
    return {"typos": spelling.typos(body.text, body.language, body.ignore + said)}


class CorrectionsRequest(BaseModel):
    word: str = Field(max_length=100)
    language: str = Field(pattern=LANGUAGE)


@app.post("/api/corrections")
def corrections(body: CorrectionsRequest):
    return {"words": spelling.corrections(body.word, body.language)}


class Rule(BaseModel):
    word: str
    say: str


class Rules(BaseModel):
    rules: list[Rule]


@app.get("/api/pronunciations")
def get_pronunciations():
    return {"rules": library.read_rules()}


@app.put("/api/pronunciations")
def put_pronunciations(body: Rules):
    rules = [{"word": normalize(r.word, "").strip(), "say": r.say.strip()} for r in body.rules]
    if (len(rules) > 500 or not all(1 <= len(v) <= 60 for r in rules for v in r.values())
            or len({r["word"].lower() for r in rules}) != len(rules)):
        raise fail(400, "bad_pronunciation", "Use up to 500 different words, each 1 to 60 characters long.")
    with lock:
        library.write_json(library.RULES, {"rules": rules})
    return {"rules": rules}


# ---------- clips ----------

@app.get("/api/clips/{clip_id}")
def clip(clip_id: str, download: bool = False, kind: str = Query("wav", alias="format", pattern="^(wav|ogg)$")):
    wav = library.clip_file(clip_id)
    if kind == "wav":
        return FileResponse(wav, media_type="audio/wav", filename=wav.name if download else None)
    headers = {"Content-Disposition": f"attachment; filename*=utf-8''{quote(wav.stem)}.ogg"} if download else {}
    return Response(library.ogg(wav), media_type="audio/ogg", headers=headers)


@app.post("/api/clips/{clip_id}/keep")
def keep_clip(clip_id: str):
    with lock:
        group = library.keep_clip(library.clip_file(clip_id))
        for job in active():
            if group and job.group == group:
                job.cancelled = True  # a take was chosen, so no more are needed
    return {"ok": True}


@app.delete("/api/clips/{clip_id}")
def delete_clip(clip_id: str):
    with lock:
        library.delete_clip(library.clip_file(clip_id))
    return {"ok": True}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True))


def start_worker():
    library.cleanup()
    threading.Thread(target=worker, daemon=True, name="worker").start()
