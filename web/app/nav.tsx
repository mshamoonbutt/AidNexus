"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const PUBLIC = [["/help", "Get help"], ["/give", "Give help"], ["/feed", "Feed"], ["/map", "Map"]];
const TEAMS = [["/ngo", "Organisations"], ["/gov", "Government"], ["/admin", "Admin"]];

export default function Nav() {
  const path = usePathname();
  const link = ([href, label]: string[]) => (
    <Link key={href} href={href} aria-current={path === href ? "page" : undefined}
      className={`shrink-0 rounded-full px-3.5 py-1.5 text-sm font-bold transition ${path === href ? "bg-brand text-white" : "text-gray-700 hover:bg-orange-100"}`}>
      {label}
    </Link>
  );
  return (
    <header className="sticky top-0 z-[1000] border-b border-orange-100 bg-cream/90 backdrop-blur">
      <nav className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2.5" aria-label="Main">
        <Link href="/" className="flex shrink-0 items-center gap-2 text-xl font-extrabold tracking-tight">
          <span aria-hidden className="grid h-9 w-9 place-items-center rounded-2xl bg-brand text-lg">🫶</span>
          <span>Aid<span className="text-brand">Nexus</span></span>
        </Link>
        {/* one scrollable row on small screens: no menu button to find */}
        <div className="order-last flex w-full items-center gap-1 overflow-x-auto pb-1 md:order-none md:w-auto md:flex-1 md:pb-0">
          {PUBLIC.map(link)}
          <span className="mx-1 h-5 w-px shrink-0 bg-orange-200 md:ml-auto" aria-hidden />
          <span className="shrink-0 text-[11px] font-bold tracking-wide text-gray-400 uppercase">Teams</span>
          {TEAMS.map(link)}
        </div>
        <Link href="/help" className="btn ml-auto !px-4 !py-2 md:ml-0">I need help</Link>
      </nav>
    </header>
  );
}
