import type { ReactNode } from "react";
import { useEffect } from "react";
import { Command } from "cmdk";
import { AnimatePresence, m } from "motion/react";
import { Cloud, Languages, Moon, RefreshCw, Search, Sparkles } from "lucide-react";
import type { FontRecord, Lang } from "../lib/types";
import type { Strings } from "../lib/i18n";
import { formatBytes } from "../lib/format";

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  fonts: FontRecord[];
  t: Strings;
  lang: Lang;
  onPreview: (font: FontRecord) => void;
  onRescan: () => void;
  onToggleTheme: () => void;
  onToggleLang: () => void;
  onSystemFonts: () => void;
  onCloud: () => void;
}

export function CommandPalette({
  open,
  onClose,
  fonts,
  t,
  lang,
  onPreview,
  onRescan,
  onToggleTheme,
  onToggleLang,
  onSystemFonts,
  onCloud,
}: CommandPaletteProps) {
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <>
          <m.div
            className="qz-overlay"
            initial={false}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.14 }}
            onClick={onClose}
          />
          <m.div
            className="fixed inset-x-0 top-[12vh] z-50 mx-auto w-[min(620px,92vw)] overflow-hidden rounded-2xl border border-line-strong"
            style={{ background: "var(--surface)", boxShadow: "var(--shadow)" }}
            initial={false}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.99 }}
            transition={{ duration: 0.18, ease: "easeOut" }}
          >
            <Command label={t.palettePlaceholder} loop>
              <div className="flex items-center gap-2 border-b border-line px-4">
                <Search size={15} className="text-muted" />
                <Command.Input
                  autoFocus
                  placeholder={t.palettePlaceholder}
                  className="h-12 flex-1 bg-transparent text-[13.5px] outline-none placeholder:text-muted"
                />
                <span className="qz-kbd">ESC</span>
              </div>
              <Command.List className="max-h-[380px] overflow-y-auto p-2">
                <Command.Empty className="px-3 py-8 text-center text-[12px] text-muted">
                  {t.noResults}
                </Command.Empty>
                <Command.Group
                  heading={t.paletteFonts}
                  className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-2 [&_[cmdk-group-heading]]:text-[10px] [&_[cmdk-group-heading]]:uppercase [&_[cmdk-group-heading]]:tracking-[0.18em] [&_[cmdk-group-heading]]:text-muted"
                >
                  {fonts.slice(0, 8).map((font) => (
                    <Command.Item
                      key={font.sha256}
                      value={`${font.family_name} ${font.style_name} ${font.file_name}`}
                      onSelect={() => {
                        onPreview(font);
                        onClose();
                      }}
                      className="flex cursor-default items-center gap-2 rounded-lg px-2.5 py-2 text-[12.5px] text-ink data-[selected=true]:bg-[var(--accent-soft)]"
                    >
                      <Sparkles size={13} className="text-muted" />
                      <span className="truncate" dir="auto">
                        {font.family_name}
                      </span>
                      <span className="truncate text-[11px] text-muted" dir="auto">
                        {font.style_name}
                      </span>
                      <span className="ms-auto text-[10.5px] text-muted" dir="ltr">
                        {formatBytes(font.file_size_bytes)}
                      </span>
                    </Command.Item>
                  ))}
                </Command.Group>

                <Command.Group
                  heading={t.paletteCommands}
                  className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-2 [&_[cmdk-group-heading]]:text-[10px] [&_[cmdk-group-heading]]:uppercase [&_[cmdk-group-heading]]:tracking-[0.18em] [&_[cmdk-group-heading]]:text-muted"
                >
                  <CommandItem icon={<RefreshCw size={13} />} label={t.commandRescan} onSelect={() => { onRescan(); onClose(); }} />
                  <CommandItem icon={<Moon size={13} />} label={t.commandTheme} onSelect={() => { onToggleTheme(); onClose(); }} />
                  <CommandItem icon={<Languages size={13} />} label={t.commandLang} onSelect={() => { onToggleLang(); onClose(); }} />
                  <CommandItem icon={<Sparkles size={13} />} label={t.commandSystemFonts} onSelect={() => { onSystemFonts(); onClose(); }} />
                  <CommandItem icon={<Cloud size={13} />} label={t.commandCloud} onSelect={() => { onCloud(); onClose(); }} />
                </Command.Group>
              </Command.List>
              <div className="flex items-center gap-3 border-t border-line px-4 py-2 text-[10.5px] text-muted">
                <span dir="ltr">↑↓</span>
                <span dir="ltr">↵</span>
                <span className="ms-auto">{lang === "ar" ? "اختصارات لوحة المفاتيح" : "Keyboard shortcuts"}</span>
              </div>
            </Command>
          </m.div>
        </>
      )}
    </AnimatePresence>
  );
}

function CommandItem({ icon, label, onSelect }: { icon: ReactNode; label: string; onSelect: () => void }) {
  return (
    <Command.Item
      value={label}
      onSelect={onSelect}
      className="flex cursor-default items-center gap-2 rounded-lg px-2.5 py-2 text-[12.5px] text-ink data-[selected=true]:bg-[var(--accent-soft)]"
    >
      <span className="text-muted">{icon}</span>
      {label}
    </Command.Item>
  );
}
