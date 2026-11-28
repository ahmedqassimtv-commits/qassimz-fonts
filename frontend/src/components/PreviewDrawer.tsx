import { useEffect, useState } from "react";
import { AnimatePresence, m } from "motion/react";
import { Check, ChevronRight, Download, ExternalLink, FolderOpen, Trash2, X } from "lucide-react";
import type { FontRecord, Lang } from "../lib/types";
import type { Strings } from "../lib/i18n";
import { directionFor, formatBytes, languageLabel, shortHash, weightLabel } from "../lib/format";
import { ensureFontFace, familyStack } from "../lib/fonts";

interface PreviewDrawerProps {
  font: FontRecord | null;
  t: Strings;
  lang: Lang;
  specimenAr: string;
  specimenEn: string;
  installed: boolean;
  busy: boolean;
  onInstall: (font: FontRecord) => void;
  onUninstall: (font: FontRecord) => void;
  onReveal: (font: FontRecord) => void;
  onClose: () => void;
  familyOverride?: string | null;
  hideReveal?: boolean;
}

export function PreviewDrawer({
  font,
  t,
  lang,
  specimenAr,
  specimenEn,
  installed,
  busy,
  onInstall,
  onUninstall,
  onReveal,
  onClose,
  familyOverride,
  hideReveal = false,
}: PreviewDrawerProps) {
  const [family, setFamily] = useState<string | null>(null);

  useEffect(() => {
    if (!font) return;
    // A cloud-only font has no local file to fetch, so the caller registers the
    // face from bytes it already verified and hands the family name in.
    if (familyOverride !== undefined) {
      setFamily(familyOverride);
      return;
    }
    setFamily(ensureFontFace(font.sha256));
  }, [font, familyOverride]);

  const sample = font
    ? font.language_tag === "ar"
      ? specimenAr
      : font.language_tag === "both"
        ? `${specimenAr} · ${specimenEn}`
        : specimenEn
    : "";

  const openLicense = (url: string) => {
    if (window.pywebview?.api?.open_external) {
      void window.pywebview.api.open_external(url);
      return;
    }
    window.open(url, "_blank", "noopener,noreferrer");
  };

  return (
    <AnimatePresence>
      {font && (
        <>
          <m.div
            className="qz-overlay"
            initial={false}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.16 }}
            onPointerDown={onClose}
          />
          <m.aside
            key={font.sha256}
            className="qz-sheet fixed inset-y-0 end-0 z-50 flex w-[440px] max-w-[90vw] flex-col"
            initial={false}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: 40, opacity: 0 }}
            transition={{ duration: 0.22, ease: "easeOut" }}
            role="dialog"
            aria-modal="true"
            onPointerDown={(event) => event.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-line px-5 py-3">
              <span className="qz-label">{t.previewTitle}</span>
              <button
                type="button"
                onClick={onClose}
                className="grid h-8 w-8 place-items-center rounded-md border border-line-strong text-muted transition-colors hover:border-ink hover:text-ink"
                aria-label={t.close}
                title={t.close}
              >
                <X size={15} />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto px-5 py-4">
              <h2 className="text-[22px] font-semibold leading-tight" dir="auto">
                {font.family_name}
              </h2>
              <div className="mt-1 flex flex-wrap items-center gap-2 text-[12px] text-muted">
                <span dir="auto">{font.style_name}</span>
                <span className="opacity-40">·</span>
                <span>{weightLabel(font.weight_class, lang)}</span>
                <span className="opacity-40">·</span>
                <span>{languageLabel(font, lang)}</span>
                {font.license_badge !== "unknown" && (
                  <span className="rounded border border-line px-1.5 py-[1px] text-[11px] text-ink">
                    {t.licenseBadges[font.license_badge]}
                  </span>
                )}
              </div>

              <div className="mt-5 rounded-lg border border-line p-4" style={{ background: "var(--surface-2)" }}>
                <div className="qz-label">{t.previewSizes}</div>
                {[54, 34, 21].map((px) => (
                  <div
                    key={px}
                    className="mt-2 break-words"
                    style={{
                      fontFamily: familyStack(family, font.family_name),
                      fontSize: px,
                      lineHeight: 1.65,
                      direction: directionFor(font),
                      textAlign: directionFor(font) === "rtl" ? "right" : "left",
                      overflowWrap: "anywhere",
                    }}
                  >
                    {sample}
                  </div>
                ))}
              </div>

              <section className="mt-5 rounded-lg border border-line p-4">
                <h3 className="qz-label">{t.licenseTitle}</h3>
                <dl className="mt-3 space-y-2.5 text-[12.5px]">
                  <Row label={t.licenseDesigner} value={font.designer || font.manufacturer || "—"} />
                  <Row label={t.licensePublisher} value={font.manufacturer || "—"} />
                  <div className="flex gap-3">
                    <dt className="w-[86px] shrink-0 text-muted">{t.licenseCopyright}</dt>
                    <dd className="min-w-0 flex-1">
                      <span className="rounded border border-line px-1.5 py-[1px] text-[11.5px]">
                        {t.licenseBadges[font.license_badge]}
                      </span>
                      <p className="mt-2 whitespace-pre-line break-words text-[12px] leading-relaxed text-muted" dir="auto">
                        {font.copyright || font.license_text || t.licenseNone}
                      </p>
                      {font.license_text && font.copyright && (
                        <p className="mt-2 line-clamp-4 whitespace-pre-line break-words text-[11.5px] leading-relaxed text-muted/80" dir="auto">
                          {font.license_text}
                        </p>
                      )}
                      {font.license_url && (
                        <button
                          type="button"
                          onClick={() => openLicense(font.license_url)}
                          className="mt-2 inline-flex items-center gap-1 text-[12px] text-ink underline decoration-line-strong underline-offset-2 hover:decoration-ink"
                        >
                          <ExternalLink size={12} />
                          {t.licenseOpen}
                        </button>
                      )}
                    </dd>
                  </div>
                </dl>
              </section>

              <details className="mt-4 rounded-lg border border-line px-4 py-3">
                <summary className="flex cursor-pointer list-none items-center gap-1.5 text-[12.5px] text-muted">
                  <ChevronRight size={13} className="transition-transform [details[open]_&]:rotate-90" />
                  {t.technicalDetails}
                </summary>
                <dl className="mt-3 space-y-2 text-[12px]">
                  <Row label={t.filePath} value={font.path} mono />
                  <Row label={t.fileHash} value={shortHash(font.sha256)} mono />
                  <Row label={t.fileSize} value={`${formatBytes(font.file_size_bytes)} · ${font.file_ext}`} />
                  <Row label={t.faces} value={String(font.face_count)} />
                  <Row label={t.style} value={font.postscript_name || font.style_name} />
                </dl>
              </details>
            </div>

            <div className="flex items-center gap-2 border-t border-line px-5 py-3">
              {installed ? (
                <>
                  <span className="flex h-9 flex-1 items-center justify-center gap-1.5 rounded-md border border-line-strong text-[12.5px]">
                    <Check size={13} /> {t.installedBadge}
                  </span>
                  <button type="button" className="qz-btn h-9" onClick={() => onUninstall(font)}>
                    <Trash2 size={13} />
                    {t.uninstall}
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  className="qz-btn h-9 flex-1"
                  data-variant="primary"
                  disabled={busy}
                  onClick={() => onInstall(font)}
                >
                  <Download size={13} />
                  {busy ? t.installing : t.install}
                </button>
              )}
              {!hideReveal && (
                <button type="button" className="qz-btn h-9" onClick={() => onReveal(font)}>
                  <FolderOpen size={13} />
                  {t.reveal}
                </button>
              )}
            </div>
          </m.aside>
        </>
      )}
    </AnimatePresence>
  );
}

function Row({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex gap-3">
      <dt className="w-[86px] shrink-0 text-muted">{label}</dt>
      <dd
        className={`min-w-0 flex-1 text-ink/90 ${mono ? "font-code text-[11.5px] break-all" : "break-words"}`}
        dir="ltr"
        style={{ textAlign: "start" }}
      >
        {value}
      </dd>
    </div>
  );
}
