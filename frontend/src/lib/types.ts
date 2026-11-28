export type Lang = "ar" | "en";
export type Theme = "dark" | "light" | "system";
export type Tab = "cloud" | "local" | "collections";
export type Filter = "all" | "ar" | "en" | "installed" | "notInstalled";

export interface FontRecord {
  sha256: string;
  path: string;
  file_name: string;
  file_ext: string;
  file_size_bytes: number;
  family_name: string;
  style_name: string;
  weight_class: number;
  is_italic: boolean;
  language_tag: "ar" | "en" | "both";
  is_system: boolean;
  face_count: number;
  postscript_name: string;
  modified_at: number;
  copyright: string;
  manufacturer: string;
  designer: string;
  license_text: string;
  license_url: string;
  license_badge: LicenseBadge;
  installed: boolean;
  error: string;
}

export type LicenseBadge = "ofl" | "free" | "copyrighted" | "unknown";

export interface ScanStats {
  scanned_files: number;
  duplicates: number;
  failures: number;
  duration_ms: number;
  total: number;
  hidden_system: number;
  scanned_dirs: string[];
}

export interface Settings {
  theme: Theme;
  language: Lang;
  specimen_ar: string;
  specimen_en: string;
  specimen_size: number;
  show_system_fonts: boolean;
  font_dirs: string[];
  last_tab: Tab;
  cloud_url: string;
  cloud_anon_key: string;
  window: Record<string, unknown>;
}

export interface CloudStatus {
  configured: boolean;
  signed_in: boolean;
  email: string;
  user_id: string;
  persistent: boolean;
  expires_at: number;
  saved_at: number;
  problem?: string;
  message?: string;
}

export interface CloudAuthResult extends Partial<CloudStatus> {
  ok?: boolean;
  needs_confirmation?: boolean;
}

export interface CloudFont {
  sha256: string;
  family: string;
  style: string;
  file_name: string;
  size_bytes: number;
  language_tag: string;
  license: string;
  storage_path: string;
  created_at?: string;
}

export interface CloudFontsResponse {
  ok: boolean;
  count: number;
  fonts: CloudFont[];
}

export interface CloudUploadResult {
  ok: boolean;
  uploaded: number;
  total: number;
  skipped: number;
  failed: { sha256: string; error: string }[];
}

export interface CloudInstallResult {
  ok: boolean;
  font: FontRecord;
  path: string;
  installed: boolean;
  result: InstallResult | null;
}

export interface FontsResponse {
  ok: boolean;
  fonts: FontRecord[];
  stats: ScanStats;
  settings: Settings;
  version: string;
  platform: string;
}

export interface InstallResult {
  sha256: string;
  installed: boolean;
  target_path: string;
  registry_value: string;
  requires_restart: boolean;
  already_present: boolean;
  message: string;
}

export interface ToastMessage {
  id: number;
  kind: "success" | "error" | "info";
  text: string;
}
