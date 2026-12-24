"use client";
import { useRef, useState } from "react";
import { KIND, Org, api, useApi } from "../lib";
import { KeyGate } from "../parts";

type Mission = {
  id: number; status: string; reason: string; need_id: number; summary_en: string; category: string;
  urgency: number; people_count: number; lat: number; lng: number; district: string; brief: string | null;
};

const btn = "rounded-full border px-4 py-2 text-sm font-bold transition active:scale-95 disabled:opacity-50";

function MissionCard({ m, reload }: { m: Mission; reload: () => void }) {
  const [msg, setMsg] = useState("");
  const file = useRef<HTMLInputElement>(null);
  const open = m.status === "offered" || m.status === "accepted";
  async function act(action: string) {
    const body = new FormData();
    if (action === "done") {
      const f = file.current?.files?.[0];
      if (!f) return setMsg("Choose a proof photo first.");
      body.append("proof", f);
    }
    try {
      setMsg((await api(`/api/assignments/${m.id}/${action}`, { method: "POST", body })).message);
      reload();
    } catch (e) {
      setMsg((e as Error).message);
    }
  }
  return (
    <article className="card">
      <div className="flex flex-wrap items-center gap-2 text-xs text-gray-500">
        <span className={`chip capitalize ${open ? "bg-sky-100 text-sky-900" : "bg-gray-100 text-gray-700"}`}>{m.status}</span>
        <span className="capitalize">{m.category}</span>
        <span>{m.district} · {m.people_count} people · urgency {m.urgency}/5</span>
        <span className="ml-auto">need #{m.need_id}</span>
      </div>
      <p className="mt-2 text-[17px] leading-snug font-bold">{m.summary_en}</p>
      {m.brief && <p className="mt-2 rounded-2xl bg-violet-50 px-3 py-2 text-sm text-violet-950"><b>AI brief:</b> {m.brief}</p>}
      <p className="mt-1 text-xs text-gray-500">Why you: {m.reason}</p>
      {open && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <a href={`https://maps.google.com/?q=${m.lat},${m.lng}`} target="_blank" rel="noreferrer" className={btn + " border-orange-200 bg-white hover:bg-orange-50"}>📍 Open location</a>
          {m.status === "offered" && <button onClick={() => act("accept")} className={btn + " border-emerald-600 bg-emerald-600 text-white hover:bg-emerald-700"}>✓ Accept</button>}
          <button onClick={() => act("decline")} className={btn + " border-orange-200 bg-white hover:bg-orange-50"}>Decline</button>
          <label className="text-xs text-gray-600">
            📷 Proof photo <input ref={file} type="file" accept="image/*" className="text-sm file:mr-2 file:rounded-full file:border-0 file:bg-orange-100 file:px-3 file:py-1.5 file:font-semibold" />
          </label>
          <button onClick={() => act("done")} className={btn + " border-brand bg-brand text-white hover:bg-brand-dark"}>✅ Mark delivered</button>
        </div>
      )}
      {msg && <p role="status" className="mt-2 text-sm text-gray-700">{msg}</p>}
    </article>
  );
}

export default function Portal() {
  const { data: orgs, error } = useApi<Org[]>("/api/orgs", 5000);
  const [id, setId] = useState<number>();
  const list = (orgs ?? []).filter((o) => o.type !== "citizen").sort((a, b) => b.open - a.open);
  const org = list.find((o) => o.id === id) ?? list[0];
  const { data: missions, error: mErr, reload } = useApi<Mission[]>(org ? `/api/orgs/${org.id}/missions` : null);
  return (
    <main className="mx-auto w-full max-w-4xl space-y-4 px-4 py-6">
      <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Your missions</h1>
      <p className="text-gray-600">Accept a mission, deliver, and close it with a photo.</p>
      {error && <p className="rounded bg-red-50 p-3 text-sm text-red-800">Cannot reach the server: {error}</p>}
      {org && (
        <>
          <label className="block text-sm">
            Signed in as{" "}
            <select value={org.id} onChange={(e) => setId(Number(e.target.value))} className="field !w-auto">
              {list.map((o) => <option key={o.id} value={o.id}>{o.name} ({o.city})</option>)}
            </select>
            <span className="ml-2 text-xs text-gray-500">Demo sign-in: pick any organisation.</span>
          </label>
          <section className="grid gap-3 sm:grid-cols-3">
            {org.resources.map((r) => (
              <div key={r.id} className="card !p-4">
                <p className="text-xs text-gray-500">{KIND[r.kind] ?? r.kind}</p>
                <p className="text-lg font-semibold">{r.capacity - r.capacity_used} <span className="text-sm font-normal text-gray-500">free of {r.capacity}</span></p>
                <div className="mt-1 h-1.5 rounded bg-gray-100"><div className="h-1.5 rounded bg-blue-500" style={{ width: `${(100 * r.capacity_used) / r.capacity}%` }} /></div>
              </div>
            ))}
            <div className="card !p-4">
              <p className="text-xs text-gray-500">Track record</p>
              <p className="text-lg font-semibold">{org.delivered} <span className="text-sm font-normal text-gray-500">delivered · {org.declined} declined</span></p>
            </div>
          </section>
          <h2 className="text-xl font-extrabold">Missions</h2>
          <KeyGate error={mErr} />
          {missions?.length === 0 && <div className="card text-center"><p aria-hidden className="text-5xl">☕</p><p className="mt-2 font-bold">No missions yet</p><p className="text-sm text-gray-500">New ones appear here as soon as you are matched.</p></div>}
          {missions?.map((m) => <MissionCard key={m.id} m={m} reload={reload} />)}
        </>
      )}
    </main>
  );
}
