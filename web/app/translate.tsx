"use client";
import { useEffect, useState } from "react";
import { api } from "./lib";

// English name (sent to the model) and the name people recognise. Four from Pakistan, five from elsewhere.
const LANGS = [["English", "English"], ["Urdu", "اردو"], ["Punjabi (Shahmukhi)", "پنجابی"], ["Sindhi", "سنڌي"], ["Pashto", "پښتو"],
  ["Arabic", "العربية"], ["Chinese (Simplified)", "中文"], ["Spanish", "Español"], ["French", "Français"], ["Bengali", "বাংলা"]];
const RTL = /urdu|shahmukhi|sindhi|pashto|balochi|arabic|persian|farsi|dari|hebrew|kashmiri|uyghur/i;
// React marks each element once it has taken it over. Changing server-sent text before that is an error.
const ready = (el: Element | null) => !!el && Object.keys(el).some((k) => k.startsWith("__reactFiber$"));
const SKIP = "script,style,textarea,[lang]:not(html),[data-keep],.leaflet-container";

/** 7 h ago and 9 h ago are one phrase, {1} h ago: translated once, then the numbers go back in.
 *  The slots are numbered because another language may put them in another order. */
const NUM = /\d[\d,.]*\d|\d/g;
const template = (s: string) => { let i = 0; return s.replace(NUM, () => `{${++i}}`); };
const fill = (t: string, src: string) => {
  const nums = src.match(NUM) ?? [];
  const whole = nums.every((_, i) => t.split(`{${i + 1}}`).length === 2); // each number exactly once
  return whole ? t.replace(/\{(\d+)\}/g, (_, i) => nums[i - 1] ?? "") : undefined; // else keep the original
};

/** Shows the whole app in the chosen language. It reads the text that is on screen, asks the
 *  server (which asks the model once per string and remembers the answer), and swaps it in place,
 *  so new pages and new requests are covered without a word list to maintain.
 *  ponytail: sentences built from several pieces ("Request #", "12") are translated piece by piece,
 *  so word order can be off; move the fixed wording to a message catalogue if that matters. */
export default function Translate() {
  const [lang, setLang] = useState("English");
  const [busy, setBusy] = useState(false);
  const [asking, setAsking] = useState(false);
  useEffect(() => setLang(localStorage.getItem("lang") ?? "English"), []);
  const choose = (l: string) => { localStorage.setItem("lang", l); location.reload(); };

  useEffect(() => {
    if (lang === "English") return;
    document.documentElement.dir = RTL.test(lang) ? "rtl" : "ltr";
    const known = new Map<string, string>(); // English -> translated
    const ours = new Set<string>(); // text we wrote, so it is not sent back for translation
    let timer: ReturnType<typeof setTimeout>, tries = 0;
    const later = (ms: number) => { clearTimeout(timer); timer = setTimeout(run, ms); };
    let retryAt = 0;
    const find = (src: string) => known.get(src) ?? (known.has(template(src)) ? fill(known.get(template(src))!, src) : undefined);
    const swap = (spots: { src: string; set: (v: string) => void }[]) => spots.forEach((s) => {
      const v = find(s.src);
      if (v && v !== s.src) { ours.add(v.trim()); s.set(v); }
    });
    async function run() {
      const spots: { src: string; set: (v: string) => void }[] = [];
      let early = false;
      const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      for (let n = walk.nextNode(); n; n = walk.nextNode()) {
        const full = n.nodeValue ?? "", src = full.trim(), node = n;
        if (!/\p{L}{2}/u.test(src) || (/^([A-Z]{2,5}|[\d:]+ [AP]M)$/.test(src) && !known.has(src)) || ours.has(src) || node.parentElement?.closest(SKIP)) continue;
        if (!ready(node.parentElement)) { early = true; continue; }
        spots.push({ src, set: (v) => { node.nodeValue = full.replace(src, v); } });
      }
      document.querySelectorAll<HTMLInputElement>("[placeholder]").forEach((el) => {
        if (!ready(el)) early = true;
        else if (el.placeholder && !ours.has(el.placeholder)) spots.push({ src: el.placeholder, set: (v) => { el.placeholder = v; } });
      });
      document.querySelectorAll<HTMLOptGroupElement>("optgroup").forEach((el) => {
        if (ready(el) && !ours.has(el.label)) spots.push({ src: el.label, set: (v) => { el.label = v; } });
      });
      if (early && tries++ < 50) return later(100); // React works in slices: wait for the whole page
      swap(spots); // saved wording first, at once; only what is left waits for the model
      const left = spots.filter((s) => find(s.src) === undefined && !known.has(template(s.src)));
      if (!left.length || Date.now() < retryAt) return;
      const todo = [...new Set(left.map((s) => template(s.src)))].slice(0, 400);
      retryAt = Date.now() + 20_000; // whatever fails is asked for again, not left in English for good
      setBusy(true);
      try {
        const out: (string | null)[] = await api("/api/translate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ lang, texts: todo }) });
        todo.forEach((s, i) => { if (out[i]) known.set(s, out[i]); });
        if (!out.includes(null)) retryAt = 0;
      } catch { /* server unreachable: the page stays in English until the next try */ }
      setBusy(false);
      later(retryAt ? 20_500 : 0);
    }
    const watch = new MutationObserver(() => later(100));
    watch.observe(document.body, { childList: true, subtree: true, characterData: true });
    api(`/api/translations/${encodeURIComponent(lang)}`)
      .then((saved: Record<string, string>) => Object.entries(saved).forEach(([k, v]) => known.set(k, v)), () => {})
      .finally(run);
    return () => { watch.disconnect(); clearTimeout(timer); };
  }, [lang]);

  const listed = LANGS.some(([l]) => l === lang);
  return (
    <span data-keep className="flex shrink-0 items-center gap-1.5 text-sm">
      {asking ? (
        <form onSubmit={(e) => { e.preventDefault(); const v = new FormData(e.currentTarget).get("l")?.toString().trim(); if (v) choose(v); }}>
          <input name="l" autoFocus required pattern="[A-Za-z][A-Za-z \(\)\-]{1,39}" placeholder="Language, in English" aria-label="Language name in English" className="field !w-44 !py-1.5" />
        </form>
      ) : (
        <select aria-label="Language" value={lang} onChange={(e) => (e.target.value === "+" ? setAsking(true) : choose(e.target.value))}
          className="rounded-lg border border-orange-200 bg-white px-2 py-1.5 font-semibold">
          {LANGS.map(([l, own]) => <option key={l} value={l}>{own}</option>)}
          {!listed && <option value={lang}>{lang}</option>}
          <option value="+">Other language…</option>
        </select>
      )}
      {busy && <span role="status" className="text-xs text-gray-500">…</span>}
    </span>
  );
}
