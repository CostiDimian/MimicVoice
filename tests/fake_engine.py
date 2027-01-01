"""Stands in for worker.EngineProcess: no PyTorch, no model. Speech is a tone."""
import threading
import time

import numpy as np

from mimicvoice.worker import Cancelled

RATE = 24000
SAMPLES_PER_CHARACTER = 200


class FakeEngine:
    def __init__(self, model_dir=None):
        self.loaded = False
        self.device_name = None
        self.last_used = time.time()
        self.ready = True  # the transcription model
        self.calls = []  # (method, arguments...)
        self.fail = {}  # method -> exception to raise
        self.cancel = set()  # methods that report being cancelled
        self.slow = {}  # method -> event to wait for
        self.started = threading.Event()  # set when a slow method is waiting
        self.silent = False

    def _call(self, method, *args):
        self.calls.append((method, *args))
        if method in self.slow:
            self.started.set()
            assert self.slow[method].wait(10), f"{method} was never released"
        if method in self.cancel:
            raise Cancelled
        if method in self.fail:
            raise self.fail[method]

    def load(self):
        self._call("load")
        self.loaded, self.device_name = True, "Fake"

    def stop(self):
        self.calls.append(("stop",))
        self.loaded = False

    def encode_voice(self, wav, words, save_to):
        self.stop()
        self._call("encode_voice", str(wav), words)
        with open(save_to, "wb") as f:
            f.write(b"prompt:" + words.encode())

    def speak(self, prompt_path, text, language, speed, steps, seed, on_progress):
        on_progress(0.0)
        self._call("speak", text, language, speed, steps, seed)
        on_progress(0.5)
        on_progress(1.0)
        n = 0 if self.silent else len(text) * SAMPLES_PER_CHARACTER
        loudness = 0.2 + (seed % 1000) / 5000
        return (loudness * np.sin(np.arange(n) * 0.07)).astype(np.float32), RATE

    def transcribe(self, wav_path):
        self.stop()
        self._call("transcribe", str(wav_path))
        return {"text": "Şi ţie", "language": "ro"}

    def transcriber_ready(self):
        return self.ready

    def download_transcriber(self, on_progress):
        on_progress(0.3)
        self._call("download_transcriber")
        on_progress(1.0)
        self.ready = True

    def said(self):
        return [call[1] for call in self.calls if call[0] == "speak"]
