"""Start MimicVoice:  python -m mimicvoice [--port 7860] [--no-browser]"""
import argparse
import json
import logging
import os
import socket
import sys
import threading
import urllib.request
import warnings
import webbrowser


def already_running(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=1) as r:
            return json.load(r).get("app") == "MimicVoice"
    except Exception:
        return False


def is_free(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def main():
    parser = argparse.ArgumentParser(prog="mimicvoice")
    parser.add_argument("--port", type=int, default=7860)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    warnings.filterwarnings("ignore", message=".*ffmpeg.*")
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")

    port = args.port
    if already_running(port):
        print("MimicVoice is already open.")
        if not args.no_browser:
            webbrowser.open(f"http://127.0.0.1:{port}")
        return
    while not is_free(port):
        port += 1

    from . import server
    if not (server.MODEL / "model.safetensors").exists():
        sys.exit("The voice model is missing. Run the installer first (install.bat or ./install.sh).")
    import uvicorn
    url = f"http://127.0.0.1:{port}"
    print(f"MimicVoice is running at {url}\nClose this window to stop it.", flush=True)
    server.start_worker()
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    uvicorn.run(server.app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
