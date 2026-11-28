import type { CSSProperties } from "react";
import { useEffect, useRef, useState } from "react";
import { computePosition, flip, offset, shift } from "@floating-ui/dom";
import { Check, Download, FolderOpen, MoreHorizontal, ScanEye, Trash2, Upload } from "lucide-react";
import type { FontRecord, Lang, Tab } from "../lib/types";
import type { Strings } from "../lib/i18n";
import { directionFor, formatBytes, languageLabel } from "../lib/format";
import { ensureFontFace, familyStack } from "../lib/fonts";

export type FontRowVariant = "row" | "card";

interface FontRowProps {
  font: FontRecord;
  t: Strings;
  lang: Lang;
  tab: Tab;
  size: number;
  specimen: string;
  installed: boolean;
  busy: boolean;
  variant: FontRowVariant;
  onInstall: () => void;
  onUpload: () => void;
  uploading: boolean;
  onUninstall: () => void;
  onPreview: () => void;
  onReveal: () => void;
  style: CSSProperties;
}

export function FontRow({
  font,
  t,
  lang,
  tab,
  size,
  specimen,
  installed,
  busy,
  variant,
  onInstall,
  onUpload,
  uploading,
  onUninstall,
  onPreview,
  onReveal,
  style,
}: FontRowProps) {
  const [family, setFamily] = useState<string | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setFamily(ensureFontFace(font.sha256));
  }, [font.sha256]);

  useEffect(() => {
    if (!menuOpen) return;
    const place = async () => {
      if (!buttonRef.current || !menuRef.current) return;
      const { x, y } = await computePosition(buttonRef.current, menuRef.current, {
        placement: "bottom-end",
        strategy: "fixed",
        middleware: [offset(6), flip(), shift({ padding: 10 })],
      });
      if (menuRef.current) {
        menuRef.current.style.left = `${x}px`;
        menuRef.current.style.top = `${y}px`;
      }
    };
    void place();
    const onDocClick = (event: MouseEvent) => {
      if (menuRef.current?.contains(event.target as Node)) return;
      if (buttonRef.current?.contains(event.target as Node)) return;
      setMenuOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [menuOpen]);

  const stack = familyStack(family, font.family_name);
  const direction = directionFor(font);
  const isCard = variant === "card";
  const specimenSize = isCard ? Math.min(Math.max(size, 16), 34) : Math.min(Math.max(size, 16), 72);

  return (
    <div
      className={`group h-full ${isCard ? "qz-card flex flex-col p-4" : "qz-row flex flex-col justify-center px-3 pb-3 pt-2.5"}`}
      style={style}
    >
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
            <span className="inline-flex items-baseline gap-x-1.5 min-w-0" dir="ltr">
              <h3 className="truncate text-[13.5px] font-semibold tracking-[0.01em]">
                {font.family_name}
              </h3>
              <span className="truncate text-[12px] text-muted">
                {font.style_name}
              </span>
            </span>
            {font.license_badge !== "unknown" && (
              <span className="rounded border border-line px-1.5 py-[1px] text-[11px] text-muted">
                {t.licenseBadges[font.license_badge]}
              </span>
            )}
          </div>
          <div className="mt-1 flex items-center gap-1.5 text-[12px] text-muted">
            <span dir="ltr">{formatBytes(font.file_size_bytes)}</span>
            <span className="opacity-40">·</span>
            <span dir="ltr" className="font-code uppercase">
              {font.file_ext.replace(".", "")}
            </span>
            <span className="opacity-40">·</span>
            <span>{languageLabel(font, lang)}</span>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-1">
          {installed ? (
            <span className="inline-flex h-7 items-center gap-1 rounded-md border border-line px-2 text-[11.5px] text-ink">
              <Check size={12} />
              {t.installedBadge}
            </span>
          ) : (
            <button
              type="button"
              className="qz-btn h-7 px-2.5 text-[11.5px]"
              disabled={busy}
              onClick={onInstall}
              title={t.install}
            >
              <Download size={12} />
              {busy ? t.installing : t.install}
            </button>
          )}
          {tab === "local" && (
            <button
              type="button"
              className="qz-btn h-7 px-2.5 text-[11.5px]"
              disabled={uploading}
              onClick={onUpload}
              title={t.uploadToAccount}
            >
              <Upload size={12} />
              {uploading ? t.uploadingOne : t.uploadToAccount}
            </button>
          )}
          <button
            ref={buttonRef}
            type="button"
            className="qz-btn h-7 w-7 px-0"
            data-variant="ghost"
            aria-label="More"
            onClick={() => setMenuOpen((value) => !value)}
          >
            <MoreHorizontal size={14} />
          </button>
        </div>
      </div>

      <div
        className={isCard ? "qz-specimen-wrap mt-auto pt-2" : "qz-specimen"}
        style={{
          fontFamily: stack,
          fontSize: specimenSize,
          direction,
          textAlign: direction === "rtl" ? "right" : "left",
          lineHeight: 1.65,
          unicodeBidi: "isolate",
          minHeight: isCard ? undefined : Math.round(specimenSize * 1.65),
          display: isCard ? "-webkit-box" : undefined,
          WebkitLineClamp: isCard ? 2 : undefined,
          WebkitBoxOrient: isCard ? "vertical" : undefined,
        }}
      >
        {specimen}
      </div>

      {menuOpen && (
        <div ref={menuRef} className="qz-menu" style={{ position: "fixed", left: 0, top: 0 }} role="menu">
          <button type="button" className="qz-menu-item" onClick={() => { setMenuOpen(false); onPreview(); }}>
            <ScanEye size={14} /> {t.preview}
          </button>
          <button type="button" className="qz-menu-item" onClick={() => { setMenuOpen(false); onReveal(); }}>
            <FolderOpen size={14} /> {t.reveal}
          </button>
          {installed && (
            <>
              <div className="qz-divider" />
              <button
                type="button"
                className="qz-menu-item"
                data-danger="true"
                onClick={() => { setMenuOpen(false); onUninstall(); }}
              >
                <Trash2 size={14} /> {t.uninstall}
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
}
