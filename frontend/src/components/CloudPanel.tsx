import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Cloud,
  CloudUpload,
  HardDriveDownload,
  KeyRound,
  LogOut,
  RefreshCw,
  ScanEye,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { api, ApiError } from "../lib/api";
import { formatBytes } from "../lib/format";
import type { CloudFont, CloudStatus, FontRecord, Lang, LicenseBadge } from "../lib/types";
import { PreviewDrawer } from "./PreviewDrawer";
import type { Strings } from "../lib/i18n";

interface CloudPanelProps {
  t: Strings;
  fonts: FontRecord[];
  lang: Lang;
  specimenAr: string;
  specimenEn: string;
}

const EMPTY: CloudStatus = {
  configured: false,
  signed_in: false,
  email: "",
  user_id: "",
  persistent: false,
  expires_at: 0,
  saved_at: 0,
};

function errorText(t: Strings, error: unknown): string {
  if (error instanceof ApiError) {
    const known = t.cloudErrors[error.code];
    return known ?? error.message;
  }
  return t.cloudErrors.cloud_error;
}

function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (whole, key: string) =>
    key in values ? String(values[key]) : whole,
  );
}

export function CloudPanel({ t, fonts, lang, specimenAr, specimenEn }: CloudPanelProps) {
  const [status, setStatus] = useState<CloudStatus>(EMPTY);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [rowBusy, setRowBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [url, setUrl] = useState("");
  const [anonKey, setAnonKey] = useState("");
  const [editingConfig, setEditingConfig] = useState(false);
  const [cloudFonts, setCloudFonts] = useState<CloudFont[]>([]);
  const [listLoading, setListLoading] = useState(false);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);
  const [confirmDelete, setConfirmDelete] = useState("");
  const [leaving, setLeaving] = useState("");
  const [preview, setPreview] = useState<{ font: FontRecord; family: string } | null>(null);
  const [previewBusy, setPreviewBusy] = useState("");
  const releaseFace = useRef<(() => void) | null>(null);

  const closePreview = useCallback(() => {
    releaseFace.current?.();
    releaseFace.current = null;
    setPreview(null);
  }, []);

  useEffect(() => () => releaseFace.current?.(), []);

  const refresh = useCallback(async () => {
    try {
      const next = await api.cloudStatus();
      setStatus({ ...EMPTY, ...next });
    } catch (err) {
      setError(errorText(t, err));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const loadCloud = useCallback(async () => {
    setListLoading(true);
    try {
      const result = await api.cloudFonts();
      setCloudFonts(result.fonts ?? []);
      setError("");
    } catch (err) {
      setCloudFonts([]);
      setError(errorText(t, err));
    } finally {
      setListLoading(false);
    }
  }, [t]);

  useEffect(() => {
    if (status.signed_in) void loadCloud();
    else setCloudFonts([]);
  }, [status.signed_in, loadCloud]);

  const run = async (task: () => Promise<CloudStatus | { ok: boolean }>) => {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await task();
      if ("configured" in result) setStatus({ ...EMPTY, ...result });
      await refresh();
    } catch (err) {
      setError(errorText(t, err));
    } finally {
      setBusy(false);
    }
  };

  const saveConfig = () =>
    run(async () => {
      await api.cloudConfig(url.trim(), anonKey.trim());
      setAnonKey("");
      setEditingConfig(false);
      return api.cloudStatus();
    });

  const signIn = (create: boolean) =>
    run(async () => {
      const call = create ? api.cloudSignUp : api.cloudSignIn;
      const result = await call(email.trim(), password);
      setPassword("");
      if (result.needs_confirmation) setNotice(t.cloudConfirmEmail);
      return api.cloudStatus();
    });

  const signOut = () =>
    run(async () => {
      await api.cloudSignOut();
      setConfirmDelete("");
      return api.cloudStatus();
    });

  const cloudShas = useMemo(
    () => new Set(cloudFonts.map((font) => font.sha256.toLowerCase())),
    [cloudFonts],
  );

  const pending = useMemo(
    () => fonts.filter((font) => !cloudShas.has(font.sha256.toLowerCase())),
    [fonts, cloudShas],
  );

  const uploadAll = async () => {
    if (pending.length === 0) {
      setNotice(t.cloudAllSynced);
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    setProgress({ done: 0, total: pending.length });
    let failed = 0;
    for (const [index, font] of pending.entries()) {
      try {
        await api.cloudUpload(font.sha256);
      } catch {
        failed += 1;
      }
      setProgress({ done: index + 1, total: pending.length });
    }
    setProgress(null);
    setBusy(false);
    await loadCloud();
    if (failed > 0) setError(t.cloudErrors.cloud_error);
    else setNotice(fill(t.cloudUploaded, { done: pending.length, total: pending.length }));
  };

  const openPreview = async (row: CloudFont) => {
    setPreviewBusy(row.sha256);
    setError("");
    setNotice("");
    try {
      const blob = await api.cloudFontBlob(row.sha256);
      const buffer = await blob.arrayBuffer();
      const family = `QZC-${row.sha256.slice(0, 12)}`;
      // Bytes straight from memory: no object URL, no file on disk.
      const face = new FontFace(family, buffer);
      await face.load();
      document.fonts.add(face);
      closePreview();
      releaseFace.current = () => {
        document.fonts.delete(face);
      };
      const local = fonts.find((item) => item.sha256 === row.sha256);
      const extension = row.file_name.includes(".")
        ? `.${row.file_name.split(".").pop() ?? "ttf"}`.toLowerCase()
        : ".ttf";
      const record: FontRecord =
        local ?? {
          sha256: row.sha256,
          path: `cloud/${row.storage_path}`,
          file_name: row.file_name,
          file_ext: extension,
          file_size_bytes: row.size_bytes,
          family_name: row.family,
          style_name: row.style,
          weight_class: 400,
          is_italic: false,
          language_tag: (row.language_tag === "ar" || row.language_tag === "both" ? row.language_tag : "en") as FontRecord["language_tag"],
          is_system: false,
          face_count: 1,
          postscript_name: "",
          modified_at: 0,
          copyright: "",
          manufacturer: "",
          designer: "",
          license_text: "",
          license_url: "",
          license_badge: (row.license || "unknown") as LicenseBadge,
          installed: false,
          error: "",
        };
      setPreview({ font: record, family });
    } catch (err) {
      setError(errorText(t, err));
    } finally {
      setPreviewBusy("");
    }
  };

  const rowAction = async (key: string, task: () => Promise<string>) => {
    setRowBusy(key);
    setError("");
    setNotice("");
    try {
      const message = await task();
      if (message) setNotice(message);
    } catch (err) {
      setError(errorText(t, err));
    } finally {
      setRowBusy("");
    }
  };

  const installFont = (font: CloudFont) =>
    rowAction(font.sha256, async () => {
      await api.cloudInstall(font.sha256);
      return t.cloudInstalled;
    });

  const deleteFont = (font: CloudFont) =>
    rowAction(font.sha256, async () => {
      if (confirmDelete !== font.sha256) {
        setConfirmDelete(font.sha256);
        return "";
      }
      await api.cloudDelete(font.sha256, font.storage_path);
      setConfirmDelete("");
      setLeaving(font.sha256);
      window.setTimeout(() => {
        setCloudFonts((current) => current.filter((row) => row.sha256 !== font.sha256));
        setLeaving("");
      }, 150);
      return "";
    });

  const card =
    "qz-rise w-full max-w-[400px] rounded-2xl border border-line p-5 text-start shadow-[0_18px_40px_-28px_rgba(0,0,0,0.6)]";
  const cardStyle = { background: "var(--surface)" } as const;
  const input =
    "h-9 w-full rounded-lg border border-line bg-transparent px-3 text-[12.5px] outline-none focus:border-accent/60";

  if (loading) {
    return (
      <div className="flex min-h-0 flex-1 items-center justify-center">
        <span className="text-[12.5px] text-muted">{t.cloudWorking}</span>
      </div>
    );
  }

  if (status.signed_in && !editingConfig) {
    const percent = progress
      ? Math.round((progress.done / Math.max(1, progress.total)) * 100)
      : 0;
    return (
      <div className="qz-fade-in relative z-10 flex min-h-0 flex-1 flex-col">
        <header
          className="sticky top-0 z-20 flex shrink-0 flex-wrap items-center gap-x-3 gap-y-2 border-b border-line px-5 py-2.5"
          style={{ background: "var(--app-bg)" }}
        >
          <div
            className="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-line text-accent"
            style={{ background: "var(--chip)" }}
          >
            <ShieldCheck size={15} />
          </div>
          <div className="min-w-0 flex-1">
            <h2 className="truncate text-[13.5px] font-semibold">{t.cloudLibraryTitle}</h2>
            <p className="truncate text-[11.5px] text-muted">
              <span dir="ltr">{status.email || "—"}</span>
              <span className="opacity-40"> · </span>
              {fill(t.cloudFontsCount, { count: cloudFonts.length })}
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              className="qz-btn"
              data-variant="primary"
              disabled={busy || listLoading}
              onClick={() => void uploadAll()}
            >
              <CloudUpload size={13} />
              {busy ? `${t.cloudUploading} ${progress ? `${progress.done}/${progress.total}` : ""}`.trim() : t.cloudUploadAll}
            </button>
            <button
              type="button"
              className="qz-btn"
              disabled={busy || listLoading}
              onClick={() => void loadCloud()}
            >
              <RefreshCw size={13} className={listLoading ? "qz-spin" : undefined} />
              {t.cloudRefresh}
            </button>
            <button
              type="button"
              className="qz-btn qz-icon"
              title={t.cloudAdvanced}
              aria-label={t.cloudAdvanced}
              onClick={() => {
                setUrl("");
                setAnonKey("");
                setEditingConfig(true);
              }}
            >
              <KeyRound size={14} />
            </button>
            <button
              type="button"
              className="qz-btn qz-icon"
              title={t.cloudSignOut}
              aria-label={t.cloudSignOut}
              disabled={busy}
              onClick={() => void signOut()}
            >
              <LogOut size={14} />
            </button>
          </div>
        </header>

        <div className="h-[3px] w-full shrink-0" style={{ background: "transparent" }}>
          <div
            className="h-full bg-accent transition-[width] duration-200 ease-out"
            style={{ width: progress ? `${percent}%` : "0%" }}
          />
        </div>

        {(error || notice) && (
          <div
            className="qz-fade-in flex shrink-0 items-center gap-2 border-b border-line px-5 py-1.5 text-[11.5px]"
            style={{ color: error ? "var(--accent)" : "var(--muted)" }}
          >
            {error || notice}
          </div>
        )}

        <div className="qz-scroll-fade relative min-h-0 flex-1 overflow-y-auto overscroll-contain pb-8">
          {listLoading && cloudFonts.length === 0 ? (
            <div className="flex min-h-full items-center justify-center py-16">
              <span className="text-[12.5px] text-muted">{t.cloudWorking}</span>
            </div>
          ) : cloudFonts.length === 0 ? (
            <div className="qz-fade-in flex min-h-full items-center justify-center px-6 py-16">
              <div className="max-w-[420px] text-center">
                <div
                  className="mx-auto mb-3 grid h-11 w-11 place-items-center rounded-xl border border-line text-accent"
                  style={{ background: "var(--chip)" }}
                >
                  <Cloud size={18} />
                </div>
                <p className="text-[13px] leading-[1.7] text-muted">{t.cloudEmpty}</p>
              </div>
            </div>
          ) : (
            <ul className="flex flex-col">
              {cloudFonts.map((font, index) => {
                const rowKey = font.sha256;
                const working = rowBusy === rowKey;
                const isLeaving = leaving === rowKey;
                return (
                  <li
                    key={rowKey}
                    className={`${isLeaving ? "qz-row-out" : "qz-row-in"} flex items-center gap-3 border-b border-line px-5 py-3 transition-colors hover:bg-[var(--row-hover)]`}
                    style={{ animationDelay: isLeaving ? "0ms" : `${Math.min(index, 14) * 18}ms` }}
                  >
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[13.5px] font-semibold tracking-[0.01em]">
                        <span dir="auto">{font.family || font.file_name}</span>
                      </p>
                      <p className="mt-0.5 truncate text-[12px] text-muted">
                        <span dir="auto">{font.style}</span>
                      </p>
                    </div>
                    <div className="flex shrink-0 items-center gap-2 text-[12px] text-muted">
                      <span dir="ltr">{formatBytes(font.size_bytes)}</span>
                      <span className="opacity-40">·</span>
                      <span dir="ltr" className="font-code uppercase">
                        {font.language_tag}
                      </span>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5">
                      <button
                        type="button"
                        className="qz-btn h-7 px-2.5 text-[11.5px]"
                        disabled={working || isLeaving || previewBusy === rowKey}
                        title={t.cloudPreview}
                        onClick={() => void openPreview(font)}
                      >
                        <ScanEye size={12} />
                        {previewBusy === rowKey ? t.cloudWorking : t.cloudPreview}
                      </button>
                      <button
                        type="button"
                        className="qz-btn h-7 px-2.5 text-[11.5px]"
                        disabled={working || isLeaving}
                        title={t.cloudInstall}
                        onClick={() => void installFont(font)}
                      >
                        <HardDriveDownload size={12} />
                        {t.cloudInstall}
                      </button>
                      <button
                        type="button"
                        className={`qz-btn qz-icon${confirmDelete === rowKey ? " text-amber-500" : ""}`}
                        disabled={working || isLeaving}
                        title={confirmDelete === rowKey ? t.cloudDeleteConfirm : t.cloudDelete}
                        aria-label={t.cloudDelete}
                        onClick={() => void deleteFont(font)}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        {!status.persistent && (
          <p className="shrink-0 border-t border-line px-5 py-1 text-[11px] text-muted">
            {t.cloudMemoryOnly}
          </p>
        )}

        <PreviewDrawer
          font={preview?.font ?? null}
          t={t}
          lang={lang}
          specimenAr={specimenAr}
          specimenEn={specimenEn}
          installed={false}
          busy={Boolean(preview && rowBusy === preview.font.sha256)}
          familyOverride={preview?.family ?? null}
          hideReveal
          onInstall={(record) => {
            const row = cloudFonts.find((item) => item.sha256 === record.sha256);
            if (row) void installFont(row);
          }}
          onUninstall={() => undefined}
          onReveal={() => undefined}
          onClose={closePreview}
        />
      </div>
    );
  }

  return (
    <div className="qz-fade-in flex min-h-0 flex-1 flex-col items-center justify-center gap-3 px-6 py-6">
      <div
        className="grid h-14 w-14 place-items-center rounded-2xl border border-line text-accent"
        style={{ background: "var(--chip)" }}
      >
        <Cloud size={20} />
      </div>

      {editingConfig ? (
        <div className={card} style={cardStyle}>
          <h2 className="text-[15px] font-semibold">{t.cloudConnectTitle}</h2>
          <p className="mt-1 text-[12px] leading-relaxed text-muted">{t.cloudConnectBody}</p>
          <label className="mt-3 block text-[11px] text-muted">{t.cloudUrl}</label>
          <input
            className={input}
            dir="ltr"
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            placeholder="https://xxxx.supabase.co"
            spellCheck={false}
          />
          <label className="mt-2.5 block text-[11px] text-muted">{t.cloudAnon}</label>
          <input
            className={input}
            dir="ltr"
            type="password"
            value={anonKey}
            onChange={(event) => setAnonKey(event.target.value)}
            placeholder="sb_publishable_…"
            spellCheck={false}
          />
          <div className="mt-4 flex items-center gap-2">
            <button
              type="button"
              className="qz-btn"
              data-variant="primary"
              disabled={busy || !url.trim() || !anonKey.trim()}
              onClick={() => void saveConfig()}
            >
              {busy ? t.cloudWorking : t.cloudSave}
            </button>
            <button type="button" className="qz-btn" onClick={() => setEditingConfig(false)}>
              {t.cancel}
            </button>
          </div>
        </div>
      ) : (
        <div className={card} style={cardStyle}>
          <h2 className="text-[15px] font-semibold">{t.cloudTitle}</h2>
          <p className="mt-1 text-[12px] leading-relaxed text-muted">{t.cloudBody}</p>
          <label className="mt-3 block text-[11px] text-muted">{t.cloudEmail}</label>
          <input
            className={input}
            dir="ltr"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@example.com"
            spellCheck={false}
          />
          <label className="mt-2.5 block text-[11px] text-muted">{t.cloudPassword}</label>
          <input
            className={input}
            dir="ltr"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="••••••••"
          />
          <div className="mt-4 flex items-center gap-2">
            <button
              type="button"
              className="qz-btn"
              data-variant="primary"
              disabled={busy || !email.trim() || password.length < 6}
              onClick={() => void signIn(false)}
            >
              {busy ? t.cloudWorking : t.cloudSignIn}
            </button>
            <button
              type="button"
              className="qz-btn"
              disabled={busy || !email.trim() || password.length < 6}
              onClick={() => void signIn(true)}
            >
              {t.cloudSignUp}
            </button>
          </div>
          <button
            type="button"
            className="mt-3 inline-flex items-center gap-1 text-[11px] text-muted underline decoration-line underline-offset-2 hover:text-ink"
            onClick={() => setEditingConfig(true)}
          >
            <KeyRound size={11} /> {t.cloudSettings}
          </button>
        </div>
      )}

      {error && <p className="max-w-[400px] text-center text-[11.5px] text-amber-500">{error}</p>}
      {notice && <p className="max-w-[400px] text-center text-[11.5px] text-accent">{notice}</p>}
    </div>
  );
}
