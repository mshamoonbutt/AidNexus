"use client";
import { useCallback, useEffect, useState } from "react";

export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Check = { name: string; pass: boolean; detail?: string };
export type Need = {
  id: number; created_at: number; category: string | null; summary_en: string | null;
  district: string | null; country?: string | null; urgency: number; people_count: number; alerted: number; hazard?: string | null; status: string; org_name: string | null; reason: string | null;
  proof_id: number | null; photo_id?: number | null; score?: number | null; checks?: Check[]; demo?: boolean; scenario?: string | null; hard_to_reach?: boolean;
  area_lat?: number | null; area_lng?: number | null; // public, rounded to about 11 km
  // staff only
  lat?: number; lng?: number; original_text?: string; language?: string | null;
  assignment_id?: number | null; verification?: { score: number; checks: Check[]; needs_review: string | null; reviewer_note?: string | null; helper_brief?: string | null; hard_to_reach?: string | null; hazard?: string | null } | null;
};
export type Area = {
  id: number; created_at: number; lat: number; lng: number; place: string; kind: string; note: string;
  country?: string | null; reporter: string; confirmed: number; reports: number; requests_nearby: number; demo: boolean;
};
export const AREA: Record<string, string> = { cut_off: "Cut off, no signal", flooded: "Flooded", damaged: "Buildings damaged", other: "Other" };
export type Resource = { id: number; kind: string; capacity: number; capacity_used: number };
export type Org = {
  id: number; name: string; type: string; city: string; country: string | null; about: string | null; lat: number; lng: number; verified: number;
  delivered: number; declined: number; open: number; alerts: number; avg_minutes: number | null; resources: Resource[];
};

export const staffKey = () => (typeof window === "undefined" ? "" : localStorage.getItem("staffKey") ?? "");

/** The organisation signed in on this device. The key lets it manage itself and nothing else. */
export const myOrg = (): { id: number; key: string } | null =>
  typeof window === "undefined" ? null : JSON.parse(localStorage.getItem("myOrg") ?? "null");

const names = new Intl.DisplayNames(["en"], { type: "region" });
export const country = (code?: string | null) => (code ? names.of(code.toUpperCase()) ?? code : "Unknown country");
/** [code, name, how many] for a country filter, by name. */
export const countries = (list: { country?: string | null }[]) =>
  [...new Set(list.map((x) => x.country).filter((c): c is string => !!c))]
    .map((c) => [c, country(c), list.filter((x) => x.country === c).length] as const).sort((a, b) => a[1].localeCompare(b[1]));

export async function api(path: string, init: RequestInit = {}) {
  const res = await fetch(API + path, { ...init, headers: { "X-Admin-Key": staffKey(), "X-Org-Key": myOrg()?.key ?? "", ...init.headers } });
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail ?? `Error ${res.status}`);
  return res.json();
}

/** Fetch a path and keep it fresh by polling. Pass null to skip. */
export function useApi<T>(path: string | null, ms = 3000) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string>();
  const reload = useCallback(() => {
    if (!path) return;
    api(path).then((d) => { setData(d); setError(undefined); }, (e) => setError(e.message));
  }, [path]);
  useEffect(() => {
    reload();
    if (!ms) return;
    const t = setInterval(reload, ms);
    return () => clearInterval(t);
  }, [reload, ms]);
  return { data, error, reload };
}

export const ago = (t: number) => {
  const m = Math.max(0, Math.round((Date.now() / 1000 - t) / 60));
  return m < 1 ? "just now" : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago`;
};

export const STATUS: Record<string, { label: string; color: string; soft: string }> = {
  new: { label: "Received", color: "#6b7280", soft: "bg-gray-100 text-gray-700" },
  flagged: { label: "Being checked", color: "#d97706", soft: "bg-amber-100 text-amber-900" },
  verified: { label: "Waiting for help", color: "#dc2626", soft: "bg-rose-100 text-rose-800" },
  assigned: { label: "Help is coming", color: "#2563eb", soft: "bg-sky-100 text-sky-900" },
  delivered: { label: "Delivered", color: "#16a34a", soft: "bg-emerald-100 text-emerald-900" },
  rejected: { label: "Not confirmed", color: "#9ca3af", soft: "bg-gray-100 text-gray-600" },
};

export const CATEGORY: Record<string, { label: string }> = {
  rescue: { label: "Rescue", }, shelter: { label: "Shelter", },
  food: { label: "Food & water", }, medical: { label: "Medical", },
  transport: { label: "Transport", }, other: { label: "Other", },
};

export const KIND: Record<string, string> = {
  boat: "Boats", vehicle: "Vehicles", shelter: "Shelter places", food_packs: "Food packs",
  medical_team: "Medical teams", rescue_team: "Rescue teams",
};

export const HAZARD: Record<string, { label: string; color: string }> = {
  flood: { label: "Flood", color: "#0ea5e9" }, storm: { label: "Storm", color: "#4f46e5" },
  earthquake: { label: "Earthquake", color: "#a16207" }, wildfire: { label: "Wildfire", color: "#ea580c" },
  landslide: { label: "Landslide", color: "#78716c" }, conflict: { label: "War and conflict", color: "#b91c1c" },
  cyclone: { label: "Storm", color: "#4f46e5" }, volcano: { label: "Volcano", color: "#7f1d1d" },
};
