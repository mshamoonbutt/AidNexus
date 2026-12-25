"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import Translate from "./translate";

const PUBLIC = [["/help", "Report a need"], ["/give", "Give help"], ["/feed", "Public feed"], ["/map", "Map"]];
const TEAMS = [["/ngo", "Organisations"], ["/gov", "Government"], ["/admin", "Admin"]];

export default function Nav() {
  const path = usePathname();
  const link = ([href, label]: string[]) => (
    <Link key={href} href={href} aria-current={path === href ? "page" : undefined}
      className={`shrink-0 rounded-lg px-3 py-1.5 text-sm font-semibold transition ${path === href ? "bg-orange-100 text-brand-dark" : "text-gray-700 hover:bg-orange-50"}`}>
      {label}
    </Link>
  );
  return (
    <header className="sticky top-0 z-[1000] border-b border-orange-100 bg-cream/95 backdrop-blur">
      <nav className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2.5" aria-label="Main">
        <Link href="/" data-keep className="shrink-0 font-display text-2xl font-bold tracking-tight">
          Aid<span className="text-brand">Nexus</span>
        </Link>
        {/* one scrollable row on small screens: no menu button to find */}
        <div className="order-last flex w-full items-center gap-1 overflow-x-auto pb-1 md:order-none md:w-auto md:flex-1 md:pb-0">
          {PUBLIC.map(link)}
          <span className="mx-1 h-5 w-px shrink-0 bg-orange-200 md:ms-auto" aria-hidden />
          <span className="shrink-0 text-xs font-semibold text-gray-500">Teams</span>
          {TEAMS.map(link)}
        </div>
        <span className="ms-auto md:ms-0"><Translate /></span>
        <Link href="/help" className="btn !px-4 !py-2">Report a need</Link>
      </nav>
    </header>
  );
}
