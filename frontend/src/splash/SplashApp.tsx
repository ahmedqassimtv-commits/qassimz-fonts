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
      starting: "جارٍ تجهيز مكتبتك…",
      scanning: "جارٍ قراءة الخطوط…",
      ready: "أوشكنا على الانتهاء…",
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
      starting: "Preparing your library…",
      scanning: "Loading typefaces…",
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
    // Arabic keeps the same left-to-right composition as English; only the strings change.
    root.setAttribute("dir", "ltr");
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
    >
      <div className="qz-splash__info">
        <motion.div className="qz-splash__brand" {...enter(0.05)}>
          <motion.img
            className="qz-splash__logo"
            src="./logo.svg"
            alt=""
            draggable={false}
            initial={reduce ? false : { opacity: 0, scale: 0.85, rotate: -6 }}
            animate={{ opacity: 1, scale: 1, rotate: 0 }}
            transition={{ duration: 0.28, ease, delay: reduce ? 0 : 0.05 }}
            style={{ willChange: "transform, opacity" }}
          />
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
            <span dir="auto">{t.status[stage]}</span>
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
            <span dir="auto">{t.rights}</span>
            <span dir="auto">{t.version}</span>
          </div>
        </motion.div>

        <motion.div className="qz-splash__footer" {...enter(0.28)}>
          <img className="qz-splash__suite" src="./suite-logo.svg" alt="" draggable={false} />
          <span dir="auto">{t.footer}</span>
        </motion.div>
      </div>

      <div className="qz-splash__art">
        <div className="qz-splash__art-inner">
          <svg className="qz-splash__art-svg" viewBox="0 0 302 372" fill="none" aria-hidden="true">
            <defs>
              <radialGradient id="qzGlow" cx="56%" cy="40%" r="64%">
                <stop offset="0%" stopColor="#F59E0B" stopOpacity="0.15" />
                <stop offset="100%" stopColor="#F59E0B" stopOpacity="0" />
              </radialGradient>
              <linearGradient id="qzAa" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#FBBF24" />
                <stop offset="100%" stopColor="#F59E0B" />
              </linearGradient>
              <pattern id="qzGrid" width="24" height="24" patternUnits="userSpaceOnUse">
                <path d="M24 0H0V24" fill="none" stroke="var(--qz-art-grid)" strokeWidth="0.75" />
              </pattern>
              <radialGradient id="qzFade" cx="50%" cy="46%" r="74%">
                <stop offset="40%" stopColor="#FFFFFF" stopOpacity="1" />
                <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0" />
              </radialGradient>
              <mask id="qzGridMask">
                <rect x="0" y="0" width="302" height="372" fill="url(#qzFade)" />
              </mask>
            </defs>

            <rect x="0" y="0" width="302" height="372" fill="url(#qzGlow)" />
            <rect x="0" y="0" width="302" height="372" fill="url(#qzGrid)" mask="url(#qzGridMask)" />

            {/* metric guides: ascender, cap height, x-height, descender */}
            <g stroke="var(--qz-art-guide)" strokeWidth="0.75">
              <line x1="16" y1="80" x2="286" y2="80" />
              <line x1="16" y1="114" x2="286" y2="114" />
              <line x1="16" y1="180" x2="286" y2="180" />
              <line x1="16" y1="276" x2="286" y2="276" />
            </g>
            <line x1="16" y1="236" x2="286" y2="236" stroke="#F59E0B" strokeOpacity="0.24" strokeWidth="0.75" />

            <motion.g
              animate={reduce ? undefined : { y: [0, -5, 0] }}
              transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
              style={{ willChange: "transform" }}
            >
              <text
                x="18"
                y="236"
                direction="ltr"
                unicodeBidi="isolate"
                fontFamily="'Geist Sans', system-ui, sans-serif"
                fontWeight={700}
                fontSize="116"
                fill="url(#qzAa)"
                fillOpacity="0.95"
              >
                Aa
              </text>
              <text
                x="180"
                y="266"
                direction="ltr"
                unicodeBidi="isolate"
                fontFamily="'IBM Plex Sans Arabic', system-ui, sans-serif"
                fontWeight={600}
                fontSize="100"
                fill="#F59E0B"
                fillOpacity="0.5"
              >
                ق
              </text>
            </motion.g>

            {/* specimen rule with tick marks */}
            <g stroke="var(--qz-art-guide)" strokeWidth="0.75">
              <line x1="16" y1="318" x2="286" y2="318" />
              <line x1="16" y1="318" x2="16" y2="326" />
              <line x1="106" y1="318" x2="106" y2="324" />
              <line x1="196" y1="318" x2="196" y2="326" />
              <line x1="286" y1="318" x2="286" y2="324" />
            </g>
          </svg>
        </div>
      </div>
    </motion.div>
  );
}
