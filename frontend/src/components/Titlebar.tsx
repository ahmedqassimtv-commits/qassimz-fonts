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

/** QASSIMZ FONTs lockup: the Q lands first, then the rest reveals from behind it. */
function BrandLockup({ lang }: { lang: Lang }) {
  const reduce = useReducedMotion();
  const base = { opacity: 1, x: 0, scale: 1, rotate: 0, clipPath: "inset(0 0% 0 0%)" };
  const hiddenFrom = (from: string) => (reduce ? base : { opacity: 0, clipPath: from });

  if (lang === "ar") {
    return (
      <div className="flex items-baseline gap-1.5" dir="rtl">
        <m.span
          className="inline-block text-[13px] font-semibold tracking-[0.01em]"
          initial={hiddenFrom("inset(0 0 0 100%)")}
          animate={{ ...base, transition: { duration: 0.24, ease: EASE } }}
          style={{ willChange: "transform, opacity" }}
        >
          قاسمز
        </m.span>
        <m.span
          className="inline-block text-[10.5px] font-medium tracking-[0.16em] text-muted"
          dir="ltr"
          initial={hiddenFrom("inset(0 0 0 100%)")}
          animate={{ ...base, transition: { duration: 0.22, delay: 0.16, ease: EASE } }}
          style={{ willChange: "transform, opacity" }}
        >
          FONTs
        </m.span>
      </div>
    );
  }

  return (
    <div className="flex items-baseline" dir="ltr">
      <m.span
        className="inline-block origin-left text-[13px] font-semibold tracking-[0.01em]"
        initial={reduce ? base : { opacity: 0, scale: 0.85, rotate: -6 }}
        animate={{ ...base, transition: { duration: 0.26, ease: EASE } }}
        style={{ willChange: "transform, opacity" }}
      >
        Q
      </m.span>
      <m.span
        className="inline-block text-[13px] font-semibold tracking-[0.01em]"
        initial={hiddenFrom("inset(0 100% 0 0%)")}
        animate={{ ...base, transition: { duration: 0.24, delay: 0.18, ease: EASE } }}
        style={{ willChange: "transform, opacity" }}
      >
        ASSIMZ
      </m.span>
      <m.span
        className="inline-block text-[10.5px] font-medium tracking-[0.16em] text-muted"
        initial={hiddenFrom("inset(0 100% 0 0%)")}
        animate={{ ...base, transition: { duration: 0.22, delay: 0.3, ease: EASE } }}
        style={{ willChange: "transform, opacity" }}
      >
        &nbsp;FONTs
      </m.span>
    </div>
  );
}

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
  const [accountOpen, setAccountOpen] = useState(false);
  const labels: Record<Tab, string> = t.tabs;

  return (
    <header className="qz-drag relative z-30 flex h-12 shrink-0 items-center justify-between border-b border-line px-3">
      {/* wordmark */}
      <div className="flex items-center gap-2.5 ps-1">
        <img
          src="./logo.svg"
          alt=""
          className="h-[30px] w-[30px] shrink-0 select-none"
          draggable={false}
        />
        <BrandLockup lang={lang} />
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
