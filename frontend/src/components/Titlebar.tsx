import { useState } from "react";
import type { ReactNode } from "react";
import { m, useReducedMotion } from "motion/react";
import { CircleUserRound, Minus, Moon, Square, Sun, X } from "lucide-react";
import type { Lang, Tab, Theme } from "../lib/types";
import type { Strings } from "../lib/i18n";
import { AccountPopover } from "./AccountPopover";

interface TitlebarProps {
  t: Strings;
  theme: Theme;
  lang: Lang;
  tab: Tab;
  status: "loading" | "ready" | "error";
  onTab: (tab: Tab) => void;
  onToggleTheme: () => void;
  onToggleLang: () => void;
  onWindowAction: (action: "minimize" | "maximize" | "close") => void;
  onConnect: () => void;
}

const tabs: Tab[] = ["cloud", "local", "collections"];


const EASE = [0.22, 1, 0.36, 1] as const;

export function Titlebar({
  t,
  theme,
  lang,
  tab,
  status,
  onTab,
  onToggleTheme,
  onToggleLang,
  onWindowAction,
  onConnect,
}: TitlebarProps) {
  const reduce = useReducedMotion();
  const [accountOpen, setAccountOpen] = useState(false);
  const labels: Record<Tab, string> = t.tabs;

  return (
    <header className="qz-drag relative z-30 flex h-12 shrink-0 items-center justify-between border-b border-line px-3">
      {/* lockup: Fn icon | brand wordmark + sleek product pill */}
      <div className="flex items-center gap-2.5 ps-1">
        <m.img
          src="./logo.svg"
          alt="QASSIMZ FONTs"
          className="h-[26px] w-[26px] shrink-0 select-none"
          draggable={false}
          initial={reduce ? false : { opacity: 0, scale: 0.85, rotate: -6 }}
          animate={{ opacity: 1, scale: 1, rotate: 0 }}
          transition={{ duration: 0.26, ease: EASE }}
          style={{ willChange: "transform, opacity" }}
        />

        <span className="h-4 w-[1px] shrink-0 bg-line" aria-hidden="true" />

        <div className="flex items-center gap-2">
          {lang === "ar" ? (
            <>
              <m.span
                role="img"
                aria-label="قاسمز"
                className="qz-wordmark h-[17px] shrink-0 select-none"
                draggable={false}
                initial={reduce ? false : { opacity: 0, clipPath: "inset(0 0 0 100%)" }}
                animate={{ opacity: 1, clipPath: "inset(0 0% 0 0%)" }}
                transition={{ duration: 0.24, delay: reduce ? 0 : 0.14, ease: EASE }}
                style={{ willChange: "transform, opacity" }}
              />
              <m.span
                className="inline-flex h-[20px] items-center rounded-md border border-line px-2 text-[11px] font-semibold tracking-normal text-muted"
                style={{ background: "var(--surface-2, rgba(255,255,255,0.05))" }}
                initial={reduce ? false : { opacity: 0, scale: 0.92 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ duration: 0.22, delay: reduce ? 0 : 0.24, ease: EASE }}
              >
                الخطوط
              </m.span>
            </>
          ) : (
            <>
              <span
                className="inline-block text-[13px] font-bold tracking-[-0.02em] select-none"
                style={{ color: "var(--ink)" }}
                dir="ltr"
              >
                QASSIMZ
              </span>
              <m.span
                className="inline-flex h-[20px] items-center rounded-md border border-line px-1.5 text-[10px] font-semibold tracking-[0.08em] text-muted select-none"
                style={{ background: "var(--surface-2, rgba(255,255,255,0.05))" }}
                dir="ltr"
                initial={reduce ? false : { opacity: 0, scale: 0.92 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ duration: 0.22, delay: reduce ? 0 : 0.24, ease: EASE }}
              >
                FONTs
              </m.span>
            </>
          )}
        </div>
      </div>

      {/* tabs, optically centred */}
      <nav className="absolute left-1/2 flex h-12 -translate-x-1/2 items-stretch" aria-label={t.navTitle}>
        {tabs.map((id) => {
          const active = tab === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => onTab(id)}
              className="relative flex items-center px-3.5 text-[12.5px] transition-colors"
              style={{ color: active ? "var(--ink)" : "var(--muted)", fontWeight: active ? 600 : 450 }}
            >
              {labels[id]}
              {active && (
                <m.span
                  layoutId="tab-underline"
                  className="absolute inset-x-2 bottom-0 h-[2px] rounded-full"
                  style={{ background: "var(--accent)" }}
                  transition={{ duration: 0.22, ease: "easeOut" }}
                />
              )}
            </button>
          );
        })}
      </nav>

      {/* account, language, theme, window */}
      <div className="flex items-center gap-1">
        <button
          type="button"
          onClick={() => setAccountOpen((value) => !value)}
          className="qz-nodrag relative grid h-8 w-8 place-items-center rounded-full text-muted transition-colors hover:text-ink"
          aria-label={t.account}
          title={t.account}
        >
          <CircleUserRound size={16} />
          <span
            className="absolute end-1.5 top-1.5 h-1.5 w-1.5 rounded-full"
            style={{ background: status === "loading" ? "var(--muted)" : "var(--accent)" }}
          />
        </button>

        <button
          type="button"
          onClick={onToggleLang}
          title={t.languageSwitch}
          aria-label={t.languageSwitch}
          className="qz-nodrag flex h-8 items-center gap-1 px-2 text-[10.5px] font-semibold tracking-[0.08em] text-muted transition-colors hover:text-ink"
        >
          <span style={{ color: lang === "ar" ? "var(--ink)" : "var(--muted)" }}>AR</span>
          <span className="opacity-30">/</span>
          <span style={{ color: lang === "en" ? "var(--ink)" : "var(--muted)" }}>EN</span>
        </button>

        <button
          type="button"
          onClick={onToggleTheme}
          title={t.themeSwitch}
          aria-label={t.themeSwitch}
          className="qz-nodrag grid h-8 w-8 place-items-center rounded-full text-muted transition-colors hover:text-ink"
        >
          {theme === "light" ? <Moon size={14} /> : <Sun size={14} />}
        </button>

        <div className="qz-nodrag ms-1 flex items-center">
          <WindowButton label={t.minimize} onClick={() => onWindowAction("minimize")}>
            <Minus size={14} />
          </WindowButton>
          <WindowButton label={t.maximize} onClick={() => onWindowAction("maximize")}>
            <Square size={10} />
          </WindowButton>
          <WindowButton label={t.closeWindow} danger onClick={() => onWindowAction("close")}>
            <X size={14} />
          </WindowButton>
        </div>
      </div>

      <AccountPopover
        open={accountOpen}
        t={t}
        onClose={() => setAccountOpen(false)}
        onConnect={() => {
          setAccountOpen(false);
          onConnect();
        }}
      />
    </header>
  );
}

function WindowButton({
  children,
  label,
  onClick,
  danger,
}: {
  children: ReactNode;
  label: string;
  onClick: () => void;
  danger?: boolean;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={onClick}
      className={`grid h-12 w-[46px] place-items-center text-muted transition-colors ${
        danger ? "hover:bg-[#b3261e] hover:text-white" : "hover:bg-[var(--row-hover)] hover:text-ink"
      }`}
    >
      {children}
    </button>
  );
}
