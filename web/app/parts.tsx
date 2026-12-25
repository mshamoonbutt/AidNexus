"use client";
import { useEffect, useRef, useState } from "react";
import { API, CATEGORY, HAZARD, Need, STATUS, ago, api, useApi } from "./lib";

export function PageHead({ title, sub, children }: { title: string; sub: string; children?: React.ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-3xl tracking-tight sm:text-[2.6rem]">{title}</h1>
        <p className="mt-1 max-w-2xl text-gray-600">{sub}</p>
      </div>
      {children}
    </header>
  );
}

/** Shown on staff pages when the key is missing or wrong. */
export function KeyGate({ error }: { error?: string }) {
  const [key, setKey] = useState("");
  if (error !== "admin key required") return error ? <p className="card !border-red-200 text-sm text-red-800">We can&apos;t reach the server: {error}</p> : null;
  return (
    <form className="card mx-auto max-w-md text-center" onSubmit={(e) => { e.preventDefault(); localStorage.setItem("staffKey", key); location.reload(); }}>
      <h2 className="mt-1 text-lg font-extrabold">Staff sign-in</h2>
      <p className="text-sm text-gray-600">This page is for authorised teams. Enter the staff key to continue.</p>
      <input type="password" value={key} onChange={(e) => setKey(e.target.value)} placeholder="Staff key" aria-label="Staff key" className="field mt-3" />
      <button className="btn mt-3 w-full">Continue</button>
      <p className="mt-2 text-xs text-gray-500">Demo: one shared key. A real deployment would use personal accounts.</p>
    </form>
  );
}

export type Pos = { lat: number; lng: number; acc: number };

/** The device's position, kept up to date while `on`. It stays in the browser until a form is sent. */
export function useLive(start: boolean) {
  const [pos, setPos] = useState<Pos>();
  const [on, setOn] = useState(start);
  const [msg, setMsg] = useState("");
  useEffect(() => {
    if (!on) return setPos(undefined);
    const stop = (why: string) => { setOn(false); setMsg(why); };
    if (!window.isSecureContext) return stop("Location only works on a secure (https) address or on localhost.");
    if (!navigator.geolocation) return stop("This device can't share a location.");
    let id = 0, found = false;
    // Laptops have no GPS: if the precise request fails, ask once more for a rough fix (wifi based).
    const watch = (precise: boolean) => {
      id = navigator.geolocation.watchPosition(
        (p) => { found = true; setPos({ lat: p.coords.latitude, lng: p.coords.longitude, acc: Math.round(p.coords.accuracy) }); setMsg(""); },
        (e) => {
          // a dropped signal after a good fix is normal: keep the last position, the watch goes on
          if (found && e.code !== e.PERMISSION_DENIED) return;
          navigator.geolocation.clearWatch(id);
          if (e.code === e.PERMISSION_DENIED) return stop("Location is blocked for this site. Allow it from the lock icon in the address bar, then press Use my location.");
          if (precise) return watch(false);
          stop("This device could not work out where it is (no GPS or location service).");
        },
        { enableHighAccuracy: precise, maximumAge: 10_000, timeout: precise ? 8_000 : 15_000 });
    };
    watch(true);
    return () => navigator.geolocation.clearWatch(id);
  }, [on]);
  return { pos, on, setOn, msg };
}

/** Where the person is. With `live` it follows the device's position from the moment the form
 *  opens (not for a relative reporting from far away: their own position would be wrong).
 *  `shared` uses a position the page already follows, so a map and its form always agree. */
export function Where({ live = false, shared }: { live?: boolean; shared?: ReturnType<typeof useLive> }) {
  const own = useLive(live && !shared);
  const [typed, setTyped] = useState(false);
  const loc = shared ?? own;
  const on = loc.on && !typed;
  const pos = on ? loc.pos : undefined;
  const use = (yes: boolean) => { setTyped(!yes); if (yes || !shared) loc.setOn(yes); };
  return (
    <div>
      <div className="flex gap-2">
        {on ? (
          <p role="status" className="flex-1 rounded-2xl bg-emerald-50 px-4 py-2.5 text-sm font-semibold text-emerald-800">
            {pos ? <>Live location on <span className="font-normal">(within {pos.acc} m)</span></> : "Finding you…"}
            <button type="button" onClick={() => use(false)} className="ms-2 font-normal underline">type a place instead</button>
          </p>
        ) : (
          <>
            <input name="place" placeholder="Town or area" aria-label="Where" className="field" />
            <button type="button" onClick={() => use(true)} className="btn-soft shrink-0">Use my location</button>
          </>
        )}
      </div>
      {pos && <><input type="hidden" name="lat" value={pos.lat.toFixed(5)} /><input type="hidden" name="lng" value={pos.lng.toFixed(5)} /></>}
      {loc.msg && !on && <p className="mt-1 text-xs text-amber-700">{loc.msg} <span>Type your town instead.</span></p>}
    </div>
  );
}

/** Photos come only from the camera, taken now: there is no file picker, so an old or downloaded
 *  picture cannot be attached. ponytail: enforced in the browser only; a modified client could
 *  still post a file, so the server keeps its own checks (duplicate photo, AI photo match). */
export function Camera({ onChange, max = 3, label }: { onChange: (shots: Blob[]) => void; max?: number; label: string }) {
  const video = useRef<HTMLVideoElement>(null);
  const [stream, setStream] = useState<MediaStream>();
  const [shots, setShots] = useState<{ blob: Blob; url: string }[]>([]);
  const [msg, setMsg] = useState("");
  const close = () => setStream((s) => { s?.getTracks().forEach((t) => t.stop()); return undefined; });
  useEffect(() => { if (video.current && stream) video.current.srcObject = stream; }, [stream]);
  useEffect(() => close, []);
  const set = (next: { blob: Blob; url: string }[]) => { setShots(next); onChange(next.map((s) => s.blob)); };
  async function open() {
    try {
      setStream(await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } }));
      setMsg("");
    } catch {
      setMsg("The camera isn't available here.");
    }
  }
  function snap() {
    const v = video.current!;
    const c = document.createElement("canvas");
    c.width = v.videoWidth; c.height = v.videoHeight;
    c.getContext("2d")!.drawImage(v, 0, 0);
    c.toBlob((blob) => {
      if (!blob) return;
      const next = [...shots, { blob, url: URL.createObjectURL(blob) }];
      set(next);
      if (next.length >= max) close();
    }, "image/jpeg", 0.85);
  }
  return (
    <div className="space-y-2">
      {stream && <video ref={video} autoPlay playsInline muted className="w-full rounded-2xl bg-black" />}
      <div className="flex flex-wrap items-center gap-2">
        {shots.map((s, i) => (
          <span key={s.url} className="relative">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={s.url} alt={`Photo ${i + 1}`} className="h-16 w-16 rounded-xl object-cover" />
            <button type="button" aria-label={`Remove photo ${i + 1}`} onClick={() => set(shots.filter((x) => x !== s))}
              className="absolute -top-1.5 -right-1.5 grid h-5 w-5 place-items-center rounded-full bg-gray-800 text-xs text-white">×</button>
          </span>
        ))}
        {stream ? (
          <><button type="button" onClick={snap} className="btn !px-4 !py-2">Take photo</button>
            <button type="button" onClick={close} className="text-xs text-gray-600 underline">close camera</button></>
        ) : shots.length < max && <button type="button" onClick={open} className="btn-soft">{label}</button>}
      </div>
      {msg && <p className="text-xs text-amber-700">{msg}</p>}
    </div>
  );
}

/** Records a voice note in the browser, so asking for help is as easy as talking. */
export function Recorder({ onChange }: { onChange: (b: Blob | undefined) => void }) {
  const [state, setState] = useState<"idle" | "recording" | "done">("idle");
  const [msg, setMsg] = useState("");
  const rec = useRef<MediaRecorder>(null);
  async function start() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const chunks: Blob[] = [];
      const r = new MediaRecorder(stream);
      r.ondataavailable = (e) => chunks.push(e.data);
      r.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        onChange(new Blob(chunks, { type: r.mimeType.split(";")[0] }));
        setState("done");
      };
      r.start();
      rec.current = r;
      setState("recording");
      setMsg("");
    } catch {
      setMsg("The microphone isn't available here. You can type instead.");
    }
  }
  const recording = state === "recording";
  return (
    <div className="flex flex-col items-center gap-2 rounded-3xl border border-orange-200 bg-orange-50 p-6 text-center">
      <button type="button" onClick={recording ? () => rec.current?.stop() : start}
        aria-label={recording ? "Stop recording" : "Record a voice note"}
        className={`grid h-24 w-24 place-items-center rounded-full text-4xl text-white transition active:scale-95 ${recording ? "recording bg-red-600" : "bg-brand hover:bg-brand-dark"}`}>
        {recording ? <span aria-hidden className="h-7 w-7 rounded-sm bg-white" /> : (
          <svg aria-hidden viewBox="0 0 24 24" className="h-10 w-10" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round">
            <rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" />
          </svg>
        )}
      </button>
      <p className="font-bold" role="status">
        {recording ? "Listening… tap to stop" : state === "done" ? "Voice note ready" : "Tap and tell us what you need"}
      </p>
      {state === "done" ? (
        <button type="button" onClick={() => { onChange(undefined); setState("idle"); }} className="text-xs text-gray-600 underline">Remove and record again</button>
      ) : (
        <p className="text-xs text-gray-600">Speak in any language. You don&apos;t need to write anything.</p>
      )}
      {msg && <p className="text-xs text-amber-700">{msg}</p>}
    </div>
  );
}

const SIGNS = [
  ["Flood water", "M3 8c2-2 4-2 6 0s4 2 6 0 4-2 6 0M3 13c2-2 4-2 6 0s4 2 6 0 4-2 6 0M3 18c2-2 4-2 6 0s4 2 6 0 4-2 6 0"],
  ["Fire", "M12 3c1 4 6 6 6 11a6 6 0 0 1-12 0c0-2.5 1.5-4 2.5-5 .3 2 1.2 3 2 3 1.5-2-.5-5 1.5-9z"],
  ["Trapped", "M3 21h18M5 21V10l7-6 7 6v11M12 4l-2 5 4 3-3 4 2 5"],
  ["Hurt or sick", "M9 4h6v5h5v6h-5v5H9v-5H4V9h5z"],
  ["No food or water", "M4 12h16a8 8 0 0 1-16 0zM9 9c0-2 2-2 2-5M14 9c0-2 2-2 2-5"],
  ["No shelter", "M12 4 3 20h18zM12 12l-4 8M12 12l4 8"],
];

/** For people who cannot speak or write: tapped pictures become the text of the request. The words are
 *  read from the buttons, so they come out in the language the page is shown in. */
export function Signs({ onChange }: { onChange: (text: string) => void }) {
  const [on, setOn] = useState<number[]>([]);
  const [people, setPeople] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  function set(next: number[], n: number) {
    setOn(next);
    setPeople(n);
    const word = (k: string | number) => root.current?.querySelector(`[data-word="${k}"]`)?.textContent ?? "";
    onChange([...next.map(word), ...(n ? [`${word("people")}: ${n}`] : [])].join(", "));
  }
  const step = "grid h-10 w-10 place-items-center rounded-xl border border-orange-200 bg-white text-xl font-bold disabled:opacity-40";
  return (
    <div ref={root} role="group" aria-label="Or tap what is wrong" className="space-y-2">
      <p className="text-sm font-bold">Or tap what is wrong</p>
      <div className="grid grid-cols-3 gap-2">
        {SIGNS.map(([label, path], i) => (
          <button key={label} type="button" aria-pressed={on.includes(i)} onClick={() => set(on.includes(i) ? on.filter((x) => x !== i) : [...on, i], people)}
            className={`flex flex-col items-center gap-1 rounded-2xl border p-3 text-center text-xs font-bold transition active:scale-95 ${on.includes(i) ? "border-brand bg-brand text-white" : "border-orange-200 bg-white text-gray-700 hover:bg-orange-50"}`}>
            <svg aria-hidden viewBox="0 0 24 24" className="h-9 w-9" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d={path} /></svg>
            <span data-word={i}>{label}</span>
          </button>
        ))}
      </div>
      <div className="flex items-center gap-3 text-sm font-bold">
        <span data-word="people">How many people</span>
        <button type="button" aria-label="One less" disabled={!people} onClick={() => set(on, people - 1)} className={`${step} ms-auto`}>−</button>
        <output className="w-6 text-center text-lg tabular-nums">{people || "?"}</output>
        <button type="button" aria-label="One more" disabled={people >= 99} onClick={() => set(on, people + 1)} className={step}>+</button>
      </div>
    </div>
  );
}

type Track = { id: number; status: string; waiting: string | null; message: string; summary: string | null; area: string | null };
const STEPS = ["Received", "Checked", "Help coming", "Delivered"];
const STEP: Record<string, number> = { draft: 0, new: 0, flagged: 0, verified: 1, assigned: 2, delivered: 3 };

/** The person's own view of their request, reached by a private code kept in this browser. */
export function Tracker({ code }: { code: string }) {
  const { data: t, reload } = useApi<Track>(`/api/track/${code}`);
  const [err, setErr] = useState("");
  if (!t) return null;
  async function addLocation(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    try {
      await api(`/api/track/${code}/location`, { method: "POST", body: new FormData(e.currentTarget) });
      setErr("");
      reload();
    } catch (x) {
      setErr((x as Error).message);
    }
  }
  const at = STEP[t.status] ?? 0;
  return (
    <div className="rounded-2xl bg-orange-50 p-4">
      {t.summary && <p className="text-sm font-semibold">{t.summary}</p>}
      <p className="text-xs text-gray-500">Request #{t.id}{t.area && ` · ${t.area}`}</p>
      <ol className="mt-3 flex items-start" aria-label="Progress">
        {STEPS.map((label, i) => {
          const done = t.status !== "rejected" && i <= at;
          return (
            <li key={label} className="flex flex-1 flex-col items-center gap-1 text-center">
              <div className="flex w-full items-center">
                <span className={`h-1 flex-1 rounded ${i === 0 ? "invisible" : done ? "bg-emerald-400" : "bg-orange-200"}`} />
                <span aria-hidden className={`grid h-8 w-8 place-items-center rounded-full text-sm font-semibold ${done ? "bg-emerald-700 text-white" : "border border-orange-300 text-gray-500"}`}>{i + 1}</span>
                <span className={`h-1 flex-1 rounded ${i === STEPS.length - 1 ? "invisible" : i < at ? "bg-emerald-400" : "bg-orange-200"}`} />
              </div>
              <span className={`text-[11px] font-semibold ${done ? "text-gray-800" : "text-gray-400"}`}>{label}</span>
            </li>
          );
        })}
      </ol>
      <p role="status" dir="auto" className={`mt-3 whitespace-pre-line rounded-xl px-3 py-2 text-sm font-semibold ${t.waiting ? "bg-amber-100 text-amber-900" : "bg-white text-gray-800"}`}>{t.message}</p>
      {t.waiting === "location" && (
        <form onSubmit={addLocation} className="mt-2 space-y-2">
          <Where />
          <button className="btn w-full">Send my location</button>
        </form>
      )}
      {err && <p className="mt-1 text-xs text-red-700">{err}</p>}
    </div>
  );
}

export function NeedCard({ n }: { n: Need }) {
  const s = STATUS[n.status] ?? STATUS.new;
  const cat = CATEGORY[n.category ?? "other"] ?? CATEGORY.other;
  const hazard = HAZARD[n.hazard ?? n.verification?.hazard ?? ""];
  return (
    <article className="card flex gap-4">
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`chip ${s.soft}`}><span aria-hidden className="h-1.5 w-1.5 rounded-full" style={{ background: s.color }} /> {s.label}</span>
          <span className="chip bg-orange-50 text-gray-700">{cat.label}</span>
          {hazard && <span className="chip border border-gray-200 bg-white text-gray-700"><span aria-hidden className="h-1.5 w-1.5 rounded-full" style={{ background: hazard.color }} /> {hazard.label}</span>}
          {n.urgency >= 4 && <span className="chip bg-rose-50 text-rose-700">Urgent</span>}
          {(n.hard_to_reach || n.verification?.hard_to_reach) && <span className="chip bg-violet-50 text-violet-800">Hard to reach</span>}
          {(n.demo || n.scenario) && <span className="chip bg-gray-100 text-gray-500">Demo data</span>}
          <span className="ms-auto text-xs text-gray-400">#{n.id}</span>
        </div>
        <p className="mt-2 text-[17px] leading-snug font-bold">{n.summary_en}</p>
        <p className="mt-1 text-sm text-gray-500">{n.district} · {n.people_count} {n.people_count === 1 ? "person" : "people"} · {ago(n.created_at)}</p>
        {!!n.checks?.length && (
          <p className="mt-2 flex flex-wrap gap-1.5">
            {n.checks.map((c) => (
              <span key={c.name} className={`chip !font-semibold ${c.pass ? "bg-emerald-50 text-emerald-800" : "bg-gray-100 text-gray-600"}`}>
                {c.pass ? "✓" : "–"} {c.name.replaceAll("_", " ")}
              </span>
            ))}
          </p>
        )}
        {n.org_name && (
          <p className="mt-3 rounded-2xl bg-sky-50 px-3 py-2 text-sm">
            <b>{n.org_name}</b> {n.status === "delivered" ? "delivered this." : "is on the way."}
          </p>
        )}
        {!n.org_name && n.alerted > 0 && (
          <p className="mt-3 rounded-2xl bg-orange-50 px-3 py-2 text-sm">{n.alerted === 1 ? "One team was alerted." : `${n.alerted} teams alerted at the same time. The first to accept will go.`}</p>
        )}
        {n.status === "verified" && !n.alerted && (
          <p className="mt-3 rounded-2xl bg-rose-50 px-3 py-2 text-sm text-rose-900">No team nearby can take this yet. The authorities can see it.</p>
        )}
        {n.proof_id && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={`${API}/api/media/${n.proof_id}`} alt="Proof of delivery" className="mt-3 max-h-56 rounded-2xl border border-orange-100" />
        )}
      </div>
    </article>
  );
}

export function Empty({ title, sub }: { title: string; sub: string }) {
  return (
    <div className="rounded-3xl bg-orange-50 py-8 text-center">
      <p className="font-display text-lg font-bold">{title}</p>
      <p className="text-sm text-gray-500">{sub}</p>
    </div>
  );
}
