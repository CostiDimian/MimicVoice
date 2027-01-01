"use strict";
// Sample audio: decoding, the WAV that is sent, a good default selection and quality checks.
const RATE = 24000, HOP = 480; // 20 ms frames
const MIN_SEL = 3, MAX_SEL = 20;
// Thresholds, tried on synthetic signals.
const LIMITS = {
  quietDb: -32,        // speech quieter than this (dBFS) is "too quiet"
  noiseSnr: 20,        // less than this many dB between speech and background...
  noiseFloor: -55,     // ...when the background is louder than this
  pause: 1.0,          // seconds
  clipLevel: 0.985, clipShare: 0.0005, // samples in flat runs of 3 or more
};

function levels(data) {
  const db = new Float32Array(Math.max(1, Math.floor(data.length / HOP)));
  for (let f = 0; f < db.length; f++) {
    let sum = 0; const end = Math.min(data.length, (f + 1) * HOP);
    for (let i = f * HOP; i < end; i++) sum += data[i] * data[i];
    db[f] = 10 * Math.log10(sum / HOP + 1e-10);
  }
  return db;
}
function measure(db) {
  const sorted = Float32Array.from(db).sort(), at = q => sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))];
  const floor = at(0.05), speech = at(0.9);
  return { floor, speech, silence: Math.min(Math.max(floor + 8, speech - 35), speech - 12) };
}
// Runs of silent frames at least `min` frames long, as [from, to).
function quietRuns(db, threshold, min) {
  const runs = [];
  for (let f = 0, from = -1; f <= db.length; f++) {
    const quiet = f < db.length && db[f] < threshold;
    if (quiet && from < 0) from = f;
    if (!quiet && from >= 0) { if (f - from >= min) runs.push([from, f]); from = -1; }
  }
  return runs;
}
function checkSample(data) {
  const db = levels(data), m = measure(db), found = [];
  let clipped = 0, run = 0;
  for (let i = 0; i <= data.length; i++) {
    if (i < data.length && Math.abs(data[i]) >= LIMITS.clipLevel) run++;
    else { if (run >= 3) clipped += run; run = 0; }
  }
  if (m.speech < LIMITS.quietDb) found.push("quiet");
  if (m.speech - m.floor < LIMITS.noiseSnr && m.floor > LIMITS.noiseFloor) found.push("noise");
  if (quietRuns(db, m.silence, Math.floor(LIMITS.pause * RATE / HOP) + 1).length) found.push("pauses");
  if (clipped > data.length * LIMITS.clipShare) found.push("clipping");
  return found;
}
// A stretch of about 5-10 s that starts and ends in silence and is mostly speech. In seconds.
function bestSelection(data) {
  const total = data.length / RATE, per = HOP / RATE, db = levels(data), m = measure(db);
  const runs = quietRuns(db, m.silence, 7);
  const voiced = new Int32Array(db.length + 1);
  db.forEach((v, i) => voiced[i + 1] = voiced[i] + (v >= m.silence ? 1 : 0));
  const first = db.findIndex(v => v >= m.silence), last = db.length - 1 - [...db].reverse().findIndex(v => v >= m.silence);
  const trimmed = first < 0 ? [0, total] : [Math.max(0, first * per - 0.2), Math.min(total, (last + 1) * per + 0.2)];
  if (total <= 10) return trimmed[1] - trimmed[0] >= MIN_SEL ? trimmed : [0, total];
  const starts = [0, ...runs.map(([a, b]) => Math.max(a * per, b * per - 0.2))];
  const ends = [...runs.map(([a, b]) => Math.min(b * per, a * per + 0.2)), total];
  const long = runs.filter(([a, b]) => (b - a) * per > LIMITS.pause);
  let best = null, bestScore = -Infinity, low = 0;
  for (const s of starts) {
    while (low < ends.length && ends[low] < s + 5) low++;
    for (let k = low; k < ends.length && ends[k] <= s + 10; k++) {
      const e = ends[k], a = Math.floor(s / per), b = Math.min(db.length, Math.floor(e / per));
      const share = (voiced[b] - voiced[a]) / Math.max(1, b - a);
      const pauses = long.filter(([p, q]) => p * per < e - 1 && q * per > s + 1).length;
      const score = 2 * share - Math.abs(e - s - 8) / 20 - pauses;
      if (score > bestScore) { best = [s, e]; bestScore = score; }
    }
  }
  if (best) return best;
  const from = Math.min(trimmed[0], total - 8);
  return [from, from + 8];
}
function wavBlob(data) {
  const v = new DataView(new ArrayBuffer(44 + data.length * 2));
  const str = (o, s) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)));
  str(0, "RIFF"); v.setUint32(4, 36 + data.length * 2, true); str(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, RATE, true); v.setUint32(28, RATE * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); str(36, "data"); v.setUint32(40, data.length * 2, true);
  for (let i = 0; i < data.length; i++) v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, data[i])) * 32767, true);
  return new Blob([v], { type: "audio/wav" });
}
// Heights 0..1 of `count` bars over data[from..to).
function wavePeaks(data, count, from = 0, to = data.length) {
  const peaks = Array(count).fill(0), step = (to - from) / count;
  for (let i = from; i < to; i++) { const p = Math.min(count - 1, Math.floor((i - from) / step)), x = Math.abs(data[i]); if (x > peaks[p]) peaks[p] = x; }
  const top = Math.max(...peaks) || 1;
  return peaks.map(p => p / top);
}
// The browser decodes any format it knows, resampled to 24 kHz; channels are averaged to mono.
async function decodeMono(blob) {
  const ctx = new OfflineAudioContext(1, 1, RATE), decoded = await ctx.decodeAudioData(await blob.arrayBuffer());
  const out = new Float32Array(decoded.length), n = decoded.numberOfChannels;
  for (let c = 0; c < n; c++) { const d = decoded.getChannelData(c); for (let i = 0; i < d.length; i++) out[i] += d[i] / n; }
  return out;
}
if (typeof module !== "undefined") module.exports = { checkSample, bestSelection, RATE };
