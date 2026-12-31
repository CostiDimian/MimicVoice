# MimicVoice

Type a text and hear it in a voice you added from a few seconds of audio. It runs on your own computer: no account, no cloud, no training step.

![MimicVoice with three voices, a text and a list of clips](docs/screenshot.png)

- **Voice cloning** from a 5 to 10 second sample, recorded in the app or loaded from a file
- **31 languages** in the menu, including Romanian and English
- **Fast and Best** quality, speaking speed, live progress and cancel
- **Every clip is kept** as a WAV file you can play, download or delete
- **Light on memory:** made to run on a 2 GB graphics card, and frees its memory after 10 idle minutes

## Install

You need [Python](https://www.python.org/downloads/) 3.10 to 3.13, about 10 GB of free disk space, and 8 GB of RAM.

**Windows:** download this repository (Code > Download ZIP) and unpack it, or clone it. Then double-click `install.bat`, and `MimicVoice.bat` to start.

**Linux and macOS:**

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

It has been tested on Windows 11 with an NVIDIA MX110 (2 GB) and 8 GB of RAM. Other setups should work but have not been tested yet; please open an issue if yours does not.

Measured on that computer with a two-second sentence:

| | Time |
|---|---|
| Opening the app until the model is ready | about 20 s |
| Speak, Fast | about 30 s |
| Speak, Best | about 60 s |

While the model is loaded, the app reserves about 3.4 GB of memory and 1 GB on the graphics card; at rest, about 0.3 GB. Newer graphics cards should be much faster.

## Tips for a good voice

- Record 5 to 10 seconds in a quiet room, at a steady pace, without long pauses.
- Type exactly the words you said. The model matches them to the sound.
- The clips copy the mood of the sample. For excited speech, record an excited sample.
- Full sentences sound better than two or three words.
- Use the correct letters of the language (for Romanian: ă â î ș ț).

## Your files and privacy

Voices are stored in `voices/` and clips in `output/`, inside the app's folder. Nothing is uploaded: the server accepts connections from your own computer only, and the internet is used only by the installer. Git ignores both folders, so your voice is not published if you push your copy.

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

It uses [OmniVoice](https://github.com/k2-fsa/OmniVoice) (code: Apache-2.0). The [voice model](https://huggingface.co/k2-fsa/OmniVoice) is downloaded separately and is licensed **CC-BY-NC, for non-commercial use only**. Its audio tokenizer has its own license, included in the download.
