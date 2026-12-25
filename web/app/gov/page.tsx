"use client";
import { useState } from "react";
import { AREA, Area, KIND, Need, Org, STATUS, ago, api, countries, useApi } from "../lib";
import { KeyGate, PageHead } from "../parts";
import WorldMap, { Known, Legend, Sources, RISK, RiverPoint } from "../worldmap";

type Risk = { date: string; replay: boolean; points: (RiverPoint & { districts: string[] })[]; preposition: { point: string; kind: string; org: string; free: number; km: number }[] };
type Side = { served: number; unserved: number; duplicate_trips: number; urgent_unserved: number };
type Scenario = { needs: number; orgs: number; deliveries_per_org: number; uncoordinated: Side; coordinated: Side };
type Quiet = { name: string; lat: number; lng: number; why: string; country: string | null };
type Point = { lat?: number | null; lng?: number | null };

/** Centre and zoom that show all these places. */
function around(points: Point[]): [number, number, number] | undefined {
  const at = points.filter((p): p is { lat: number; lng: number } => p.lat != null && p.lng != null);
  if (!at.length) return undefined;
  const lat = at.map((p) => p.lat), lng = at.map((p) => p.lng);
  const [s, n, w, e] = [Math.min(...lat), Math.max(...lat), Math.min(...lng), Math.max(...lng)];
  return [(s + n) / 2, (w + e) / 2, Math.min(9, Math.floor(Math.log2(600 / Math.max(e - w, (n - s) * 1.6, 1))))];
}
const panel = "card !p-4";

export default function Government() {
  const { data: needs, error } = useApi<Need[]>("/api/needs");
  const { data: allOrgs } = useApi<Org[]>("/api/orgs", 5000);
  const [country, setCountry] = useState("");
  const [on, setOn] = useState("");
  const { data: risk, error: riskErr } = useApi<Risk>(`/api/risk?country=${country.toUpperCase()}${on ? `&on=${on}` : ""}`, 0);
  const [view, setView] = useState<[number, number, number]>();
  const { data: allAreas, reload: reloadAreas } = useApi<Area[]>("/api/areas", 10000);
  const { data: allQuiet } = useApi<Quiet[]>("/api/silent", 15000);
  const confirm = (a: Area) => {
    const body = new FormData();
    body.append("confirmed", String(!a.confirmed));
    api(`/api/areas/${a.id}/confirm`, { method: "POST", body }).then(reloadAreas);
  };
  const [known, setKnown] = useState<Known>();
  const [scenario, setScenario] = useState<Scenario>();
  const [brief, setBrief] = useState<{ headline: string; priorities: string[] } | "loading" | string>();
  if (error) return <main className="mx-auto w-full max-w-7xl px-4 py-10"><KeyGate error={error} /></main>;

  // one choice of country drives everything on this page
  const here = <T extends { country?: string | null }>(list?: T[]) => list?.filter((x) => !country || x.country === country);
  const all = here(needs) ?? [], orgs = here(allOrgs), areas = here(allAreas), quiet = here(allQuiet);
  const choose = (c: string) => {
    setCountry(c);
    setBrief(undefined);
    const inside = (list?: (Point & { country?: string | null })[]) => (list ?? []).filter((x) => x.country === c);
    setView(c ? around([...inside(needs), ...inside(allOrgs), ...inside(allAreas), ...inside(allQuiet)]) : [28, 75, 2]);
  };
  const waiting = all.filter((n) => n.status === "verified");
  const stats: [string, number, string][] = [
    ["Waiting for a helper", waiting.length, STATUS.verified.color],
    ["Help on the way", all.filter((n) => n.status === "assigned").length, STATUS.assigned.color],
    ["Being checked", all.filter((n) => ["new", "flagged"].includes(n.status)).length, STATUS.flagged.color],
    ["Delivered", all.filter((n) => n.status === "delivered").length, STATUS.delivered.color],
  ];
  return (
    <main className="mx-auto w-full max-w-7xl px-4 py-6">
      <PageHead title="Command view" sub="For disaster authorities: where help is still missing, what the rivers will do this week, and where to move supplies.">
        <label className="text-xs font-semibold text-gray-600">Country
          <select value={country} onChange={(e) => choose(e.target.value)} className="field mt-1 font-normal text-gray-900">
            <option value="">All countries</option>
            {countries([...(needs ?? []), ...(allOrgs ?? []), ...(allQuiet ?? [])]).map(([c, name]) => <option key={c} value={c}>{name}</option>)}
          </select>
        </label>
      </PageHead>
      <section className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        {stats.map(([label, v, c]) => (
          <div key={label} className={panel + " text-center"}>
            <p className="text-3xl font-extrabold" style={{ color: c }}>{v}</p>
            <p className="text-xs text-gray-500">{label}</p>
          </div>
        ))}
      </section>
      <div className="grid gap-4 lg:grid-cols-[1fr_24rem]">
        <div className="space-y-4">
          <WorldMap needs={all} orgs={orgs} areas={areas} risk={risk?.points} view={view} onKnown={setKnown} className="h-[50vh] lg:h-[60vh]" />
          <section className={panel}><Legend river /></section>
          <Sources known={known} onView={setView} />
          <section className={panel}>
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-extrabold">Coordination scenario</h2>
              <span className="chip bg-amber-100 !text-[10px] text-amber-900">SIMULATION</span>
            </div>
            <button onClick={() => api("/api/scenario").then(setScenario)} className="btn-soft mt-2 !py-1.5 !text-xs">Run</button>
            {scenario && (
              <>
                <table className="mt-2 w-full text-sm">
                  <thead><tr className="text-start text-xs text-gray-500"><th /><th>Each org alone</th><th>Coordinated</th></tr></thead>
                  <tbody>
                    {([["Needs served", "served"], ["Unserved", "unserved"], ["Urgent left unserved", "urgent_unserved"], ["Wasted duplicate trips", "duplicate_trips"]] as const).map(([label, k]) => (
                      <tr key={k}><td className="py-0.5">{label}</td><td>{scenario.uncoordinated[k]}</td><td className="font-bold text-emerald-700">{scenario.coordinated[k]}</td></tr>
                    ))}
                  </tbody>
                </table>
                <p className="mt-1 text-[11px] text-gray-500">Seeded, not real: {scenario.needs} needs, {scenario.orgs} organisations, {scenario.deliveries_per_org} deliveries each.</p>
              </>
            )}
          </section>
        </div>
        <aside className="space-y-3">
          <section className={panel + " !border-violet-200"}>
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-extrabold">AI situation summary</h2>
              <button onClick={() => { setBrief("loading"); api(`/api/brief?country=${country}`).then(setBrief).catch((e) => setBrief(String(e.message))); }}
                disabled={brief === "loading"} className="btn-soft !py-1 !text-xs">{brief === "loading" ? "Reading…" : brief ? "Refresh" : "Summarise"}</button>
            </div>
            {typeof brief === "string" && brief !== "loading" && <p className="mt-1 text-xs text-amber-700">{brief}</p>}
            {typeof brief === "object" && (
              <>
                <p className="mt-1 text-sm">{brief.headline}</p>
                <ul className="mt-1 list-disc space-y-1 ps-4 text-xs">{brief.priorities.map((p) => <li key={p}>{p}</li>)}</ul>
              </>
            )}
            <p className="mt-1 text-[11px] text-gray-500">Written by AI from the open requests. It informs; staff decide.</p>
          </section>
          <section className={panel + " !border-violet-200"}>
            <h2 className="text-sm font-extrabold">Silent areas</h2>
            <p className="text-xs text-gray-500">A crisis is known or reported here, but nobody has asked for help. They may have no signal. Send a team to look.</p>
            {quiet?.length === 0 && <p className="mt-1 text-xs text-gray-500">None right now.</p>}
            <ul className="mt-2 space-y-1.5 text-sm">
              {quiet?.map((q) => (
                <li key={q.name + q.lat}><button onClick={() => setView([q.lat, q.lng, 8])} className="text-start hover:underline"><b>{q.name}</b></button><span className="block text-xs text-gray-600">{q.why}</span></li>
              ))}
            </ul>
          </section>
          <section className={panel}>
            <h2 className="text-sm font-extrabold">Areas marked by people</h2>
            {!areas?.length && <p className="mt-1 text-xs text-gray-500">None yet.</p>}
            <ul className="mt-2 space-y-2 text-sm">
              {areas?.map((a) => (
                <li key={a.id}>
                  <button onClick={() => setView([a.lat, a.lng, 9])} className="text-start hover:underline"><b>{a.place}</b>: {AREA[a.kind]?.toLowerCase()}</button>
                  {a.note && <span className="block text-xs text-gray-600">“{a.note}”</span>}
                  <span className="block text-xs text-gray-500">{a.reporter} · {a.reports} {a.reports > 1 ? "marks" : "mark"} nearby · {ago(a.created_at)}{a.demo && " · demo data"}</span>
                  <button onClick={() => confirm(a)} className={`mt-1 ${a.confirmed ? "btn-soft" : "btn !bg-violet-700"} !px-3 !py-1 !text-xs`}>{a.confirmed ? "Confirmed ✓ (undo)" : "Confirm"}</button>
                </li>
              ))}
            </ul>
          </section>
          <section className={panel}>
            <h2 className="text-sm font-extrabold">Still waiting for a helper</h2>
            {waiting.length === 0 && <p className="mt-1 text-xs text-gray-500">None right now.</p>}
            <ul className="mt-1 space-y-1.5 text-sm">
              {waiting.map((n) => (
                <li key={n.id}><button onClick={() => n.lat != null && n.lng != null && setView([n.lat, n.lng, 10])} className="text-start hover:underline">#{n.id} {n.district}: {n.summary_en} <span className="text-xs text-gray-500">({ago(n.created_at)})</span></button><span className={`block text-xs ${n.alerted ? "text-gray-500" : "font-semibold text-red-700"}`}>{n.alerted ? `${n.alerted} alerted, nobody has accepted yet` : "No team can reach this. It needs you."}</span></li>
              ))}
            </ul>
          </section>
          <section className={panel}>
            <h2 className="text-sm font-extrabold">River forecast</h2>
            <div className="mt-2 flex flex-wrap gap-2 text-sm">
              <input type="date" value={on} onChange={(e) => setOn(e.target.value)} aria-label="Replay date" className="field !w-auto !py-1.5" />
              {on && <button onClick={() => setOn("")} className="text-xs text-gray-500 underline">Live</button>}
            </div>
            <p className="mt-1 text-xs text-gray-500">{risk ? (risk.replay ? `REPLAY of ${risk.date}: real historical river data.` : `Live forecast for the week from ${risk.date}.`) : riskErr ?? "Loading…"} High = above every day of the past year. Source: Open-Meteo Flood API (model output, not gauges).</p>
            {risk?.points.length === 0 && <p className="mt-1 text-xs text-gray-500">We have no river points in this country yet.</p>}
            <ul className="mt-2 space-y-0.5 text-xs">
              {risk?.points.map((p) => (
                <li key={p.name}><span className="me-1 inline-block h-2.5 w-2.5 rounded-full" style={{ background: RISK[p.level] }} />{p.name}: <b>{p.level}</b> ({p.peak_m3s.toLocaleString()} m³/s, year max {p.year_max_m3s.toLocaleString()})</li>
              ))}
            </ul>
            {!!risk?.preposition.length && (
              <>
                <h3 className="mt-3 text-xs font-bold text-gray-500">Suggested pre-positioning</h3>
                <ul className="mt-1 space-y-0.5 text-xs">
                  {risk.preposition.map((s, i) => <li key={i}>{s.point}: {s.free} {KIND[s.kind]?.toLowerCase()} from {s.org} ({s.km} km)</li>)}
                </ul>
              </>
            )}
          </section>
        </aside>
      </div>
    </main>
  );
}
