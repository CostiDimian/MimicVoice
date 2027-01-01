"""A fresh server for every test: empty data folder, fake engine, its own worker thread."""
import importlib
import io
import sys
import time
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def sample(seconds=3.0, loudness=0.3, rate=16000):
    out = io.BytesIO()
    sf.write(out, loudness * np.sin(np.arange(int(seconds * rate)) * 0.05), rate, format="WAV")
    return out.getvalue()


class App:
    def __init__(self, server, client, engine, data):
        self.server, self.http, self.engine, self.data = server, client, engine, data

    def wait(self, response):
        """Follow a job to its end."""
        assert response.status_code == 200, response.text
        job = response.json()
        end = time.time() + 10
        while job["state"] in ("queued", "running"):
            assert time.time() < end, job
            time.sleep(0.01)
            job = self.http.get(f"/api/jobs/{job['id']}").json()
        return job

    def done(self, response):
        job = self.wait(response)
        assert job["state"] == "done", job
        return job["result"]

    def idle(self):
        """Wait until the model is loaded again and nothing is left to do."""
        end = time.time() + 10
        while self.server.active() or not self.server.waiting.empty() or self.server.Status.phase == "loading":
            assert time.time() < end
            time.sleep(0.01)

    def add(self, name="Ana", words="These are my words.", **extra):
        return self.http.post("/api/voices", data={"name": name, "words": words, "permission": "true", **extra},
                              files={"sample": ("s.wav", sample())})

    def speak(self, text="The first sentence is here. And the second one follows.", voice="Ana", **extra):
        return self.http.post("/api/speak", json={"voice": voice, "text": text, **extra})

    def library(self):
        return self.http.get("/api/library").json()

    def clip(self, clip_id):
        return next(c for c in self.library()["clips"] if c["id"] == clip_id)

    def audio(self, clip_id):
        return sf.read(str(self.data / "output" / f"{clip_id}.wav"), dtype="int16")[0]


@pytest.fixture
def app(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from fake_engine import FakeEngine

    model = tmp_path / "model"
    model.mkdir()
    (model / "model.safetensors").write_bytes(b"")
    data = tmp_path / "data"
    monkeypatch.setenv("MIMICVOICE_DATA", str(data))
    monkeypatch.setenv("MIMICVOICE_MODEL", str(model))
    import mimicvoice
    for name in ("server", "library"):
        sys.modules.pop(f"mimicvoice.{name}", None)
        if hasattr(mimicvoice, name):
            delattr(mimicvoice, name)
    server = importlib.import_module("mimicvoice.server")
    engine = FakeEngine()
    server.Status.engine = engine
    server.start_worker()
    with TestClient(server.app, base_url="http://127.0.0.1") as client:
        it = App(server, client, engine, data)
        it.idle()
        yield it
        for event in engine.slow.values():
            event.set()


@pytest.fixture
def ana(app):
    app.done(app.add())
    app.idle()
    return app
