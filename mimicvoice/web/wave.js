"use strict";
// The sound panel: thin bars that rise while a voice speaks and play back the clip.
// Every change only sets a target; the bars glide there, and drawing stops once they arrive.
const wave = (() => {
  const canvas = document.getElementById("sound"), pen = canvas.getContext("2d");
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const PITCH = 5, WIDTH = 3, REST = 0.05;
  let peaks = [0], mode = "voice", fill = 0, shown = 0, now = [], frame = 0, last = 0, colors = null;

  function peakAt(share) {
    const at = share * (peaks.length - 1), i = Math.floor(at), next = peaks[Math.min(i + 1, peaks.length - 1)];
    return Math.max(REST, peaks[i] + (next - peaks[i]) * (at - i));
  }
  function draw(time) {
    frame = 0;
    const w = canvas.clientWidth, h = canvas.clientHeight, ratio = devicePixelRatio;
    if (!w || !h) return;
    if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(h * ratio)) { canvas.width = Math.round(w * ratio); canvas.height = Math.round(h * ratio); }
    if (!colors) { const s = getComputedStyle(document.documentElement); colors = { rest: s.getPropertyValue("--wave"), on: s.getPropertyValue("--accent") }; }
    const passed = last ? Math.min(50, time - last) : 16;
    const ease = ms => calm.matches ? 1 : 1 - Math.exp(-passed / ms);
    const count = Math.max(1, Math.floor(w / PITCH)), pitch = w / count;
    if (now.length !== count) now = Array.from({ length: count }, (_, i) => now.length ? now[Math.floor(i * now.length / count)] : REST);
    // Progress arrives in steps; a clip's position is exact.
    shown = mode === "job" ? shown + (fill - shown) * ease(380) : fill;
    let moving = Math.abs(fill - shown) > 0.001;
    const edge = shown * w, rest = new Path2D(), on = new Path2D();
    for (let i = 0; i < count; i++) {
      const share = count > 1 ? i / (count - 1) : 0, target = mode === "job" && share > shown ? REST : peakAt(share);
      now[i] += (target - now[i]) * ease(90);
      if (Math.abs(target - now[i]) > 0.004) moving = true;
      const tall = Math.max(WIDTH, now[i] * h), x = i * pitch + (pitch - WIDTH) / 2;
      (x + WIDTH / 2 < edge ? on : rest).roundRect(x, (h - tall) / 2, WIDTH, tall, WIDTH / 2);
    }
    pen.setTransform(ratio, 0, 0, ratio, 0, 0); pen.clearRect(0, 0, w, h);
    pen.fillStyle = colors.rest; pen.fill(rest);
    pen.fillStyle = colors.on; pen.fill(on);
    if (mode === "clip") { pen.beginPath(); pen.roundRect(Math.min(w - 3, Math.max(0, edge - 1.5)), 0, 3, h, 1.5); pen.fill(); }
    last = moving ? time : 0;
    if (moving) ask();
  }
  function ask() { if (!frame) frame = requestAnimationFrame(draw); }
  new ResizeObserver(ask).observe(canvas);
  new MutationObserver(() => { colors = null; ask(); }).observe(document.documentElement, { attributeFilter: ["data-theme"] });
  return {
    set(next) {
      if (next.mode === "job" && mode !== "job") shown = 0;
      ({ peaks = peaks, mode = mode, fill = fill } = next); ask();
    },
  };
})();
