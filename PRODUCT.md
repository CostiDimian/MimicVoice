# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
People who find MimicVoice on GitHub and install it on their own computer. They arrive without guidance, often on a modest laptop, and want to hear a text in a voice they added. Romanian and English speakers are both first-class.

## Product Purpose
Type a text and hear it in a voice made from a 3 to 20 second sample (5 to 10 is best). Success: a newcomer adds a voice, writes a text and plays the first clip without reading documentation.

## Positioning
Voice cloning that runs entirely on the user's computer: no account, no cloud, no training step. Light enough for a 2 GB graphics card.

## Operating Context
Runs at 127.0.0.1 in the browser. Generation takes from about 10 seconds to over a minute, so waiting, progress and cancel are part of normal use. Clips are downloaded as WAV or as WhatsApp audio (OGG).

## Capabilities and Constraints
- Voices: add by recording or file, trim, transcribe, edit, delete, with a permission confirmation.
- Text: pause marks, pronunciations, Romanian letter suggestions; language, speed, Fast/Best quality, one to three takes.
- Clips: play, search, keep one take, redo one sentence, download, delete.
- Status: starting, loading, ready, resting, error; click to free memory.
- Plain HTML, CSS and JavaScript with no build step and no dependencies. The server's Content-Security-Policy allows only its own files; the page must work offline.
- The page shares the computer with a heavy model: animation must be cheap.

## Brand Commitments
- Name MimicVoice and the coral waveform icon.
- The existing colour theme in dark and light (confirmed by the user): blue-black or cool grey grounds with a coral accent.
- One standout motion moment: the voice waveform comes alive while speaking and playing. Everything else is quick and smooth (confirmed by the user).
- The layout may be rearranged freely (confirmed by the user).

## Evidence on Hand
README.md holds measured speed and memory figures. Waveforms are drawn from real audio peaks. There are no testimonials or usage numbers; do not invent any.

## Product Principles
1. The voice is the subject: show real sound, not decoration.
2. Always say what the computer is doing and how long is left.
3. A newcomer's next step is always visible.
4. Nothing leaves the computer.

## Accessibility & Inclusion
Keyboard operation, visible focus, labelled controls and reduced-motion support exist today and must remain.
