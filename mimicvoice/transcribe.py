"""Writes down what is said in a voice sample, on this computer (Whisper large-v3-turbo)."""
import os
from pathlib import Path

REPO = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
FILES = ("config.json", "model.bin", "preprocessor_config.json", "tokenizer.json", "vocabulary.json")


def is_ready(folder):
    return all((Path(folder) / name).is_file() for name in FILES)


def download(folder, on_progress):
    """Fetch the model once. An interrupted download continues where it stopped."""
    import requests
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name in sorted(FILES, key=lambda n: n == "model.bin"):  # the big one last
        target, partial = folder / name, folder / (name + ".part")
        for attempt in range(8):
            if target.is_file():
                break
            have = partial.stat().st_size if partial.exists() else 0
            try:
                with requests.get(f"https://huggingface.co/{REPO}/resolve/main/{name}", stream=True, timeout=30,
                                  headers={"Range": f"bytes={have}-"} if have else {}) as r:
                    r.raise_for_status()
                    if have and r.status_code != 206:
                        have = 0
                    total = have + int(r.headers.get("Content-Length", 0))
                    with open(partial, "ab" if have else "wb") as f:
                        for block in r.iter_content(2**20):
                            f.write(block)
                            have += len(block)
                            if name == "model.bin" and total:
                                on_progress(min(have / total, 1.0))
                if total and have < total:
                    continue
                os.replace(partial, target)
            except requests.RequestException:
                if attempt == 7:
                    raise RuntimeError("download failed, check the internet connection") from None


def transcribe(folder, wav_path):
    from faster_whisper import WhisperModel
    model = WhisperModel(str(folder), device="cpu", compute_type="int8", cpu_threads=os.cpu_count() // 2 or 1)
    segments, info = model.transcribe(str(wav_path), beam_size=5)
    return {"text": " ".join(s.text.strip() for s in segments), "language": info.language}
