"""Tests of the PyTorch build choice. No network, no graphics card, no PyTorch."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import install  # noqa: E402


def smi(monkeypatch, output="", error=None, platform="win32"):
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        if error:
            raise error
        return subprocess.CompletedProcess(command, 0, stdout=output)

    monkeypatch.setattr(install.sys, "platform", platform)
    monkeypatch.setattr(install.subprocess, "run", fake_run)
    return calls


@pytest.mark.parametrize("output, build, label", [
    ("NVIDIA GeForce GTX 1060 6GB, 6.1\n", "cu126", "NVIDIA GeForce GTX 1060 6GB"),
    ("NVIDIA GeForce MX110, 5.0\n", "cu126", "NVIDIA GeForce MX110"),
    ("NVIDIA GeForce RTX 3060, 8.6\n", "cu126", "NVIDIA GeForce RTX 3060"),
    ("NVIDIA GeForce RTX 5070, 12.0\n", "cu128", "NVIDIA GeForce RTX 5070"),
    ("NVIDIA GeForce GT 730, 3.5\n", "cpu", "processor (NVIDIA GeForce GT 730 is too old)"),
])
def test_one_card(monkeypatch, output, build, label):
    smi(monkeypatch, output)
    assert install.choose_build(False) == (build, label)


@pytest.mark.parametrize("output", [
    "", "\n", "NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver.\n",
    "Some card, [N/A]\n",
])
def test_broken_output(monkeypatch, output):
    smi(monkeypatch, output)
    assert install.choose_build(False) == ("cpu", "processor (no NVIDIA card found)")


@pytest.mark.parametrize("error", [
    FileNotFoundError("nvidia-smi"),
    subprocess.CalledProcessError(9, "nvidia-smi"),
    subprocess.TimeoutExpired("nvidia-smi", 30),
])
def test_missing_or_failing(monkeypatch, error):
    smi(monkeypatch, error=error)
    assert install.choose_build(False) == ("cpu", "processor (no NVIDIA card found)")


@pytest.mark.parametrize("output, build, label", [
    ("GT 730, 3.5\nRTX 5070, 12.0\n", "cu128", "RTX 5070"),
    ("GTX 1060, 6.1\nRTX 3060, 8.6\n", "cu126", "RTX 3060"),
    ("Odd card, [N/A]\nGTX 1060, 6.1\n", "cu126", "GTX 1060"),
])
def test_several_cards(monkeypatch, output, build, label):
    smi(monkeypatch, output)
    assert install.choose_build(False) == (build, label)


def test_mac_does_not_ask(monkeypatch):
    calls = smi(monkeypatch, platform="darwin")
    assert install.choose_build(False) == (None, "Mac (processor)")
    assert not calls


def test_cpu_option_does_not_ask(monkeypatch):
    calls = smi(monkeypatch)
    assert install.choose_build(True) == ("cpu", "processor only")
    assert not calls
