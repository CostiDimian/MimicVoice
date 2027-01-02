# MimicVoice

Type a text and hear it in a voice you added from a few seconds of audio. It runs on your own computer: no account, no cloud, no training step.

![MimicVoice with voices on the left, the text and its sound in the middle, and the clips on the right](docs/screenshot.png)

- **Voice cloning** from a 5 to 10 second sample, recorded in the app or loaded from a file
- **31 languages** in the menu, including Romanian and English
- **Fast and Best** quality, speaking speed, live progress and cancel
- **Up to three takes** of a text, and you keep the best one
- **Fix one sentence** of a long text without making the rest again
- **Pauses and pronunciations:** `[pause 1.5]` in the text, and your own list of how words should be said
- **Writes the words of your sample for you**, on your computer (an optional 1.6 GB download, offered the first time)
- **Trim a long recording** in the app, with warnings about noise, long pauses and low volume
- **Edit a voice** later: its name, words or sample
- **Every clip is kept**, and can be downloaded as WAV or as WhatsApp audio (OGG/Opus)
- **Romanian and English** interface, and suggestions for missing Romanian letters
- **Light on memory:** made to run on a 2 GB graphics card, and frees its memory after 10 idle minutes

## Install

You need about 10 GB of free disk space and 8 GB of RAM.

**Windows:** download this repository (Code > Download ZIP) and unpack it, or clone it. Then double-click `install.bat`, and `MimicVoice.bat` to start. You do not need Python: if it is missing, the installer puts a private copy in the app's folder.

**Linux and macOS:** with Python 3.10 to 3.13 installed,

```sh
git clone https://github.com/CostiDimian/MimicVoice.git
cd MimicVoice
sh install.sh
sh mimicvoice.sh
```

The installer detects your graphics card and downloads the right version of PyTorch and the voice model (several GB in total). If it is interrupted, run it again. The app opens in your browser at `http://127.0.0.1:7860`.

| Computer | What is used |
|---|---|
| NVIDIA GTX 900 series or newer, RTX 20 to 50 series | Graphics card |
| AMD, Intel, Mac, or no graphics card | Processor (slower) |

To ignore the graphics card, install with `install.bat --cpu` or `sh install.sh --cpu`.

## Speed and memory

Measured on Windows 11 with an NVIDIA MX110 (2 GB), an Intel i5-8265U and 8 GB of RAM, with a two-second sentence:

| | 1.0 | 1.1 |
|---|---|---|
| Speak, Fast | 30 s | 9 s |
| Speak, Best | 59 s | 22 s |
| Opening the app until the model is ready | 17 to 20 s | 20 to 22 s |
| Waking from rest | not measured the same way | 11 s |
| Memory reserved while the model is loaded | 3.4 GB | 2.8 to 3.2 GB |
| Memory reserved at rest | 0.3 GB | 0.3 GB |

The first clip of a new voice takes about 20 seconds more. Without the graphics card, a four-second sentence takes about 50 seconds in Fast on the same computer.

**Not tested yet:** newer NVIDIA cards, Linux and macOS with the real voice model, and computers with less than 8 GB of RAM. Please open an issue if something does not work there.

## Tips for a good voice

- Record 5 to 10 seconds in a quiet room, at a steady pace, without long pauses.
- Type exactly the words you said. The model matches them to the sound.
- The clips copy the mood of the sample. For excited speech, record an excited sample.
- Full sentences sound better than two or three words.
- Use the correct letters of the language (for Romanian: ă â î ș ț).
- The Romanian ț sometimes comes out as s, t or c, and this depends mostly on the voice. Make 3 takes and keep the best one, or redo only the sentence that went wrong; if it happens often, try another sample. In our test (four sentences, 42 ț per group), best of 3 raised the ț heard correctly from 38% to 64%; real speakers scored 71% with the same checker. Best quality, respelling it as "ts" and other model settings did not help.

## Spelling

When the language is Romanian or English, the app underlines possible typos in your text. Click an underlined word to see corrections, or to ignore it from now on. This works without internet, and the browser's own check is turned off because it often has only English. Names inside a sentence, words in your pronunciation list and British spellings are not marked. It checks spelling, not grammar. Text in the other languages is not checked.

If you update from an older version, run the installer again so this can work.

## Your files and privacy

Voices are stored in `voices/` and clips in `output/`, inside the app's folder. Nothing is uploaded: the server accepts connections from your own computer only, and the internet is used only by the installer and, if you agree to it, to download the model that writes the words of your samples. Git ignores both folders, except for the included `Cosmin` voice, so the voices you add are not published if you push your copy.

`Cosmin` is the default voice, so you can try the app right away. It is a clone of a real person's voice, included with his permission; its sample is AI-generated, not a recording of him. You can delete it in the app like any other voice.

## Settings

Set these environment variables before starting, if you need them:

| Variable | Default | Meaning |
|---|---|---|
| `MIMICVOICE_IDLE_MINUTES` | `10` | Free the memory after this many idle minutes (`0` = never) |
| `MIMICVOICE_DATA` | app folder | Where `voices/` and `output/` are kept |
| `MIMICVOICE_MODEL` | `model/` | Where the voice model is |

`--port 8000` changes the port and `--no-browser` stops the page from opening.

## Use it responsibly

Only clone your own voice or the voice of someone who agreed to it. Do not use it to impersonate, deceive or harass anyone, and tell listeners that the speech is AI-generated. Clips carry a note saying so in the file's metadata.

## Licenses

The code in this repository is under the [MIT License](LICENSE).

The spelling check uses [spylls](https://github.com/zverok/spylls) (MPL-2.0) and two word lists that keep their own licenses: [Romanian](mimicvoice/dictionaries/ro.LICENSE.txt) (Rospell; GPL-2.0, LGPL-2.1 or MPL-1.1) and [English](mimicvoice/dictionaries/en.LICENSE.txt) (SCOWL; MIT and BSD).

It uses [OmniVoice](https://github.com/k2-fsa/OmniVoice) (code: Apache-2.0). The [voice model](https://huggingface.co/k2-fsa/OmniVoice) is downloaded separately and is licensed **CC-BY-NC, for non-commercial use only**. Its audio tokenizer has its own license, included in the download.
