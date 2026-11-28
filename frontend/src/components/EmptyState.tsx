import type { ReactNode } from "react";

interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  body: string;
  action?: { label: string; onClick: () => void };
}

export function EmptyState({ icon, title, body, action }: EmptyStateProps) {
  return (
    <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-3 px-8 text-center">
      <div
        className="grid h-14 w-14 place-items-center rounded-2xl border border-line text-accent"
        style={{ background: "var(--chip)" }}
      >
        {icon}
      </div>
      <h2 className="text-[16px] font-semibold">{title}</h2>
      <p className="max-w-[360px] text-[12.5px] leading-relaxed text-muted">{body}</p>
      {action && (
        <button type="button" className="qz-btn mt-1" data-variant="primary" onClick={action.onClick}>
          {action.label}
        </button>
      )}
    </div>
  );
}
