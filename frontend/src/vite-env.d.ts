/// <reference types="vite/client" />

interface PywebviewApi {
  window_action?: (action: "minimize" | "maximize" | "close") => Promise<unknown>;
  open_external?: (url: string) => Promise<unknown>;
}

interface Window {
  pywebview?: { api?: PywebviewApi };
}
