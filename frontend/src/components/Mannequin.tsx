import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { User, Shuffle, Loader2, Sparkles, Zap, RotateCcw } from "lucide-react";
import tryonImg from "@/assets/tryon-result.jpg";
import { CATEGORIES, type Category, type Garment } from "@/lib/mock-data";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

type Props = {
  equipped: Record<Category, string | null>;
  items: Garment[];
  userPhoto: string | null;
  rendering: boolean;
  tryonUrl: string | null;
  hasCachedTryon?: boolean;
  onTryOn: () => void;
  onApply?: () => void;
  onRandomize: () => void;
  onClear: () => void;
  onReset?: () => void;
};

export function Mannequin({
  equipped,
  items,
  userPhoto,
  rendering,
  tryonUrl,
  hasCachedTryon = false,
  onTryOn,
  onApply,
  onRandomize,
  onClear,
  onReset,
}: Props) {
  const [applyHovered, setApplyHovered] = useState(false);

  const equippedItems = CATEGORIES.map((c) => {
    const id = equipped[c];
    const item = id ? items.find((i) => i.id === id) ?? null : null;
    return item;
  });
  const equippedCount = equippedItems.filter(Boolean).length;
  const hasBase = !!(userPhoto || tryonUrl);
  const canApply = hasBase && equippedCount > 0 && !rendering;
  const showPhoto = !!(tryonUrl || userPhoto);

  function ApplyTooltipContent() {
    if (!hasBase) {
      return <p className="text-xs">Upload a photo of yourself first</p>;
    }
    if (equippedCount === 0) {
      return <p className="text-xs">Select at least one clothing item</p>;
    }
    return (
      <div className="space-y-1.5">
        <p className="text-[10px] font-semibold uppercase tracking-wider opacity-70">
          Will apply
        </p>
        <ul className="space-y-0.5">
          {equippedItems.filter(Boolean).map((g) => (
            <li key={g!.id} className="flex items-center gap-1.5 text-xs">
              <span className="text-[9px] uppercase tracking-wider opacity-60 w-14 shrink-0">
                {g!.category}
              </span>
              <span className="font-medium">{g!.name}</span>
            </li>
          ))}
        </ul>
        {hasCachedTryon && (
          <div className="flex items-center gap-1 pt-0.5 text-[10px] text-yellow-300">
            <Zap className="h-2.5 w-2.5 fill-yellow-300" />
            Instant · cached result
          </div>
        )}
      </div>
    );
  }

  return (
    <section
      className="overflow-hidden rounded-3xl bg-card"
      style={{ boxShadow: "var(--shadow-card)" }}
    >
      <div className="flex items-center justify-between border-b border-border px-5 py-3">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-accent/15 text-accent">
            <User className="h-3.5 w-3.5" />
          </div>
          <div>
            <p className="text-sm font-medium text-foreground">Your Character</p>
            <p className="text-[11px] text-muted-foreground">Live try-on</p>
          </div>
        </div>
        <div className="flex items-center gap-1">
          <TooltipProvider delayDuration={200}>
            {onApply && (
              <Tooltip>
                <TooltipTrigger asChild>
                  <button
                    onClick={onApply}
                    disabled={!canApply}
                    onMouseEnter={() => setApplyHovered(true)}
                    onMouseLeave={() => setApplyHovered(false)}
                    className={`relative rounded-full px-3 py-1.5 text-[11px] font-medium transition-all
                      ${canApply
                        ? applyHovered
                          ? "bg-accent/80 text-accent-foreground scale-105 shadow-md"
                          : "bg-accent text-accent-foreground hover:bg-accent/90"
                        : "bg-accent/40 text-accent-foreground opacity-40 cursor-not-allowed"
                      }`}
                  >
                    {hasCachedTryon && canApply && (
                      <Zap className="absolute -top-1 -right-1 h-3 w-3 fill-yellow-400 text-yellow-400" />
                    )}
                    Apply
                  </button>
                </TooltipTrigger>
                <TooltipContent
                  side="bottom"
                  className="max-w-[200px] bg-popover text-popover-foreground border border-border shadow-lg"
                >
                  <ApplyTooltipContent />
                </TooltipContent>
              </Tooltip>
            )}

            <Tooltip>
              <TooltipTrigger asChild>
                <button
                  onClick={onTryOn}
                  disabled={!canApply}
                  className="rounded-full p-1.5 text-accent transition hover:bg-accent/10 disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  <Sparkles className="h-4 w-4" />
                </button>
              </TooltipTrigger>
              <TooltipContent side="bottom">
                <p className="text-xs">
                  {!hasBase
                    ? "Upload yourself first"
                    : equippedCount === 0
                    ? "Select clothes first"
                    : "AI outfit try-on"}
                </p>
              </TooltipContent>
            </Tooltip>
          </TooltipProvider>

          <button
            onClick={onRandomize}
            className="rounded-full p-1.5 text-muted-foreground transition hover:bg-muted hover:text-foreground"
            title="Surprise me"
          >
            <Shuffle className="h-4 w-4" />
          </button>
          {onReset && (userPhoto || tryonUrl) && (
            <button
              onClick={onReset}
              className="rounded-full p-1.5 text-muted-foreground transition hover:bg-muted hover:text-foreground"
              title="Clear try-on & photo"
            >
              <RotateCcw className="h-4 w-4" />
            </button>
          )}
          <button
            onClick={onClear}
            className="rounded-full px-2 py-1 text-[11px] text-muted-foreground transition hover:text-foreground"
          >
            Clear
          </button>
        </div>
      </div>

      <div className="grid grid-cols-[1fr_auto] gap-0">
        {/* Mannequin canvas */}
        <div className="relative aspect-[3/4] overflow-hidden bg-gradient-to-b from-muted to-background">
          {/* subtle grid floor */}
          <div
            className="absolute inset-0 opacity-[0.04]"
            style={{
              backgroundImage:
                "linear-gradient(var(--color-foreground) 1px, transparent 1px), linear-gradient(90deg, var(--color-foreground) 1px, transparent 1px)",
              backgroundSize: "24px 24px",
            }}
          />
          <AnimatePresence mode="wait">
            {showPhoto ? (
              <motion.div
                key={tryonUrl ?? "local-photo"}
                initial={{ opacity: 0, scale: 1.02 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.4 }}
                className="absolute inset-0"
              >
                <img
                  src={tryonUrl ?? userPhoto!}
                  alt="Try-on"
                  className="h-full w-full object-cover"
                />
                {!tryonUrl && equippedCount > 0 && userPhoto && (
                  <img
                    src={tryonImg}
                    alt=""
                    className="absolute inset-0 h-full w-full object-cover mix-blend-luminosity opacity-90"
                  />
                )}
              </motion.div>
            ) : (
              <motion.div
                key="placeholder"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="absolute inset-0 flex flex-col items-center justify-center gap-4 px-6"
              >
                <div
                  className="text-muted-foreground/35"
                  aria-hidden
                >
                  <svg
                    viewBox="0 0 120 200"
                    className="mx-auto h-40 w-24 sm:h-48 sm:w-28"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth={1.25}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <ellipse cx="60" cy="28" rx="22" ry="24" />
                    <path d="M60 52v18M32 78c0-12 12-22 28-22s28 10 28 22v72c0 6-4 10-10 10H42c-6 0-10-4-10-10V78z" />
                    <path d="M32 78 18 92M88 78l14 14M42 150v38M78 150v38" opacity={0.85} />
                  </svg>
                </div>
                <div className="text-center">
                  <p className="text-xs font-medium text-muted-foreground">
                    Your character
                  </p>
                  <p className="mt-1 max-w-[200px] text-[11px] leading-snug text-muted-foreground/70">
                    Upload a photo in the add zone to see the live try-on.
                  </p>
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {rendering && (
            <div className="absolute inset-0 flex items-center justify-center bg-background/60 backdrop-blur-sm">
              <div className="flex items-center gap-2 rounded-full bg-card px-4 py-2 text-sm shadow-lg">
                <Loader2 className="h-4 w-4 animate-spin text-accent" />
                Rendering try-on…
              </div>
            </div>
          )}
        </div>

        {/* Equipment slots */}
        <div className="flex w-16 flex-col gap-2 border-l border-border bg-muted/30 p-2 sm:w-20">
          {CATEGORIES.map((cat, i) => {
            const item = equippedItems[i];
            return (
              <div
                key={cat}
                className={`relative aspect-square overflow-hidden rounded-xl border ${
                  item ? "border-accent bg-card" : "border-dashed border-border bg-card/40"
                }`}
                title={cat}
              >
                {item ? (
                  <img src={item.image} alt={item.name} className="h-full w-full object-cover" />
                ) : (
                  <div className="flex h-full items-center justify-center text-[9px] uppercase tracking-wider text-muted-foreground">
                    {cat.slice(0, 3)}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Equipped summary */}
      <div className="border-t border-border px-5 py-3">
        <p className="text-[10px] uppercase tracking-wider text-muted-foreground">
          Wearing
        </p>
        <div className="mt-1 min-h-[20px] text-sm leading-tight text-foreground">
          {equippedCount > 0
            ? (
              <span className="flex flex-wrap gap-x-1.5 gap-y-0.5">
                {equippedItems.filter(Boolean).map((g, idx) => (
                  <span key={g!.id} className="inline">
                    {g!.name}
                    {idx < equippedCount - 1 && <span className="text-muted-foreground mx-1.5">·</span>}
                  </span>
                ))}
              </span>
            )
            : "Nothing yet"}
        </div>
      </div>
    </section>
  );
}
