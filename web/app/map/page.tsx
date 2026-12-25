"use client";
import { useMemo, useState } from "react";
import { AREA, Area, CATEGORY, Need, Org, STATUS, ago, api, useApi } from "../lib";
import { PageHead, Where, useLive } from "../parts";
import WorldMap, { Known, Legend, Sources } from "../worldmap";

export default function PublicMap() {
  const { data: needs } = useApi<Need[]>("/api/public/needs", 5000);
  const { data: orgs } = useApi<Org[]>("/api/orgs", 15000);
  const { data: areas, reload: reloadAreas } = useApi<Area[]>("/api/areas", 10000);
  const loc = useLive(true);
  const [who, setWho] = useState("onsite");
  const [note, setNote] = useState("");
  async function mark(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    try {
      await api("/api/areas", { method: "POST", body: new FormData(form) });
      setNote("Marked. Staff will see it and can send a team to check.");
      form.reset();
      reloadAreas();
    } catch (err) {
      setNote((err as Error).message);
    }
  }
  const [known, setKnown] = useState<Known>();
  const live = known?.live ?? [];
  const [view, setView] = useState<[number, number, number]>();
  const [sel, setSel] = useState<number>();
  // the public map only ever gets coordinates rounded to about 11 km
  const pins = useMemo(() => (needs ?? []).map((n) => ({ ...n, lat: n.area_lat ?? undefined, lng: n.area_lng ?? undefined })), [needs]);
  const need = needs?.find((n) => n.id === sel);
  const open = (needs ?? []).filter((n) => n.status !== "delivered");
  return (
    <main className="mx-auto w-full max-w-7xl px-4 py-6">
      <PageHead title="Live map" sub="Verified requests, helpers and live disaster alerts. Request positions are approximate to protect people." />
      <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
        <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-2 text-sm">
          {loc.on
            ? <p role="status" className="font-semibold text-blue-700">{loc.pos ? <>Live location on <span className="font-normal">(within {loc.pos.acc} m)</span></> : "Finding you…"}</p>
            : <button onClick={() => loc.setOn(true)} className="btn-soft">Use my location</button>}
          {loc.pos && <button onClick={() => setView([loc.pos!.lat, loc.pos!.lng, 12])} className="btn-soft !py-1">Go to me</button>}
          {!loc.on && loc.msg && <p className="text-xs text-amber-700">{loc.msg}</p>}
        </div>
        <WorldMap me={loc.pos} needs={pins} orgs={orgs} areas={areas} approx view={view} onKnown={setKnown} onSelect={setSel} className="h-[55vh] lg:h-[72vh]" />
        <p className="text-xs text-gray-600"><span>Live alerts from GDACS. Crisis areas from UN, government and news reports.</span> <a href="#sources" className="font-semibold text-brand-dark underline">See every source</a></p>
        </div>
        <aside className="space-y-3">
          {need && (
            <section className="card !p-4">
              <div className="flex items-center justify-between">
                <span className={`chip ${STATUS[need.status]?.soft}`}>{STATUS[need.status]?.label}</span>
                <button onClick={() => setSel(undefined)} className="text-xs text-gray-500 underline">Close</button>
              </div>
              <p className="mt-2 font-bold">{need.summary_en}</p>
              <p className="text-sm text-gray-500">{CATEGORY[need.category ?? "other"]?.label} · {need.district} · {ago(need.created_at)}</p>
              {need.org_name && <p className="mt-2 text-sm"><b>{need.org_name}</b></p>}
            </section>
          )}
          <form onSubmit={mark} className="card space-y-2 !border-violet-200 !p-4">
            <h2 className="text-sm font-extrabold">Mark an affected area</h2>
            <p className="text-xs text-gray-600">Know a place that is cut off, where people cannot call for help? Mark it, even if you are far away.</p>
            <select name="kind" aria-label="What is wrong there" className="field">
              {Object.entries(AREA).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
            </select>
            <select name="reporter" value={who} onChange={(e) => setWho(e.target.value)} aria-label="How do you know" className="field">
              <option value="onsite">I am there or passed through</option>
              <option value="relative">My family or friends are there</option>
              <option value="organisation">I am with a relief team</option>
            </select>
            {/* someone far away is not standing in the area they are marking */}
            <Where key={String(who === "relative")} shared={who === "relative" ? undefined : loc} />
            <input name="note" maxLength={300} placeholder="Anything useful (optional)" aria-label="Note" className="field" />
            <button className="btn w-full">Mark this area</button>
            {note && <p role="status" className="text-xs font-semibold text-gray-700">{note}</p>}
          </form>
          <section className="card !p-4">
            <h2 className="text-sm font-extrabold">Areas marked by people</h2>
            {!areas?.length && <p className="mt-1 text-xs text-gray-500">None yet.</p>}
            <ul className="mt-1 space-y-1.5 text-sm">
              {areas?.slice(0, 6).map((a) => (
                <li key={a.id}>
                  <button onClick={() => setView([a.lat, a.lng, 8])} className="text-left hover:underline">{a.place}</button>
                  <span className="block text-xs text-gray-500">{AREA[a.kind]} · {a.confirmed ? "confirmed" : "not confirmed"} · {ago(a.created_at)}{a.demo && " · demo data"}</span>
                </li>
              ))}
            </ul>
          </section>
          <section className="card !p-4">
            <h2 className="text-sm font-extrabold">Open requests</h2>
            {open.length === 0 && <p className="mt-1 text-xs text-gray-500">None right now.</p>}
            <ul className="mt-1 space-y-1.5 text-sm">
              {open.slice(0, 8).map((n) => (
                <li key={n.id}>
                  <button onClick={() => { setSel(n.id); if (n.area_lat != null && n.area_lng != null) setView([n.area_lat, n.area_lng, 8]); }} className="text-left hover:underline">
                    {CATEGORY[n.category ?? "other"]?.label} · {n.district}
                  </button>
                </li>
              ))}
            </ul>
          </section>
          <section className="card !p-4">
            <h2 className="text-sm font-extrabold">Live disaster alerts</h2>
            {known && live.length === 0 && <p className="mt-1 text-xs text-gray-500">{known.checked ? "No orange or red alerts in the last 30 days." : "We could not reach GDACS, so live alerts are missing right now."}</p>}
            <ul className="mt-1 space-y-1 text-sm">
              {live.map((e) => (
                <li key={e.name + e.lat}>
                  <button onClick={() => setView([e.lat, e.lng, 6])} className="text-left hover:underline">
                    <span className="mr-1.5 inline-block h-2.5 w-2.5 rounded-full" style={{ background: e.alert === "Red" ? "#b91c1c" : "#ea580c" }} />{e.name}
                  </button>
                  <span className="block pl-4 text-xs text-gray-500">{e.from} {e.url && <a data-keep href={e.url} target="_blank" rel="noreferrer" className="underline">GDACS report</a>}</span>
                </li>
              ))}
            </ul>
            <p className="mt-1 text-[11px] text-gray-500">Source: GDACS{known?.checked ? `, checked ${ago(known.checked)}` : ""}.</p>
          </section>
          <section className="card !p-4"><h2 className="mb-1 text-sm font-extrabold">Legend</h2><Legend /></section>
          <Sources known={known} onView={setView} />
        </aside>
      </div>
    </main>
  );
}
