#!/bin/sh
cd "$(dirname "$0")" || exit 1
if ! .venv/bin/python -c "" >/dev/null 2>&1; then
    echo "ERROR: MimicVoice is not installed yet, or the folder was moved. Run: sh install.sh" >&2
    exit 1
fi
exec .venv/bin/python -m mimicvoice "$@"
