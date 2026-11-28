import { AnimatePresence, m } from "motion/react";
import { AlertTriangle, CheckCircle2, Info } from "lucide-react";
import type { ToastMessage } from "../lib/types";

const icons = {
  success: <CheckCircle2 size={15} className="text-emerald-400" />,
  error: <AlertTriangle size={15} className="text-amber-400" />,
  info: <Info size={15} className="text-accent" />,
};

export function Toasts({ toasts }: { toasts: ToastMessage[] }) {
  return (
    <div className="pointer-events-none fixed bottom-10 start-5 z-[60] flex flex-col gap-2">
      <AnimatePresence>
        {toasts.map((toast) => (
          <m.div
            key={toast.id}
            initial={{ opacity: 0, y: 12, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.98 }}
            transition={{ duration: 0.18, ease: "easeOut" }}
            className="flex items-center gap-2.5 rounded-xl border border-line-strong px-3.5 py-2.5 text-[12px]"
            style={{ background: "var(--surface)", boxShadow: "var(--shadow)" }}
          >
            {icons[toast.kind]}
            <span className="max-w-[340px]">{toast.text}</span>
          </m.div>
        ))}
      </AnimatePresence>
    </div>
  );
}
