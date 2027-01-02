"use strict";
// Underlines typos in the text, in the language chosen for the voice. The server has the dictionaries.
const ignored = new Set(JSON.parse(store.get("ignored", "[]")));
let typos = [], typoText = "", typoTimer, placeTypo = () => {};

function checkSpelling() {
  const text = $("text").value, language = $("language").value;
  $("text").lang = language;
  // Marks away from the edit stay, moved along with their words.
  let a = 0, b = 0; const most = Math.min(text.length, typoText.length);
  while (a < most && text[a] === typoText[a]) a++;
  while (b < most - a && text[text.length - 1 - b] === typoText[typoText.length - 1 - b]) b++;
  const grown = text.length - typoText.length, kept = typoText.length - b;
  if (text !== typoText) typos = typos.flatMap(([s, e]) => e < a ? [[s, e]] : s > kept ? [[s + grown, e + grown]] : []);
  typoText = text; drawTypos();
  clearTimeout(typoTimer);
  if (text.trim()) typoTimer = setTimeout(async () => {
    try {
      const r = await api("spelling", json("POST", { text, language, ignore: [...ignored] }));
      if ($("text").value !== text || $("language").value !== language) return;
      typos = r.typos; drawTypos();
      $("typoSay").textContent = typos.length ? t("typosFound", { n: typos.length }) : "";
    } catch { /* the text works without it */ }
  }, 700);
}
function drawTypos() {
  const box = $("marks"), parts = []; let end = 0;
  for (const [s, e] of typos) { parts.push(typoText.slice(end, s), el("u", { textContent: typoText.slice(s, e) })); end = e; }
  box.replaceChildren(...parts, typoText.slice(end) + "\n"); fitMarks();
}
function fitMarks() { $("marks").style.width = $("text").clientWidth + "px"; $("marks").scrollTop = $("text").scrollTop; }
new ResizeObserver(() => { fitMarks(); placeTypo(); }).observe($("text"));
addEventListener("resize", () => requestAnimationFrame(() => placeTypo()));
addEventListener("scroll", e => { if (e.target !== $("typo")) $("typo").hidePopover(); }, { capture: true, passive: true });
$("text").addEventListener("scroll", fitMarks, { passive: true });

async function openTypo(index, focus) {
  const [s, e] = typos[index], word = typoText.slice(s, e), menu = $("typo"), was = typoText;
  const item = (label, onclick) => { const b = el("button", { type: "button", textContent: label, onclick }); b.setAttribute("role", "menuitem"); return b; };
  const ignore = item(t("ignoreWord"), () => {
    menu.hidePopover(); ignored.add(word.toLowerCase()); store.set("ignored", JSON.stringify([...ignored].slice(-1000)));
    typos = typos.filter(([s, e]) => typoText.slice(s, e).toLowerCase() !== word.toLowerCase()); drawTypos(); $("text").focus();
  });
  const note = el("span", { className: "note", textContent: t("looking") });
  // Follows the word when the page is zoomed or resized.
  const place = placeTypo = () => {
    if (!menu.matches(":popover-open")) return;
    const r = $("marks").querySelectorAll("u")[index]?.getClientRects()[0], box = $("text").getBoundingClientRect();
    if (!r || r.bottom < Math.max(0, box.top) || r.top > Math.min(innerHeight, box.bottom)) menu.hidePopover();
    else placeMenu(menu, r);
  };
  menu.replaceChildren(note, ignore); menu.showPopover(); place(); if (focus) ignore.focus();
  let words = [];
  try { words = (await api("corrections", json("POST", { word, language: $("language").value }))).words; } catch { /* shown as none */ }
  if (!note.isConnected || !menu.matches(":popover-open") || $("text").value !== was) return;
  note.replaceWith(...(words.length ? words.map(w => item(w, () => {
    menu.hidePopover();
    const box = $("text"); if (box.value !== was) return;
    box.focus(); box.setSelectionRange(s, e);
    // insertText keeps Ctrl+Z working.
    if (!document.execCommand("insertText", false, w)) { box.setRangeText(w, s, e, "end"); textChanged(); }
  })) : [el("span", { className: "note", textContent: t("noCorrection") })]));
  place(); if (focus) menu.querySelector("button").focus();
}
const typoAt = (x, y) => [...$("marks").querySelectorAll("u")].findIndex(u => [...u.getClientRects()].some(r => x >= r.left && x <= r.right && y >= r.top && y <= r.bottom + 4));
$("text").addEventListener("click", e => {
  const i = typoAt(e.clientX, e.clientY);
  if (i >= 0 && $("text").selectionStart === $("text").selectionEnd) openTypo(i);
});
$("text").addEventListener("contextmenu", e => {
  const at = $("text").selectionStart;
  const i = e.button === 2 ? typoAt(e.clientX, e.clientY) : typos.findIndex(([s, end]) => s <= at && at <= end);
  if (i >= 0) { e.preventDefault(); openTypo(i, e.button !== 2); }
});
$("text").addEventListener("input", () => $("typo").hidePopover());
$("typo").addEventListener("keydown", e => {
  const all = [...$("typo").querySelectorAll("button")], step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
  if (!step) return;
  e.preventDefault(); all[(all.indexOf(document.activeElement) + step + all.length) % all.length].focus();
});
