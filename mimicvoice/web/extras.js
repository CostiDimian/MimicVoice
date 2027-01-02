"use strict";
// Text helpers (pause, pronunciations, Romanian letters), sentence editing, and the start of the page.

// ---------- pause ----------
$("pause").onclick = () => {
  const box = $("text"), from = box.selectionStart, to = box.selectionEnd, before = box.value.slice(0, from), after = box.value.slice(to);
  const mark = (before && !/\s$/.test(before) ? " " : "") + t("pauseMark") + (/^\s/.test(after) ? "" : " ");
  if (box.value.length - (to - from) + mark.length > box.maxLength) return;
  box.setRangeText(mark, from, to, "end"); box.focus(); textChanged();
};

// ---------- Romanian letters ----------
const answers = new Map(); // text -> suggestion, or null when there is none or it was ignored
let suggestTimer;
function textChanged() {
  checkSpelling();
  store.set("text", $("text").value); $("suggest").hidden = true; refresh();
  if (phase === "sleeping" && $("text").value.trim()) { phase = "loading"; api("wake", { method: "POST" }).catch(() => {}); }
  clearTimeout(suggestTimer); suggestTimer = setTimeout(suggest, 900);
}
async function suggest() {
  const text = $("text").value;
  if ($("language").value !== "ro" || !text.trim()) return;
  if (!answers.has(text)) {
    answers.set(text, null);
    try { answers.set(text, (await api("suggest", json("POST", { text, language: "ro" }))).suggestion); }
    catch { answers.delete(text); return; }
  }
  showSuggestion(text);
}
function showSuggestion(text) {
  const better = answers.get(text);
  if (!better || better === text || $("text").value !== text || $("language").value !== "ro") return;
  const old = text.split(/\s+/).filter(Boolean);
  let i = 0;
  // Only the changed words are marked.
  $("suggestText").replaceChildren(...better.split(/(\s+)/).map(part => {
    if (!part.trim()) return part;
    const changed = part !== old[i++];
    return changed ? el("mark", { textContent: part }) : part;
  }));
  $("suggest").hidden = false;
  $("suggestText").querySelector("mark")?.scrollIntoView({ block: "nearest" });
}
$("useSuggestion").onclick = () => {
  const better = answers.get($("text").value);
  if (!better) return;
  $("text").value = better; answers.set(better, null); store.set("text", better); $("suggest").hidden = true; refresh(); checkSpelling(); $("text").focus();
};
$("ignoreSuggestion").onclick = () => { answers.set($("text").value, null); $("suggest").hidden = true; $("text").focus(); };
$("text").oninput = textChanged;
$("language").onchange = () => { store.set("language", $("language").value); $("suggest").hidden = true; typos = []; checkSpelling(); };

// ---------- pronunciations ----------
function pronRow(rule = { word: "", say: "" }) {
  const input = (key, label) => { const i = el("input", { type: "text", maxLength: 60, value: rule[key], autocomplete: "off" }); i.setAttribute("aria-label", t(label)); return i; };
  const li = el("li", {}, input("word", "word"), input("say", "say"));
  li.append(iconButton("icon", CROSS, t("removeRow"), () => { const next = li.nextElementSibling ?? li.previousElementSibling; li.remove(); (next?.querySelector("input") ?? $("addRow")).focus(); }));
  return li;
}
$("pronounce").onclick = async () => {
  try {
    const { rules } = await api("pronunciations");
    $("pronRows").replaceChildren(...(rules.length ? rules.map(pronRow) : [pronRow()]));
    $("pronError").textContent = ""; $("pron").showModal(); $("pronRows").querySelector("input").focus();
  } catch (e) { toast(failure(e)); }
};
$("addRow").onclick = () => { const row = pronRow(); $("pronRows").append(row); row.querySelector("input").focus(); };
$("closePron").onclick = () => $("pron").close();
$("pronForm").onsubmit = async e => {
  e.preventDefault();
  const rules = [...$("pronRows").children].map(li => { const [word, say] = [...li.querySelectorAll("input")].map(i => i.value.trim()); return { word, say }; }).filter(r => r.word || r.say);
  if (rules.some(r => !r.word || !r.say)) return void ($("pronError").textContent = t("pronHalf"));
  try { await api("pronunciations", json("PUT", { rules })); $("pron").close(); toast(t("pronSaved")); }
  catch (err) { $("pronError").textContent = failure(err); }
};

// ---------- sentences of a clip ----------
const partPlayer = new Audio();
let edited = null, partEnd = 0, partPlaying = -1, redoJob = null, partFrame, version = 0;
function stopPart() {
  partPlayer.pause(); cancelAnimationFrame(partFrame); partPlaying = -1;
  $("parts").querySelectorAll(".round").forEach(b => b.classList.remove("on"));
}
function playPart(n) {
  if (partPlaying === n) return stopPart();
  stopPart(); closePlayer();
  const part = edited.parts[n]; partPlaying = n; partEnd = part.end;
  partPlayer.src = `/api/clips/${enc(edited.id)}?v=${++version}`;
  partPlayer.currentTime = part.start; partPlayer.play().catch(() => {});
  $("parts").children[n].querySelector(".round").classList.add("on");
  (function watch() { if (partPlayer.currentTime >= partEnd || partPlayer.ended) return stopPart(); partFrame = requestAnimationFrame(watch); })();
}
function fit(box) { box.style.height = "auto"; box.style.height = box.scrollHeight + 2 + "px"; }
function drawParts() {
  // Text typed in other sentences survives a redo.
  const typed = [...$("parts").querySelectorAll("textarea")].map(b => b.value !== b.defaultValue ? b.value : null);
  $("parts").replaceChildren(...edited.parts.map((part, n) => {
    const box = el("textarea", { rows: 1, maxLength: 1000, defaultValue: part.text, oninput: () => fit(box) });
    if (typed[n] != null) box.value = typed[n];
    box.setAttribute("aria-label", t("sentenceN", { n: n + 1 }));
    const redo = el("button", { type: "button", className: "quiet slim redo", textContent: t("redo"), disabled: !!redoJob, onclick: () => redoPart(n, box) });
    return el("li", { onclick: e => { if (e.target === e.currentTarget) playPart(n); } }, iconButton("round small", PLAY, t("playSentence", { n: n + 1 }), () => playPart(n)), box, redo);
  }));
  $("parts").querySelectorAll("textarea").forEach(fit);
}
function openSentences(c) {
  edited = c; $("parts").replaceChildren(); $("partError").textContent = ""; $("partTask").hidden = !redoJob;
  $("sentences").showModal(); drawParts(); $("parts").querySelector(".round")?.focus();
}
async function redoPart(n, box) {
  const c = edited, text = box.value.trim(), body = text && text !== c.parts[n].text ? { text } : {};
  stopPart(); if (current?.id === c.id) closePlayer();
  $("partError").textContent = ""; $("partTask").hidden = false; $("partText").textContent = t("gettingReady");
  redoJob = "new"; drawParts();
  let done = false;
  try {
    const j = await api(`clips/${enc(c.id)}/parts/${n}/redo`, json("POST", body));
    redoJob = j.id;
    const timer = {}, end = await follow(j.id, x => { $("partText").textContent = `${t("sentenceN", { n: n + 1 })}: ${describeJob(x, timer)}`; });
    if (end.state === "failed") throw Object.assign(new Error(), { detail: end.error });
    done = end.state === "done";
    await reload();
  } catch (e) { if ($("sentences").open) $("partError").textContent = failure(e); else toast(failure(e)); }
  redoJob = null; $("partTask").hidden = true;
  if (edited?.id !== c.id) return;
  edited = clips.find(k => k.id === c.id);
  if (!edited) return $("sentences").close();
  if (done) {
    const now = $("parts").querySelectorAll("textarea")[n];
    if (now) now.value = now.defaultValue; // take the server's wording for this one
    toast(t("redoDone"));
  }
  if ($("sentences").open) { drawParts(); if (done) { $("parts").children[n]?.querySelector(".round").focus(); playPart(n); } }
}
$("partCancel").onclick = () => { if (redoJob && redoJob !== "new") { cancelJob(redoJob); $("partText").textContent = t("cancelling"); } };
$("closeSentences").onclick = () => $("sentences").close();
$("sentences").addEventListener("close", stopPart);

// ---------- start ----------
$("language").value = "";
applyLanguage();
{
  const system = navigator.language.slice(0, 2);
  $("language").value = store.get("language", LANGUAGES.includes(system) ? system : "en");
}
$("text").value = store.get("text", ""); $(store.get("quality", "fast")).checked = true; $("takes" + store.get("takes", "1")).checked = true;
checkSpelling(); drawSound(); reload().catch(e => toast(failure(e))); poll();
