"use client";
import { useState } from "react";
import { CATEGORY, HAZARD, Need, countries, useApi } from "../lib";
import { Empty, NeedCard, PageHead } from "../parts";

const NONE = { country: "", hazard: "", cat: "", show: "", text: "" };

export default function Feed() {
  const { data: needs, error } = useApi<Need[]>("/api/public/needs");
  const [f, setF] = useState(NONE);
  const all = needs ?? [];
  const words = f.text.toLowerCase().split(/\s+/).filter(Boolean);
  const list = all.filter((n) => (!f.country || n.country === f.country) && (!f.hazard || n.hazard === f.hazard)
    && (!f.cat || n.category === f.cat) && (!f.show || (f.show === "delivered") === (n.status === "delivered"))
    && words.every((w) => `${n.summary_en} ${n.district} ${n.org_name ?? ""} #${n.id}`.toLowerCase().includes(w)));
  const delivered = list.filter((n) => n.status === "delivered").length;
  const filtered = Object.values(f).some(Boolean);
  const pick = (k: keyof typeof NONE, label: string, every: string, options: (readonly [string, string])[]) => (
    <label className="text-xs font-semibold text-gray-600">{label}
      <select value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} className={`field mt-1 font-normal text-gray-900 ${f[k] ? "!border-brand" : ""}`}>
        <option value="">{every}</option>
        {options.map(([v, name]) => <option key={v} value={v}>{name}</option>)}
      </select>
    </label>
  );
  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-6">
      <PageHead title="Verified requests" sub="Every request here has been checked. Only the area is shown, never personal details.">
        {!!needs?.length && <span role="status" className="chip bg-emerald-100 text-emerald-900">{delivered} delivered · {list.length - delivered} open</span>}
      </PageHead>
      <section className="card mb-4 !p-4" aria-label="Filters">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {pick("country", "Country", "All countries", countries(all).map(([c, name, n]) => [c, `${name} (${n})`] as const))}
          {pick("hazard", "Disaster", "All disasters", Object.entries(HAZARD).filter(([h]) => all.some((n) => n.hazard === h)).map(([h, x]) => [h, x.label] as const))}
          {pick("cat", "Need", "All kinds", Object.entries(CATEGORY).map(([c, x]) => [c, x.label] as const))}
          {pick("show", "Progress", "Open and delivered", [["open", "Open"], ["delivered", "Delivered"]])}
        </div>
        <div className="mt-3 flex gap-2">
          <input type="search" value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} placeholder="Search a town, a team or a word" aria-label="Search requests" className="field" />
          {filtered && <button onClick={() => setF(NONE)} className="btn-soft shrink-0">Clear</button>}
        </div>
      </section>
      <div className="space-y-3">
        {error && <p className="card !border-red-200 text-sm text-red-800">We can&apos;t reach the server right now: {error}</p>}
        {needs && list.length === 0 && (filtered
          ? <Empty title="No request matches these filters" sub="Try another country or clear the filters." />
          : <Empty title="Nothing here right now" sub="Verified requests appear here as they come in." />)}
        {list.map((n) => <NeedCard key={n.id} n={n} />)}
      </div>
    </main>
  );
}
