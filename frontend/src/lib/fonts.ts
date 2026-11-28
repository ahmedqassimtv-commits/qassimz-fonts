import { fontFileUrl } from "./api";

const registered = new Map<string, string>();
const failed = new Set<string>();

/** Registers a synthetic @font-face family for one font file (per SHA-256). */
export function ensureFontFace(sha256: string): string | null {
  const family = `QZ-${sha256.slice(0, 12)}`;
  if (registered.has(sha256)) return family;
  if (failed.has(sha256)) return null;
  registered.set(sha256, family);
  try {
    const face = new FontFace(family, `url("${fontFileUrl(sha256)}")`, { display: "swap" });
    face
      .load()
      .then((loaded) => {
        document.fonts.add(loaded);
      })
      .catch(() => {
        failed.add(sha256);
        registered.delete(sha256);
      });
  } catch {
    failed.add(sha256);
    registered.delete(sha256);
    return null;
  }
  return family;
}

export function familyStack(family: string | null, original: string): string {
  const quoted = `"${original.replace(/"/g, "")}"`;
  return family ? `"${family}", ${quoted}, system-ui` : `${quoted}, system-ui`;
}
