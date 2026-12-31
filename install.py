"""MimicVoice installer. Needs only Python; everything goes in this folder.

    python install.py            detect the graphics card
    python install.py --cpu      use the processor only
"""
import argparse
import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PY = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
TORCH = "2.9.1"
MODEL_REPO = "k2-fsa/OmniVoice"


def run(*args):
    subprocess.run([str(a) for a in args], check=True, cwd=ROOT)


def choose_build(cpu_only):
    """Pick the PyTorch build for this computer."""
    if sys.platform == "darwin":
        return None, "Mac (processor)"
    if cpu_only:
        return "cpu", "processor only"
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,compute_cap", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=30, check=True).stdout
        name, cap = [x.strip() for x in out.strip().splitlines()[0].rsplit(",", 1)]
        cap = float(cap)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return "cpu", "processor (no NVIDIA card found)"
    if cap < 5:
        return "cpu", f"processor ({name} is too old)"
    # cu126 still supports old cards (GTX 900/1000); RTX 50 needs cu128.
    return ("cu128" if cap >= 9 else "cu126"), name


# Runs inside the new environment.
DOWNLOAD = r"""
import os, sys, time
# Plain HTTP with a timeout: the default transfer method can hang for ever on some connections.
os.environ.update(HF_HUB_DISABLE_XET="1", HF_HUB_DOWNLOAD_TIMEOUT="30", HF_HUB_DISABLE_SYMLINKS_WARNING="1")
from pathlib import Path
import torch
from huggingface_hub import snapshot_download
from safetensors.torch import load_file, save_file
model = Path("model")
final, full = model / "model.safetensors", model / "download" / "model.safetensors"
if not (final.exists() and (model / "audio_tokenizer" / "model.safetensors").exists()):
    for attempt in range(1, 9):
        try:
            snapshot_download(sys.argv[1], local_dir=model / "download", max_workers=2)
            break
        except Exception as e:
            if attempt == 8:
                raise
            print(f"Connection problem ({type(e).__name__}). Continuing in 10 s...", flush=True)
            time.sleep(10)
    print("Converting the model to half size...", flush=True)
    tensors = {k: (v.half() if v.is_floating_point() else v) for k, v in load_file(full).items()}
    save_file(tensors, model / "model.tmp", metadata={"format": "pt"})
    del tensors
    import shutil
    for item in (model / "download").iterdir():
        if item.name not in ("model.safetensors", ".cache", ".gitattributes"):
            target = model / item.name
            if target.is_dir():
                shutil.rmtree(target)
            shutil.move(str(item), str(target))
    (model / "model.tmp").replace(final)
    shutil.rmtree(model / "download", ignore_errors=True)
print("Voice model ready.")
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cpu", action="store_true", help="do not use the graphics card")
    args = parser.parse_args()
    if not (3, 10) <= sys.version_info[:2] <= (3, 13):
        sys.exit(f"Python 3.10 to 3.13 is needed; this is {sys.version.split()[0]}. Get it from https://www.python.org")

    build, label = choose_build(args.cpu)
    print(f"[1/4] Setting up for: {label}", flush=True)
    if not PY.exists():
        venv.create(ENV, with_pip=True)
    print("[2/4] Downloading PyTorch (up to 3 GB)...", flush=True)
    index = ["--index-url", f"https://download.pytorch.org/whl/{build}"] if build else []
    run(PY, "-m", "pip", "install", "--disable-pip-version-check", "-q", "--progress-bar", "on",
        f"torch=={TORCH}", f"torchaudio=={TORCH}", *index)
    print("[3/4] Installing the app's packages...", flush=True)
    run(PY, "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", "requirements.txt")
    # OmniVoice also lists demo and training packages that this app never uses.
    run(PY, "-m", "pip", "install", "--disable-pip-version-check", "-q", "--no-deps", "omnivoice==0.2.1")
    print("[4/4] Downloading the voice model (about 3 GB)...", flush=True)
    (ROOT / "model").mkdir(exist_ok=True)
    run(PY, "-c", DOWNLOAD, MODEL_REPO)
    print("\nDone! Start the app with " + ("MimicVoice.bat" if os.name == "nt" else "./mimicvoice.sh"))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError:
        sys.exit("\nThe installation stopped because of the error above. "
                 "Check your internet connection and free disk space, then run it again; it continues where it left off.")
