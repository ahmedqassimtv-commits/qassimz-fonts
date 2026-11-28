import { useEffect, useRef } from "react";
import { useVirtualizer } from "@tanstack/react-virtual";
import type { FontRecord, Lang, Tab } from "../lib/types";
import type { Strings } from "../lib/i18n";
import { sampleFor } from "../lib/format";
import { FontRow } from "./FontRow";
import type { ViewMode } from "./SpecimenControlDock";

interface VirtualFontListProps {
  fonts: FontRecord[];
  t: Strings;
  lang: Lang;
  tab: Tab;
  size: number;
  view: ViewMode;
  specimenAr: string;
  specimenEn: string;
  installed: Set<string>;
  busy: Set<string>;
  uploading: Set<string>;
  onInstall: (font: FontRecord) => void;
  onUpload: (font: FontRecord) => void;
  onUninstall: (font: FontRecord) => void;
  onPreview: (font: FontRecord) => void;
  onReveal: (font: FontRecord) => void;
}

export function VirtualFontList({
  fonts,
  t,
  lang,
  tab,
  size,
  view,
  specimenAr,
  specimenEn,
  installed,
  busy,
  uploading,
  onInstall,
  onUpload,
  onUninstall,
  onPreview,
  onReveal,
}: VirtualFontListProps) {
  const parentRef = useRef<HTMLDivElement>(null);
  const columns = view === "grid" ? 2 : 1;
  const rowCount = Math.ceil(fonts.length / columns);
  const specimen = view === "grid" ? Math.min(Math.max(size, 16), 34) : Math.min(Math.max(size, 16), 72);
  const rowHeight =
    view === "grid" ? Math.round(specimen * 1.65 * 2 + 112) : Math.round(specimen * 1.65 + 92);

  const virtualizer = useVirtualizer({
    count: rowCount,
    getScrollElement: () => parentRef.current,
    estimateSize: () => rowHeight,
    overscan: 6,
  });

  useEffect(() => {
    virtualizer.measure();
  }, [rowHeight, virtualizer]);

  return (
    <div
      ref={parentRef}
      className="qz-scroll-fade relative z-10 min-h-0 flex-1 overflow-y-auto px-5 pt-3"
    >
      <div style={{ height: virtualizer.getTotalSize() + 56, position: "relative", width: "100%", paddingBottom: 56 }}>
        {virtualizer.getVirtualItems().map((item) => {
          const start = item.index * columns;
          const slice = fonts.slice(start, start + columns);
          if (slice.length === 0) return null;
          return (
            <div
              key={item.key}
              style={{
                position: "absolute",
                top: 0,
                insetInlineStart: 0,
                width: "100%",
                height: item.size,
                transform: `translateY(${item.start}px)`,
                display: "grid",
                gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))`,
                gap: 10,
                paddingBottom: 2,
              }}
            >
              {slice.map((font) => (
                <FontRow
                  key={font.sha256}
                  font={font}
                  t={t}
                  lang={lang}
                  tab={tab}
                  size={size}
                  specimen={sampleFor(font, specimenAr, specimenEn)}
                  installed={installed.has(font.sha256)}
                  busy={busy.has(font.sha256)}
              uploading={uploading.has(font.sha256)}
                  variant={view === "grid" ? "card" : "row"}
                  onInstall={() => onInstall(font)}
                  onUpload={() => onUpload(font)}
                  onUninstall={() => onUninstall(font)}
                  onPreview={() => onPreview(font)}
                  onReveal={() => onReveal(font)}
                  style={{ height: item.size - 2 }}
                />
              ))}
            </div>
          );
        })}
      </div>
    </div>
  );
}
