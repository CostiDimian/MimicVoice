"""Runs the engine in a separate process.

Python and PyTorch keep much of their memory even after a model is deleted.
Ending the whole process is the only way to give all of it back.
"""
import multiprocessing
import time
from pathlib import Path

from . import transcribe


class Cancelled(Exception):
    pass


class _Transcriber:
    """Same shape as Engine, but does not import PyTorch."""

    def __init__(self, model_dir):
        self.dir = Path(model_dir) / "transcriber"

    def transcribe(self, wav_path):
        return transcribe.transcribe(self.dir, wav_path)


def _serve(pipe, model_dir, transcriber):
    """Child process: answer calls until the pipe closes."""
    try:
        if transcriber:
            engine = _Transcriber(model_dir)
        else:
            from .engine import Engine
            engine = Engine(model_dir)
    except BaseException as e:
        pipe.send(("error", f"{type(e).__name__}: {e}"))
        return

    def on_progress(value):
        pipe.send(("progress", value))
        if pipe.recv() == "cancel":
            raise Cancelled

    pipe.send(("done", None))
    while True:
        try:
            name, args, wants_progress = pipe.recv()
        except (EOFError, OSError, KeyboardInterrupt):
            return
        try:
            extra = {"on_progress": on_progress} if wants_progress else {}
            pipe.send(("done", getattr(engine, name)(*args, **extra)))
        except Cancelled:
            pipe.send(("cancelled", None))
        except Exception as e:
            pipe.send(("error", f"{type(e).__name__}: {e}"))


class EngineProcess:
    """Used by one thread at a time (the server's job worker), except for ``stop``."""

    def __init__(self, model_dir):
        self.dir = str(model_dir)
        self.process = self.pipe = self.device_name = None
        self.last_used = time.time()

    @property
    def loaded(self):
        return self.process is not None and self.process.is_alive()

    def _start(self, transcriber=False):
        context = multiprocessing.get_context("spawn")
        self.pipe, theirs = context.Pipe()
        self.process = context.Process(target=_serve, args=(theirs, self.dir, transcriber), daemon=True)
        self.process.start()
        theirs.close()
        self._answer(None)

    def _answer(self, on_progress):
        try:
            while True:
                kind, value = self.pipe.recv()
                if kind == "done":
                    return value
                if kind == "cancelled":
                    raise Cancelled
                if kind == "error":
                    raise RuntimeError(value)
                try:
                    on_progress(value)
                except Cancelled:
                    self.pipe.send("cancel")
                else:
                    self.pipe.send("go")
        except (EOFError, OSError):
            self.stop()
            raise RuntimeError("the voice engine stopped, probably because the computer ran out of memory. "
                               "Close other programs and try again.") from None

    def _call(self, name, *args, on_progress=None):
        try:
            self.pipe.send((name, args, on_progress is not None))
            return self._answer(on_progress)
        finally:
            self.last_used = time.time()

    def load(self):
        if not self.loaded:
            try:
                self._start()
                self.device_name = self._call("load")
            except Exception:
                self.stop()
                raise

    def encode_voice(self, wav_path, words, save_to):
        # Needs a different, large model: give it a process of its own and end it afterwards.
        self.stop()
        try:
            self._start()
            self._call("encode_voice", str(wav_path), words, str(save_to))
        finally:
            self.stop()

    def transcriber_ready(self):
        return transcribe.is_ready(Path(self.dir) / "transcriber")

    def download_transcriber(self, on_progress):
        transcribe.download(Path(self.dir) / "transcriber", on_progress)

    def transcribe(self, wav_path):
        """Return {"text", "language"}. Makes room first and ends its process afterwards."""
        self.stop()
        try:
            self._start(transcriber=True)
            return self._call("transcribe", str(wav_path))
        finally:
            self.stop()

    def speak(self, *args, on_progress):
        self.load()
        return self._call("speak", *args, on_progress=on_progress)

    def stop(self):
        process, self.process = self.process, None
        if process is not None:
            process.terminate()
            process.join(10)
            self.pipe.close()
