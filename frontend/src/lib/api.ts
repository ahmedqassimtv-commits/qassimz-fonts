import type { CloudAuthResult, CloudStatus, FontsResponse, InstallResult, Settings } from "./types";

const SESSION_KEY = "qz.session_token";
const params = new URLSearchParams(window.location.search);
const urlToken = params.get("t") ?? "";

let storedToken = "";
try {
  if (urlToken) {
    sessionStorage.setItem(SESSION_KEY, urlToken);
    storedToken = urlToken;
  } else {
    storedToken = sessionStorage.getItem(SESSION_KEY) ?? "";
  }
} catch {
  storedToken = urlToken;
}

// Keep the session token in sessionStorage (cleared on window close) and strip it from the visible URL.
if (urlToken) {
  params.delete("t");
  const query = params.toString();
  window.history.replaceState(
    null,
    "",
    `${window.location.pathname}${query ? `?${query}` : ""}${window.location.hash}`,
  );
}

export const sessionToken = storedToken;
export const hasSession = Boolean(sessionToken);

export class ApiError extends Error {
  code: string;
  status: number;

  constructor(code: string, message: string, status = 0) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  if (!sessionToken) {
    throw new ApiError("no_session", "No local session token. Launch the app from QASSIMZ FONTs.");
  }
  const response = await fetch(path, {
    ...init,
    headers: { "X-QZ-Token": sessionToken, ...(init.headers as Record<string, string> | undefined) },
  });
  const text = await response.text();
  let payload: unknown = null;
  try {
    payload = text ? JSON.parse(text) : null;
  } catch {
    payload = null;
  }
  if (!response.ok) {
    const body = payload as { error?: string; message?: string } | null;
    throw new ApiError(body?.error ?? "http_error", body?.message ?? response.statusText, response.status);
  }
  return payload as T;
}

function post<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body ?? {}),
  });
}

export function fontFileUrl(sha256: string): string {
  return `/font-file/${sha256}?t=${encodeURIComponent(sessionToken)}`;
}

export const api = {
  fonts: () => request<FontsResponse>("/api/fonts"),
  health: () => request<{ ok: boolean; version: string; platform: string }>("/api/health"),
  rescan: (showSystemFonts?: boolean) =>
    post<FontsResponse>("/api/rescan", showSystemFonts === undefined ? {} : { show_system_fonts: showSystemFonts }),
  install: (sha256: string) => post<{ ok: boolean; result: InstallResult }>("/api/install", { sha256 }),
  uninstall: (sha256: string) => post<{ ok: boolean }>("/api/uninstall", { sha256 }),
  reveal: (sha256: string) => post<{ ok: boolean }>("/api/reveal", { sha256 }),
  sync: () => post<{ ok: boolean; uploaded: number; pending: number }>("/api/sync", {}),
  saveSettings: (patch: Partial<Settings>) =>
    post<{ ok: boolean; settings: Settings }>("/api/settings", { settings: patch }),
  cloudStatus: () => request<CloudStatus & { ok: boolean }>("/api/cloud"),
  cloudConfig: (url: string, anonKey: string) =>
    post<CloudStatus & { ok: boolean }>("/api/cloud/config", { url, anon_key: anonKey }),
  cloudSignIn: (email: string, password: string) =>
    post<CloudAuthResult>("/api/cloud/sign_in", { email, password }),
  cloudSignUp: (email: string, password: string) =>
    post<CloudAuthResult>("/api/cloud/sign_up", { email, password }),
  cloudSignOut: () => post<CloudStatus & { ok: boolean }>("/api/cloud/sign_out", {}),
  quit: () => post<{ ok: boolean }>("/api/quit", {}),
};
