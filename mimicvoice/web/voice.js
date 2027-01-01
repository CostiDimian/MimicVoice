"use strict";
// Adding and editing a voice.
const dlg = { session: 0, editing: null, data: null, sel: [0, 0], view: 0, job: null };
let recorder = null, meterFrame, voiceJob = null;
const VIEW = 60, MAX_RECORD = 60, MAX_FILE = 600;
const total = () => dlg.data.length / RATE;
const viewLength = () => Math.min(VIEW, total());
const slice = () => dlg.data.subarray(Math.round(dlg.sel[0] * RATE), Math.round(dlg.sel[1] * RATE));
const dialogOpen = () => $("add").open;

function openVoice(v = null) {
  dlg.session++; dlg.editing = v; dlg.data = null; dlg.job = null;
  $("addForm").reset(); stopPlayers(); closePlayer();
  $("addError").textContent = ""; $("transcribeLine").hidden = true; $("wordsHint").hidden = true; $("trim").hidden = true; $("transcribe").disabled = !v;
  $("addTitle").textContent = v ? t("editVoice", { name: v.name }) : t("addVoice");
  $("addIntro").textContent = t(v ? "editIntro" : "addIntro");
  $("save").textContent = t(v ? "save" : "add"); $("save").disabled = false;
  $("currentSample").hidden = $("replaceHint").hidden = !v;
  $("permissionLine").hidden = !!v;
  $("meter").replaceChildren(el("span", { textContent: t("sampleHint") }));
  const lang = $("voiceLanguage");
  languageOptions(lang);
  if (v && !v.language) lang.prepend(el("option", { value: "", textContent: t("notSet") }));
  lang.value = v ? v.language ?? "" : $("language").value;
  if (v) {
    $("words").value = v.words; $("name").value = v.name;
    $("currentBars").replaceChildren(bars(v.peaks, 60)); $("currentLength").textContent = t("seconds", { n: num(v.seconds) });
  }
  $("add").showModal();
}

// ---------- the current sample and the selection ----------
const player = new Audio();
let playerUrl = null, playFrame;
function stopPlayers() {
  player.pause(); cancelAnimationFrame(playFrame); $("playhead").hidden = true;
  $("playCurrent").classList.remove("on"); $("playCurrent").setAttribute("aria-label", t("play"));
  $("playSelection").textContent = t("playSelection");
}
player.onended = stopPlayers;
$("playCurrent").onclick = () => {
  const was = $("playCurrent").classList.contains("on"); stopPlayers(); if (was) return;
  player.src = `/api/voices/${enc(dlg.editing.name)}/sample`; player.play().catch(() => {});
  $("playCurrent").classList.add("on"); $("playCurrent").setAttribute("aria-label", t("pause"));
};
$("playSelection").onclick = () => {
  const was = $("playSelection").textContent === t("stop"); stopPlayers(); if (was) return;
  if (playerUrl) URL.revokeObjectURL(playerUrl);
  const from = dlg.sel[0];
  player.src = playerUrl = URL.createObjectURL(wavBlob(slice())); player.play().catch(() => {});
  $("playSelection").textContent = t("stop"); $("playhead").hidden = false;
  (function draw() {
    $("playhead").style.left = (from + player.currentTime - dlg.view) / viewLength() * 100 + "%";
    playFrame = requestAnimationFrame(draw);
  })();
};

// ---------- trimming ----------
function drawWave() {
  const from = Math.round(dlg.view * RATE), peaks = wavePeaks(dlg.data, 120, from, from + Math.round(viewLength() * RATE));
  $("waveBars").replaceChildren(bars(peaks, 120), bars(peaks, 120, "fill"));
}
function drawSelection() {
  const len = viewLength(), a = (dlg.sel[0] - dlg.view) / len * 100, b = (dlg.sel[1] - dlg.view) / len * 100;
  $("wave").style.setProperty("--a", a + "%"); $("wave").style.setProperty("--b", b + "%");
  [["handleA", dlg.sel[0], a], ["handleB", dlg.sel[1], b]].forEach(([id, s, x]) => {
    const h = $(id); h.style.left = x + "%";
    h.setAttribute("aria-valuemin", 0); h.setAttribute("aria-valuemax", total().toFixed(1)); h.setAttribute("aria-valuenow", s.toFixed(1));
    h.setAttribute("aria-valuetext", t("seconds", { n: num(s) }));
  });
  $("selText").textContent = t("selected", { sel: t("seconds", { n: num(dlg.sel[1] - dlg.sel[0]) }), total: total() < 60 ? t("seconds", { n: num(total()) }) : clock(total()) });
  if (total() > VIEW) {
    $("scroll").max = (total() - VIEW).toFixed(1); $("scroll").value = dlg.view;
    $("scrollText").textContent = `${clock(dlg.view)} – ${clock(dlg.view + VIEW)}`;
  }
}
function runChecks() {
  $("warnings").replaceChildren(...checkSample(slice()).map(w => el("li", { textContent: t("w_" + w) })));
}
let checkTimer;
// Moves one edge; the other follows when needed so the length stays between 3 and 20 s.
function setEdge(edge, s) {
  const min = Math.min(MIN_SEL, total());
  let [a, b] = dlg.sel;
  if (edge === 0) { a = Math.max(0, Math.min(s, total() - min)); b = Math.min(Math.max(b, a + min), a + MAX_SEL, total()); }
  else { b = Math.min(total(), Math.max(s, min)); a = Math.max(Math.min(a, b - min), b - MAX_SEL, 0); }
  setSelection(a, b);
}
function setSelection(a, b) {
  stopPlayers(); dlg.sel = [a, b]; drawSelection();
  clearTimeout(checkTimer); checkTimer = setTimeout(runChecks, 150);
}
[["handleA", 0], ["handleB", 1]].forEach(([id, edge]) => {
  $(id).onkeydown = e => {
    const step = e.shiftKey ? 1 : 0.1, now = dlg.sel[edge];
    const to = { ArrowLeft: now - step, ArrowDown: now - step, ArrowRight: now + step, ArrowUp: now + step, PageDown: now - 1, PageUp: now + 1, Home: 0, End: total() }[e.key];
    if (to === undefined) return;
    e.preventDefault(); setEdge(edge, to);
    // Keep the handle that was moved in sight.
    if (dlg.sel[edge] < dlg.view || dlg.sel[edge] > dlg.view + viewLength()) { dlg.view = Math.max(0, Math.min(dlg.sel[edge] - viewLength() / 2, total() - viewLength())); drawWave(); drawSelection(); }
  };
});
let drag = null;
const timeAt = x => { const r = $("wave").getBoundingClientRect(); return dlg.view + Math.min(1, Math.max(0, (x - r.left) / r.width)) * viewLength(); };
$("wave").onpointerdown = e => {
  const at = timeAt(e.clientX), [a, b] = dlg.sel;
  const edge = e.target === $("handleA") ? 0 : e.target === $("handleB") ? 1 : null;
  // Inside the selection the whole block moves; outside it, the nearer edge jumps there.
  drag = edge !== null ? { edge, off: at - dlg.sel[edge] } : at > a && at < b ? { edge: "both", off: at - a, len: b - a } : { edge: at < a ? 0 : 1, off: 0 };
  $("wave").setPointerCapture(e.pointerId); e.preventDefault();
  if (edge !== null) $(edge ? "handleB" : "handleA").focus();
  else if (drag.edge !== "both") setEdge(drag.edge, at);
};
$("wave").onpointermove = e => {
  if (!drag || !e.buttons) return;
  const at = timeAt(e.clientX) - drag.off;
  if (drag.edge === "both") { const a = Math.max(0, Math.min(at, total() - drag.len)); setSelection(a, a + drag.len); }
  else setEdge(drag.edge, at);
};
$("wave").onpointerup = () => { drag = null; };
$("scroll").oninput = () => {
  const by = +$("scroll").value - dlg.view; dlg.view += by;
  const len = dlg.sel[1] - dlg.sel[0], a = Math.max(0, Math.min(dlg.sel[0] + by, total() - len));
  drawWave(); setSelection(a, a + len);
};

// The length of a file without decoding it (unknown for recordings).
function duration(blob) {
  return new Promise(done => {
    const a = new Audio(), url = URL.createObjectURL(blob), end = d => { URL.revokeObjectURL(url); done(d); };
    a.preload = "metadata"; a.onloadedmetadata = () => end(a.duration); a.onerror = () => end(NaN); a.src = url;
  });
}
async function useSample(blob) {
  const session = dlg.session;
  $("addError").textContent = ""; stopPlayers();
  $("meter").replaceChildren(el("span", { textContent: t("reading") }));
  let data = null, problem = "";
  const length = await duration(blob);
  if (Number.isFinite(length) && length > MAX_FILE + 1) problem = t("tooLong");
  else try { data = await decodeMono(blob); } catch { problem = t("err_unreadable_audio"); }
  if (session !== dlg.session) return;
  if (data && data.length / RATE > MAX_FILE + 1) { data = null; problem = t("tooLong"); }
  if (data && data.length / RATE < MIN_SEL) { problem = t("tooShort", { n: num(data.length / RATE) }); data = null; }
  dlg.data = data; $("trim").hidden = !data; $("permissionLine").hidden = !data && !!dlg.editing;
  $("transcribe").disabled = !data && !dlg.editing;
  $("meter").replaceChildren(el("span", { textContent: t(data ? "another" : "sampleHint") }));
  $("addError").textContent = problem;
  if (!data) return;
  dlg.sel = bestSelection(data);
  $("scrollLine").hidden = total() <= VIEW;
  dlg.view = Math.max(0, Math.min((dlg.sel[0] + dlg.sel[1] - viewLength()) / 2, total() - viewLength()));
  drawWave(); drawSelection(); runChecks();
}

// ---------- recording ----------
function stopRecording() { if (recorder?.state === "recording") recorder.stop(); }
$("record").onclick = async () => {
  if (recorder?.state === "recording") return stopRecording();
  let stream;
  const session = dlg.session;
  stopPlayers();
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false } }); }
  catch { $("addError").textContent = t("micBlocked"); return; }
  if (session !== dlg.session || !dialogOpen()) return stream.getTracks().forEach(x => x.stop());
  const ctx = new AudioContext(), an = ctx.createAnalyser(), data = new Uint8Array(an.fftSize), parts = [], begun = Date.now();
  ctx.createMediaStreamSource(stream).connect(an);
  recorder = new MediaRecorder(stream); recorder.ondataavailable = e => parts.push(e.data);
  recorder.onstop = () => {
    cancelAnimationFrame(meterFrame); stream.getTracks().forEach(x => x.stop()); ctx.close(); $("record").classList.remove("on"); $("record").setAttribute("aria-label", t("record"));
    if ($("add").open && session === dlg.session) useSample(new Blob(parts));
  };
  recorder.start(); $("record").classList.add("on"); $("record").setAttribute("aria-label", t("stopRecording")); $("addError").textContent = "";
  const cells = Array.from({ length: 48 }, () => el("i")), level = Array(48).fill(0), label = el("span"); $("meter").replaceChildren(...cells, label);
  let n = 0;
  (function draw() {
    an.getByteTimeDomainData(data);
    if (n++ % 4 === 0) { level.shift(); level.push(Math.max(...data.map(x => Math.abs(x - 128))) / 128); cells.forEach((c, i) => c.style.height = 3 + level[i] * 97 + "%"); }
    const s = (Date.now() - begun) / 1000; label.textContent = clock(s); if (s > MAX_RECORD) return stopRecording();
    meterFrame = requestAnimationFrame(draw);
  })();
};
$("choose").onclick = () => $("file").click();
$("file").onchange = () => { if ($("file").files[0]) useSample($("file").files[0]); $("file").value = ""; };
for (const e of ["dragover", "dragleave", "drop"]) $("sampler").addEventListener(e, ev => { ev.preventDefault(); $("sampler").classList.toggle("over", e === "dragover"); if (e === "drop" && ev.dataTransfer.files[0]) useSample(ev.dataTransfer.files[0]); });

// ---------- writing the words ----------
function transcribeStatus(text) {
  $("transcribeLine").hidden = !text; $("transcribeText").textContent = text; $("transcribe").disabled = !!text;
}
async function askDownload() {
  return ask(t("downloadTitle"), t("downloadText"), { yes: t("download"), no: t("notNow"), danger: false });
}
async function transcribe() {
  const session = dlg.session, here = () => session === dlg.session && $("add").open;
  const run = async j => {
    dlg.job = j.id;
    const end = await follow(j.id, x => { if (here()) transcribeStatus(describeJob(x)); });
    if (end.state === "failed") throw Object.assign(new Error(), { detail: end.error });
    return end.state === "done" ? end : null;
  };
  $("addError").textContent = ""; $("wordsHint").hidden = true;
  try {
    const status = await api("status");
    if (status.transcriber === "missing") {
      let running = status.jobs.find(j => j.kind === "download");
      if (!running) { if (!await askDownload() || !here()) return; running = await api("transcriber", { method: "POST" }); }
      transcribeStatus(t("downloading"));
      if (!await run(running) || !here()) return;
    }
    transcribeStatus(t("transcribing"));
    const sound = dlg.data ? wavBlob(slice()) : wavBlob(await decodeMono(await (await fetch(`/api/voices/${enc(dlg.editing.name)}/sample`)).blob()));
    const form = new FormData(); form.append("sample", sound, "sample.wav");
    const end = await run(await api("transcribe", { method: "POST", body: form }));
    if (!end || !here()) return;
    $("words").value = end.result.text; $("wordsHint").hidden = false;
    if (LANGUAGES.includes(end.result.language)) $("voiceLanguage").value = end.result.language;
    $("words").focus();
  } catch (e) { if (here()) $("addError").textContent = failure(e); }
  finally { if (session === dlg.session) { dlg.job = null; transcribeStatus(""); } }
}
$("transcribe").onclick = transcribe;
$("transcribeCancel").onclick = () => { if (dlg.job) { cancelJob(dlg.job); $("transcribeText").textContent = t("cancelling"); } };

// ---------- saving ----------
$("closeAdd").onclick = () => $("add").close();
$("add").addEventListener("close", () => {
  stopRecording(); stopPlayers();
  // A download goes on; a transcription nobody waits for does not.
  if (dlg.job) api("jobs/" + dlg.job).then(j => { if (j.kind === "transcribe") cancelJob(j.id); }).catch(() => {});
  dlg.data = null;
});
$("addForm").onsubmit = async e => {
  e.preventDefault(); stopRecording();
  const v = dlg.editing, name = $("name").value.trim(), words = $("words").value.trim(), language = $("voiceLanguage").value;
  const problem = !v && !dlg.data ? "needSample" : !words ? "needWords" : !name ? "needName" : dlg.data && !$("permission").checked ? "needPermission" : "";
  $("addError").textContent = problem && t(problem); if (problem) return;
  const form = new FormData();
  if (!v) { form.append("name", name); form.append("words", words); }
  else { if (name !== v.name) form.append("new_name", name); if (words !== v.words) form.append("words", words); }
  if (language && (!v || language !== v.language)) form.append("language", language);
  if (dlg.data) { form.append("permission", "true"); form.append("sample", wavBlob(slice()), "sample.wav"); }
  if (v && ![...form.keys()].length) return $("add").close();
  const session = dlg.session;
  $("save").disabled = true;
  try {
    const j = await api(v ? "voices/" + enc(v.name) : "voices", { method: "POST", body: form });
    if (session === dlg.session) $("add").close();
    if (j.renamed) {
      if (voice === v.name) { voice = j.renamed; store.set("voice", voice); }
      await reload();
    } else {
      const wasSelected = !v || voice === v.name;
      trackVoice(j.id, v ? name : j.voice ?? name, wasSelected);
      await reload();
    }
  } catch (err) { if (session === dlg.session) $("addError").textContent = failure(err); }
  $("save").disabled = false;
};

// ---------- preparing a voice ----------
function showVoiceTask(progress) {
  $("voiceTask").hidden = !voiceJob;
  if (!voiceJob) return;
  const j = voiceJob.view;
  $("voiceTaskText").textContent = `${t("preparingNamed", { name: voiceJob.name })}${j?.state === "queued" ? " · " + t("queued") : j?.stage === "loading" ? " · " + t("loading") : "…"}`;
}
async function trackVoice(id, name, select = false) {
  const mine = voiceJob = { id, name };
  if (select) { voice = name; store.set("voice", name); }
  showVoiceTask();
  try {
    const end = await follow(id, j => { mine.view = j; if (voiceJob === mine) showVoiceTask(); });
    if (end.state === "failed") toast(errText(end.error));
    if (end.state === "done") { if (select) { voice = typeof end.result === "string" ? end.result : name; store.set("voice", voice); } toast(t("voiceReady", { name })); }
    await reload();
  } catch (e) { toast(failure(e)); }
  if (voiceJob === mine) { voiceJob = null; showVoiceTask(); }
}
$("voiceTaskCancel").onclick = () => voiceJob && cancelJob(voiceJob.id);
