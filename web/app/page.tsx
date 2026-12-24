"use client";
import Link from "next/link";
import { Need, Org, useApi } from "./lib";

const ROLES = [
  ["/help", "🙋", "I need help", "Say what you need in your own language. No form, no account.", "Ask for help"],
  ["/give", "🎁", "I want to help", "Offer a room, a vehicle or supplies, or pledge for a patient's medicines.", "Give help"],
  ["/ngo", "🤝", "Organisations", "Receive missions matched to your stock and close them with proof.", "Open missions"],
  ["/gov", "🏛️", "Government bodies", "See unserved areas, flood forecasts and where to pre-position supplies.", "Open command view"],
  ["/map", "🗺️", "Live map", "Requests, helpers and live disaster alerts around the world.", "Open the map"],
  ["/feed", "📰", "Public feed", "Every verified request and what happened to it, with proof.", "Read the feed"],
];
const STEPS = [
  ["🎙️", "Ask", "Voice, text or photo, in any language.", ""],
  ["🧠", "Understand", "AI works out what, how many, how urgent, where.", "AI"],
  ["🔎", "Verify", "Disaster alerts, photos and bills are checked.", "AI"],
  ["🎯", "Match", "A fixed rule picks the nearest free helper.", "Rule"],
  ["✅", "Deliver", "Closed with a proof photo that AI checks.", "AI"],
];

export default function Landing() {
  const { data: needs } = useApi<Need[]>("/api/public/needs", 10000);
  const { data: orgs } = useApi<Org[]>("/api/orgs", 0);
  const stats = [
    [needs?.length, "requests verified"],
    [needs?.filter((n) => n.status === "delivered").length, "delivered with proof"],
    [orgs?.filter((o) => o.type !== "citizen").length, "organisations listed"],
    [orgs && new Set(orgs.map((o) => o.city.split(",").pop()?.trim())).size, "towns and cities covered"],
  ];
  return (
    <main>
      <section className="mx-auto grid max-w-7xl items-center gap-8 px-4 py-10 md:grid-cols-[1.2fr_1fr] md:py-16">
        <div>
          <p className="chip bg-orange-100 text-brand-dark">A trust layer for welfare and disaster relief</p>
          <h1 className="mt-4 text-4xl leading-tight font-extrabold tracking-tight sm:text-5xl lg:text-6xl">
            Need help? <span className="text-brand">Just say it.</span>
          </h1>
          <p className="mt-4 max-w-xl text-lg text-gray-600">
            AidNexus turns a voice note in any language into a verified request, matches it to the nearest helper, and follows it to proof of delivery.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href="/help" className="btn !px-7 !py-3.5 !text-base">I need help</Link>
            <Link href="/give" className="btn-soft !px-7 !py-3.5 !text-base">I want to help</Link>
          </div>
          <p className="mt-4 text-sm text-gray-500">Free to use. No account. Personal details are never shown publicly.</p>
        </div>
        <div className="card !p-6">
          <div className="ml-auto max-w-[85%] rounded-3xl rounded-br-md bg-brand px-4 py-3 text-white">
            <p className="text-sm opacity-80">🎙️ Voice note · 0:07</p>
            <p className="font-bold" dir="auto">ہمارے گھر میں پانی آ گیا ہے، پانچ لوگ چھت پر ہیں</p>
          </div>
          <div className="mt-3 max-w-[90%] rounded-3xl rounded-bl-md bg-orange-50 px-4 py-3">
            <p className="text-xs font-bold text-gray-500">UNDERSTOOD</p>
            <p className="font-bold">Rescue · 5 people · urgent · Lahore</p>
            <p className="mt-1 text-sm text-emerald-700">✓ inside a declared flood zone</p>
          </div>
          <div className="mt-3 max-w-[90%] rounded-3xl rounded-bl-md bg-sky-50 px-4 py-3">
            <p className="font-bold">🚤 A boat team is on the way</p>
            <p className="text-sm text-gray-600">Nearest team with a free boat, 12 km away</p>
          </div>
          <p className="mt-3 text-center text-xs text-gray-400">Illustration of one request</p>
        </div>
      </section>

      <section className="border-y border-orange-100 bg-white">
        <dl className="mx-auto grid max-w-7xl grid-cols-2 gap-4 px-4 py-6 text-center md:grid-cols-4">
          {stats.map(([v, label]) => (
            <div key={label as string}>
              <dd className="text-3xl font-extrabold text-brand">{v ?? "–"}</dd>
              <dt className="text-sm text-gray-600">{label}</dt>
            </div>
          ))}
        </dl>
        <p className="pb-3 text-center text-xs text-gray-400">Live from this demo. Organisations are listed with illustrative stock and are not partners.</p>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-12">
        <h2 className="text-2xl font-extrabold sm:text-3xl">Where do you want to go?</h2>
        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {ROLES.map(([href, emoji, title, text, cta]) => (
            <Link key={href} href={href} className="card group transition hover:-translate-y-0.5 hover:border-brand">
              <span aria-hidden className="grid h-12 w-12 place-items-center rounded-2xl bg-orange-50 text-2xl">{emoji}</span>
              <h3 className="mt-3 text-lg font-extrabold">{title}</h3>
              <p className="mt-1 text-sm text-gray-600">{text}</p>
              <p className="mt-3 text-sm font-bold text-brand">{cta} →</p>
            </Link>
          ))}
        </div>
      </section>

      <section className="bg-white">
        <div className="mx-auto max-w-7xl px-4 py-12">
          <h2 className="text-2xl font-extrabold sm:text-3xl">How it works</h2>
          <ol className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {STEPS.map(([emoji, title, text, tag], i) => (
              <li key={title} className="rounded-3xl border border-orange-100 bg-cream p-4">
                <div className="flex items-center justify-between">
                  <span aria-hidden className="text-3xl">{emoji}</span>
                  {tag && <span className={`chip ${tag === "AI" ? "bg-violet-100 text-violet-900" : "bg-emerald-100 text-emerald-900"}`}>{tag}</span>}
                </div>
                <h3 className="mt-2 font-extrabold">{i + 1}. {title}</h3>
                <p className="text-sm text-gray-600">{text}</p>
              </li>
            ))}
          </ol>
          <div className="mt-6 grid gap-4 md:grid-cols-3">
            <div className="rounded-3xl bg-violet-50 p-5"><h3 className="font-extrabold">AI understands</h3><p className="mt-1 text-sm text-gray-700">It reads speech, photos, prescriptions and bills, writes a brief for the team going out, and checks the proof photo.</p></div>
            <div className="rounded-3xl bg-emerald-50 p-5"><h3 className="font-extrabold">Rules decide</h3><p className="mt-1 text-sm text-gray-700">Who gets assigned is a plain score anyone can audit. Every decision is logged with its reason.</p></div>
            <div className="rounded-3xl bg-amber-50 p-5"><h3 className="font-extrabold">People review</h3><p className="mt-1 text-sm text-gray-700">Doubtful or high-value cases go to a person. Money goes to the vendor, never through the platform.</p></div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-12">
        <h2 className="text-2xl font-extrabold sm:text-3xl">No internet? No phone?</h2>
        <p className="mt-1 max-w-2xl text-gray-600">The people worst hit are often the ones who cannot ask. So AidNexus does not wait for them to.</p>
        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[["Someone else can ask", "A neighbour, a passing team, or a relative in another country can report for people who cannot.", "/help"],
            ["Anyone can mark an area", "Mark a village as cut off. Several marks from different people raise its priority.", "/map"],
            ["Silence is a signal", "An area inside a known disaster that sends no requests is listed for a scout team.", "/gov"],
            ["It waits for a signal", "A request typed with no connection is kept on the phone and sends itself later.", "/help"]].map(([title, text, href]) => (
            <Link key={title} href={href} className="card transition hover:border-brand">
              <h3 className="font-extrabold">{title}</h3>
              <p className="mt-1 text-sm text-gray-600">{text}</p>
            </Link>
          ))}
        </div>
        <div className="mt-4 rounded-3xl border border-dashed border-orange-300 p-5">
          <p className="chip bg-amber-100 text-amber-900">Planned with government partners, not built</p>
          <p className="mt-2 text-sm text-gray-700">Satellite radar images to map flooded and damaged areas with no one on the ground · a missed-call and voice-menu line for basic phones · cell-broadcast alerts through telecom operators · mesh radio relays carried by relief teams where every network is down.</p>
        </div>
      </section>

      <footer className="mx-auto max-w-7xl px-4 py-8 text-sm text-gray-500">
        <p><b className="text-gray-700">AidNexus</b> · built for HackX 2026 · non-profit: no fees, no ads.</p>
        <p className="mt-1">In immediate danger, also contact your local emergency services.</p>
      </footer>
    </main>
  );
}
