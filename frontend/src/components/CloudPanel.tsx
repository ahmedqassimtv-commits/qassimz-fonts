import { useCallback, useEffect, useState } from "react";
import { Cloud, KeyRound, LogOut, Mail, ShieldCheck } from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { CloudStatus } from "../lib/types";
import type { Strings } from "../lib/i18n";

interface CloudPanelProps {
  t: Strings;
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

export function CloudPanel({ t }: CloudPanelProps) {
  const [status, setStatus] = useState<CloudStatus>(EMPTY);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [url, setUrl] = useState("");
  const [anonKey, setAnonKey] = useState("");
  const [editingConfig, setEditingConfig] = useState(false);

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
      return api.cloudStatus();
    });

  const card =
    "w-full max-w-[380px] rounded-2xl border border-line p-5 text-start shadow-[0_18px_40px_-28px_rgba(0,0,0,0.6)]";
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

  const needsConfig = !status.configured || editingConfig;

  return (
    <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-3 px-8">
      <div
        className="grid h-14 w-14 place-items-center rounded-2xl border border-line text-accent"
        style={{ background: "var(--chip)" }}
      >
        {status.signed_in ? <ShieldCheck size={20} /> : <Cloud size={20} />}
      </div>

      {needsConfig ? (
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
            placeholder="eyJhbGciOi…"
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
            {status.configured && (
              <button type="button" className="qz-btn" onClick={() => setEditingConfig(false)}>
                {t.cancel}
              </button>
            )}
          </div>
        </div>
      ) : status.signed_in ? (
        <div className={card} style={cardStyle}>
          <h2 className="text-[15px] font-semibold">{t.cloudSignedIn}</h2>
          <p className="mt-1 flex items-center gap-1.5 text-[12.5px] text-muted" dir="ltr">
            <Mail size={13} /> {status.email || "—"}
          </p>
          <p className="mt-2 text-[11.5px] leading-relaxed text-muted">{t.cloudSyncNext}</p>
          <button
            type="button"
            className="qz-btn mt-4"
            disabled={busy}
            onClick={() => void signOut()}
          >
            <LogOut size={13} /> {t.cloudSignOut}
          </button>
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

      {error && <p className="max-w-[380px] text-center text-[11.5px] text-amber-500">{error}</p>}
      {notice && <p className="max-w-[380px] text-center text-[11.5px] text-accent">{notice}</p>}
      {!status.persistent && status.signed_in && (
        <p className="max-w-[380px] text-center text-[11px] text-muted">{t.cloudMemoryOnly}</p>
      )}
    </div>
  );
}
