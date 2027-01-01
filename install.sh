#!/bin/sh
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
    echo "ERROR: python3 was not found. Install Python 3.10 to 3.13 (with venv) and run this again." >&2
    exit 1
fi
exec python3 install.py "$@"
