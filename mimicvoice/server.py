"""Local web server for MimicVoice. Listens on this computer only."""
import json
import logging
import os
import queue
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import soundfile as sf
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .worker import Cancelled, EngineProcess

ROOT = Path(__file__).resolve().parent.parent
MODEL = Path(os.environ.get("MIMICVOICE_MODEL", ROOT / "model"))
DATA = Path(os.environ.get("MIMICVOICE_DATA", ROOT))
VOICES, OUTPUT = DATA / "voices", DATA / "output"
IDLE_MINUTES = float(os.environ.get("MIMICVOICE_IDLE_MINUTES", 10))
STEPS = {"fast": 16, "best": 32}
MAX_UPLOAD = 25 * 2**20
log = logging.getLogger("mimicvoice")

for folder in (VOICES, OUTPUT):
    folder.mkdir(parents=True, exist_ok=True)


# ---------- engine, loaded in the background so the page opens at once ----------

class Status:
    engine = None
    phase = "starting"  # starting, loading, ready, sleeping, error
    error = None


def encode_voice(folder):
    """Prepare a voice (once). The speech model makes room for this and is loaded again afterwards."""
    Status.phase = "loading"
    if Status.engine is None:
        Status.engine = EngineProcess(MODEL)
    try:
        Status.engine.encode_voice(folder / "sample.wav", (folder / "text.txt").read_text(encoding="utf-8").strip(),
                                   folder / "voice.pt")
    finally:
        Status.phase = "sleeping"


def get_engine():
    if Status.engine is None:
        Status.engine = EngineProcess(MODEL)
    if not Status.engine.loaded:
        Status.phase = "loading"
        try:
            Status.engine.load()
        except Exception as e:
            Status.phase, Status.error = "error", f"The voice model could not be loaded: {e}"[:300]
            raise
    Status.phase, Status.error = "ready", None
    return Status.engine


# ---------- jobs: one worker, so memory use stays flat ----------

class Job:
    def __init__(self, kind, work, **info):
        self.id, self.kind, self.work, self.info = uuid.uuid4().hex[:12], kind, work, info
        self.state, self.progress, self.error, self.result = "queued", 0.0, None, None
        self.cancelled = False

    def step(self, value):
        self.progress = value
        if self.cancelled:
            raise Cancelled

    def view(self):
        return {"id": self.id, "kind": self.kind, "state": self.state, "progress": round(self.progress, 3),
                "error": self.error, "result": self.result, **self.info}


jobs, waiting = {}, queue.Queue()


def submit(job):
    for old in [j.id for j in jobs.values() if j.state in ("done", "failed", "cancelled")][:-20]:
        jobs.pop(old, None)
    if sum(j.state in ("queued", "running") for j in jobs.values()) >= 20:
        raise HTTPException(429, "Too many clips are waiting. Let some finish first.")
    jobs[job.id] = job
    waiting.put(job)
    return job.view()


def worker():
    try:
        get_engine()
    except Exception:
        log.exception("Loading failed")
    while True:
        try:
            job = waiting.get(timeout=15)
        except queue.Empty:
            engine = Status.engine
            if engine and engine.loaded and IDLE_MINUTES > 0 and time.time() - engine.last_used > IDLE_MINUTES * 60:
                engine.stop()
                Status.phase = "sleeping"
            continue
        if job.cancelled:
            job.state = "cancelled"
            continue
        job.state = "running"
        try:
            job.result = job.work(job)
            job.progress, job.state = 1.0, "done"
        except Cancelled:
            job.state = "cancelled"
        except Exception as e:
            log.exception("Job failed")
            job.state = "failed"
            job.error = ("Not enough memory. Close other programs or use a shorter text."
                         if "out of memory" in str(e).lower() or isinstance(e, MemoryError)
                         else f"Something went wrong: {e}"[:300])


# ---------- voices and clips on disk ----------

def peaks(audio, n=120):
    parts = np.array_split(np.abs(audio), n)
    p = np.array([float(x.max()) if len(x) else 0.0 for x in parts])
    return [round(float(v), 3) for v in p / (p.max() or 1)]


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def describe(wav, meta_path):
    """Length and waveform of a file, remembered in a small JSON file next to it."""
    meta = read_json(meta_path)
    if "peaks" not in meta:
        audio, rate = sf.read(str(wav), always_2d=True)
        meta.update(seconds=round(len(audio) / rate, 2), peaks=peaks(audio.mean(axis=1)))
        write_json(meta_path, meta)
    return meta


def list_voices():
    out = []
    for folder in sorted(VOICES.iterdir(), key=lambda p: p.name.lower()):
        if (folder / "sample.wav").is_file() and (folder / "text.txt").is_file():
            try:
                meta = describe(folder / "sample.wav", folder / "meta.json")
            except Exception:
                continue
            out.append({"name": folder.name, "seconds": meta["seconds"], "peaks": meta["peaks"],
                        "words": (folder / "text.txt").read_text(encoding="utf-8").strip()})
    return out


def list_clips():
    out = []
    for wav in sorted(OUTPUT.glob("*.wav"), key=lambda p: p.stat().st_mtime, reverse=True)[:200]:
        try:
            meta = describe(wav, wav.with_suffix(".json"))
        except Exception:
            continue
        out.append({"id": wav.stem, "created": wav.stat().st_mtime, "text": meta.get("text") or re.sub(r"^\d{8}[_-]\d{6}[_-]", "", wav.stem).replace("_", " "),
                    "voice": meta.get("voice", ""), "seconds": meta["seconds"], "peaks": meta["peaks"],
                    "took": meta.get("took")})
    return out


def voice_folder(name):
    # Compare with the real folder names, so a crafted name can never leave the voices folder.
    for folder in VOICES.iterdir():
        if folder.name == name and (folder / "sample.wav").is_file():
            return folder
    raise HTTPException(404, "This voice no longer exists.")


def clip_file(clip_id):
    for wav in OUTPUT.glob("*.wav"):
        if wav.stem == clip_id:
            return wav
    raise HTTPException(404, "This clip no longer exists.")


# ---------- web ----------

app = FastAPI(title="MimicVoice", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
LOCAL = {"127.0.0.1", "localhost"}


@app.middleware("http")
async def local_only(request: Request, call_next):
    """Other websites open in the same browser must not be able to use this server."""
    origin = request.headers.get("origin")
    host = urlsplit("//" + request.headers.get("host", ""))
    if host.hostname not in LOCAL or (origin and urlsplit(origin).netloc != host.netloc):
        return JSONResponse({"detail": "Only available on this computer."}, 403)
    if int(request.headers.get("content-length") or 0) > MAX_UPLOAD:
        return JSONResponse({"detail": "This file is too large."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'")
    return response


@app.get("/api/status")
def status():
    engine = Status.engine
    return {"app": "MimicVoice", "version": __version__, "phase": Status.phase, "error": Status.error,
            "device": engine.device_name if engine else None,
            "jobs": [j.view() for j in list(jobs.values()) if j.state in ("queued", "running")]}


@app.get("/api/library")
def library():
    return {"voices": list_voices(), "clips": list_clips()}


class SpeakRequest(BaseModel):
    voice: str
    text: str = Field(max_length=5000)
    language: str = Field("en", pattern=r"^[a-z]{2,3}$")
    speed: float = Field(1.0, ge=0.7, le=1.3)
    quality: str = Field("fast", pattern="^(fast|best)$")


@app.post("/api/speak")
def speak(body: SpeakRequest):
    text = body.text.strip()
    if not re.search(r"\w", text):
        raise HTTPException(400, "Type a text first.")
    folder = voice_folder(body.voice)

    def work(job):
        start = time.time()
        prompt = folder / "voice.pt"
        if not prompt.exists():
            encode_voice(folder)
        engine = get_engine()
        audio, rate = engine.speak(prompt, text, body.language, body.speed, STEPS[body.quality], on_progress=job.step)
        audio = np.asarray(audio, dtype=np.float32)
        if len(audio) == 0:
            raise RuntimeError("the model returned no sound. Try again or use a longer text.")
        audio *= 0.9 / max(float(np.abs(audio).max()), 1e-6)
        slug = re.sub(r"[^\w]+", "-", text)[:40].strip("-") or "clip"
        wav = OUTPUT / f"{time.strftime('%Y%m%d-%H%M%S')}-{slug}.wav"
        with sf.SoundFile(str(wav), "w", rate, 1, "PCM_16") as f:
            f.comment = "AI-generated speech (MimicVoice)"
            f.write(audio)
        write_json(wav.with_suffix(".json"), {
            "text": text, "voice": folder.name, "language": body.language, "quality": body.quality,
            "seconds": round(len(audio) / rate, 2), "took": round(time.time() - start, 1), "peaks": peaks(audio)})
        return wav.stem

    return submit(Job("speak", work, text=text[:200], voice=folder.name))


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "Unknown job.")
    return jobs[job_id].view()


@app.delete("/api/jobs/{job_id}")
def cancel(job_id: str):
    if job_id in jobs:
        jobs[job_id].cancelled = True
    return {"ok": True}


@app.post("/api/voices")
def add_voice(name: str = Form(max_length=60), words: str = Form(max_length=1000),
              permission: bool = Form(False), sample: UploadFile = File()):
    name = re.sub(r"[^\w \-]", "", name).strip()
    words = words.strip()
    if not name or not words:
        raise HTTPException(400, "Fill in the name and the exact words.")
    if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", name):
        raise HTTPException(400, "Choose another name.")
    if not permission:
        raise HTTPException(400, "Only add your own voice or one you have permission to use.")
    if any(p.name.lower() == name.lower() for p in VOICES.iterdir()):
        raise HTTPException(409, "A voice with this name already exists.")
    try:
        audio, rate = sf.read(sample.file, always_2d=True)
    except Exception:
        raise HTTPException(400, "This audio file could not be read.")
    seconds = len(audio) / rate
    if not 2 <= seconds <= 20:
        raise HTTPException(400, f"The sample is {seconds:.1f} s long. Use 3 to 20 s; 5 to 10 s is best.")
    if float(np.abs(audio).max()) < 0.01:
        raise HTTPException(400, "The sample is silent. Check your microphone.")
    folder = VOICES / name
    folder.mkdir()
    sf.write(str(folder / "sample.wav"), audio.mean(axis=1), rate)
    (folder / "text.txt").write_text(words, encoding="utf-8")

    def work(job):
        encode_voice(folder)
        get_engine()
        return name

    return submit(Job("voice", work, voice=name))


@app.get("/api/voices/{name}/sample")
def voice_sample(name: str):
    return FileResponse(voice_folder(name) / "sample.wav", media_type="audio/wav")


@app.delete("/api/voices/{name}")
def delete_voice(name: str):
    if any(j.state in ("queued", "running") and j.info.get("voice") == name for j in jobs.values()):
        raise HTTPException(409, "This voice is in use. Wait for its clips to finish.")
    shutil.rmtree(voice_folder(name))
    return {"ok": True}


@app.get("/api/clips/{clip_id}")
def clip(clip_id: str, download: bool = False):
    wav = clip_file(clip_id)
    return FileResponse(wav, media_type="audio/wav", filename=wav.name if download else None)


@app.delete("/api/clips/{clip_id}")
def delete_clip(clip_id: str):
    wav = clip_file(clip_id)
    wav.with_suffix(".json").unlink(missing_ok=True)
    wav.unlink()
    return {"ok": True}


@app.post("/api/sleep")
def sleep():
    """Free the memory now. The model loads again when it is next needed."""
    if any(j.state in ("queued", "running") for j in jobs.values()):
        raise HTTPException(409, "Wait for the current clip to finish.")
    if Status.phase == "ready":
        Status.engine.stop()
        Status.phase = "sleeping"
    return {"ok": True}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True))


def start_worker():
    threading.Thread(target=worker, daemon=True, name="worker").start()
