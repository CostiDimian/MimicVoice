"use strict";
const $ = id => document.getElementById(id);
const LANGUAGES = { ro: "Romanian", en: "English", ar: "Arabic", bg: "Bulgarian", zh: "Chinese", hr: "Croatian", cs: "Czech", da: "Danish", nl: "Dutch", fi: "Finnish", fr: "French", de: "German", el: "Greek", he: "Hebrew", hi: "Hindi", hu: "Hungarian", id: "Indonesian", it: "Italian", ja: "Japanese", ko: "Korean", nb: "Norwegian", pl: "Polish", pt: "Portuguese", ru: "Russian", sr: "Serbian", sk: "Slovak", es: "Spanish", sv: "Swedish", tr: "Turkish", uk: "Ukrainian", vi: "Vietnamese" };
const store = { get: (k, d) => localStorage.getItem("mv-" + k) ?? d, set: (k, v) => localStorage.setItem("mv-" + k, v) };
let voices = [], clips = [], voice = store.get("voice", ""), job = null, phase = "starting";

async function api(path, options = {}) {
  let r;
  try { r = await fetch("/api/" + path, options); }
  catch { throw new Error("MimicVoice is not running. Start it again, then reload this page."); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Something in the form is not valid.");
  return data;
}
const enc = encodeURIComponent;
let toastTimer;
function toast(message) {
  $("toast").textContent = message; $("toast").classList.add("show");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => $("toast").classList.remove("show"), 5000);
}
function el(tag, props = {}, ...children) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...children); return e;
}
function icon(path) {
  const t = document.createElement("template"); t.innerHTML = `<svg viewBox="0 0 24 24">${path}</svg>`; return t.content.firstChild;
}
const PLAY = '<path class="p1" d="M8 5l11 7-11 7z"/><path class="p2" d="M7 5h4v14H7zM13 5h4v14h-4z"/>';

// A voiceprint: mirrored bars drawn from the real sound.
function bars(peaks, count, cls = "") {
  const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg");
  svg.setAttribute("class", "bars " + cls); svg.setAttribute("viewBox", `0 0 ${count * 5} 100`); svg.setAttribute("preserveAspectRatio", "none");
  for (let i = 0; i < count; i++) {
    const from = Math.floor(i * peaks.length / count), to = Math.max(from + 1, Math.floor((i + 1) * peaks.length / count));
    const h = Math.max(4, Math.max(...peaks.slice(from, to)) * 100), r = document.createElementNS(ns, "rect");
    for (const [k, v] of Object.entries({ x: i * 5 + 1, y: 50 - h / 2, width: 3, height: h, rx: 1.5 })) r.setAttribute(k, v);
    r.style.setProperty("--i", i); svg.append(r);
  }
  return svg;
}
const FLAT = Array(120).fill(0.05);

// ---------- voices ----------
function drawVoices() {
  if (!voices.some(v => v.name === voice)) voice = voices[0]?.name ?? "";
  $("voices").replaceChildren(...voices.map(v => {
    const b = el("button", { type: "button", className: "voice", title: v.words, onclick: () => pick(v.name) }, el("b", { textContent: v.name }), bars(v.peaks, 28));
    b.setAttribute("role", "radio"); b.setAttribute("aria-checked", v.name === voice); b.dataset.name = v.name;
    const x = el("button", { type: "button", className: "icon x", onclick: () => removeVoice(v.name) }, icon('<path d="M6 6l12 12M18 6L6 18"/>'));
    x.setAttribute("aria-label", `Delete ${v.name}`);
    return el("div", { className: "slot" }, b, x);
  }), el("button", { type: "button", className: "voice new", textContent: "Add a voice", onclick: openAdd }));
  drawPrint(); refresh();
}
function pick(name) {
  voice = name; store.set("voice", name);
  document.querySelectorAll(".voice[role]").forEach(b => b.setAttribute("aria-checked", b.dataset.name === name));
  drawPrint(); refresh();
}
function drawPrint() {
  const p = voices.find(v => v.name === voice)?.peaks ?? FLAT;
  $("print").replaceChildren(bars(p, 90), bars(p, 90, "fill"));
}
function ask(title, text) {
  $("confirmTitle").textContent = title; $("confirmText").textContent = text;
  const d = $("confirm"); d.returnValue = "no"; d.showModal();
  return new Promise(done => d.addEventListener("close", () => done(d.returnValue === "yes"), { once: true }));
}
async function removeVoice(name) {
  if (!await ask(`Delete “${name}”?`, "The voice and its sample are removed from this computer. Clips you made with it stay.")) return;
  try { await api("voices/" + enc(name), { method: "DELETE" }); await reload(); } catch (e) { toast(e.message); }
}

// ---------- clips ----------
const clock = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
function ago(t) {
  const m = Math.round((Date.now() / 1000 - t) / 60);
  return m < 1 ? "just now" : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : new Date(t * 1000).toLocaleDateString();
}
function clipRow(c, entering) {
  const play = el("button", { type: "button", className: "round", onclick: () => toggle(c) }, icon(PLAY));
  play.setAttribute("aria-label", "Play");
  const save = el("a", { className: "icon", href: `/api/clips/${enc(c.id)}?download=true` }, icon('<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>'));
  save.setAttribute("aria-label", "Download");
  const del = el("button", { type: "button", className: "icon" }, icon('<path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13"/>'));
  del.setAttribute("aria-label", "Delete");
  const li = el("li", { className: "clip" + (entering ? " enter" : "") }, el("div", {}, el("div", { className: "row" }, play,
    el("div", {}, el("p", { textContent: c.text, title: c.text }), el("small", {}, ...[c.voice, clock(Math.max(1, Math.round(c.seconds))), ago(c.created)].filter(Boolean).map(t => el("span", { textContent: t })))),
    el("div", { className: "tools" }, save, del))));
  li.dataset.id = c.id;
  del.onclick = async () => {
    if (!await ask("Delete this clip?", c.text)) return;
    try {
      if (current?.id === c.id) closePlayer();
      await api("clips/" + enc(c.id), { method: "DELETE" });
      clips = clips.filter(k => k.id !== c.id); li.classList.add("leave");
      setTimeout(() => { li.remove(); if (!clips.length) drawClips(); }, 400);
    } catch (e) { toast(e.message); }
  };
  if (entering) requestAnimationFrame(() => requestAnimationFrame(() => li.classList.remove("enter")));
  return li;
}
function drawClips(newId) {
  $("clips").replaceChildren(...(clips.length ? clips.map(c => clipRow(c, c.id === newId))
    : [el("li", { className: "empty", textContent: voices.length ? "Your clips appear here after you press Speak." : "Add a voice first, then write something for it to say." })]));
  markCurrent();
}
async function reload(newId) {
  ({ voices, clips } = await api("library"));
  drawVoices(); drawClips(newId);
}

// ---------- player ----------
const audio = new Audio(); let current = null, frame;
function toggle(c) {
  if (current?.id === c.id) { audio.paused ? audio.play() : audio.pause(); return; }
  current = c; audio.src = `/api/clips/${enc(c.id)}`;
  $("nowVoice").textContent = c.voice || "Clip"; $("nowText").textContent = c.text;
  $("seek").replaceChildren(bars(c.peaks, 100), bars(c.peaks, 100, "fill"));
  document.body.classList.add("playing"); $("player").inert = false;
  audio.play().catch(() => {}); tick();
}
function closePlayer() { audio.pause(); current = null; document.body.classList.remove("playing"); $("player").inert = true; markCurrent(); }
function tick() {
  cancelAnimationFrame(frame);
  const d = audio.duration || current?.seconds || 1, at = audio.currentTime / d * 100;
  $("seek").style.setProperty("--done", at + "%"); $("seek").setAttribute("aria-valuenow", Math.round(at));
  $("clock").textContent = `${clock(audio.currentTime)} / ${clock(d)}`;
  if (!audio.paused) frame = requestAnimationFrame(tick);
}
function markCurrent() {
  const on = current && !audio.paused;
  $("play").classList.toggle("on", !!on); $("play").setAttribute("aria-label", on ? "Pause" : "Play");
  document.querySelectorAll(".clip").forEach(li => {
    const me = li.dataset.id === current?.id; li.classList.toggle("current", me);
    const b = li.querySelector(".round"); b?.classList.toggle("on", !!(me && on)); b?.setAttribute("aria-label", me && on ? "Pause" : "Play");
  });
}
for (const e of ["play", "pause", "ended", "seeked", "loadedmetadata"]) audio.addEventListener(e, () => { markCurrent(); tick(); });
$("play").onclick = () => current && toggle(current);
$("closePlayer").onclick = closePlayer;
function seekTo(x) { const r = $("seek").getBoundingClientRect(); if (audio.duration) audio.currentTime = Math.min(1, Math.max(0, (x - r.left) / r.width)) * audio.duration; }
$("seek").onpointerdown = e => { $("seek").setPointerCapture(e.pointerId); seekTo(e.clientX); };
$("seek").onpointermove = e => { if (e.buttons) seekTo(e.clientX); };
$("seek").onkeydown = e => { const d = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (d) { audio.currentTime += d; e.preventDefault(); } };

// ---------- speaking ----------
function refresh() { $("speak").disabled = !!job || !voice || !$("text").value.trim() || phase === "error"; }
function showJob(text, progress) {
  $("progress").hidden = !job; $("print").classList.toggle("busy", !!job);
  $("print").style.setProperty("--done", (progress ?? 0) * 100 + "%");
  $("progressText").textContent = text; $("speak").textContent = job ? "Working…" : "Speak"; refresh();
}
const wait = ms => new Promise(r => setTimeout(r, ms));
async function follow(id, onUpdate) {
  for (;;) {
    const j = await api("jobs/" + id);
    if (["done", "failed", "cancelled"].includes(j.state)) return j;
    onUpdate?.(j); await wait(600);
  }
}
async function speak() {
  if ($("speak").disabled) return;
  job = "new"; showJob("Getting ready");
  try {
    const j = await api("speak", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
      voice, text: $("text").value, language: $("language").value, speed: +$("speed").value, quality: document.querySelector("[name=quality]:checked").value }) });
    await track(j.id);
  } catch (e) { toast(e.message); }
  job = null; showJob("");
}
async function track(id) {
  job = id; let start = 0, first = 0;
  const end = await follow(id, j => {
    let text = phase === "loading" ? "Loading the voice model" : "Getting ready";
    if (j.progress > 0) {
      if (!start) { start = Date.now(); first = j.progress; }
      const left = j.progress > first ? (Date.now() - start) / (j.progress - first) * (1 - j.progress) / 1000 : 0;
      text = `${Math.round(j.progress * 100)}%` + (left ? `, about ${left < 60 ? Math.ceil(left) + " s" : Math.ceil(left / 60) + " min"} left` : "");
    }
    showJob(text, j.progress);
  });
  if (end.state === "failed") toast(end.error);
  if (end.state === "done") { showJob("Done", 1); await reload(end.result); const c = clips.find(c => c.id === end.result); if (c) toggle(c); }
}
$("speak").onclick = speak;
$("cancel").onclick = () => { if (job && job !== "new") { api("jobs/" + job, { method: "DELETE" }).catch(() => {}); $("progressText").textContent = "Cancelling"; } };
$("text").oninput = () => { store.set("text", $("text").value); refresh(); };
$("text").onkeydown = e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) speak(); };
$("speed").oninput = () => { $("speedValue").textContent = (+$("speed").value).toFixed(2) + "×"; };
$("language").onchange = () => store.set("language", $("language").value);
document.querySelectorAll("[name=quality]").forEach(r => r.onchange = () => store.set("quality", r.value));

// ---------- adding a voice ----------
let sample = null, recorder = null, meterFrame;
// The browser decodes any format it knows; the app always receives a plain mono WAV.
async function toWav(blob) {
  const ctx = new OfflineAudioContext(1, 1, 24000), decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
  const out = new OfflineAudioContext(1, Math.ceil(decoded.duration * 24000), 24000), src = out.createBufferSource();
  src.buffer = decoded; src.connect(out.destination); src.start();
  const data = (await out.startRendering()).getChannelData(0), v = new DataView(new ArrayBuffer(44 + data.length * 2));
  const str = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  str(0, "RIFF"); v.setUint32(4, 36 + data.length * 2, true); str(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, 24000, true); v.setUint32(28, 48000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); str(36, "data"); v.setUint32(40, data.length * 2, true);
  const peaks = Array(80).fill(0);
  data.forEach((x, i) => { v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x)) * 32767, true); const p = Math.floor(i / data.length * 80); peaks[p] = Math.max(peaks[p], Math.abs(x)); });
  const top = Math.max(...peaks) || 1;
  return { blob: new Blob([v], { type: "audio/wav" }), seconds: decoded.duration, peaks: peaks.map(p => p / top) };
}
async function useSample(blob) {
  $("addError").textContent = "";
  try { sample = await toWav(blob); } catch { $("addError").textContent = "This file could not be read as audio."; return; }
  $("meter").replaceChildren(bars(sample.peaks, 60));
  const a = $("samplePreview"); if (a.src) URL.revokeObjectURL(a.src); a.src = URL.createObjectURL(sample.blob); a.hidden = false;
  if (sample.seconds < 3 || sample.seconds > 20) $("addError").textContent = `This sample is ${sample.seconds.toFixed(1)} s long. Use 3 to 20 s.`;
}
function openAdd() {
  $("addForm").reset(); sample = null; $("addError").textContent = ""; $("samplePreview").hidden = true;
  $("meter").replaceChildren(el("span", { textContent: "Record, or drop an audio file here" })); $("add").showModal();
}
function stopRecording() { if (recorder?.state === "recording") recorder.stop(); }
$("record").onclick = async () => {
  if (recorder?.state === "recording") return stopRecording();
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false } }); }
  catch { $("addError").textContent = "The microphone is not available. Allow it in the browser, or choose a file."; return; }
  const ctx = new AudioContext(), an = ctx.createAnalyser(), data = new Uint8Array(an.fftSize), parts = [], begun = Date.now();
  ctx.createMediaStreamSource(stream).connect(an);
  recorder = new MediaRecorder(stream); recorder.ondataavailable = e => parts.push(e.data);
  recorder.onstop = () => { cancelAnimationFrame(meterFrame); stream.getTracks().forEach(t => t.stop()); ctx.close(); $("record").classList.remove("on"); if ($("add").open) useSample(new Blob(parts)); };
  recorder.start(); $("record").classList.add("on"); $("addError").textContent = "";
  const cells = Array.from({ length: 48 }, () => el("i")), level = Array(48).fill(0), label = el("span"); $("meter").replaceChildren(...cells, label);
  let n = 0;
  (function draw() {
    an.getByteTimeDomainData(data);
    if (n++ % 4 === 0) { level.shift(); level.push(Math.max(...data.map(x => Math.abs(x - 128))) / 128); cells.forEach((c, i) => c.style.height = 3 + level[i] * 97 + "%"); }
    const s = (Date.now() - begun) / 1000; label.textContent = clock(s); if (s > 19.5) return stopRecording();
    meterFrame = requestAnimationFrame(draw);
  })();
};
$("choose").onclick = () => $("file").click();
$("file").onchange = () => $("file").files[0] && useSample($("file").files[0]);
for (const e of ["dragover", "dragleave", "drop"]) $("sampler").addEventListener(e, ev => { ev.preventDefault(); $("sampler").classList.toggle("over", e === "dragover"); if (e === "drop" && ev.dataTransfer.files[0]) useSample(ev.dataTransfer.files[0]); });
$("closeAdd").onclick = () => $("add").close();
$("add").addEventListener("close", () => { stopRecording(); $("samplePreview").pause(); });
$("addForm").onsubmit = async e => {
  e.preventDefault();
  const problem = !sample ? "Record or choose a sample first." : !$("words").value.trim() ? "Type the exact words spoken in the sample." : !$("name").value.trim() ? "Give the voice a name." : !$("permission").checked ? "Confirm that you may use this voice." : "";
  $("addError").textContent = problem; if (problem) return;
  const form = new FormData();
  form.append("name", $("name").value); form.append("words", $("words").value); form.append("permission", "true"); form.append("sample", sample.blob, "sample.wav");
  $("save").disabled = true;
  try { const j = await api("voices", { method: "POST", body: form }); voice = j.voice; store.set("voice", voice); $("add").close(); await reload(); $("text").focus(); }
  catch (err) { $("addError").textContent = err.message; }
  $("save").disabled = false;
};

// ---------- status ----------
async function poll() {
  try {
    const s = await api("status"); phase = s.phase;
    const label = { starting: "Starting", loading: "Loading the voice model", ready: `Ready on ${s.device}`, sleeping: "Resting, memory is free", error: s.error }[phase];
    $("status").dataset.phase = phase; $("status").lastElementChild.textContent = label;
    $("status").disabled = phase !== "ready" || s.jobs.length > 0; $("status").title = phase === "ready" ? "Click to free the memory. The model loads again when you press Speak." : "";
    const running = s.jobs.find(j => j.kind === "speak");
    if (running && !job) { job = running.id; track(running.id).catch(e => toast(e.message)).finally(() => { job = null; showJob(""); }); }
  } catch { phase = "error"; $("status").dataset.phase = "error"; $("status").lastElementChild.textContent = "Not running"; }
  refresh(); setTimeout(poll, phase === "ready" || phase === "sleeping" ? 4000 : 1200);
}
$("status").onclick = () => api("sleep", { method: "POST" }).then(() => toast("Memory freed. The model loads again when you press Speak.")).catch(e => toast(e.message));

function setTheme(t) { document.documentElement.dataset.theme = t; store.set("theme", t); }
setTheme(store.get("theme", matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"));
$("theme").onclick = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
$("language").append(...Object.entries(LANGUAGES).sort((a, b) => a[1].localeCompare(b[1])).map(([v, t]) => el("option", { value: v, textContent: t })));
$("language").value = store.get("language", LANGUAGES[navigator.language.slice(0, 2)] ? navigator.language.slice(0, 2) : "en");
$("text").value = store.get("text", ""); $(store.get("quality", "fast")).checked = true;
drawPrint(); reload().catch(e => toast(e.message)); poll();
