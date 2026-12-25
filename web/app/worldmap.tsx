"use client";
import "leaflet/dist/leaflet.css";
import type * as Leaflet from "leaflet";
import { useEffect, useRef, useState } from "react";
import { AREA, Area, HAZARD, KIND, Need, Org, STATUS, api } from "./lib";

export type Live = { name: string; type: string; alert: string; lat: number; lng: number; radius_km: number; from?: string; url?: string | null };
export type Zone = { name: string; type: string; when: string; ongoing: boolean; source: string; url: string; lat: number; lng: number };
export type Known = { zones: Zone[]; live: Live[]; checked: number | null };
export type RiverPoint = { name: string; lat: number; lng: number; level: string; peak_m3s: number; year_max_m3s: number };
export const RISK: Record<string, string> = { high: "#dc2626", watch: "#f59e0b", none: "#94a3b8" };
const WORLD: [number, number, number] = [28, 75, 2];

/** One map for every page. `approx` draws needs as soft area circles (public, rounded coordinates). */
export default function WorldMap({ needs, orgs, areas, risk, view, me, approx, onSelect, onKnown, className = "" }: {
  needs?: Need[]; orgs?: Org[]; areas?: Area[]; risk?: RiverPoint[]; view?: [number, number, number]; me?: { lat: number; lng: number; acc: number }; approx?: boolean;
  onSelect?: (id: number) => void; onKnown?: (known: Known) => void; className?: string;
}) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<{ L: typeof Leaflet; map: Leaflet.Map; layers: Record<string, Leaflet.LayerGroup> }>(null);
  const [ready, setReady] = useState(false);
  const select = useRef(onSelect);
  select.current = onSelect;
  const follow = useRef(true); // keep the person in view until they move the map themselves
  const known = useRef(onKnown);
  known.current = onKnown;

  useEffect(() => {
    let dead = false;
    let timer: ReturnType<typeof setInterval>;
    import("leaflet").then(async (mod) => {
      const L = mod.default ?? mod;
      if (dead || !el.current) return;
      const m = L.map(el.current, { worldCopyJump: true }).setView([WORLD[0], WORLD[1]], WORLD[2]);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "© OpenStreetMap contributors" }).addTo(m);
      m.on("dragstart", () => { follow.current = false; });
      const layers = Object.fromEntries(["zones", "areas", "orgs", "risk", "needs", "me"].map((k) => [k, L.layerGroup().addTo(m)]));
      map.current = { L, map: m, layers };
      setReady(true);
      const load = async () => {
      const zones = await api("/api/zones").catch(() => null);
      if (!zones || dead) return;
      layers.zones.clearLayers();
      L.geoJSON(zones.declared, {
        style: (f) => ({ color: HAZARD[f?.properties.type]?.color ?? "#0ea5e9", weight: 1, fillOpacity: 0.12 }),
        onEachFeature: (f, layer) => layer.bindTooltip(`${f.properties.name}: ${f.properties.type}, ${f.properties.when}. Source: ${f.properties.source}. Outline approximate.`),
      }).addTo(layers.zones);
      for (const e of zones.live as Live[]) {
        L.circle([e.lat, e.lng], { radius: e.radius_km * 1000, color: e.alert === "Red" ? "#b91c1c" : "#ea580c", weight: 1, dashArray: "4", fillOpacity: 0.08 })
          .bindTooltip(`${e.name}: live ${e.alert.toLowerCase()} alert${e.from ? `, from ${e.from}` : ""}. Source: GDACS`).addTo(layers.zones);
      }
      const middle = (ring: number[][], i: number) => ring.reduce((sum, p) => sum + p[i], 0) / ring.length;
      known.current?.({
        zones: zones.declared.features.map((f: { properties: Zone; geometry: { coordinates: number[][][] } }) =>
          ({ ...f.properties, lat: middle(f.geometry.coordinates[0], 1), lng: middle(f.geometry.coordinates[0], 0) })),
        live: zones.live, checked: zones.live_checked,
      });
      };
      load();
      timer = setInterval(load, 300_000); // a control room keeps this page open all day
    });
    return () => { dead = true; clearInterval(timer); map.current?.map.remove(); map.current = null; };
  }, []);

  useEffect(() => {
    if (!view || !map.current) return;
    follow.current = view[0] === me?.lat && view[1] === me?.lng; // "Go to me" follows again, any other place does not
    map.current.map.setView([view[0], view[1]], view[2]);
  }, [view, ready]); // not on `me`: moving must not undo the person's own choice of view

  const seen = useRef(false);
  useEffect(() => {
    if (!map.current) return;
    const { L, map: m, layers } = map.current;
    layers.me.clearLayers();
    if (!me) { seen.current = false; follow.current = true; return; }
    L.circle([me.lat, me.lng], { radius: me.acc, color: "#2563eb", weight: 1, fillOpacity: 0.1, interactive: false }).addTo(layers.me);
    L.circleMarker([me.lat, me.lng], { radius: 8, color: "#fff", weight: 3, fillColor: "#2563eb", fillOpacity: 1 })
      .bindTooltip(`You are here (within ${me.acc} m)`).addTo(layers.me);
    if (follow.current) m.setView([me.lat, me.lng], seen.current ? m.getZoom() : 11);
    seen.current = true;
  }, [me, ready]);

  useEffect(() => {
    if (!map.current) return;
    const { L, layers } = map.current;
    layers.needs.clearLayers();
    // later ones are drawn on top: finished requests must never hide one that still needs help
    const order = ["rejected", "delivered", "assigned", "new", "flagged", "verified"];
    for (const n of [...(needs ?? [])].sort((a, b) => order.indexOf(a.status) - order.indexOf(b.status) || a.urgency - b.urgency)) {
      if (n.lat == null || n.lng == null) continue;
      const color = STATUS[n.status]?.color;
      const tip = `#${n.id} ${n.summary_en ?? "processing…"}`;
      const mark = approx
        // spread requests that share a rounded position so each stays visible
        ? L.circleMarker([n.lat + (((n.id * 37) % 9) - 4) * 0.012, n.lng + (((n.id * 53) % 9) - 4) * 0.012], { radius: 10, color, weight: 1, fillColor: color, fillOpacity: 0.4 }).bindTooltip(`${tip} (approximate area)`)
        : L.circleMarker([n.lat, n.lng], { radius: 6 + n.urgency, color: "#fff", weight: 2, fillColor: color, fillOpacity: 0.95 }).bindTooltip(tip);
      mark.on("click", () => select.current?.(n.id)).addTo(layers.needs);
    }
  }, [needs, approx, ready]);

  useEffect(() => {
    if (!map.current) return;
    const { L, layers } = map.current;
    layers.orgs.clearLayers();
    for (const o of orgs ?? []) {
      L.circleMarker([o.lat, o.lng], { radius: 4, color: "#111827", weight: 1, fillColor: o.type === "citizen" ? "#a855f7" : "#fff", fillOpacity: 1 })
        .bindTooltip(`${o.name}: ${o.resources.map((r) => `${r.capacity - r.capacity_used}/${r.capacity} ${KIND[r.kind]?.toLowerCase()}`).join(", ")}`).addTo(layers.orgs);
    }
  }, [orgs, ready]);

  useEffect(() => {
    if (!map.current) return;
    const { L, layers } = map.current;
    layers.areas.clearLayers();
    for (const a of areas ?? []) {
      L.circle([a.lat, a.lng], { radius: 15000, color: "#7c3aed", weight: a.confirmed ? 2 : 1, dashArray: a.confirmed ? undefined : "6 4", fillColor: "#7c3aed", fillOpacity: a.confirmed ? 0.18 : 0.08 })
        .bindTooltip(`${a.place}: ${AREA[a.kind]?.toLowerCase()} (${a.confirmed ? "confirmed by staff" : `marked by ${a.reports}, not confirmed`})`).addTo(layers.areas);
    }
  }, [areas, ready]);

  useEffect(() => {
    if (!map.current) return;
    const { L, layers } = map.current;
    layers.risk.clearLayers();
    for (const p of risk ?? []) {
      L.circle([p.lat, p.lng], { radius: p.level === "none" ? 8000 : 30000, color: RISK[p.level], weight: 1, fillOpacity: p.level === "none" ? 0.3 : 0.25 })
        .bindTooltip(`${p.name}: ${p.level} (peak ${p.peak_m3s.toLocaleString()} m³/s, past-year max ${p.year_max_m3s.toLocaleString()})`).addTo(layers.risk);
    }
  }, [risk, ready]);

  return <div ref={el} className={`z-0 overflow-hidden rounded-3xl border border-orange-100 ${className}`} aria-label="Map of requests, organisations and alerts" />;
}

/** Says where every layer comes from, with a link to check it. */
export function Sources({ known, onView }: { known?: Known; onView: (v: [number, number, number]) => void }) {
  const link = "font-semibold text-brand-dark underline";
  const list = (ongoing: boolean) => (
    <ul className="mt-1 space-y-1.5">
      {known?.zones.filter((z) => z.ongoing === ongoing).map((z) => (
        <li key={z.name}>
          <span className="me-1.5 inline-block h-2.5 w-2.5 rounded-sm" style={{ background: HAZARD[z.type]?.color }} />
          <button onClick={() => onView([z.lat, z.lng, 8])} className="text-start font-semibold hover:underline">{z.name}</button>
          <span className="block ps-4 text-gray-600"><span>{z.when}</span> · <a href={z.url} target="_blank" rel="noreferrer" className={link}>{z.source}</a></span>
        </li>
      ))}
    </ul>
  );
  return (
    <section className="card scroll-mt-32 !p-4 text-xs" id="sources">
      <h2 className="text-sm font-extrabold">Where this map data comes from</h2>
      <h3 className="mt-3 font-bold">Live disaster alerts</h3>
      <p className="text-gray-600"><a data-keep href="https://www.gdacs.org" target="_blank" rel="noreferrer" className={link}>GDACS</a> <span>United Nations and European Commission. Orange and red alerts of the last 30 days, refreshed every 15 minutes.</span></p>
      <h3 className="mt-3 font-bold">Ongoing crises</h3>
      {list(true)}
      <h3 className="mt-3 font-bold">Past disasters, used as demo examples</h3>
      {list(false)}
      <p className="mt-2 text-gray-600">The reports are real. The outlines are approximate and drawn by us, not official boundaries.</p>
      <h3 className="mt-3 font-bold">River forecast</h3>
      <p className="text-gray-600"><a data-keep href="https://open-meteo.com/en/docs/flood-api" target="_blank" rel="noreferrer" className={link}>Open-Meteo Flood API</a> <span>A computer model of river flow, not river gauges.</span></p>
      <h3 className="mt-3 font-bold">Areas marked by people</h3>
      <p className="text-gray-600">Reports from the public. Dashed until staff confirm them.</p>
    </section>
  );
}

export function Legend({ river }: { river?: boolean }) {
  return (
    <ul className="space-y-1 text-xs text-gray-600">
      <li><span className="me-1.5 inline-block h-2.5 w-2.5 rounded-full bg-blue-600 ring-2 ring-blue-200" />You are here</li>
      {["verified", "assigned", "delivered", "flagged"].map((k) => (
        <li key={k}><span className="me-1.5 inline-block h-2.5 w-2.5 rounded-full" style={{ background: STATUS[k].color }} />{STATUS[k].label}</li>
      ))}
      <li><span className="me-1.5 inline-block h-2.5 w-2.5 rounded-full border border-gray-900 bg-white" />Organisation <span className="mx-1.5 inline-block h-2.5 w-2.5 rounded-full bg-purple-500" />Citizen offer</li>
      <li className="pt-1 font-semibold">Reported crisis areas (approximate outline)</li>
      {["flood", "conflict", "wildfire", "earthquake", "storm"].map((k) => (
        <li key={k}><span className="me-1.5 inline-block h-2.5 w-3.5 rounded-sm" style={{ background: HAZARD[k].color, opacity: 0.45 }} />{HAZARD[k].label}</li>
      ))}
      <li><span className="me-1.5 inline-block h-2.5 w-2.5 rounded-full border border-dashed border-orange-600" />Live disaster alert (GDACS)</li>
      <li><span className="me-1.5 inline-block h-2.5 w-2.5 rounded-full border border-dashed border-violet-600 bg-violet-100" />Area marked by people (solid once staff confirm)</li>
      {river && <li><span className="me-1.5 inline-block h-2.5 w-2.5 rounded-full" style={{ background: RISK.high }} />River forecast: high <span className="mx-1.5 inline-block h-2.5 w-2.5 rounded-full" style={{ background: RISK.watch }} />watch</li>}
    </ul>
  );
}
