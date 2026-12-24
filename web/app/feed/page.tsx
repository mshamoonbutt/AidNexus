"use client";
import { useState } from "react";
import { CATEGORY, Need, useApi } from "../lib";
import { Empty, NeedCard, PageHead } from "../parts";

const SHOW = [["open", "Open"], ["delivered", "Delivered"], ["all", "All"]];

export default function Feed() {
  const { data: needs, error, reload } = useApi<Need[]>("/api/public/needs");
  const [cat, setCat] = useState("all");
  const [show, setShow] = useState("all");
  const list = (needs ?? []).filter((n) => (cat === "all" || n.category === cat)
    && (show === "all" || (show === "delivered") === (n.status === "delivered")));
  const delivered = needs?.filter((n) => n.status === "delivered").length ?? 0;
  const pill = (on: boolean) => `shrink-0 rounded-full px-3.5 py-1.5 text-sm font-bold transition ${on ? "bg-brand text-white" : "bg-white text-gray-700 hover:bg-orange-100"}`;
  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-6">
      <PageHead title="Verified requests" sub="Every request here has been checked. Only the area is shown, never personal details.">
        {!!needs?.length && <span className="chip bg-emerald-100 text-emerald-900">{delivered} delivered · {needs.length - delivered} open</span>}
      </PageHead>
      <div className="mb-2 flex gap-1.5 overflow-x-auto pb-1" role="group" aria-label="Filter by kind">
        <button onClick={() => setCat("all")} aria-pressed={cat === "all"} className={pill(cat === "all")}>All kinds</button>
        {Object.entries(CATEGORY).map(([k, c]) => (
          <button key={k} onClick={() => setCat(k)} aria-pressed={cat === k} className={pill(cat === k)}><span aria-hidden>{c.emoji}</span> {c.label}</button>
        ))}
      </div>
      <div className="mb-4 flex gap-1.5" role="group" aria-label="Filter by progress">
        {SHOW.map(([k, label]) => <button key={k} onClick={() => setShow(k)} aria-pressed={show === k} className={pill(show === k)}>{label}</button>)}
      </div>
      <div className="space-y-3">
        {error && <p className="card !border-red-200 text-sm text-red-800">We can&apos;t reach the server right now: {error}</p>}
        {needs && list.length === 0 && <Empty emoji="🌤️" title="Nothing here right now" sub="Verified requests appear here as they come in." />}
        {list.map((n) => <NeedCard key={n.id} n={n} reload={reload} />)}
      </div>
    </main>
  );
}
