"use client";
import { useEffect, useRef, useState } from "react";
import { api } from "../lib";
import { Camera, PageHead, Recorder, Signs, Tracker, Where } from "../parts";

export default function Help() {
  const [mine, setMine] = useState<string[]>([]);
  const [note, setNote] = useState("");
  const voice = useRef<Blob>(undefined);
  const photos = useRef<Blob[]>([]);
  const box = useRef<HTMLTextAreaElement>(null);
  const ours = useRef({ voice: "", signs: "" }); // what we wrote in the box, so it can be taken out again
  function write(from: "voice" | "signs", text: string) {
    if (!box.current) return;
    const rest = ours.current[from] ? box.current.value.replace(ours.current[from], "") : box.current.value;
    box.current.value = [rest, text].map((t) => t.trim()).filter(Boolean).join("\n");
    ours.current[from] = text;
  }
  const [writing, setWriting] = useState("");
  const [round, setRound] = useState(0); // remounts the camera after a request is sent
  const [who, setWho] = useState("self");
  const [queued, setQueued] = useState(0);
  const remember = (track: string) => setMine((m) => {
    const next = [track, ...m].slice(0, 5);
    localStorage.setItem("myRequests", JSON.stringify(next));
    return next;
  });
  // Requests written with no connection wait on this phone and send themselves when it returns.
  // ponytail: text and location only; a recorded voice note is not kept offline (needs IndexedDB).
  const flush = useRef(async () => {
    const waiting: Record<string, string>[] = JSON.parse(localStorage.getItem("outbox") ?? "[]");
    while (waiting.length) {
      const body = new FormData();
      for (const [k, v] of Object.entries(waiting[0])) body.append(k, v);
      try {
        remember((await api("/api/needs", { method: "POST", body })).track);
      } catch (err) {
        if (err instanceof TypeError) break; // still offline: keep it and try again later
      }
      waiting.shift();
      localStorage.setItem("outbox", JSON.stringify(waiting));
    }
    setQueued(waiting.length);
  });
  useEffect(() => {
    setMine(JSON.parse(localStorage.getItem("myRequests") ?? "[]"));
    const go = () => flush.current();
    go();
    window.addEventListener("online", go);
    return () => window.removeEventListener("online", go);
  }, []);
  async function heard(b: Blob | undefined) {
    voice.current = b;
    write("voice", "");
    setWriting("");
    if (!b) return;
    setWriting("Writing down what you said…");
    const body = new FormData(), lang = localStorage.getItem("lang");
    body.append("files", b, "voice-note");
    if (lang) body.append("lang", lang);
    body.append("zone", Intl.DateTimeFormat().resolvedOptions().timeZone ?? "");
    let text = "";
    try {
      text = (await api("/api/transcribe", { method: "POST", body })).text;
    } catch { /* the voice note is sent either way */ }
    if (voice.current !== b) return; // recorded again or already sent
    write("voice", text);
    setWriting(text ? "This is what we heard. Correct it if something is wrong." : "We could not write it out, but your voice note will be sent.");
  }
  async function send(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const body = new FormData(form);
    if (voice.current) body.append("files", voice.current, "voice-note");
    photos.current.forEach((p, i) => body.append("files", p, `photo-${i}.jpg`));
    setNote("Sending…");
    try {
      remember((await api("/api/needs", { method: "POST", body })).track);
      setNote("Got it. Follow your request below.");
      form.reset();
      photos.current = [];
      voice.current = undefined;
      ours.current = { voice: "", signs: "" };
      setWriting("");
      setRound((r) => r + 1);
    } catch (err) {
      if (!(err instanceof TypeError)) return setNote((err as Error).message);
      const fields: Record<string, string> = {};
      body.forEach((v, k) => { if (typeof v === "string" && v) fields[k] = v; });
      if (!fields.text) return setNote("No connection. Type a few words so we can save your request and send it when the connection returns.");
      const waiting = [...JSON.parse(localStorage.getItem("outbox") ?? "[]"), fields];
      localStorage.setItem("outbox", JSON.stringify(waiting));
      setQueued(waiting.length);
      setNote("No connection right now. Saved on this phone; it will send itself when the connection returns.");
      form.reset();
    }
  }
  const WHO = [["self", "For myself"], ["onsite", "For people I am with or near"], ["relative", "For family far away"]];
  return (
    <main className="mx-auto w-full max-w-5xl px-4 py-6">
      <PageHead title="Report a need" sub="Anyone can report: for yourself, for people near you, or for family far away. Speak or type in your own language." />
      <div className="grid gap-6 lg:grid-cols-[1.1fr_1fr]">
        <form onSubmit={send} className="card space-y-3">
          <fieldset>
            <legend className="mb-1.5 text-sm font-bold">Who needs help?</legend>
            <div className="flex flex-wrap gap-1.5">
              {WHO.map(([k, label]) => (
                <label key={k} className={`cursor-pointer rounded-xl border px-3.5 py-1.5 text-sm font-bold transition ${who === k ? "border-brand bg-brand text-white" : "border-orange-200 bg-white text-gray-700"}`}>
                  <input type="radio" name="reporter" value={k} checked={who === k} onChange={() => setWho(k)} className="sr-only" />{label}
                </label>
              ))}
            </div>
            {who !== "self" && <p className="mt-1.5 text-xs text-gray-600">They may have no phone or signal. Tell us where they are and what you know; a team will confirm on arrival.</p>}
          </fieldset>
          <Recorder key={`voice-${round}`} onChange={heard} />
          <Signs key={`signs-${round}`} onChange={(t) => write("signs", t)} />
          <textarea ref={box} name="text" rows={3} dir="auto" placeholder="…or type it here, in any language" aria-label="What you need" className="field" />
          {writing && <p role="status" className="text-xs font-semibold text-gray-600">{writing}</p>}
          <Camera key={round} label="Take a photo of the situation if you can" onChange={(p) => { photos.current = p; }} />
          <Where key={who} live={who !== "relative"} />
          <button className="btn w-full !py-3.5 !text-base">Send report</button>
          {note && <p role="status" className="rounded-2xl bg-orange-50 px-4 py-2 text-center text-sm font-semibold">{note}</p>}
          {queued > 0 && <p className="rounded-2xl bg-amber-100 px-4 py-2 text-center text-sm font-semibold text-amber-900">{queued} {queued > 1 ? "requests" : "request"} saved on this phone, waiting for a connection.</p>}
          <p className="text-center text-xs text-gray-500">Help is given in person: rescue, food, shelter, medicines or a ride. We never give or take money.</p>
          <p className="text-center text-xs text-gray-500">Your name, number and exact location are never shown publicly.</p>
        </form>
        <div className="space-y-4">
          <section className="card space-y-3 !border-emerald-200">
            <h2 className="text-lg font-extrabold">Your reports</h2>
            {mine.length === 0 && <p className="text-sm text-gray-500">Nothing yet. After you report, you can follow it here.</p>}
            {mine.map((code) => <Tracker key={code} code={code} />)}
            {mine.length > 0 && <p className="text-xs text-gray-500">Only this device can see these.</p>}
          </section>
          <section className="card">
            <h2 className="text-lg font-extrabold">What happens next</h2>
            <ol className="mt-2 space-y-2 text-sm text-gray-700">
              <li><b>1.</b> We understand your message and may ask where you are.</li>
              <li><b>2.</b> We check it. Some requests are looked at by a person.</li>
              <li><b>3.</b> Every team nearby that can help is alerted at once. The first to accept comes to you.</li>
              <li><b>4.</b> You see here when help is on the way and when it is done.</li>
            </ol>
          </section>
          <p className="rounded-2xl bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-900">If your life is in danger right now, also call your local emergency number.</p>
        </div>
      </div>
    </main>
  );
}
