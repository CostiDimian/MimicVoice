# MimicVoice

Local voice cloning app: a FastAPI server on `127.0.0.1` and a plain web page. Public on GitHub, used by people who are not programmers, in English and Romanian.

## Commands

On Windows use `.venv\Scripts\python.exe`; elsewhere `.venv/bin/python`.

- Run: `MimicVoice.bat` or `sh mimicvoice.sh` (port 7860; the `--port` and `--no-browser` options)
- Tests: `python -m pip install -r requirements-dev.txt`, then `python -m pytest tests`. They use a fake engine, so no model or PyTorch is needed. The app's own `.venv` has no pytest.
- Scripts: `node --check` on each file in `mimicvoice/web/*.js`. CI runs this and the tests on Windows and Linux, Python 3.10 and 3.13.

## Where things are

- `mimicvoice/server.py`: API, job queue, and the page's files
- `mimicvoice/worker.py`, `engine.py`: the voice model, in a separate process so that its memory can be freed
- `mimicvoice/library.py`: voices, clips and pronunciation rules on disk
- `mimicvoice/text.py`: sentences, pauses, pronunciations, missing Romanian letters
- `mimicvoice/spelling.py`, `dictionaries/`: typos, offline
- `mimicvoice/web/`: the page. `app.js` (main view), `extras.js` (text helpers, sentence editing, start), `spelling.js` (underlines), `voice.js` (voice dialogs), `wave.js` (the sound drawing), `i18n.js` (all words)

## Rules

- The page has no build step, no dependencies and no internet access; a strict Content-Security-Policy enforces it. Keep it that way.
- Every visible word goes in `i18n.js`, in both `en` and `ro`. Server errors have a code that is translated there.
- Romanian uses comma-below ș and ț, never cedilla.
- Correct text must never be marked as a typo: when unsure, leave it unmarked. To add a language, put `xx.dic`, `xx.aff` (Hunspell, UTF-8) and `xx.LICENSE.txt` in `dictionaries/` and add correct sentences to `tests/test_spelling.py`.
- In `style.css`, `#text` and `.marks` must keep the same font, padding and wrapping, or the underlines drift.
- Look and motion follow `DESIGN.md` and `PRODUCT.md`. Keep the colors, both themes, keyboard use and reduced motion working.
- It must run on 8 GB of RAM with a 2 GB graphics card: watch memory and do not load things before they are needed.
- Never log or upload the user's text or voices. `voices/` (except `Cosmin`), `output/`, `model/` and `pronunciations.json` are private and ignored by git.
- Do not change the pinned versions of PyTorch, transformers or `av` without testing the real model.
