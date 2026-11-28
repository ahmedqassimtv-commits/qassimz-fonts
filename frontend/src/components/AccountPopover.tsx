import { LogIn, UserRound } from "lucide-react";
import type { Strings } from "../lib/i18n";

interface AccountPopoverProps {
  open: boolean;
  t: Strings;
  onClose: () => void;
  onConnect: () => void;
}

export function AccountPopover({ open, t, onClose, onConnect }: AccountPopoverProps) {
  if (!open) return null;
  return (
    <>
      <div className="fixed inset-0 z-30" onClick={onClose} />
      <div
        className="qz-glass fixed end-3 top-[52px] z-40 w-[302px] rounded-xl border border-line p-4"
        style={{ boxShadow: "var(--shadow)" }}
      >
        <div className="flex items-center gap-2.5">
          <div className="grid h-9 w-9 place-items-center rounded-full border border-line-strong">
            <UserRound size={16} className="text-muted" />
          </div>
          <div className="min-w-0">
            <div className="text-[12.5px] font-semibold">{t.account}</div>
            <div className="flex items-center gap-1.5 text-[11px] text-muted">
              <span className="h-1.5 w-1.5 rounded-full" style={{ background: "var(--muted)" }} />
              {t.notConnected}
            </div>
          </div>
        </div>

        <div className="mt-3.5 flex items-center justify-between text-[10.5px] text-muted">
          <span>{t.storage}</span>
          <span dir="ltr">0 MB / 1 GB</span>
        </div>
        <div className="mt-1.5 h-[3px] w-full overflow-hidden rounded-full" style={{ background: "var(--line)" }}>
          <div className="h-full w-0" style={{ background: "var(--accent)" }} />
        </div>

        <button type="button" className="qz-btn mt-4 w-full" data-variant="primary" onClick={onConnect}>
          <LogIn size={13} />
          {t.cloudCta}
        </button>
        <p className="mt-2.5 text-[10.5px] leading-relaxed text-muted">{t.localOnly}</p>
      </div>
    </>
  );
}
