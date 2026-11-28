import { useEffect, useRef, useState } from "react";
import { motion, useReducedMotion } from "motion/react";

type Lang = "ar" | "en";
type Stage = "starting" | "scanning" | "ready";

const params = new URLSearchParams(window.location.search);
const lang: Lang = params.get("lang") === "en" ? "en" : "ar";
const themeParam = params.get("theme");
const theme: "light" | "dark" =
  themeParam === "light" || themeParam === "dark"
    ? themeParam
    : document.documentElement.getAttribute("data-theme") === "light"
      ? "light"
      : "dark";
const token = params.get("t") || "";

const COPY = {
  ar: {
    badge: "قاسمز",
    line1: "QASSIMZ",
    line2: "FONTs",
    status: {
      starting: "جارٍ تشغيل المحرّك المحلي…",
      scanning: "جارٍ فحص الخطوط…",
      ready: "على وشك الجهوزية…",
    } as Record<Stage, string>,
    rights: "© 2026 QASSIMZ. جميع الحقوق محفوظة.",
    version: "الإصدار 0.1.0",
    footer: "منظومة قاسمز الإبداعية",
  },
  en: {
    badge: "QASSIMZ",
    line1: "QASSIMZ",
    line2: "FONTs",
    status: {
      starting: "Starting local engine…",
      scanning: "Scanning fonts…",
      ready: "Almost ready…",
    } as Record<Stage, string>,
    rights: "© 2026 QASSIMZ. All rights reserved.",
    version: "Version 0.1.0",
    footer: "QASSIMZ Creative Suite",
  },
};

const t = COPY[lang];
const PROGRESS: Record<Stage, number> = { starting: 0.28, scanning: 0.68, ready: 1 };

export default function SplashApp() {
  const reduce = useReducedMotion();
  const [stage, setStage] = useState<Stage>("starting");
  const [exiting, setExiting] = useState(false);
  const readySent = useRef(false);

  useEffect(() => {
    const root = document.documentElement;
    root.setAttribute("dir", lang === "ar" ? "rtl" : "ltr");
    root.setAttribute("lang", lang);
    root.setAttribute("data-theme", theme);
    root.style.background = theme === "light" ? "#F7F6F2" : "#111215";
  }, []);

  // Tell Python the splash is painted so it can show this window.
  useEffect(() => {
    const api = (window as unknown as { pywebview?: { api?: Record<string, unknown> } }).pywebview?.api;
    const fn = api?.splash_ready as (() => unknown) | undefined;
    try {
      fn?.();
    } catch {
      /* browser preview: no bridge */
    }
  }, []);

  // Follow the real boot stages.
  useEffect(() => {
    let cancelled = false;
    const poll = async () => {
      try {
        const res = await fetch(`/api/boot_status?t=${encodeURIComponent(token)}`, { cache: "no-store" });
        if (!res.ok) return;
        const data = (await res.json()) as { stage?: Stage };
        if (cancelled || !data.stage) return;
        setStage(data.stage);
      } catch {
        /* keep the last known stage */
      }
    };
    void poll();
    const timer = window.setInterval(poll, 320);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  // The main window calls this once the UI is ready; fade, then let Python swap windows.
  useEffect(() => {
    (window as unknown as { __qzExit?: () => void }).__qzExit = () => setExiting(true);
    return () => {
      delete (window as unknown as { __qzExit?: () => void }).__qzExit;
    };
  }, []);

  useEffect(() => {
    if (stage !== "ready" || readySent.current) return;
    readySent.current = true;
    const api = (window as unknown as { pywebview?: { api?: Record<string, unknown> } }).pywebview?.api;
    const fn = api?.splash_stage as ((stage: string) => unknown) | undefined;
    try {
      fn?.("ready");
    } catch {
      /* browser preview */
    }
  }, [stage]);

  const ease = [0.22, 1, 0.36, 1] as const;
  const enter = (delay: number) => ({
    initial: { opacity: 0, y: reduce ? 0 : 10 },
    animate: { opacity: 1, y: 0 },
    transition: { duration: reduce ? 0 : 0.45, delay: reduce ? 0 : delay, ease },
  });

  return (
    <motion.div
      className={`qz-splash${exiting ? " qz-splash__exit" : ""}`}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: reduce ? 0 : 0.2 }}
      style={{ flexDirection: lang === "ar" ? "row-reverse" : "row" }}
    >
      <div className="qz-splash__info">
        <motion.div className="qz-splash__brand" {...enter(0.05)}>
          <img className="qz-splash__logo" src="./logo.svg" alt="" draggable={false} />
          <span className="qz-splash__badge">{t.badge}</span>
        </motion.div>

        <div className="qz-splash__title-wrap">
          <h1 className="qz-splash__title">
            <span className="qz-splash__title-line" dir="ltr">
              <motion.span
                className="qz-splash__title-q"
                initial={reduce ? false : { opacity: 0, scale: 0.85, rotate: -6 }}
                animate={{ opacity: 1, scale: 1, rotate: 0 }}
                transition={{ duration: 0.28, ease, delay: reduce ? 0 : 0.1 }}
                style={{ willChange: "transform, opacity" }}
              >
                Q
              </motion.span>
              <motion.span
                initial={reduce ? false : { opacity: 0, clipPath: "inset(0 100% 0 0%)" }}
                animate={{ opacity: 1, clipPath: "inset(0 0% 0 0%)" }}
                transition={{ duration: 0.26, ease, delay: reduce ? 0 : 0.26 }}
                style={{ willChange: "transform, opacity" }}
              >
                ASSIMZ
              </motion.span>
            </span>
            <motion.span
              className="qz-splash__title-sub"
              initial={reduce ? false : { opacity: 0, clipPath: "inset(0 100% 0 0%)" }}
              animate={{ opacity: 1, clipPath: "inset(0 0% 0 0%)" }}
              transition={{ duration: 0.24, ease, delay: reduce ? 0 : 0.4 }}
              style={{ willChange: "transform, opacity" }}
            >
              {t.line2}
            </motion.span>
          </h1>
        </div>

        <motion.div className="qz-splash__status" {...enter(0.2)}>
          <motion.p
            className="qz-splash__status-text"
            key={stage}
            initial={{ opacity: 0, y: reduce ? 0 : 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: reduce ? 0 : 0.3, ease }}
          >
            {t.status[stage]}
          </motion.p>
          <div className="qz-splash__track">
            <motion.div
              className="qz-splash__fill"
              initial={{ scaleX: PROGRESS.starting }}
              animate={{ scaleX: PROGRESS[stage] }}
              transition={{ duration: reduce ? 0 : 0.5, ease }}
            />
          </div>
          <div className="qz-splash__meta" style={{ marginTop: 10 }}>
            <span>{t.rights}</span>
            <span dir="auto">{t.version}</span>
          </div>
        </motion.div>

        <motion.div className="qz-splash__footer" {...enter(0.28)}>
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <rect x="3" y="3" width="18" height="18" rx="5" stroke="currentColor" strokeWidth="1.6" />
            <path d="M8 15V9h5M8 12h4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
          </svg>
          <span>{t.footer}</span>
        </motion.div>
      </div>

      <div className="qz-splash__art">
        <div className="qz-splash__art-inner">
          <svg className="qz-splash__art-svg" viewBox="0 0 300 372" fill="none" aria-hidden="true">
            <defs>
              <linearGradient id="qzFade" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--qz-splash-accent)" stopOpacity="0.9" />
                <stop offset="100%" stopColor="var(--qz-splash-accent)" stopOpacity="0.06" />
              </linearGradient>
            </defs>

            <g opacity="0.35" stroke="var(--qz-splash-line)" strokeWidth="1">
              {Array.from({ length: 7 }).map((_, i) => (
                <line key={`h${i}`} x1="0" y1={24 + i * 46} x2="300" y2={24 + i * 46} />
              ))}
              {Array.from({ length: 5 }).map((_, i) => (
                <line key={`v${i}`} x1={30 + i * 60} y1="0" x2={30 + i * 60} y2="372" />
              ))}
            </g>

            <motion.g
              animate={reduce ? undefined : { y: [0, -7, 0] }}
              transition={{ duration: 6.5, repeat: Infinity, ease: "easeInOut" }}
              style={{ willChange: "transform" }}
            >
              <circle cx="150" cy="168" r="78" stroke="var(--qz-splash-accent)" strokeOpacity="0.5" strokeWidth="1.2" />
              <circle cx="150" cy="168" r="54" stroke="var(--qz-splash-line)" strokeWidth="1.2" />
              <path d="M150 40v256" stroke="var(--qz-splash-line)" strokeWidth="1" />
              <path d="M22 168h256" stroke="var(--qz-splash-line)" strokeWidth="1" />
              <g stroke="var(--qz-splash-accent)" strokeWidth="12" strokeLinecap="butt">
                <path d="M96 96h108" strokeOpacity="0.85" />
                <path d="M96 128h72" strokeOpacity="0.55" />
                <path d="M96 160h96" strokeOpacity="0.72" />
                <path d="M96 192h56" strokeOpacity="0.34" />
                <path d="M96 224h84" strokeOpacity="0.6" />
              </g>
            </motion.g>

            <g stroke="var(--qz-splash-line)" strokeWidth="1">
              <rect x="28" y="300" width="118" height="8" rx="4" />
              <rect x="28" y="318" width="186" height="8" rx="4" />
              <rect x="28" y="336" width="74" height="8" rx="4" />
            </g>

            <motion.rect
              x="-80"
              y="0"
              width="80"
              height="372"
              fill="var(--qz-splash-accent)"
              fillOpacity="0.07"
              animate={reduce ? undefined : { x: [-80, 300] }}
              transition={{ duration: 3.4, repeat: Infinity, ease: "easeInOut" }}
              style={{ willChange: "transform" }}
            />
          </svg>
        </div>
      </div>
    </motion.div>
  );
}
