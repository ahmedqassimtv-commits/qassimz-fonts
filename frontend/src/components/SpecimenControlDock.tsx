import type { ReactNode } from "react";
import { CloudUpload, LayoutGrid, RefreshCw, Rows3, Search, X } from "lucide-react";
import type { Filter, Lang } from "../lib/types";
import type { Strings } from "../lib/i18n";

export type ViewMode = "rows" | "grid";

interface SpecimenControlDockProps {
  t: Strings;
  lang: Lang;
  query: string;
  onQuery: (value: string) => void;
  text: string;
  onText: (value: string) => void;
  size: number;
  onSize: (value: number) => void;
  filter: Filter;
  onFilter: (value: Filter) => void;
  view: ViewMode;
  onView: (value: ViewMode) => void;
  scanning: boolean;
  onRescan: () => void;
  syncing: boolean;
  syncProgress: number;
  onSync: () => void;
  onOpenPalette: () => void;
}

const filterKeys: Filter[] = ["all", "ar", "en", "installed"];

export function SpecimenControlDock({
  t,
  lang,
  query,
  onQuery,
  text,
  onText,
  size,
  onSize,
  filter,
  onFilter,
  view,
  onView,
  scanning,
  onRescan,
  syncing,
  syncProgress,
  onSync,
  onOpenPalette,
}: SpecimenControlDockProps) {
  return (
    <section className="relative z-20 shrink-0 px-5 pt-4">
      <div
        className="qz-glass overflow-hidden rounded-xl border border-line"
        style={{ boxShadow: "var(--shadow)" }}
      >
        {/* row 1 — search, filters, view */}
        <div className="flex items-center gap-3 border-b border-line px-4 py-2">
          <Search size={14} className="shrink-0 text-muted" />
          <input
            id="library-search"
            value={query}
            onChange={(event) => onQuery(event.target.value)}
            placeholder={t.searchInLibrary}
            className="qz-input h-8 flex-1 text-[12.5px]"
            spellCheck={false}
            autoComplete="off"
            dir={lang === "ar" ? "rtl" : "ltr"}
          />
          {query && (
            <button type="button" onClick={() => onQuery("")} className="text-muted hover:text-ink" aria-label={t.close}>
              <X size={13} />
            </button>
          )}
          <button type="button" onClick={onOpenPalette} className="qz-kbd shrink-0" title={t.searchHint}>
            Ctrl K
          </button>

          <span className="mx-1 h-4 w-px shrink-0" style={{ background: "var(--line)" }} />

          <div className="flex shrink-0 items-center gap-0.5">
            {filterKeys.map((key) => (
              <button key={key} type="button" className="qz-chip" data-active={filter === key} onClick={() => onFilter(key)}>
                {t.filters[key]}
              </button>
            ))}
          </div>

          <span className="mx-1 h-4 w-px shrink-0" style={{ background: "var(--line)" }} />

          <div className="flex shrink-0 items-center gap-0.5">
            <ViewButton active={view === "rows"} label={t.viewRows} onClick={() => onView("rows")}>
              <Rows3 size={14} />
            </ViewButton>
            <ViewButton active={view === "grid"} label={t.viewGrid} onClick={() => onView("grid")}>
              <LayoutGrid size={14} />
            </ViewButton>
          </div>
        </div>

        {/* row 2 — live specimen and size */}
        <div className="flex items-center gap-4 px-4 py-2.5">
          <input
            id="specimen-input"
            value={text}
            onChange={(event) => onText(event.target.value)}
            placeholder={t.specimenPlaceholder}
            className="qz-input flex-1"
            style={{ fontSize: 25, lineHeight: 1.55 }}
            dir={lang === "ar" ? "rtl" : "ltr"}
            spellCheck={false}
            autoComplete="off"
            aria-label={t.specimenLabel}
          />
          <div className="flex shrink-0 items-center gap-2.5">
            <span className="qz-label">{t.size}</span>
            <input
              type="range"
              min={16}
              max={72}
              step={1}
              value={size}
              onChange={(event) => onSize(Number(event.target.value))}
              className="qz-range w-[104px]"
              aria-label={t.size}
            />
            <span className="w-6 text-end text-[11px] tabular-nums text-muted" dir="ltr">
              {size}
            </span>
            <button type="button" className="qz-btn" data-variant="outline" onClick={onRescan} disabled={scanning}>
              <RefreshCw size={12} className={scanning ? "animate-spin" : ""} />
              {scanning ? t.scanning : t.rescan}
            </button>
            <button type="button" className="qz-btn" data-variant="primary" onClick={onSync} disabled={syncing}>
              <CloudUpload size={12} className={syncing ? "animate-pulse" : ""} />
              {syncing ? `${t.syncing} ${syncProgress}%` : t.sync}
            </button>
          </div>
        </div>
        {syncing && (
          <div className="h-[2px] w-full" style={{ background: "var(--line)" }}>
            <div
              className="h-full transition-[width] duration-300"
              style={{ width: `${syncProgress}%`, background: "var(--accent)" }}
            />
          </div>
        )}
      </div>
    </section>
  );
}

function ViewButton({
  active,
  label,
  onClick,
  children,
}: {
  active: boolean;
  label: string;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      title={label}
      aria-label={label}
      aria-pressed={active}
      className="grid h-7 w-7 place-items-center rounded-[6px] border transition-colors"
      style={{
        borderColor: active ? "var(--line-strong)" : "transparent",
        background: active ? "var(--chip)" : "transparent",
        color: active ? "var(--ink)" : "var(--muted)",
      }}
    >
      {children}
    </button>
  );
}
