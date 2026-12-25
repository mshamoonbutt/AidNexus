"use client";
import { useEffect, useState } from "react";
import { API, CATEGORY, country, KIND, Need, Org, STATUS, ago, api, staffKey, useApi } from "../lib";
import { Empty, KeyGate, PageHead } from "../parts";

type Event = { id: number; at: number; actor: string; type: string; detail: string };

/** The photo sent with a request is staff only, so it is fetched with the key instead of a plain link. */
function Photo({ id, label }: { id: number; label: string }) {
  const [src, setSrc] = useState<string>();
  useEffect(() => {
    let url = "";
    let gone = false;
    fetch(`${API}/api/media/${id}`, { headers: { "X-Admin-Key": staffKey() } }).then((r) => (r.ok ? r.blob() : null))
      .then((b) => { if (b && !gone) setSrc((url = URL.createObjectURL(b))); }).catch(() => {});
    return () => { gone = true; URL.revokeObjectURL(url); };
  }, [id]);
  return (
    <figure>
      <figcaption className="text-xs font-bold text-gray-500">{label}</figcaption>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {src ? <img src={src} alt={label} className="mt-1 w-full rounded-2xl border border-orange-100" /> : <p className="mt-1 text-xs text-gray-500">Loading photo…</p>}
    </figure>
  );
}

function Detail({ n }: { n: Need }) {
  const { data: events } = useApi<Event[]>(`/api/needs/${n.id}/events`);
  return (
    <div className="mt-3 space-y-2 border-t border-orange-100 pt-3 text-sm">
      {n.original_text && <div className="rounded-2xl bg-gray-50 p-3 text-sm"><span className="block text-xs font-bold text-gray-500">What the person said ({n.language})</span><p data-keep dir="auto">{n.original_text}</p></div>}
      {(n.photo_id || n.proof_id) && (
        <div className="grid gap-3 sm:grid-cols-2">
          {n.photo_id && <Photo id={n.photo_id} label="Photo sent with the request" />}
          {n.proof_id && <Photo id={n.proof_id} label="Proof of delivery" />}
        </div>
      )}
      {n.verification && (
        <ul className="space-y-0.5 text-xs">
          {n.verification.checks.map((c) => (
            <li key={c.name} className={c.pass ? "text-emerald-700" : "text-red-700"}>{c.pass ? "✓" : "✗"} {c.name.replaceAll("_", " ")}: {c.detail}</li>
          ))}
        </ul>
      )}
      {n.reason && <p className="text-xs"><b>Why this organisation:</b> {n.reason}</p>}
      <div>
        <h4 className="text-xs font-bold text-gray-500">Audit trail</h4>
        <ol className="mt-1 space-y-0.5 text-xs text-gray-700">
          {events?.filter((e) => e.type !== "understood").map((e) => (
            <li key={e.id}>{new Date(e.at * 1000).toLocaleTimeString()} · {e.actor} · {e.type.replace("status:", "→ ")} {e.detail && `· ${e.detail}`}</li>
          ))}
        </ol>
      </div>
    </div>
  );
}

export default function Admin() {
  const { data: needs, error, reload } = useApi<Need[]>("/api/needs");
  const { data: orgs, reload: reloadOrgs } = useApi<Org[]>("/api/orgs", 5000);
  const [open, setOpen] = useState<number>();
  const [filter, setFilter] = useState("all");
  if (error) return <main className="mx-auto w-full max-w-7xl px-4 py-10"><KeyGate error={error} /></main>;

  const all = needs ?? [];
  const flagged = all.filter((n) => n.status === "flagged");
  const stuck = all.filter((n) => n.status === "new");
  const offers = (orgs ?? []).filter((o) => o.type === "citizen");
  const joining = (orgs ?? []).filter((o) => o.type !== "citizen" && !o.verified);
  const rows = filter === "all" ? all : all.filter((n) => n.status === filter);
  const post = (path: string, fields: Record<string, string>, method = "POST") => {
    const body = new FormData();
    for (const [k, v] of Object.entries(fields)) body.append(k, v);
    return api(path, { method, body }).then(() => { reload(); reloadOrgs(); }, reload);
  };
  return (
    <main className="mx-auto w-full max-w-7xl px-4 py-6">
      <PageHead title="Admin" sub="Decide the cases the system would not decide alone, check citizen offers, and audit any request." />
      <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
        <div className="space-y-6">
          <section>
            <h2 className="mb-2 text-xl font-extrabold">Needs a human decision <span className="chip bg-amber-100 text-amber-900">{flagged.length}</span></h2>
            {flagged.length === 0 && <Empty title="Nothing to review" sub="Doubtful requests appear here." />}
            <div className="space-y-3">
              {flagged.map((n) => (
                <article key={n.id} className="card !border-amber-200">
                  <div className="flex flex-wrap items-center gap-2 text-xs text-gray-500">
                    <span className="chip bg-amber-100 text-amber-900">{n.verification?.needs_review}</span>
                    <span>{CATEGORY[n.category ?? "other"]?.label} · {n.district} · {n.people_count} people · urgency {n.urgency}/5 · {ago(n.created_at)}</span>
                    <span className="ms-auto">#{n.id}</span>
                  </div>
                  <p className="mt-2 text-[17px] font-bold">{n.summary_en}</p>
                  {n.verification?.reviewer_note && <p className="mt-2 rounded-2xl bg-violet-50 px-3 py-2 text-sm text-violet-950"><b>AI note:</b> {n.verification.reviewer_note}</p>}
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button onClick={() => post(`/api/needs/${n.id}/review`, { approve: "true" })} className="btn !bg-emerald-600">✓ Approve</button>
                    <button onClick={() => post(`/api/needs/${n.id}/review`, { approve: "false" })} className="btn-soft">Reject</button>
                    <button onClick={() => setOpen(open === n.id ? undefined : n.id)} className="btn-soft">{open === n.id ? "Hide details" : "Details"}</button>
                  </div>
                  {open === n.id && <Detail n={n} />}
                </article>
              ))}
            </div>
          </section>
          <section>
            <div className="mb-2 flex flex-wrap items-center gap-2">
              <h2 className="text-xl font-extrabold">All requests</h2>
              <select value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filter by status" className="field !w-auto !py-1.5">
                <option value="all">Every status</option>
                {Object.entries(STATUS).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}
              </select>
            </div>
            <div className="space-y-2">
              {rows.map((n) => (
                <article key={n.id} className="card !p-4">
                  <button onClick={() => setOpen(open === n.id ? undefined : n.id)} className="flex w-full flex-wrap items-center gap-2 text-start" aria-expanded={open === n.id}>
                    <span className="text-xs text-gray-400">#{n.id}</span>
                    <span className={`chip ${STATUS[n.status]?.soft}`}>{STATUS[n.status]?.label}</span>
                    <span className="min-w-0 flex-1 basis-60 font-semibold">{n.summary_en ?? "Being processed…"}</span>
                    {n.scenario && <span className="chip bg-gray-100 text-gray-500">Demo</span>}
                    <span className="text-xs text-gray-500">{n.district} · {n.org_name ?? (n.alerted ? `${n.alerted} alerted` : "no helper yet")} · {ago(n.created_at)}</span>
                  </button>
                  {open === n.id && <Detail n={n} />}
                </article>
              ))}
              {rows.length === 0 && <p className="text-sm text-gray-500">No requests with this status.</p>}
            </div>
          </section>
        </div>
        <aside className="space-y-3">
          <section className="card !p-4">
            <h2 className="text-sm font-extrabold">Organisations asking to join</h2>
            <p className="text-xs text-gray-500">They get no alerts until you have checked who they are.</p>
            {joining.length === 0 && <p className="mt-1 text-xs text-gray-500">None right now.</p>}
            <ul className="mt-2 space-y-3 text-sm">
              {joining.map((o) => (
                <li key={o.id}>
                  <b data-keep>{o.name}</b> <span className="text-xs text-gray-500">{o.city} · {country(o.country)}</span>
                  {o.about && <p className="text-xs text-gray-600">{o.about}</p>}
                  <p className="text-xs text-gray-500">{o.resources.map((r) => `${r.capacity} ${KIND[r.kind]?.toLowerCase()}`).join(", ") || "Nothing in stock yet"}</p>
                  <button onClick={() => post(`/api/orgs/${o.id}`, { verified: "true" }, "PATCH")} className="btn mt-1 !bg-emerald-600 !px-3 !py-1 !text-xs">Mark as checked</button>
                </li>
              ))}
            </ul>
          </section>
          <section className="card !p-4">
            <h2 className="text-sm font-extrabold">Citizen offers to check</h2>
            {offers.length === 0 && <p className="mt-1 text-xs text-gray-500">No citizen offers yet.</p>}
            <ul className="mt-2 space-y-3 text-sm">
              {offers.map((o) => (
                <li key={o.id}>
                  <b>{o.name}</b>, {o.city}
                  <p className="text-xs text-gray-500">{o.resources.map((r) => `${r.capacity} ${KIND[r.kind]?.toLowerCase()}`).join(", ")}</p>
                  <button onClick={() => post(`/api/orgs/${o.id}`, { verified: String(!o.verified) }, "PATCH")} className={`mt-1 ${o.verified ? "btn-soft" : "btn !bg-emerald-600"} !px-3 !py-1 !text-xs`}>
                    {o.verified ? "Checked ✓ (undo)" : "Mark as checked"}
                  </button>
                </li>
              ))}
            </ul>
          </section>
          <section className="card !p-4">
            <h2 className="text-sm font-extrabold">Not understood yet</h2>
            <p className="text-xs text-gray-500">Waiting for a location, or the AI could not read them.</p>
            {stuck.length === 0 && <p className="mt-1 text-xs text-gray-500">None.</p>}
            <ul className="mt-1 space-y-1 text-sm">
              {stuck.map((n) => <li key={n.id}>#{n.id} {n.summary_en ?? "no summary"} <span className="text-xs text-gray-500">({ago(n.created_at)})</span></li>)}
            </ul>
          </section>
          <section className="card !p-4">
            <h2 className="text-sm font-extrabold">Staff key</h2>
            <button onClick={() => { localStorage.removeItem("staffKey"); location.reload(); }} className="btn-soft mt-2 !py-1.5 !text-xs">Sign out on this device</button>
          </section>
        </aside>
      </div>
    </main>
  );
}
