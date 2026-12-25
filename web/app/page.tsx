"use client";
import Link from "next/link";
import { Need, Org, useApi } from "./lib";

const ROLES = [["/help", "Report a need"], ["/give", "I want to help"], ["/ngo", "Organisations"], ["/gov", "Government"], ["/map", "Live map"], ["/feed", "Public feed"]];
const STEPS = [["Ask", "The person"], ["Understand", "AI"], ["Check", "Fixed checks and AI"], ["Alert", "Every team that can help, first to accept goes"], ["Deliver", "The team, photo checked by AI"]];
const CASE = [
  ["09:14", "Understood: rescue, five people, Lahore"],
  ["09:15", "Checked: inside a reported flood area"],
  ["09:15", "Alerted: 4 teams with a free boat"],
  ["09:17", "Accepted first by one team, closed for the rest"],
  ["10:02", "Closed with a photo from the team"],
];
const QUIET = [
  ["Someone else can ask", "A neighbour, a relief team, or family abroad.", "/help"],
  ["Anyone can mark an area", "For example, a village that is cut off.", "/map"],
  ["Silence is a signal", "A disaster area with no requests gets a scout team.", "/gov"],
  ["It waits for a signal", "Saved on the phone, sent when the connection returns.", "/help"],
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
      <section className="mx-auto grid max-w-6xl items-center gap-10 px-5 pt-10 pb-12 md:grid-cols-[1.1fr_1fr] md:pt-16">
        <div>
          <h1 className="text-[2.6rem] leading-[1.05] sm:text-6xl">
            Report a need once.{" "}
            <span className="relative inline-block text-brand">
              We see it through.
              <svg aria-hidden viewBox="0 0 120 12" preserveAspectRatio="none" className="absolute -bottom-2 left-0 h-3 w-full" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round">
                <path d="M3 8c18-6 30 4 46-1s28-5 40-1 18 2 28-2" />
              </svg>
            </span>
          </h1>
          <p className="mt-6 max-w-lg text-lg text-gray-700">Flood, fire, earthquake, storm or war, in any country. Anyone can report a need in their own words, for themselves or for someone who cannot. We check it, alert every team that can get there, and follow it until help arrives.</p>
          <div className="mt-7 flex flex-wrap gap-3">
            <Link href="/help" className="btn !px-7 !py-3.5 !text-base">Report a need</Link>
            <Link href="/give" className="btn-soft !px-7 !py-3.5 !text-base">I want to help</Link>
          </div>
        </div>
        <figure className="rounded-3xl bg-orange-50 p-6 sm:p-8">
          <blockquote className="rounded-2xl bg-white p-5 shadow-sm">
            <p dir="rtl" lang="ur" className="font-urdu text-xl leading-[2.4]">ہمارے گھر میں پانی آ گیا ہے، پانچ لوگ چھت پر ہیں</p>
            <p className="text-[15px] text-gray-700">&ldquo;Water has come into our house. Five of us are on the roof.&rdquo;</p>
          </blockquote>
          <ol className="mt-5 ms-2 space-y-3.5 border-s-2 border-orange-200 ps-5">
            {CASE.map(([time, what]) => (
              <li key={what} className="relative text-[15px]">
                <span aria-hidden className="absolute top-1.5 -start-[27px] h-3 w-3 rounded-full bg-brand ring-4 ring-orange-50" />
                <span className="font-semibold">{what}</span> <span className="text-gray-500 tabular-nums">· {time}</span>
              </li>
            ))}
          </ol>
          <figcaption className="mt-4 text-xs text-gray-500">An illustration, not a real case.</figcaption>
        </figure>
      </section>

      <section className="mx-auto max-w-6xl px-5">
        <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {stats.map(([v, label]) => (
            <div key={label as string} className="rounded-2xl bg-white px-5 py-4">
              <dd className="font-display text-4xl font-bold text-brand tabular-nums">{v ?? "–"}</dd>
              <dt className="text-sm text-gray-600">{label}</dt>
            </div>
          ))}
        </dl>
        <p className="mt-2 text-xs text-gray-500">Live from this demo. Organisations shown are not partners.</p>
      </section>

      <section className="mx-auto max-w-6xl px-5 py-14">
        <h2 className="text-3xl sm:text-4xl">How it works</h2>
        <ol className="mt-6 grid gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {STEPS.map(([title, who], i) => (
            <li key={title} className="rounded-2xl bg-white p-5">
              <span className="grid h-9 w-9 place-items-center rounded-full bg-orange-100 font-display font-bold text-brand-dark">{i + 1}</span>
              <h3 className="mt-3 text-xl">{title}</h3>
              <p className="mt-0.5 text-sm text-gray-600">{who}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="bg-orange-50">
        <div className="mx-auto max-w-6xl px-5 py-14">
          <h2 className="text-3xl sm:text-4xl">No internet? No phone?</h2>
          <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {QUIET.map(([title, text, href]) => (
              <Link key={title} href={href} className="rounded-2xl bg-white p-5 transition hover:-translate-y-0.5">
                <h3 className="text-lg">{title}</h3>
                <p className="mt-1 text-sm text-gray-600">{text}</p>
              </Link>
            ))}
          </div>
          <p className="mt-4 text-sm text-gray-600"><b>Planned with government partners, not built:</b> satellite flood maps, a missed-call line, cell-broadcast alerts, mesh radio.</p>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-5 py-14">
        <ul className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
          {ROLES.map(([href, title]) => (
            <li key={href}><Link href={href} className="btn-soft w-full !py-3">{title} <span aria-hidden className="text-brand">→</span></Link></li>
          ))}
        </ul>
        <p className="mt-8 text-sm text-gray-500">AidNexus · HackX 2026 · non-profit, no fees. In immediate danger, also call your local emergency number.</p>
      </section>
    </main>
  );
}
