import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { LazyMotion, MotionConfig, domAnimation } from "motion/react";
import { Cloud, FolderHeart, SearchX, Type } from "lucide-react";
import { api, ApiError } from "./lib/api";
import { strings } from "./lib/i18n";
import type { Filter, FontRecord, Lang, ScanStats, Settings, Tab, Theme, ToastMessage } from "./lib/types";
import { Titlebar } from "./components/Titlebar";
import { SpecimenControlDock } from "./components/SpecimenControlDock";
import type { ViewMode } from "./components/SpecimenControlDock";
import { VirtualFontList } from "./components/VirtualFontList";
import { PreviewDrawer } from "./components/PreviewDrawer";
import { CommandPalette } from "./components/CommandPalette";
import { Toasts } from "./components/Toasts";
import { EmptyState } from "./components/EmptyState";
import { CloudPanel } from "./components/CloudPanel";

const params = new URLSearchParams(window.location.search);
const paramTheme = params.get("theme");
const paramLang = params.get("lang");
const paramTab = params.get("tab");
const paramView = params.get("view");

const DEFAULT_SETTINGS: Settings = {
  theme: "dark",
  language: "ar",
  specimen_ar: "الخط الجميل يروي الحكاية قبل أن تُقرأ",
  specimen_en: "The quick brown fox jumps over the lazy dog",
  specimen_size: 34,
  show_system_fonts: false,
  font_dirs: [],
  last_tab: "local",
  cloud_url: "",
  cloud_anon_key: "",
  window: {},
};

export default function App() {
  const [fonts, setFonts] = useState<FontRecord[]>([]);
  const [stats, setStats] = useState<ScanStats | null>(null);
  const [version, setVersion] = useState("0.1.0");
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState("");

  const [theme, setTheme] = useState<Theme>("dark");
  const [lang, setLang] = useState<Lang>("ar");
  const [tab, setTab] = useState<Tab>("local");
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [view, setView] = useState<ViewMode>(paramView === "grid" ? "grid" : "rows");
  const [size, setSize] = useState(34);
  const [specimenAr, setSpecimenAr] = useState(DEFAULT_SETTINGS.specimen_ar);
  const [specimenEn, setSpecimenEn] = useState(DEFAULT_SETTINGS.specimen_en);

  const [installed, setInstalled] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState<Set<string>>(new Set());
  const [uploading, setUploading] = useState<Set<string>>(new Set());
  const [preview, setPreview] = useState<FontRecord | null>(null);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [scanning, setScanning] = useState(false);
  const [updateInfo, setUpdateInfo] = useState<{
    latest_version: string;
    setup_url: string;
    release_url: string;
    delta_manifest_url?: string;
    delta_qpkg_url?: string;
    delta_manifest_sha256?: string;
    delta_bytes?: number;
    saved_pct?: number;
  } | null>(null);
  const [updatingApp, setUpdatingApp] = useState(false);

  useEffect(() => {
    let alive = true;
    api
      .checkUpdate()
      .then((res) => {
        if (alive && res.ok && res.update_available) {
          setUpdateInfo({
            latest_version: res.latest_version,
            setup_url: res.setup_url,
            release_url: res.release_url,
            delta_manifest_url: res.delta_manifest_url,
            delta_qpkg_url: res.delta_qpkg_url,
            delta_manifest_sha256: res.delta_manifest_sha256,
            delta_bytes: res.delta_bytes,
            saved_pct: res.saved_pct,
          });
        }
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, []);
  const [syncing, setSyncing] = useState(false);

  const t = strings(lang);
  const hydrated = useRef(false);

  const toast = useCallback((kind: ToastMessage["kind"], text: string) => {
    const id = Date.now() + Math.random();
    setToasts((current) => [...current, { id, kind, text }]);
    window.setTimeout(() => {
      setToasts((current) => current.filter((item) => item.id !== id));
    }, 3400);
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = await api.fonts();
        if (cancelled) return;
        setFonts(data.fonts);
        setStats(data.stats);
        setVersion(data.version);
        setInstalled(new Set(data.fonts.filter((font) => font.installed).map((font) => font.sha256)));
        const s = data.settings;
        setTheme(paramTheme === "light" || paramTheme === "dark" ? paramTheme : s.theme);
        setLang(paramLang === "ar" || paramLang === "en" ? paramLang : s.language);
        setTab(paramTab === "cloud" || paramTab === "collections" || paramTab === "local" ? paramTab : s.last_tab);
        setSize(s.specimen_size);
        setSpecimenAr(s.specimen_ar);
        setSpecimenEn(s.specimen_en);
        setStatus("ready");
        const bridge = (window as unknown as { pywebview?: { api?: Record<string, unknown> } }).pywebview?.api;
        void document.fonts.ready.then(() => {
          try {
            (bridge?.ui_ready as (() => unknown) | undefined)?.();
          } catch {
            /* browser preview: no bridge */
          }
        });
        hydrated.current = true;

        const wantedPreview = params.get("preview");
        if (wantedPreview) {
          const match = data.fonts.find((font) => font.sha256 === wantedPreview);
          if (match) setPreview(match);
        }
        if (params.get("palette") === "1") setPaletteOpen(true);
      } catch (err) {
        if (cancelled) return;
        setStatus("error");
        setError(err instanceof ApiError ? err.message : String(err));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const resolved =
      theme === "system"
        ? window.matchMedia("(prefers-color-scheme: light)").matches
          ? "light"
          : "dark"
        : theme;
    document.documentElement.dataset.theme = resolved;
  }, [theme]);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  }, [lang]);

  useEffect(() => {
    if (!hydrated.current) return;
    const timer = window.setTimeout(() => {
      void api
        .saveSettings({
          theme,
          language: lang,
          specimen_size: size,
          specimen_ar: specimenAr,
          specimen_en: specimenEn,
          last_tab: tab,
        })
        .catch(() => undefined);
    }, 400);
    return () => window.clearTimeout(timer);
  }, [theme, lang, size, specimenAr, specimenEn, tab]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const mod = event.ctrlKey || event.metaKey;
      const key = event.key.toLowerCase();
      const target = event.target as HTMLElement | null;
      const typing = !!target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA");
      if (mod && key === "k") {
        event.preventDefault();
        setPaletteOpen((value) => !value);
      } else if (!typing && event.key === "/") {
        event.preventDefault();
        document.getElementById("library-search")?.focus();
      } else if (mod && key === "f") {
        event.preventDefault();
        document.getElementById("specimen-input")?.focus();
      } else if (mod && (event.key === "=" || event.key === "+")) {
        event.preventDefault();
        setSize((value) => Math.min(72, value + 2));
      } else if (mod && event.key === "-") {
        event.preventDefault();
        setSize((value) => Math.max(16, value - 2));
      } else if (mod && event.key === "1") {
        event.preventDefault();
        setTab("cloud");
      } else if (mod && event.key === "2") {
        event.preventDefault();
        setTab("local");
      } else if (mod && event.key === "3") {
        event.preventDefault();
        setTab("collections");
      } else if (event.key === "Escape") {
        setPaletteOpen(false);
        setPreview(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return fonts.filter((font) => {
      if (needle) {
        const haystack = `${font.family_name} ${font.style_name} ${font.file_name} ${font.postscript_name}`.toLowerCase();
        if (!haystack.includes(needle)) return false;
      }
      switch (filter) {
        case "ar":
          return font.language_tag === "ar" || font.language_tag === "both";
        case "en":
          return font.language_tag === "en" || font.language_tag === "both";
        case "installed":
          return installed.has(font.sha256);
        case "notInstalled":
          return !installed.has(font.sha256);
        default:
          return true;
      }
    });
  }, [fonts, query, filter, installed]);

  const rescan = useCallback(async () => {
    setScanning(true);
    try {
      const data = await api.rescan();
      setFonts(data.fonts);
      setStats(data.stats);
      toast("success", t.toastRescanned);
    } catch (err) {
      toast("error", err instanceof ApiError ? err.message : String(err));
    } finally {
      setScanning(false);
    }
  }, [t, toast]);

  const syncFonts = useCallback(async () => {
    // The real bulk upload: POST /api/cloud/sync_up returns the actual
    // total/uploaded/skipped/failed counts. The old /api/sync endpoint
    // answered ok: True without doing anything — never call it again.
    // No fake progress timer: the upload is one request, so the button
    // just shows an honest busy state until the real result arrives.
    setSyncing(true);
    try {
      const result = await api.cloudSyncUp();
      if (result.failed.length > 0) {
        toast("error", `${t.syncFailed} · ${result.failed.length}`);
      } else if (result.uploaded === 0 && result.total > 0) {
        toast("success", t.cloudAllSynced);
      } else {
        toast("success", `${t.syncDone} · ${result.uploaded}/${result.total}`);
      }
    } catch (err) {
      if (err instanceof ApiError && (err.code === "not_signed_in" || err.code === "not_configured")) {
        toast("info", t.syncNeedSignIn);
        setTab("cloud");
      } else {
        toast("error", err instanceof ApiError ? err.message : String(err));
      }
    } finally {
      setSyncing(false);
    }
  }, [t, toast]);

  const uploadToAccount = useCallback(
    async (font: FontRecord) => {
      setUploading((current) => new Set(current).add(font.sha256));
      try {
        await api.cloudUpload(font.sha256);
        toast("success", `${t.uploadedOne} · ${font.family_name}`);
      } catch (err) {
        if (err instanceof ApiError && (err.code === "not_signed_in" || err.code === "not_configured")) {
          toast("info", t.syncNeedSignIn);
          setTab("cloud");
        } else {
          const message = err instanceof ApiError ? err.message : String(err);
          toast("error", message);
        }
      } finally {
        setUploading((current) => {
          const next = new Set(current);
          next.delete(font.sha256);
          return next;
        });
      }
    },
    [t, toast],
  );

  const uninstall = useCallback(
    async (font: FontRecord) => {
      try {
        await api.uninstall(font.sha256);
        setInstalled((current) => {
          const next = new Set(current);
          next.delete(font.sha256);
          return next;
        });
        toast("success", `${t.uninstall} · ${font.family_name}`);
      } catch (err) {
        toast("error", err instanceof ApiError ? err.message : String(err));
      }
    },
    [t, toast],
  );

  const install = useCallback(
    async (font: FontRecord) => {
      setBusy((current) => new Set(current).add(font.sha256));
      try {
        await api.install(font.sha256);
        setInstalled((current) => new Set(current).add(font.sha256));
        toast("success", `${t.toastInstalled} · ${font.family_name}`);
      } catch (err) {
        const message = err instanceof ApiError ? err.message : String(err);
        toast("error", `${t.toastInstallFailed} · ${message}`);
      } finally {
        setBusy((current) => {
          const next = new Set(current);
          next.delete(font.sha256);
          return next;
        });
      }
    },
    [t, toast],
  );

  const reveal = useCallback(
    async (font: FontRecord) => {
      try {
        await api.reveal(font.sha256);
      } catch {
        toast("error", font.path);
      }
    },
    [toast],
  );

  const toggleTheme = useCallback(() => {
    setTheme((value) => (value === "dark" ? "light" : "dark"));
  }, []);

  const toggleLang = useCallback(() => {
    setLang((value) => (value === "ar" ? "en" : "ar"));
  }, []);

  const windowAction = useCallback((action: "minimize" | "maximize" | "close") => {
    void window.pywebview?.api?.window_action?.(action);
  }, []);

  const specimenText = lang === "ar" ? specimenAr : specimenEn;
  const setSpecimenText = (value: string) => {
    if (lang === "ar") setSpecimenAr(value);
    else setSpecimenEn(value);
  };

  const nf = (n: number) => n.toLocaleString(lang === "ar" ? "ar-EG" : "en-US");

  return (
    <LazyMotion features={domAnimation}>
      <MotionConfig reducedMotion="user">
        <div className="relative flex h-full flex-col overflow-hidden bg-app text-ink">
          <Titlebar
            t={t}
            theme={theme}
            lang={lang}
            tab={tab}
            status={status}
            onTab={setTab}
            onToggleTheme={toggleTheme}
            onToggleLang={toggleLang}
            onWindowAction={windowAction}
            onConnect={() => {
              setTab("cloud");
              toast("info", t.cloudBody);
            }}
          />

          {updateInfo && (
            <div
              className="flex items-center justify-between gap-3 px-4 py-2 text-[13px] font-medium shrink-0"
              style={{
                background: "rgba(245, 158, 11, 0.14)",
                borderBottom: "1px solid rgba(245, 158, 11, 0.35)",
              }}
            >
              <span>
                {lang === "ar"
                  ? `تحديث ذكي متاح (v${updateInfo.latest_version}${
                      updateInfo.delta_bytes && updateInfo.delta_bytes > 0
                        ? ` · ${Math.max(1, Math.round(updateInfo.delta_bytes / 1024))} KB فقط — توفير ${Math.round(updateInfo.saved_pct || 0)}%`
                        : ""
                    })`
                  : `Smart Delta Update available (v${updateInfo.latest_version}${
                      updateInfo.delta_bytes && updateInfo.delta_bytes > 0
                        ? ` · ${Math.max(1, Math.round(updateInfo.delta_bytes / 1024))} KB only — ${Math.round(updateInfo.saved_pct || 0)}% saved`
                        : ""
                    })`}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={updatingApp}
                  onClick={async () => {
                    setUpdatingApp(true);
                    try {
                      const res = await api.installUpdate(updateInfo);
                      if (res.ok && res.restart_required) {
                        toast(
                          "success",
                          lang === "ar"
                            ? res.message_ar || "تم التحديث الذكي! أعد تشغيل البرنامج."
                            : res.message_en || "Delta update applied! Restart app.",
                        );
                        setUpdateInfo(null);
                      }
                    } finally {
                      setUpdatingApp(false);
                    }
                  }}
                  className="h-7 px-3 rounded-md text-[12.5px] font-semibold cursor-pointer disabled:opacity-60"
                  style={{ background: "#F59E0B", color: "#0C0C0E" }}
                >
                  {updatingApp
                    ? lang === "ar"
                      ? "جارٍ التحميل…"
                      : "Downloading…"
                    : lang === "ar"
                      ? "تحديث الآن"
                      : "Update Now"}
                </button>
                <button
                  type="button"
                  onClick={() => setUpdateInfo(null)}
                  className="h-7 px-2 rounded-md text-[12px] opacity-75 hover:opacity-100 cursor-pointer"
                >
                  ✕
                </button>
              </div>
            </div>
          )}

          {tab !== "cloud" && (
            <SpecimenControlDock
              t={t}
              lang={lang}
              query={query}
              onQuery={setQuery}
              text={specimenText}
              onText={setSpecimenText}
              size={size}
              onSize={setSize}
              filter={filter}
              onFilter={setFilter}
              view={view}
              onView={setView}
              scanning={scanning}
              onRescan={() => void rescan()}
              syncing={syncing}
              onSync={() => void syncFonts()}
              onOpenPalette={() => setPaletteOpen(true)}
            />
          )}

          {status === "error" ? (
            <EmptyState
              icon={<SearchX size={20} />}
              title={t.errorLoad}
              body={error}
              action={{ label: t.retry, onClick: () => window.location.reload() }}
            />
          ) : tab === "cloud" ? (
            <CloudPanel t={t} fonts={fonts} lang={lang} specimenAr={specimenAr} specimenEn={specimenEn} />
          ) : tab === "collections" ? (
            <EmptyState
              icon={<FolderHeart size={20} />}
              title={t.collectionsTitle}
              body={t.collectionsBody}
              action={{ label: t.collectionsCta, onClick: () => toast("info", t.collectionsBody) }}
            />
          ) : filtered.length === 0 ? (
            <EmptyState
              icon={fonts.length === 0 ? <Type size={20} /> : <SearchX size={20} />}
              title={fonts.length === 0 ? t.emptyTitle : t.emptySearchTitle}
              body={fonts.length === 0 ? t.emptyBody : t.emptySearchBody}
              action={
                fonts.length === 0
                  ? { label: t.rescan, onClick: () => void rescan() }
                  : {
                      label: t.filters.all,
                      onClick: () => {
                        setFilter("all");
                        setQuery("");
                      },
                    }
              }
            />
          ) : (
            <VirtualFontList
              fonts={filtered}
              t={t}
              lang={lang}
              tab={tab}
              size={size}
              view={view}
              specimenAr={specimenAr}
              specimenEn={specimenEn}
              installed={installed}
              busy={busy}
              uploading={uploading}
              onInstall={(font) => void install(font)}
              onUpload={(font) => void uploadToAccount(font)}
              onUninstall={(font) => void uninstall(font)}
              onPreview={setPreview}
              onReveal={(font) => void reveal(font)}
            />
          )}

          <footer className="relative z-10 flex h-7 shrink-0 items-center justify-between gap-2 border-t border-line px-5 text-[12.5px] text-muted">
            <span className="flex items-center gap-2">
              <span className="tabular-nums">{filtered.length}</span>
              <span>{t.fontsWord}</span>
              <span className="opacity-40">•</span>
              <span>{t.footerScan}</span>
              <span className="tabular-nums" dir="ltr">
                {stats ? `${stats.duration_ms} ms` : "—"}
              </span>
              {stats && stats.hidden_system > 0 && (
                <>
                  <span className="opacity-40">•</span>
                  <span>{t.hiddenSystem(stats.hidden_system)}</span>
                </>
              )}
            </span>
            <span className="flex items-center gap-1.5" dir="ltr">
              <span className="tracking-[0.06em]">QASSIMZ FONTs</span>
              <span className="tabular-nums opacity-70">v{version}</span>
            </span>
          </footer>

          <PreviewDrawer
            font={preview}
            t={t}
            lang={lang}
            specimenAr={specimenAr}
            specimenEn={specimenEn}
            installed={preview ? installed.has(preview.sha256) : false}
            busy={preview ? busy.has(preview.sha256) : false}
            onInstall={(font) => void install(font)}
            onUninstall={(font) => void uninstall(font)}
            onReveal={(font) => void reveal(font)}
            onClose={() => setPreview(null)}
          />

          <CommandPalette
            open={paletteOpen}
            onClose={() => setPaletteOpen(false)}
            fonts={fonts}
            t={t}
            lang={lang}
            onPreview={setPreview}
            onRescan={() => void rescan()}
            onToggleTheme={toggleTheme}
            onToggleLang={toggleLang}
            onSystemFonts={() => {
              setFilter("all");
              void api
                .rescan(true)
                .then((data) => {
                  setFonts(data.fonts);
                  setStats(data.stats);
                })
                .catch(() => undefined);
            }}
            onCloud={() => setTab("cloud")}
          />

          <Toasts toasts={toasts} />
        </div>
      </MotionConfig>
    </LazyMotion>
  );
}
