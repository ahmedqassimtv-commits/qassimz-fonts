import type { FontRecord, Lang } from "./types";

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 KB";
  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  const digits = value >= 10 || unit === 0 ? 0 : 1;
  return `${value.toFixed(digits)} ${units[unit]}`;
}

export function weightLabel(weight: number, lang: Lang): string {
  const table: Array<[number, string, string]> = [
    [100, "Thin", "رفيع"],
    [200, "ExtraLight", "خفيف جداً"],
    [300, "Light", "خفيف"],
    [400, "Regular", "عادي"],
    [500, "Medium", "وسط"],
    [600, "SemiBold", "نصف عريض"],
    [700, "Bold", "عريض"],
    [800, "ExtraBold", "عريض جداً"],
    [900, "Black", "أسود"],
  ];
  let match = table[3];
  for (const row of table) {
    if (weight >= row[0]) match = row;
  }
  return lang === "ar" ? match[2] : match[1];
}

export function languageLabel(font: FontRecord, lang: Lang): string {
  const ar = { ar: "عربي", en: "إنجليزي", both: "عربي + إنجليزي" };
  const en = { ar: "Arabic", en: "Latin", both: "Arabic + Latin" };
  return lang === "ar" ? ar[font.language_tag] : en[font.language_tag];
}

export function sampleFor(font: FontRecord, specimenAr: string, specimenEn: string): string {
  if (font.language_tag === "ar") return specimenAr;
  if (font.language_tag === "both") return `${specimenAr} · ${specimenEn}`;
  return specimenEn;
}

export function directionFor(font: FontRecord): "rtl" | "ltr" {
  return font.language_tag === "ar" ? "rtl" : "ltr";
}

export function shortHash(sha: string): string {
  return `${sha.slice(0, 8)}…${sha.slice(-6)}`;
}
