"use client";
import Link from "next/link";
import { useState } from "react";
import { KIND, Need, Org, api, useApi } from "../lib";
import { Empty, NeedCard, PageHead, Where } from "../parts";

export default function Give() {
  const { data: needs, reload } = useApi<Need[]>("/api/public/needs");
  const { data: orgs, reload: reloadOrgs } = useApi<Org[]>("/api/orgs", 10000);
  const [note, setNote] = useState("");
  const fund = (needs ?? []).filter((n) => n.amount && n.status === "verified");
  const offers = (orgs ?? []).filter((o) => o.type === "citizen");
  const ranked = (orgs ?? []).filter((o) => o.delivered > 0).sort((a, b) => b.delivered - a.delivered);
  async function offer(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    setNote("Sending…");
    try {
      await api("/api/resources", { method: "POST", body: new FormData(form) });
      setNote("Thank you. Your offer is listed and will be checked before it is used.");
      form.reset();
      reloadOrgs();
    } catch (err) {
      setNote((err as Error).message);
    }
  }
  return (
    <main className="mx-auto w-full max-w-7xl px-4 py-6">
      <PageHead title="You can help" sub="Offer what you have, or cover a verified medical bill. You are matched only when someone nearby needs it." />
      <div className="grid gap-6 lg:grid-cols-[24rem_1fr]">
        <aside className="space-y-4">
          <form onSubmit={offer} className="card space-y-3">
            <h2 className="text-lg font-extrabold">🎁 Offer a room, vehicle or supplies</h2>
            <input name="name" required placeholder="Your name" aria-label="Your name" className="field" />
            <div className="flex gap-2">
              <select name="kind" aria-label="What you can offer" className="field">
                <option value="shelter">A place to stay</option>
                <option value="vehicle">A vehicle</option>
                <option value="boat">A boat</option>
                <option value="food_packs">Food packs</option>
              </select>
              <input name="capacity" type="number" min={1} required placeholder="For how many?" aria-label="For how many people or packs" className="field" />
            </div>
            <Where />
            <button className="btn w-full !py-3">Offer my help</button>
            {note && <p role="status" className="rounded-2xl bg-orange-50 px-4 py-2 text-center text-sm font-semibold">{note}</p>}
          </form>
          <section className="card">
            <h2 className="text-lg font-extrabold">Neighbours offering help</h2>
            {offers.length === 0 && <p className="mt-1 text-sm text-gray-500">Be the first in your area.</p>}
            <ul className="mt-2 space-y-1.5 text-sm">
              {offers.map((o) => (
                <li key={o.id}>
                  <b>{o.name}</b>, {o.city}: {o.resources.map((r) => `${r.capacity} ${KIND[r.kind]?.toLowerCase()}`).join(", ")}{" "}
                  <span className={`chip ${o.verified ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800"}`}>{o.verified ? "checked" : "not checked yet"}</span>
                </li>
              ))}
            </ul>
          </section>
          <section className="card">
            <h2 className="text-lg font-extrabold">Helpers who delivered</h2>
            <p className="text-xs text-gray-500">Counted from missions closed with a proof photo.</p>
            {ranked.length === 0 && <p className="mt-2 text-sm text-gray-500">No completed missions yet.</p>}
            <ul className="mt-2 space-y-1.5 text-sm">
              {ranked.map((o) => (
                <li key={o.id} className="flex items-center justify-between gap-2"><span>{o.name}</span><span className="chip bg-emerald-50 text-emerald-800">{o.delivered} delivered</span></li>
              ))}
            </ul>
          </section>
        </aside>
        <section className="space-y-3">
          <h2 className="text-xl font-extrabold">Verified bills you can cover</h2>
          <p className="text-sm text-gray-600">Each prescription and bill was read and compared before it appears here. Payment goes to the pharmacy, never to the person.</p>
          {fund.length === 0 && <Empty emoji="💊" title="Nothing waiting for funding" sub="Verified medical requests with a bill appear here." />}
          {fund.map((n) => <NeedCard key={n.id} n={n} reload={reload} />)}
          <p className="text-sm">Want to see everything? <Link href="/feed" className="font-bold text-brand underline">Open the full feed</Link></p>
        </section>
      </div>
    </main>
  );
}
