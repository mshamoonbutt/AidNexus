"use client";
import { useEffect, useRef, useState } from "react";
import { HAZARD, KIND, Org, api, countries, country, myOrg, staffKey, useApi } from "../lib";
import { Camera, Empty, PageHead, Where } from "../parts";

type Mission = {
  id: number; status: string; reason: string; need_id: number; summary_en: string; category: string;
  urgency: number; people_count: number; lat: number | null; lng: number | null; district: string; hazard: string | null; brief: string | null;
};

const btn = "rounded-xl border px-4 py-2 text-sm font-bold transition active:scale-95 disabled:opacity-50";

const LABEL: Record<string, string> = { offered: "New alert", accepted: "Yours", done: "Delivered", declined: "Declined", closed: "Taken by another team" };

function MissionCard({ m, reload }: { m: Mission; reload: () => void }) {
  const [msg, setMsg] = useState("");
  const proof = useRef<Blob>(undefined);
  const alert = m.status === "offered", mine = m.status === "accepted";
  const open = alert || mine;
  async function act(action: string) {
    const body = new FormData();
    if (action === "done") {
      if (!proof.current) return setMsg("Take a proof photo first.");
      body.append("proof", proof.current, "proof.jpg");
    }
    try {
      setMsg((await api(`/api/assignments/${m.id}/${action}`, { method: "POST", body })).message);
      reload();
    } catch (e) {
      setMsg((e as Error).message);
    }
  }
  return (
    <article className={`card ${alert ? "!border-brand" : ""}`}>
      <div className="flex flex-wrap items-center gap-2 text-xs text-gray-500">
        <span className={`chip ${alert ? "bg-rose-100 text-rose-800" : mine ? "bg-sky-100 text-sky-900" : "bg-gray-100 text-gray-700"}`}>{LABEL[m.status] ?? m.status}</span>
        {m.hazard && HAZARD[m.hazard] && <span>{HAZARD[m.hazard].label}</span>}
        <span className="capitalize">{m.category}</span>
        <span>{m.district} · {m.people_count} people · urgency {m.urgency}/5</span>
        <span className="ml-auto">need #{m.need_id}</span>
      </div>
      <p className="mt-2 text-[17px] leading-snug font-bold">{m.summary_en}</p>
      {m.brief && <p className="mt-2 rounded-2xl bg-violet-50 px-3 py-2 text-sm text-violet-950"><b>AI brief:</b> {m.brief}</p>}
      <p className="mt-1 text-xs text-gray-500">Why you: {m.reason}</p>
      {alert && <p className="mt-1 text-xs text-gray-500">Other teams were alerted too. The first to accept gets it, and only that team sees the exact location.</p>}
      {open && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {mine && <a href={`https://maps.google.com/?q=${m.lat},${m.lng}`} target="_blank" rel="noreferrer" className={btn + " border-orange-200 bg-white hover:bg-orange-50"}>Open location</a>}
          {alert && <button onClick={() => act("accept")} className={btn + " border-emerald-600 bg-emerald-600 text-white hover:bg-emerald-700"}>✓ Accept</button>}
          <button onClick={() => act("decline")} className={btn + " border-orange-200 bg-white hover:bg-orange-50"}>{alert ? "Decline" : "We can't go"}</button>
          {mine && <Camera max={1} label="Take proof photo" onChange={(p) => { proof.current = p[0]; }} />}
          {mine && <button onClick={() => act("done")} className={btn + " border-brand bg-brand text-white hover:bg-brand-dark"}>Mark delivered</button>}
        </div>
      )}
      {msg && <p role="status" className="mt-2 text-sm text-gray-700">{msg}</p>}
    </article>
  );
}

type Save = (path: string, init: RequestInit, done: string) => Promise<boolean>;
const stockText = (o: Org) => o.resources.map((r) => `${r.capacity - r.capacity_used} ${KIND[r.kind]?.toLowerCase()}`).join(" · ");

function Stock({ org, save }: { org: Org; save: Save }) {
  const missing = Object.keys(KIND).filter((k) => !org.resources.some((r) => r.kind === k));
  const send = (kind: string) => (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget, body = new FormData(form);
    if (kind) body.append("kind", kind);
    save(`/api/orgs/${org.id}/stock`, { method: "PUT", body }, "Inventory updated.").then((ok) => ok && !kind && form.reset());
  };
  return (
    <section className="card">
      <h2 className="text-lg font-extrabold">Inventory</h2>
      <p className="text-xs text-gray-500">You are only alerted for what is free here. It goes down by itself when you accept a mission.</p>
      <ul className="mt-3 divide-y divide-orange-100">
        {org.resources.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-2.5">
            <div className="min-w-40 flex-1">
              <p className="text-sm font-bold">{KIND[r.kind]}</p>
              <p className="text-xs text-gray-500">{r.capacity - r.capacity_used} free, {r.capacity_used} in use</p>
              <div className="mt-1 h-1.5 rounded bg-gray-100"><div className="h-1.5 rounded bg-brand" style={{ width: `${(100 * r.capacity_used) / r.capacity}%` }} /></div>
            </div>
            <form onSubmit={send(r.kind)} className="flex items-center gap-2">
              <label className="text-xs text-gray-600">Total <input key={r.capacity} name="capacity" type="number" min={r.capacity_used} max={100000} required defaultValue={r.capacity} aria-label={`Total ${KIND[r.kind]}`} className="field ml-1 !w-24 !py-1.5" /></label>
              <button className="btn-soft !py-1.5">Save</button>
            </form>
          </li>
        ))}
      </ul>
      {org.resources.length === 0 && <p className="mt-2 text-sm text-gray-600">Nothing listed yet. Add what you have so you can be alerted.</p>}
      {missing.length > 0 && (
        <form onSubmit={send("")} className="mt-3 flex flex-wrap gap-2 border-t border-orange-100 pt-3">
          <select name="kind" aria-label="What to add" className="field !w-auto flex-1">{missing.map((k) => <option key={k} value={k}>{KIND[k]}</option>)}</select>
          <input name="capacity" type="number" min={1} max={100000} required placeholder="How many" aria-label="How many" className="field !w-28" />
          <button className="btn">Add</button>
        </form>
      )}
    </section>
  );
}

function Dashboard({ org, manage, reload }: { org: Org; manage: boolean; reload: () => void }) {
  const { data: missions, error, reload: again } = useApi<Mission[]>(manage ? `/api/orgs/${org.id}/missions` : null);
  const [edit, setEdit] = useState(false);
  const [note, setNote] = useState("");
  const save: Save = async (path, init, done) => {
    try {
      const r = await api(path, init);
      setNote(r.recheck ? "Saved. Because the name or base changed, staff will check you again before new alerts." : done);
      reload();
      return true;
    } catch (e) {
      setNote((e as Error).message);
      return false;
    }
  };
  const stats: [string, string | number][] = [["New alerts", org.alerts], ["On the way", org.open], ["Delivered", org.delivered],
    ["Average time to deliver", org.avg_minutes == null ? "–" : org.avg_minutes < 90 ? `${org.avg_minutes} min` : `${Math.round(org.avg_minutes / 60)} h`]];
  return (
    <div className="space-y-4">
      <section className="card">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 data-keep className="text-2xl">{org.name}</h2>
            <p className="text-sm text-gray-600">{org.city}</p>
          </div>
          <span className={`chip ${org.verified ? "bg-emerald-50 text-emerald-800" : "bg-amber-100 text-amber-900"}`}>{org.verified ? "Checked by staff" : "Waiting to be checked"}</span>
        </div>
        {org.about && <p className="mt-2 text-sm">{org.about}</p>}
        <p className="mt-3 flex flex-wrap items-center gap-2 text-sm"><span className="chip bg-sky-100 text-sky-900">Works in: {country(org.country)}</span><span className="text-xs text-gray-600">Alerted only for needs in this country, within 300 km of the base.</span></p>
        {!org.verified && manage && <p className="mt-3 rounded-2xl bg-amber-50 px-3 py-2 text-sm text-amber-900">Fill in your inventory now. Alerts start once staff have checked your organisation.</p>}
        {manage && <button onClick={() => setEdit(!edit)} aria-expanded={edit} className="btn-soft mt-3">{edit ? "Close" : "Edit profile"}</button>}
        {edit && (
          <form className="mt-3 space-y-2 border-t border-orange-100 pt-3" onSubmit={(e) => { e.preventDefault(); save(`/api/orgs/${org.id}/profile`, { method: "PUT", body: new FormData(e.currentTarget) }, "Profile saved.").then((ok) => ok && setEdit(false)); }}>
            <label className="block text-xs text-gray-600">Name<input name="name" required minLength={3} maxLength={80} defaultValue={org.name} className="field mt-1" /></label>
            <label className="block text-xs text-gray-600">About<textarea name="about" rows={2} maxLength={400} defaultValue={org.about ?? ""} className="field mt-1" /></label>
            <p className="text-xs text-gray-600">New base, only if you have moved:</p>
            <Where />
            <button className="btn">Save profile</button>
          </form>
        )}
        {note && <p role="status" className="mt-3 rounded-2xl bg-orange-50 px-3 py-2 text-sm font-semibold">{note}</p>}
      </section>
      <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {stats.map(([label, v]) => <div key={label} className="card !p-4"><dd className="font-display text-3xl font-bold text-brand">{v}</dd><dt className="text-xs text-gray-600">{label}</dt></div>)}
      </dl>
      {manage ? (
        <div className="grid items-start gap-4 lg:grid-cols-[1fr_24rem]">
          <section className="space-y-3">
            <h2 className="text-xl font-extrabold">Missions</h2>
            {error && <p className="text-sm text-red-800">{error}</p>}
            {missions?.length === 0 && <Empty title="No missions yet" sub="Alerts appear here as soon as someone nearby needs what you have." />}
            {missions?.map((m) => <MissionCard key={m.id} m={m} reload={() => { again(); reload(); }} />)}
          </section>
          <Stock org={org} save={save} />
        </div>
      ) : (
        <section className="card"><h2 className="text-lg font-extrabold">Free right now</h2><p className="mt-1 text-sm">{stockText(org) || "Nothing listed"}</p></section>
      )}
    </div>
  );
}

function Join({ onIn }: { onIn: (id: number, key: string) => void }) {
  const [note, setNote] = useState("");
  const [made, setMade] = useState<{ id: number; key: string }>();
  async function register(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    try {
      setMade(await api("/api/orgs", { method: "POST", body: new FormData(e.currentTarget) }));
    } catch (x) {
      setNote((x as Error).message);
    }
  }
  async function signIn(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const key = String(new FormData(e.currentTarget).get("key")).trim();
    try {
      onIn((await api("/api/my-org", { headers: { "X-Org-Key": key } })).id, key);
    } catch (x) {
      setNote((x as Error).message);
    }
  }
  if (made) return (
    <section className="card mx-auto max-w-xl space-y-3">
      <h2 className="text-xl font-extrabold">You are registered</h2>
      <p className="text-sm">This is your private key. Save it now: it is shown only once, and it is how you sign in on another device.</p>
      <p data-keep className="rounded-xl bg-orange-50 p-3 font-mono text-sm break-all select-all">{made.key}</p>
      <button onClick={() => onIn(made.id, made.key)} className="btn w-full">I saved it, open my dashboard</button>
    </section>
  );
  return (
    <div className="grid items-start gap-4 md:grid-cols-[1.3fr_1fr]">
      <form onSubmit={register} className="card space-y-3">
        <h2 className="text-xl font-extrabold">Register your organisation</h2>
        <input name="name" required minLength={3} maxLength={80} placeholder="Name of the organisation" aria-label="Name of the organisation" className="field" />
        <textarea name="about" rows={2} maxLength={400} placeholder="What you do, in a sentence or two" aria-label="What you do" className="field" />
        <p className="text-xs text-gray-600">Your base. It sets the country you work in, for example: Sydney, Australia.</p>
        <Where />
        <button className="btn w-full !py-3">Register</button>
        <ol className="list-decimal space-y-1 pl-5 text-sm text-gray-600"><li>Register and fill in your inventory.</li><li>Staff check that you are who you say.</li><li>You are alerted about needs in your country.</li></ol>
      </form>
      <form onSubmit={signIn} className="card space-y-3">
        <h2 className="text-lg font-extrabold">Already registered?</h2>
        <input name="key" type="password" required placeholder="Organisation key" aria-label="Organisation key" className="field" />
        <button className="btn-soft w-full">Sign in</button>
      </form>
      {note && <p role="status" className="rounded-2xl bg-amber-50 px-4 py-2 text-sm font-semibold text-amber-900 md:col-span-2">{note}</p>}
    </div>
  );
}

export default function Organisations() {
  const { data: orgs, error, reload } = useApi<Org[]>("/api/orgs", 4000);
  const [tab, setTab] = useState<"dash" | "all" | "join">("all");
  const [id, setId] = useState<number>();
  const [mine, setMine] = useState<number>();
  const [staff, setStaff] = useState(false);
  const [where, setWhere] = useState("");
  useEffect(() => { // read after the first paint: the server does not know who is signed in
    const m = myOrg();
    setMine(m?.id); setId(m?.id); setStaff(!!staffKey());
    if (m || staffKey()) setTab("dash");
  }, []);
  const list = (orgs ?? []).filter((o) => o.type !== "citizen").sort((a, b) => b.alerts + b.open - a.alerts - a.open);
  const org = list.find((o) => o.id === id) ?? list[0];
  const shown = list.filter((o) => !where || o.country === where).sort((a, b) => a.name.localeCompare(b.name));
  const tabs = [["dash", mine && id === mine ? "My dashboard" : "Dashboard"], ["all", "All organisations"], ["join", "Join"]] as const;
  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-6">
      <PageHead title="Organisations" sub="Every team that can help in the same country is alerted together. The first to accept goes." />
      <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="View">
        {tabs.map(([k, label]) => <button key={k} onClick={() => setTab(k)} aria-pressed={tab === k} className={`rounded-xl border px-4 py-2 text-sm font-semibold transition ${tab === k ? "border-brand bg-brand text-white" : "border-orange-300 text-gray-700 hover:bg-orange-50"}`}>{label}</button>)}
        {mine && <button onClick={() => { localStorage.removeItem("myOrg"); location.reload(); }} className="ml-auto text-sm text-gray-600 underline">Sign out</button>}
      </div>
      {error && <p className="card mb-4 !border-red-200 text-sm text-red-800">We can&apos;t reach the server right now: {error}</p>}
      {tab === "dash" && org && (
        <>
          {staff && (
            <label className="mb-4 block text-sm">
              Viewing{" "}
              <select data-keep value={org.id} onChange={(e) => setId(Number(e.target.value))} className="field !w-auto max-w-full">
                {countries(list).map(([c, name]) => (
                  <optgroup key={c} label={name}>
                    {list.filter((o) => o.country === c).map((o) => <option key={o.id} value={o.id}>{o.name}{o.alerts ? ` · ${o.alerts} new` : ""}</option>)}
                  </optgroup>
                ))}
              </select>
              <span className="ml-2 text-xs text-gray-500">Demo: staff can open any organisation.</span>
            </label>
          )}
          <Dashboard key={org.id} org={org} manage={staff || org.id === mine} reload={reload} />
        </>
      )}
      {tab === "all" && (
        <>
          <label className="mb-4 block text-sm">Country{" "}
            <select value={where} onChange={(e) => setWhere(e.target.value)} className="field !w-auto">
              <option value="">All countries</option>
              {countries(list).map(([c, name, n]) => <option key={c} value={c}>{`${name} (${n})`}</option>)}
            </select>
          </label>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {shown.map((o) => (
              <li key={o.id}>
                <button onClick={() => { setId(o.id); setTab("dash"); }} className="card h-full w-full !p-4 text-left transition hover:-translate-y-0.5">
                  <span className="chip bg-sky-100 text-sky-900">{country(o.country)}</span>{" "}
                  {!o.verified && <span className="chip bg-amber-100 text-amber-900">Waiting to be checked</span>}
                  <span data-keep className="mt-2 block font-display text-lg leading-tight font-bold">{o.name}</span>
                  <span className="block text-sm text-gray-600">{o.city}</span>
                  <span className="mt-2 block text-xs text-gray-600">{stockText(o) || "Nothing listed"}</span>
                  <span className="mt-1 block text-xs font-semibold text-emerald-800">{o.delivered} delivered</span>
                </button>
              </li>
            ))}
          </ul>
          <p className="mt-4 text-xs text-gray-500">Example organisations with made-up stock. They are not partners.</p>
        </>
      )}
      {tab === "join" && <Join onIn={(oid, key) => { localStorage.setItem("myOrg", JSON.stringify({ id: oid, key })); setMine(oid); setId(oid); setTab("dash"); reload(); }} />}
    </main>
  );
}
