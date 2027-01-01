"""MimicVoice installer. Needs only Python; everything goes in this folder.

    python install.py            detect the graphics card
    python install.py --cpu      use the processor only
    python install.py --dry-run  only say what would be done

On Windows, install.bat finds Python (or gets a private one) and runs this.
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
    cards = []
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,compute_cap", "--format=csv,noheader"],
                             capture_output=True, text=True, errors="replace", timeout=30, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    for line in out.splitlines():
        try:
            name, cap = [x.strip() for x in line.rsplit(",", 1)]
            cards.append((float(cap), name))
        except ValueError:
            pass  # a warning, or a card that does not say what it can do
    if not cards:
        return "cpu", "processor (no NVIDIA card found)"
    cap, name = max(cards, key=lambda card: card[0])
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


def make_env():
    """Create .venv, or rebuild one that was left half made or whose Python is gone."""
    if PY.exists():
        try:
            # Not "pip --version": it prints the folder's path, which can fail on unusual letters.
            check = [str(PY), "-c", "import pip._internal.cli.main"]
            if subprocess.run(check, capture_output=True).returncode == 0:
                return
        except OSError:
            pass
        print("The environment in .venv is incomplete; making it again.", flush=True)
    venv.create(ENV, clear=ENV.exists(), with_pip=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cpu", action="store_true", help="do not use the graphics card")
    parser.add_argument("--dry-run", action="store_true", help="say what would be done, download nothing")
    parser.add_argument("--no-pause", action="store_true", help="for install.bat: close without waiting for a key")
    args = parser.parse_args()
    if not (3, 10) <= sys.version_info[:2] <= (3, 13):
        sys.exit(f"Python 3.10 to 3.13 is needed; this is {sys.version.split()[0]}. Get it from https://www.python.org")

    build, label = choose_build(args.cpu)
    print(f"[1/4] Setting up for: {label}", flush=True)
    if args.dry_run:
        private = (ROOT / ".python") in Path(sys.base_prefix).resolve().parents
        print(f"Python: {sys.version.split()[0]} at {sys.executable} "
              f"({'private to this folder' if private else 'already on this computer'})")
        print(f"PyTorch: {TORCH}, build {build or 'standard'}")
        print("Dry run: nothing was installed.")
        return
    # pip prints paths; without this, unusual letters in them can stop it when output is redirected.
    os.environ["PYTHONUTF8"] = "1"
    make_env()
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
    # A folder name may have letters that the console cannot show.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    try:
        main()
    except subprocess.CalledProcessError:
        sys.exit("\nThe installation stopped because of the error above. "
                 "Check your internet connection and free disk space, then run it again; it continues where it left off.")
    except OSError as e:
        sys.exit(f"\nThe installation stopped: {e}. Close MimicVoice, check free disk space, then run it again.")
