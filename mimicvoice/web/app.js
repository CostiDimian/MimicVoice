"use strict";
const $ = id => document.getElementById(id);
const LANGUAGES = ["ro", "en", "ar", "bg", "zh", "hr", "cs", "da", "nl", "fi", "fr", "de", "el", "he", "hi", "hu", "id", "it", "ja", "ko", "nb", "pl", "pt", "ru", "sr", "sk", "es", "sv", "tr", "uk", "vi"];
const store = { get: (k, d) => localStorage.getItem("mv-" + k) ?? d, set: (k, v) => localStorage.setItem("mv-" + k, v) };
let voices = [], clips = [], voice = store.get("voice", ""), job = null, phase = "starting", lastStatus = null;

async function api(path, options = {}) {
  let r;
  try { r = await fetch("/api/" + path, options); }
  catch { throw Object.assign(new Error(t("err_offline")), { code: "offline" }); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(errText(data.detail)), { code: data.detail?.code, detail: data.detail });
  return data;
}
const json = (method, body) => ({ method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
// Errors are kept as objects so they read in the language chosen now.
const failure = e => e.detail ? errText(e.detail) : e.code ? t("err_" + e.code) : e.message;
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
  const box = document.createElement("template"); box.innerHTML = `<svg viewBox="0 0 24 24">${path}</svg>`; return box.content.firstChild;
}
function iconButton(cls, path, label, onclick) {
  const b = el("button", { type: "button", className: cls, onclick }, icon(path));
  b.setAttribute("aria-label", label); return b;
}
const PLAY = '<path class="p1" d="M8 5l11 7-11 7z"/><path class="p2" d="M7 5h4v14H7zM13 5h4v14h-4z"/>';
const CROSS = '<path d="M6 6l12 12M18 6L6 18"/>';
const PENCIL = '<path d="M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4"/>';
const DOTS = '<path d="M5 12h.01M12 12h.01M19 12h.01" stroke-width="3"/>';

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

// A yes/no question; resolves true for yes.
function ask(title, text, { yes = t("del"), no = t("keep"), danger = true } = {}) {
  $("confirmTitle").textContent = title; $("confirmText").textContent = text;
  $("confirmYes").textContent = yes; $("confirmNo").textContent = no;
  $("confirmYes").className = danger ? "danger" : "primary";
  const d = $("confirm"); d.returnValue = "no"; d.showModal();
  return new Promise(done => d.addEventListener("close", () => done(d.returnValue === "yes"), { once: true }));
}

// ---------- jobs ----------
const wait = ms => new Promise(r => setTimeout(r, ms));
const following = new Set();
async function follow(id, onUpdate) {
  following.add(id);
  try {
    for (;;) {
      const j = await api("jobs/" + id);
      if (["done", "failed", "cancelled"].includes(j.state)) return j;
      await onUpdate?.(j); await wait(600);
    }
  } catch (e) { following.delete(id); throw e; }
}
const cancelJob = id => api("jobs/" + id, { method: "DELETE" }).catch(() => {});
// What a job is doing, in words. `clock` remembers when progress began, to guess the time left.
function describeJob(j, timer = {}) {
  if (j.state === "queued") return t("queued");
  let text = t(j.stage ?? (phase === "loading" ? "loading" : "gettingReady"));
  if (j.takes > 1 && j.stage === "speaking") text += `, ${t("takeOf", { take: j.take, takes: j.takes })}`;
  if (j.progress > 0 && j.progress < 1) {
    if (!timer.start) { timer.start = Date.now(); timer.first = j.progress; }
    const left = j.progress > timer.first ? (Date.now() - timer.start) / (j.progress - timer.first) * (1 - j.progress) / 1000 : 0;
    text += ` · ${Math.round(j.progress * 100)}%`;
    if (left) text += `, ${left < 60 ? t("secondsLeft", { n: Math.ceil(left) }) : t("minutesLeft", { n: Math.ceil(left / 60) })}`;
  }
  return text;
}

// ---------- voices ----------
function drawVoices() {
  if (!voices.some(v => v.name === voice)) voice = voices[0]?.name ?? "";
  $("voices").replaceChildren(...voices.map(v => {
    const b = el("button", { type: "button", className: "voice", title: v.words, onclick: () => pick(v.name) }, el("b", { textContent: v.name }), bars(v.peaks, 28));
    b.setAttribute("role", "radio"); b.setAttribute("aria-checked", v.name === voice); b.dataset.name = v.name;
    const tools = el("div", { className: "cardTools" },
      iconButton("icon", PENCIL, t("editLabel", { name: v.name }), () => openVoice(v)),
      iconButton("icon", CROSS, t("deleteLabel", { name: v.name }), () => removeVoice(v.name)));
    return el("div", { className: "slot" }, b, tools);
  }), el("button", { type: "button", className: "voice new", textContent: t("addVoice"), onclick: () => openVoice() }));
  // Bring the chosen voice into view without moving the page.
  const row = $("voices"), chosen = row.querySelector('[aria-checked="true"]')?.parentElement;
  if (chosen) row.scrollLeft = Math.max(Math.min(row.scrollLeft, chosen.offsetLeft - row.offsetLeft), chosen.offsetLeft - row.offsetLeft + chosen.offsetWidth - row.clientWidth + 8);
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
async function removeVoice(name) {
  if (!await ask(t("deleteVoiceTitle", { name }), t("deleteVoiceText"))) return;
  try { await api("voices/" + enc(name), { method: "DELETE" }); await reload(); } catch (e) { toast(failure(e)); }
}

// ---------- clips ----------
const clock = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
function ago(at) {
  const m = Math.round((Date.now() / 1000 - at) / 60);
  return m < 1 ? t("justNow") : m < 60 ? t("minAgo", { n: m }) : m < 1440 ? t("hAgo", { n: Math.round(m / 60) }) : new Date(at * 1000).toLocaleDateString(locale());
}
const meta = (...items) => el("small", {}, ...items.filter(Boolean).map(x => el("span", { textContent: x })));
const length = c => clock(Math.max(1, Math.round(c.seconds)));
function playButton(c) {
  const b = iconButton("round", PLAY, t("play"), () => toggle(c));
  b.dataset.id = c.id; return b;
}
const moreButton = c => {
  const b = iconButton("icon more", DOTS, t("more"), () => openMenu(c, b));
  b.setAttribute("aria-haspopup", "menu"); return b;
};
// One row per clip; the takes of one request share a block.
function clipRow(list, entering) {
  const c = list[0];
  let body;
  if (list.length === 1 && !c.group) {
    body = el("div", { className: "row" }, playButton(c),
      el("div", {}, el("p", { textContent: c.text, title: c.text }), meta(c.voice, length(c), ago(c.created))), moreButton(c));
  } else {
    body = el("div", { className: "group" },
      el("div", { className: "groupHead" }, el("p", { textContent: c.text, title: c.text }), meta(c.voice, list.length > 1 && t("takesCount", { n: list.length }), ago(c.created))),
      ...list.map(k => el("div", { className: "row take", id: "row-" + k.id }, playButton(k),
        el("div", { className: "takeName" }, el("b", { textContent: t("takeN", { n: k.take }) }), el("small", { textContent: length(k) })),
        el("div", { className: "tools" }, el("button", { type: "button", className: "quiet slim", textContent: t("keepThis"), onclick: () => keepTake(k) }), moreButton(k)))));
  }
  const li = el("li", { className: "clip" + (entering ? " enter" : "") }, el("div", {}, body));
  li.dataset.ids = list.map(k => k.id).join(" ");
  if (entering) requestAnimationFrame(() => requestAnimationFrame(() => li.classList.remove("enter")));
  return li;
}
const plain = s => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
let drawn = new Set();
function drawClips() {
  $("search").hidden = clips.length <= 5;
  const wanted = $("search").hidden ? "" : plain($("search").value.trim());
  const groups = new Map();
  for (const c of clips) groups.set(c.group ?? c.id, [...groups.get(c.group ?? c.id) ?? [], c]);
  const shown = [...groups.values()].filter(list => !wanted || list.some(c => plain(c.text + "\n" + c.voice).includes(wanted)));
  for (const list of shown) list.sort((a, b) => (a.take ?? 0) - (b.take ?? 0));
  // Only clips made since the last drawing slide in.
  const fresh = c => drawn.size > 0 && !drawn.has(c.id);
  $("clips").replaceChildren(...(shown.length ? shown.map(list => clipRow(list, list.every(fresh)))
    : [el("li", { className: "empty", textContent: clips.length ? t("noMatch") : voices.length ? t("emptyClips") : t("emptyNoVoice") })]));
  drawn = new Set(clips.map(c => c.id)); drawn.add("");
  markCurrent();
}
async function reload() {
  ({ voices, clips } = await api("library"));
  if (current && !clips.some(c => c.id === current.id)) closePlayer();
  drawVoices(); drawClips();
}
$("search").oninput = drawClips;

async function keepTake(c) {
  if (!await ask(t("keepTitle", { n: c.take }), t("keepText"), { yes: t("keepOnly"), no: t("goBack"), danger: false })) return;
  try {
    await api(`clips/${enc(c.id)}/keep`, { method: "POST" }); await reload();
    document.querySelector(`.round[data-id="${CSS.escape(c.id)}"]`)?.focus();
  } catch (e) { toast(failure(e)); }
}
async function deleteClip(c) {
  if (!await ask(t("deleteClipTitle"), c.text)) return;
  try {
    if (current?.id === c.id) closePlayer();
    await api("clips/" + enc(c.id), { method: "DELETE" });
    const li = [...$("clips").children].find(li => li.dataset.ids === c.id);
    clips = clips.filter(k => k.id !== c.id);
    if (li) { li.classList.add("leave"); await wait(400); }
    drawClips();
  } catch (e) { toast(failure(e)); }
}

// ---------- clip menu ----------
function openMenu(c, button) {
  const item = (label, onclick) => el("button", { type: "button", textContent: label, onclick: () => { $("menu").hidePopover(); onclick(); } });
  const link = (label, format) => el("a", { textContent: label, href: `/api/clips/${enc(c.id)}?download=true&format=${format}`, download: "", onclick: () => $("menu").hidePopover() });
  const items = [link(t("dlWav"), "wav"), link(t("dlOgg"), "ogg"),
    c.parts?.length ? item(t("editSentences"), () => openSentences(c)) : null,
    item(t("del"), () => deleteClip(c))].filter(Boolean);
  items.forEach(i => i.setAttribute("role", "menuitem"));
  items.at(-1).className = "bad";
  const menu = $("menu"); menu.replaceChildren(...items); menu.showPopover();
  const r = button.getBoundingClientRect(), h = menu.offsetHeight;
  menu.style.left = Math.max(8, r.right - menu.offsetWidth) + "px";
  menu.style.top = (r.bottom + h + 8 > innerHeight ? Math.max(8, r.top - h - 4) : r.bottom + 4) + "px";
  menu.opener = button; items[0].focus();
}
$("menu").onkeydown = e => {
  const items = [...$("menu").children], i = items.indexOf(document.activeElement);
  const to = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: items.length - 1 }[e.key];
  if (to !== undefined) { e.preventDefault(); items[(to + items.length) % items.length].focus(); }
  if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); $("menu").hidePopover(); $("menu").opener?.focus(); }
};
$("clips").addEventListener("scroll", () => $("menu").hidePopover());

// ---------- player ----------
const audio = new Audio(); let current = null, frame;
function toggle(c) {
  if (current?.id === c.id) { audio.paused ? audio.play() : audio.pause(); return; }
  current = c; audio.src = `/api/clips/${enc(c.id)}?v=${c.seconds}-${c.took ?? 0}`;
  $("nowVoice").textContent = c.voice || t("clip"); $("nowText").textContent = c.text;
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
  $("play").classList.toggle("on", !!on); $("play").setAttribute("aria-label", t(on ? "pause" : "play"));
  document.querySelectorAll("#clips .row").forEach(row => {
    const b = row.querySelector(".round"), me = b.dataset.id === current?.id;
    row.classList.toggle("current", me); b.classList.toggle("on", !!(me && on)); b.setAttribute("aria-label", t(me && on ? "pause" : "play"));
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
  $("progressText").textContent = text; $("speak").textContent = t(job ? "working" : "speak"); refresh();
}
const checked = name => document.querySelector(`[name=${name}]:checked`).value;
async function speak() {
  if ($("speak").disabled) return;
  job = "new"; showJob(t("gettingReady"));
  try {
    const j = await api("speak", json("POST", { voice, text: $("text").value, language: $("language").value, speed: +$("speed").value, quality: checked("quality"), takes: +checked("takes") }));
    await track(j.id);
  } catch (e) { toast(failure(e)); }
  job = null; showJob("");
}
async function track(id) {
  job = id; const timer = {}; let take = 1;
  const end = await follow(id, async j => {
    // Each take is saved as soon as it is ready.
    if (j.take > take) { take = j.take; await reload(); }
    showJob(describeJob(j, timer), j.progress);
  });
  if (end.state === "failed") toast(errText(end.error));
  if (end.state !== "done") return reload();
  showJob(t("done"), 1); await reload();
  const first = [end.result].flat()[0], c = clips.find(c => c.id === first);
  if (c) toggle(c);
}
$("speak").onclick = speak;
$("cancel").onclick = () => { if (job && job !== "new") { cancelJob(job); $("progressText").textContent = t("cancelling"); } };
$("text").onkeydown = e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) speak(); };
const showSpeed = () => { $("speedValue").textContent = num($("speed").value, 2) + "×"; };
$("speed").oninput = showSpeed;
for (const name of ["quality", "takes"]) document.querySelectorAll(`[name=${name}]`).forEach(r => r.onchange = () => store.set(name, r.value));

// ---------- status ----------
function showStatus() {
  const s = lastStatus;
  $("status").dataset.phase = phase;
  const label = !s ? t("st_off") : phase === "error" && s.error ? errText(s.error) : t("st_" + phase);
  $("statusText").textContent = label;
  $("statusDevice").textContent = phase === "ready" && s?.device ? " " + t("st_onDevice", { device: s.device }) : "";
  $("status").disabled = phase !== "ready" || s.jobs.length > 0; $("status").title = phase === "ready" ? t("freeHint") : label;
}
async function poll() {
  try {
    const s = await api("status"); phase = s.phase; lastStatus = s; showStatus();
    // Pick up work that was started before the page was opened or reloaded.
    for (const j of s.jobs) {
      if (following.has(j.id)) continue;
      if (j.kind === "speak" && !job) { job = j.id; track(j.id).catch(e => toast(failure(e))).finally(() => { job = null; showJob(""); }); }
      if (j.kind === "voice" && !voiceJob) trackVoice(j.id, j.voice);
    }
  } catch { phase = "error"; lastStatus = null; showStatus(); }
  refresh(); setTimeout(poll, phase === "ready" || phase === "sleeping" ? 4000 : 1200);
}
$("status").onclick = () => api("sleep", { method: "POST" }).then(() => toast(t("freed"))).catch(e => toast(failure(e)));

// ---------- theme and interface language ----------
function setTheme(x) { document.documentElement.dataset.theme = x; store.set("theme", x); }
setTheme(store.get("theme", matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"));
$("theme").onclick = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
function languageName(code) {
  const name = new Intl.DisplayNames([ui], { type: "language" }).of(code);
  return name[0].toLocaleUpperCase(ui) + name.slice(1);
}
function languageOptions(select) {
  const value = select.value;
  select.replaceChildren(...LANGUAGES.map(v => [v, languageName(v)]).sort((a, b) => a[1].localeCompare(b[1], ui)).map(([value, textContent]) => el("option", { value, textContent })));
  select.value = value;
}
function applyLanguage() {
  translatePage(); languageOptions($("language"));
  document.querySelectorAll("[data-ui]").forEach(b => b.setAttribute("aria-pressed", b.dataset.ui === ui));
  showSpeed();
}
document.querySelectorAll("[data-ui]").forEach(b => b.onclick = () => {
  ui = b.dataset.ui; store.set("ui", ui); applyLanguage();
  drawVoices(); drawClips(); showStatus(); showVoiceTask();
  $("speak").textContent = t(job ? "working" : "speak");
});
