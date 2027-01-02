"""Every endpoint of the server, with a fake engine."""
import io
import json
import os
import shutil
import threading
import time
from urllib.parse import quote

import numpy as np
import pytest
import soundfile as sf

from conftest import sample
from fake_engine import RATE, SAMPLES_PER_CHARACTER

TWO = "The first sentence is here. And the second one follows."


def code(response, status=None):
    if status:
        assert response.status_code == status, response.text
    detail = response.json()["detail"]
    assert detail["text"]
    return detail["code"]


def gate(app, method):
    app.engine.started.clear()
    app.engine.slow[method] = event = threading.Event()
    return event


def snapshot(folder):
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir())}


def leftovers(app):
    return [p for p in app.data.rglob(".*")]


def old_voice(app, name="Veche"):
    folder = app.data / "voices" / name
    folder.mkdir()
    (folder / "sample.wav").write_bytes(sample())
    (folder / "text.txt").write_text("Old words.", encoding="utf-8")
    return folder


def old_clip(app, stem="20240101-120000-an_old_clip", meta=None):
    wav = app.data / "output" / f"{stem}.wav"
    sf.write(str(wav), 0.5 * np.sin(np.arange(RATE) * 0.05), RATE)
    if meta:
        wav.with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")
    return stem


# ---------- protection ----------

@pytest.mark.parametrize("headers", [
    {"origin": "http://evil.example"}, {"origin": "null"}, {"origin": "http://127.0.0.1:9999"},
    {"host": "evil.example"}, {"host": "127.0.0.1.evil.example"}])
def test_other_sites_are_refused(app, headers):
    for method, path in [("GET", "/api/status"), ("POST", "/api/wake"), ("PUT", "/api/pronunciations"),
                         ("POST", "/api/voices/x"), ("GET", "/api/clips/x?format=ogg"), ("GET", "/")]:
        assert code(app.http.request(method, path, headers=headers), 403) == "local_only"


def test_own_origin_and_security_headers(app):
    r = app.http.get("/api/status", headers={"origin": "http://127.0.0.1"})
    assert r.status_code == 200
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert app.http.get("http://localhost/api/status").status_code == 200


def test_size_limit(app):
    app.server.MAX_UPLOAD = 1000
    assert code(app.add(), 413) == "too_large"


def test_invalid_requests(ana):
    for r in [ana.speak(takes=4), ana.speak(speed=2), ana.speak(language="../x"), ana.speak("a" * 5001),
              ana.http.post("/api/voices", data={"name": "B"}), ana.http.put("/api/pronunciations", json={}),
              ana.add("B", language="english")]:
        assert code(r, 422) == "invalid"


@pytest.mark.parametrize("trick", ["..", "../voices", "..\\..\\x", ".hidden", "C:\\Windows", "ana", "*"])
def test_path_tricks(ana, trick):
    hidden = ana.data / "voices" / ".hidden"
    hidden.mkdir()
    (hidden / "sample.wav").write_bytes(sample())
    name = quote(trick, safe="")
    for r in [ana.http.get(f"/api/voices/{name}/sample"), ana.http.delete(f"/api/voices/{name}"),
              ana.http.post(f"/api/voices/{name}", data={"new_name": "Zed"}), ana.speak(voice=trick),
              ana.http.get(f"/api/clips/{name}"), ana.http.delete(f"/api/clips/{name}"),
              ana.http.post(f"/api/clips/{name}/keep"), ana.http.post(f"/api/clips/{name}/parts/0/redo")]:
        assert r.status_code in (404, 405), r.text
    assert (hidden / "sample.wav").exists() and (ana.data / "voices" / "Ana").exists()


# ---------- status, sleep, wake, jobs ----------

def test_status(app):
    s = app.http.get("/api/status").json()
    assert (s["app"], s["phase"], s["device"], s["error"], s["jobs"], s["transcriber"]) == (
        "MimicVoice", "ready", "Fake", None, [], "ready")
    app.engine.ready = False
    assert app.http.get("/api/status").json()["transcriber"] == "missing"


def test_sleep_and_wake(app):
    assert app.http.post("/api/sleep").json() == {"ok": True}
    assert app.server.Status.phase == "sleeping" and not app.engine.loaded
    assert app.http.post("/api/wake").json() == {"ok": True}
    app.idle()
    assert app.server.Status.phase == "ready" and app.engine.loaded


@pytest.mark.parametrize("failure, expected", [
    (RuntimeError("CUDA out of memory"), "out_of_memory"),
    (RuntimeError("the voice engine stopped, probably because the computer ran out of memory."), "engine_stopped"),
    (RuntimeError("boom"), "failed")])
def test_load_errors(app, failure, expected):
    app.http.post("/api/sleep")
    app.engine.fail["load"] = failure
    app.http.post("/api/wake")
    app.idle()
    s = app.http.get("/api/status").json()
    assert s["phase"] == "error" and s["error"]["code"] == expected


def test_model_missing(app):
    app.http.post("/api/sleep")
    (app.server.MODEL / "model.safetensors").unlink()
    app.engine.fail["load"] = RuntimeError("OSError: nothing there")
    app.http.post("/api/wake")
    app.idle()
    assert app.http.get("/api/status").json()["error"]["code"] == "model_missing"


@pytest.mark.parametrize("failure, expected", [
    (RuntimeError("out of memory"), "out_of_memory"), (MemoryError(), "out_of_memory"),
    (RuntimeError("the voice engine stopped"), "engine_stopped"), (ValueError("SECRET words"), "failed")])
def test_job_errors_and_no_text_in_the_log(ana, caplog, failure, expected):
    ana.engine.fail["speak"] = failure
    job = ana.wait(ana.speak("SECRET sentence for the test."))
    assert job["state"] == "failed" and job["error"]["code"] == expected and job["error"]["text"]
    assert job["stage"] is None and "SECRET" not in caplog.text
    assert ana.library()["clips"] == []


def test_no_sound(ana):
    ana.engine.silent = True
    assert ana.wait(ana.speak())["error"]["code"] == "no_sound"


def test_unknown_job(app):
    assert code(app.http.get("/api/jobs/nothing"), 404) == "unknown_job"
    assert app.http.delete("/api/jobs/nothing").json() == {"ok": True}


def test_running_job(ana):
    release = gate(ana, "speak")
    job = ana.speak().json()
    assert ana.engine.started.wait(5)
    view = ana.http.get(f"/api/jobs/{job['id']}").json()
    assert (view["state"], view["stage"], view["take"], view["takes"]) == ("running", "speaking", 1, 1)
    assert [j["id"] for j in ana.http.get("/api/status").json()["jobs"]] == [job["id"]]
    assert code(ana.http.post("/api/sleep"), 409) == "engine_busy"
    assert code(ana.http.delete("/api/voices/Ana"), 409) == "voice_in_use"
    assert code(ana.http.post("/api/voices/Ana", data={"new_name": "Bea"}), 409) == "voice_in_use"
    release.set()
    assert ana.wait(ana.http.get(f"/api/jobs/{job['id']}"))["progress"] == 1.0


def test_too_many_jobs(ana):
    release = gate(ana, "speak")
    ids = [ana.speak().json()["id"] for _ in range(20)]
    assert code(ana.speak(), 429) == "busy"
    assert code(ana.add("Bea"), 429) == "busy"
    assert not (ana.data / "voices" / "Bea").exists()
    for job_id in ids[1:]:
        ana.http.delete(f"/api/jobs/{job_id}")
        assert ana.http.get(f"/api/jobs/{job_id}").json()["state"] == "cancelled"
    release.set()
    ana.idle()
    assert len(ana.engine.said()) == 2


# ---------- speaking ----------

def test_speak(ana):
    [clip_id] = ana.done(ana.speak(quality="best", speed=1.2))
    clip = ana.clip(clip_id)
    assert (clip["text"], clip["voice"], clip["language"], clip["quality"], clip["speed"]) == (
        TWO, "Ana", "en", "best", 1.2)
    assert clip["group"] is None and clip["take"] is None and len(clip["peaks"]) == 120
    speaks = [c for c in ana.engine.calls if c[0] == "speak"]
    assert [c[1] for c in speaks] == ["The first sentence is here.", "And the second one follows."]
    assert {c[4] for c in speaks} == {32} and speaks[0][5] != speaks[1][5]
    first, second = clip["parts"]
    assert first["start"] == 0 and second["start"] - first["end"] == pytest.approx(0.25, abs=1e-4)
    assert clip["seconds"] == pytest.approx(second["end"], abs=0.01)
    audio = ana.audio(clip_id)
    assert np.abs(audio).max() / 32768 == pytest.approx(0.9, abs=0.001)
    assert sf.SoundFile(str(ana.data / "output" / f"{clip_id}.wav")).comment.startswith("AI-generated")


def test_pauses(ana):
    text = "[pause 1] One two three. [pause 2s] Four five six. [pause][pauză 0,2] Seven eight nine. [pause 9]"
    [clip_id] = ana.done(ana.speak(text))
    clip = ana.clip(clip_id)
    a, b, c = clip["parts"]
    assert a["start"] == pytest.approx(1)
    assert b["start"] - a["end"] == pytest.approx(2, abs=1e-4)
    assert c["start"] - b["end"] == pytest.approx(0.7, abs=1e-4)
    assert len(ana.audio(clip_id)) / RATE - c["end"] == pytest.approx(5, abs=1e-4)
    assert clip["text"] == text


@pytest.mark.parametrize("text", ["", "   ", "?!...", "[pause 2]"])
def test_no_text(ana, text):
    assert code(ana.speak(text), 400) == "no_text"


def test_speak_without_voice(app):
    assert code(app.speak(), 404) == "voice_gone"


def test_romanian_letters_and_pronunciations(ana):
    rules = [{"word": " SQL ", "say": "sequel"}, {"word": "ţară", "say": "tsară"}]
    assert ana.http.put("/api/pronunciations", json={"rules": rules}).status_code == 200
    [clip_id] = ana.done(ana.speak("O ţară cu SQL mult.", language="ro"))
    assert ana.engine.said() == ["O tsară cu Sequel mult."]
    assert ana.clip(clip_id)["text"] == "O țară cu SQL mult."
    assert ana.clip(clip_id)["parts"][0]["text"] == "O țară cu SQL mult."


def test_takes_and_keep(ana):
    ids = ana.done(ana.speak(takes=3))
    clips = [ana.clip(i) for i in ids]
    assert len(set(ids)) == 3 and [c["take"] for c in clips] == [1, 2, 3]
    assert len({c["group"] for c in clips}) == 1 and clips[0]["group"]
    [single] = ana.done(ana.speak())
    assert ana.http.post(f"/api/clips/{ids[1]}/keep").json() == {"ok": True}
    assert {c["id"] for c in ana.library()["clips"]} == {ids[1], single}
    assert ana.clip(ids[1])["group"] is None and ana.clip(ids[1])["take"] is None
    assert ana.http.post(f"/api/clips/{single}/keep").json() == {"ok": True}
    assert len(ana.library()["clips"]) == 2
    assert len(list((ana.data / "output").iterdir())) == 4


def test_cancel_keeps_finished_takes(ana):
    real = ana.engine.speak

    def speak(*args, **kwargs):
        if len(ana.engine.said()) == 2:  # during the second take
            ana.engine.cancel.add("speak")
        return real(*args, **kwargs)

    ana.engine.speak = speak
    job = ana.wait(ana.speak(takes=3))
    assert job["state"] == "cancelled" and len(job["result"]) == 1
    assert [c["id"] for c in ana.library()["clips"]] == job["result"]


def test_cancel_while_speaking(ana):
    release = gate(ana, "speak")
    job = ana.speak().json()
    assert ana.engine.started.wait(5)
    ana.http.delete(f"/api/jobs/{job['id']}")
    release.set()
    assert ana.wait(ana.http.get(f"/api/jobs/{job['id']}"))["state"] == "cancelled"
    assert ana.library()["clips"] == []


def test_failed_save_leaves_nothing(ana, monkeypatch):
    real = os.replace

    def replace(source, target):
        if str(target).endswith(".wav"):
            raise PermissionError(13, "in use")
        real(source, target)

    monkeypatch.setattr(os, "replace", replace)
    assert ana.wait(ana.speak())["state"] == "failed"
    assert list((ana.data / "output").iterdir()) == []


# ---------- redo ----------

def test_redo_keeps_other_sentences(ana):
    text = "One two three. [pause 1] Four five six.\nSeven eight nine."
    [clip_id] = ana.done(ana.speak(text, takes=1))
    before, old = ana.audio(clip_id), ana.clip(clip_id)
    gain = json.loads((ana.data / "output" / f"{clip_id}.json").read_text(encoding="utf-8"))["gain"]
    new_text = "A much longer middle sentence now."
    assert ana.done(ana.http.post(f"/api/clips/{clip_id}/parts/1/redo", json={"text": new_text})) == [clip_id]
    after, clip = ana.audio(clip_id), ana.clip(clip_id)
    parts, previous = clip["parts"], old["parts"]
    start = round(previous[1]["start"] * RATE)
    tail = len(before) - round(previous[1]["end"] * RATE)
    assert np.array_equal(after[:start], before[:start])
    assert np.array_equal(after[-tail:], before[-tail:])
    assert len(after) - len(before) == (len(new_text) - len(previous[1]["text"])) * SAMPLES_PER_CHARACTER
    assert clip["text"] == "One two three. [pause 1] " + new_text + "\nSeven eight nine."
    assert [p["text"] for p in parts] == ["One two three.", new_text, "Seven eight nine."]
    assert parts[2]["start"] - parts[1]["end"] == pytest.approx(0.25, abs=1e-4)
    assert clip["seconds"] == round(len(after) / RATE, 2) and clip["created"] == pytest.approx(old["created"], abs=0.1)
    assert np.abs(after[start:round(parts[1]["end"] * RATE)]).max() / 32767 <= 0.981
    assert json.loads((ana.data / "output" / f"{clip_id}.json").read_text(encoding="utf-8"))["gain"] == gain

    ana.done(ana.http.post(f"/api/clips/{clip_id}/parts/0/redo"))  # same words, no body
    assert ana.engine.said()[-1] == "One two three."
    assert ana.clip(clip_id)["text"] == clip["text"]


@pytest.mark.parametrize("how", ["fail", "cancel", "disk"])
def test_failed_redo_leaves_the_clip(ana, monkeypatch, how):
    [clip_id] = ana.done(ana.speak())
    before = snapshot(ana.data / "output")
    if how == "fail":
        ana.engine.fail["speak"] = RuntimeError("boom")
    elif how == "cancel":
        ana.engine.cancel.add("speak")
    else:
        real = os.replace

        def replace(source, target):
            if str(target).endswith(".wav"):
                raise PermissionError(13, "in use")
            real(source, target)

        monkeypatch.setattr(os, "replace", replace)
    job = ana.wait(ana.http.post(f"/api/clips/{clip_id}/parts/0/redo", json={"text": "Something else entirely."}))
    assert job["state"] == ("cancelled" if how == "cancel" else "failed")
    assert snapshot(ana.data / "output") == before


def test_redo_refused(ana):
    old = old_clip(ana)
    assert code(ana.http.post(f"/api/clips/{old}/parts/0/redo"), 400) == "not_redoable"
    [clip_id] = ana.done(ana.speak())
    for n in (-1, 2):
        assert code(ana.http.post(f"/api/clips/{clip_id}/parts/{n}/redo"), 400) == "not_redoable"
    assert code(ana.http.post(f"/api/clips/{clip_id}/parts/0/redo", json={"text": "..."}), 400) == "no_text"
    assert code(ana.http.post("/api/clips/none/parts/0/redo"), 404) == "clip_gone"
    ana.idle()
    ana.http.delete("/api/voices/Ana")
    assert code(ana.http.post(f"/api/clips/{clip_id}/parts/0/redo"), 404) == "voice_gone"


def test_redo_of_a_deleted_clip_does_not_bring_it_back(ana):
    [clip_id] = ana.done(ana.speak())
    release = gate(ana, "speak")
    job = ana.http.post(f"/api/clips/{clip_id}/parts/0/redo").json()
    assert ana.engine.started.wait(5)
    ana.http.delete(f"/api/clips/{clip_id}")
    release.set()
    assert ana.wait(ana.http.get(f"/api/jobs/{job['id']}"))["error"]["code"] == "clip_gone"
    assert list((ana.data / "output").iterdir()) == []


# ---------- clips ----------

def test_old_clips(app):
    bare = old_clip(app)
    with_meta = old_clip(app, "20240102-120000-x", {"text": "Hi", "voice": "Ana", "language": "en",
                                                    "quality": "fast", "seconds": 1.0, "took": 2.0, "peaks": [1]})
    clips = {c["id"]: c for c in app.library()["clips"]}
    assert clips[bare]["text"] == "an old clip" and clips[bare]["seconds"] == 1.0
    assert clips[with_meta]["text"] == "Hi" and clips[with_meta]["speed"] == 1.0
    for clip in clips.values():
        assert (clip["parts"], clip["group"], clip["take"]) == ([], None, None)
    assert app.http.post(f"/api/clips/{bare}/keep").status_code == 200
    assert app.http.delete(f"/api/clips/{bare}").json() == {"ok": True}
    assert code(app.http.get(f"/api/clips/{bare}"), 404) == "clip_gone"


def test_download(ana):
    [clip_id] = ana.done(ana.speak("Țară și brânză bună.", language="ro"))
    url = f"/api/clips/{quote(clip_id)}"
    r = ana.http.get(url)
    assert r.headers["content-type"] == "audio/wav" and "content-disposition" not in r.headers
    assert "attachment" in ana.http.get(url + "?download=true").headers["content-disposition"]
    r = ana.http.get(url + "?download=true&format=ogg")
    assert r.headers["content-type"] == "audio/ogg" and r.headers["content-disposition"].endswith(".ogg")
    with sf.SoundFile(io.BytesIO(r.content)) as f:
        assert (f.format, f.subtype, f.channels) == ("OGG", "OPUS", 1)
        assert f.comment == "AI-generated speech (MimicVoice)"
        assert len(f.read()) / f.samplerate == pytest.approx(ana.clip(clip_id)["seconds"], abs=0.1)
    assert code(ana.http.get(url + "?format=mp3"), 422) == "invalid"


# ---------- voices ----------

def test_add_voice(app):
    assert app.done(app.add(" Ana! ", "  Şi ţie. ", language="ro")) == "Ana"
    app.idle()
    [voice] = app.library()["voices"]
    assert (voice["name"], voice["words"], voice["language"], voice["ready"]) == ("Ana", "Și ție.", "ro", True)
    assert voice["seconds"] == 3.0 and len(voice["peaks"]) == 120
    assert app.server.Status.phase == "ready"  # the speech model came back
    assert app.http.get("/api/voices/Ana/sample").content[:4] == b"RIFF"
    assert app.http.delete("/api/voices/Ana").json() == {"ok": True}
    assert app.library()["voices"] == [] and list((app.data / "voices").iterdir()) == []


@pytest.mark.parametrize("data, audio, status, expected", [
    ({"name": "", "words": "x"}, {}, 400, "name_words_missing"),
    ({"name": "B", "words": " "}, {}, 400, "name_words_missing"),
    ({"name": "CON", "words": "x"}, {}, 400, "bad_name"),
    ({"name": "../..", "words": "x"}, {}, 400, "bad_name"),
    ({"name": "ana", "words": "x"}, {}, 409, "name_taken"),
    ({"name": "B", "words": "x", "permission": "false"}, {}, 400, "no_permission"),
    ({"name": "B", "words": "x"}, b"not audio", 400, "unreadable_audio"),
    ({"name": "B", "words": "x"}, {"seconds": 1}, 400, "sample_length"),
    ({"name": "B", "words": "x"}, {"seconds": 21}, 400, "sample_length"),
    ({"name": "B", "words": "x"}, {"loudness": 0.001}, 400, "sample_silent")])
def test_add_voice_refused(ana, data, audio, status, expected):
    content = audio if isinstance(audio, bytes) else sample(**audio)
    r = ana.http.post("/api/voices", data={"permission": "true", **data}, files={"sample": ("s.wav", content)})
    assert code(r, status) == expected
    if expected == "sample_length":
        assert r.json()["detail"]["seconds"] == audio["seconds"]
    assert [p.name for p in (ana.data / "voices").iterdir()] == ["Ana"]


def test_old_voice(app):
    folder = old_voice(app)
    [voice] = app.library()["voices"]
    assert voice["language"] is None and voice["ready"] is False
    app.done(app.speak(voice="Veche"))
    assert (folder / "voice.pt").exists()


def test_rename(ana):
    [clip_id] = ana.done(ana.speak())
    before = snapshot(ana.data / "voices" / "Ana")
    r = ana.http.post("/api/voices/Ana", data={"new_name": "Bea", "words": "These are my words."})
    assert r.json() == {"renamed": "Bea"}
    assert snapshot(ana.data / "voices" / "Bea") == before
    assert ana.clip(clip_id)["voice"] == "Bea"
    assert ana.http.post("/api/voices/Bea", data={"new_name": "BEA"}).json() == {"renamed": "BEA"}
    assert [v["name"] for v in ana.library()["voices"]] == ["BEA"]
    assert ana.http.post("/api/voices/BEA", data={"language": "ro"}).json() == {"renamed": "BEA"}
    assert ana.library()["voices"][0]["language"] == "ro"
    ana.done(ana.add("Zoe"))
    assert code(ana.http.post("/api/voices/BEA", data={"new_name": "zoe"}), 409) == "name_taken"
    assert code(ana.http.post("/api/voices/BEA", data={"new_name": "nul"}), 400) == "bad_name"
    assert code(ana.http.post("/api/voices/Ana", data={"new_name": "x"}), 404) == "voice_gone"


def test_edit_words_and_sample(ana):
    [clip_id] = ana.done(ana.speak())
    old = snapshot(ana.data / "voices" / "Ana")
    assert ana.done(ana.http.post("/api/voices/Ana", data={"words": "New words."})) == "Ana"
    new = snapshot(ana.data / "voices" / "Ana")
    assert new["sample.wav"] == old["sample.wav"] and new["voice.pt"] == b"prompt:New words."
    r = ana.http.post("/api/voices/Ana", data={"new_name": "Bea", "permission": "true"},
                      files={"sample": ("s.wav", sample(4))})
    assert ana.done(r) == "Bea"
    [voice] = ana.library()["voices"]
    assert (voice["name"], voice["seconds"], voice["words"], voice["ready"]) == ("Bea", 4.0, "New words.", True)
    assert ana.clip(clip_id)["voice"] == "Bea"
    assert leftovers(ana) == []
    files = {"sample": ("s.wav", sample(1))}
    assert code(ana.http.post("/api/voices/Bea", files=files), 400) == "no_permission"
    assert code(ana.http.post("/api/voices/Bea", files=files, data={"permission": "true"}), 400) == "sample_length"
    assert leftovers(ana) == []


@pytest.mark.parametrize("how", ["fail", "cancel", "in_use", "second_move"])
def test_failed_edit_leaves_the_voice(ana, monkeypatch, how):
    [clip_id] = ana.done(ana.speak())
    before = snapshot(ana.data / "voices" / "Ana")
    real = os.replace

    def replace(source, target):
        name = os.path.basename(str(source))
        if (how == "in_use" and name == "Ana") or (how == "second_move" and name.startswith(".new-")):
            raise PermissionError(13, "in use")
        real(source, target)

    if how == "fail":
        ana.engine.fail["encode_voice"] = RuntimeError("out of memory")
    elif how == "cancel":
        ana.engine.cancel.add("encode_voice")
    else:
        monkeypatch.setattr(os, "replace", replace)
    job = ana.wait(ana.http.post("/api/voices/Ana", data={"words": "Other.", "new_name": "Bea"}))
    assert job["state"] == ("cancelled" if how == "cancel" else "failed")
    if how in ("in_use", "second_move"):
        assert job["error"]["code"] == "voice_in_use"
    assert snapshot(ana.data / "voices" / "Ana") == before
    assert [p.name for p in (ana.data / "voices").iterdir()] == ["Ana"]
    assert ana.clip(clip_id)["voice"] == "Ana"


def test_cancel_queued_edit_and_requests_meanwhile(ana):
    ana.done(ana.add("Zoe"))
    ana.idle()
    release = gate(ana, "speak")
    ana.speak(voice="Zoe")
    assert ana.engine.started.wait(5)
    job = ana.http.post("/api/voices/Ana", data={"words": "Other.", "new_name": "Bea"}).json()
    assert code(ana.speak(), 409) == "voice_in_use"
    assert code(ana.add("bea"), 409) == "name_taken"
    assert code(ana.http.post("/api/voices/Ana", data={"words": "x"}), 409) == "voice_in_use"
    ana.http.delete(f"/api/jobs/{job['id']}")
    release.set()
    ana.idle()
    # The cancelled edit ends at once; its folder goes when the worker reaches it.
    end = time.time() + 5
    while leftovers(ana) and time.time() < end:
        time.sleep(0.01)
    assert sorted(p.name for p in (ana.data / "voices").iterdir()) == ["Ana", "Zoe"]


def test_in_use_delete_and_rename(ana, monkeypatch):
    def replace(source, target):
        raise PermissionError(13, "in use")

    monkeypatch.setattr(os, "replace", replace)
    assert code(ana.http.delete("/api/voices/Ana"), 409) == "voice_in_use"
    assert code(ana.http.post("/api/voices/Ana", data={"new_name": "Bea"}), 409) == "voice_in_use"
    assert (ana.data / "voices" / "Ana" / "sample.wav").exists()


def test_startup_cleanup(ana):
    voices = ana.data / "voices"
    (voices / ".new-1234").mkdir()
    (voices / ".del-1234").mkdir()
    shutil.copytree(voices / "Ana", voices / ".old-Ana")  # finished edit: remove
    shutil.copytree(voices / "Ana", voices / ".old-Lost")  # interrupted edit: restore
    (ana.data / "output" / ".12.mv-part").write_bytes(b"x")
    ana.server.library.cleanup()
    assert sorted(p.name for p in voices.iterdir()) == ["Ana", "Lost"]
    assert leftovers(ana) == []


# ---------- transcription ----------

def post_transcribe(app, content=None):
    return app.http.post("/api/transcribe", files={"sample": ("s.wav", content or sample())})


def test_transcribe(app):
    assert app.done(post_transcribe(app)) == {"text": "Și ție", "language": "ro"}
    app.idle()
    assert app.engine.loaded and list((app.data / "voices").iterdir()) == []


def test_transcribe_errors(app):
    assert code(post_transcribe(app, b"nothing"), 400) == "unreadable_audio"
    app.engine.fail["transcribe"] = RuntimeError("boom")
    assert app.wait(post_transcribe(app))["error"]["code"] == "failed"
    app.engine.ready = False
    assert code(post_transcribe(app), 409) == "transcriber_missing"
    app.idle()
    assert list((app.data / "voices").iterdir()) == []


def test_download_transcriber(app):
    app.engine.ready = False
    release = gate(app, "download_transcriber")
    job = app.http.post("/api/transcriber").json()
    assert app.engine.started.wait(5)
    again = app.http.post("/api/transcriber").json()
    assert again["id"] == job["id"] and again["stage"] == "downloading" and again["progress"] == 0.3
    release.set()
    app.done(app.http.get(f"/api/jobs/{job['id']}"))
    assert app.http.get("/api/status").json()["transcriber"] == "ready"


@pytest.mark.parametrize("how, state", [("fail", "failed"), ("cancel", "cancelled")])
def test_download_fails(app, how, state):
    if how == "fail":
        app.engine.fail["download_transcriber"] = OSError("no network")
    else:
        app.engine.cancel.add("download_transcriber")
    job = app.wait(app.http.post("/api/transcriber"))
    assert job["state"] == state
    if how == "fail":
        assert job["error"]["code"] == "download_failed"


# ---------- text help ----------

def test_suggest(app):
    def ask(text, language):
        return app.http.post("/api/suggest", json={"text": text, "language": language}).json()

    assert ask("Imi place branza.", "ro") == {"suggestion": "Îmi place brânză."}
    assert ask("Imi place branza.", "en") == {"suggestion": None}


def test_spelling(app):
    def ask(text, language, **more):
        return app.http.post("/api/spelling", json={"text": text, "language": language, **more}).json()["typos"]

    assert ask("I recieve it", "en") == [[2, 9]]
    assert ask("I recieve it", "en", ignore=["Recieve"]) == []
    assert ask("I recieve it", "fr") == []
    app.http.put("/api/pronunciations", json={"rules": [{"word": "recieve", "say": "receive"}]})
    assert ask("I recieve it", "en") == []
    words = app.http.post("/api/corrections", json={"word": "recieve", "language": "en"}).json()["words"]
    assert words[0] == "receive"


def test_pronunciations(app):
    assert app.http.get("/api/pronunciations").json() == {"rules": []}
    assert app.library()["pronunciations"] == []
    rules = [{"word": "GIF", "say": "jif"}]
    assert app.http.put("/api/pronunciations", json={"rules": rules}).json() == {"rules": rules}
    assert app.http.get("/api/pronunciations").json() == {"rules": rules}
    assert app.library()["pronunciations"] == rules
    bad = [[{"word": " ", "say": "x"}], [{"word": "a", "say": "x" * 61}],
           [{"word": "a", "say": "x"}, {"word": "A ", "say": "y"}],
           [{"word": str(i), "say": "x"} for i in range(501)]]
    for case in bad:
        assert code(app.http.put("/api/pronunciations", json={"rules": case}), 400) == "bad_pronunciation"
    assert app.http.get("/api/pronunciations").json() == {"rules": rules}
