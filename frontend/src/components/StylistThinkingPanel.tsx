import { useEffect, useRef, useState } from "react";
import { BrainCircuit, Loader2, Sparkles, Star } from "lucide-react";
import type { ClaudeOutfitOption } from "@/lib/api";
import type { Garment } from "@/lib/mock-data";

const SLOTS: { key: keyof Pick<ClaudeOutfitOption, "top" | "bottom" | "shoes" | "outerwear">; label: string }[] = [
  { key: "top", label: "Top" },
  { key: "bottom", label: "Bottom" },
  { key: "shoes", label: "Shoes" },
  { key: "outerwear", label: "Outer" },
];

// Fake stylist "thinking" lines shown while the API call is in-flight.
const MOCK_THINKING_LINES = [
  "Scanning reference images for silhouette and proportion…",
  "Reading color temperature — warm neutrals with cool undertones detected.",
  "Cross-referencing texture signals: structured vs. relaxed layering.",
  "Evaluating wardrobe candidates against reference palette…",
  "Checking current weather conditions — adjusting for outerwear…",
  "Weighing occasion cues and aesthetic coherence…",
  "Ranking top candidates by visual alignment score…",
  "Finalizing outfit proposals…",
];

type Props = {
  thinkingLog: string[];
  outfits: ClaudeOutfitOption[] | null;
  summary: string | null;
  matching: boolean;
  itemById: Record<string, Garment>;
  onSelectOutfit: (outfit: ClaudeOutfitOption) => void;
};

export function StylistThinkingPanel({
  thinkingLog,
  outfits,
  summary,
  matching,
  itemById,
  onSelectOutfit,
}: Props) {
  const logRef = useRef<HTMLDivElement>(null);
  const [mockLines, setMockLines] = useState<string[]>([]);
  const mockTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // While matching, drip mock thinking lines in. Clear them when real log arrives.
  useEffect(() => {
    if (matching) {
      setMockLines([]);
      let idx = 0;
      mockTimerRef.current = setInterval(() => {
        if (idx < MOCK_THINKING_LINES.length) {
          setMockLines((prev) => [...prev, MOCK_THINKING_LINES[idx]]);
          idx++;
        } else {
          clearInterval(mockTimerRef.current!);
        }
      }, 600);
    } else {
      if (mockTimerRef.current) clearInterval(mockTimerRef.current);
      setMockLines([]);
    }
    return () => {
      if (mockTimerRef.current) clearInterval(mockTimerRef.current);
    };
  }, [matching]);

  const displayLines = thinkingLog.length > 0 ? thinkingLog : mockLines;

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: "smooth" });
  }, [displayLines, matching]);

  const primaryOutfit = outfits?.[0] ?? null;
  const alternativeOutfits = outfits?.slice(1) ?? [];

  return (
    <section
      className="flex max-h-[620px] flex-col rounded-3xl bg-card"
      style={{ boxShadow: "var(--shadow-card)" }}
    >
      <div className="flex items-center gap-2 border-b border-border px-5 py-4">
        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-accent/15">
          <BrainCircuit className="h-4 w-4 text-accent" />
        </div>
        <div>
          <p className="text-sm font-medium text-foreground">Claude stylist</p>
          <p className="text-xs text-muted-foreground">Thinking log & outfit picks</p>
        </div>
      </div>

      {/* Thinking log */}
      <div ref={logRef} className="max-h-48 min-h-[7rem] space-y-2 overflow-y-auto border-b border-border/60 px-5 py-3">
        {matching && displayLines.length === 0 && (
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-accent" />
            Warming up the stylist…
          </div>
        )}
        {displayLines.map((line, i) => (
          <p
            key={`${i}-${line.slice(0, 24)}`}
            className="font-mono text-[11px] leading-relaxed text-muted-foreground"
          >
            {matching && thinkingLog.length === 0 ? (
              <span className="text-accent/80">&rsaquo; </span>
            ) : (
              <span className="text-muted-foreground/50">&rsaquo; </span>
            )}
            {line}
          </p>
        ))}
        {!matching && displayLines.length === 0 && (
          <p className="text-xs text-muted-foreground">
            Select refs on the mood board and press &ldquo;Create from refs&rdquo; to see Claude&apos;s reasoning
            and outfit picks here.
          </p>
        )}
      </div>

      {/* Summary */}
      {summary && (
        <div className="border-b border-border/60 px-5 py-3">
          <p className="text-[10px] font-medium uppercase tracking-wider text-accent">Summary</p>
          <p className="mt-1 text-sm leading-relaxed text-foreground/90">{summary}</p>
        </div>
      )}

      {/* Outfit picks */}
      <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4">
        <div className="flex items-center gap-2 text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
          <Sparkles className="h-3 w-3" />
          Outfits you can try
        </div>

        {!matching && displayLines.length > 0 && (!outfits || outfits.length === 0) && (
          <p className="text-xs text-muted-foreground">No outfit options in the last response.</p>
        )}

        {/* Primary — highly recommended */}
        {primaryOutfit && (
          <OutfitCard
            outfit={primaryOutfit}
            idx={0}
            itemById={itemById}
            onSelectOutfit={onSelectOutfit}
            primary
          />
        )}

        {/* Alternatives */}
        {alternativeOutfits.map((outfit, idx) => (
          <OutfitCard
            key={`${outfit.label}-${idx + 1}`}
            outfit={outfit}
            idx={idx + 1}
            itemById={itemById}
            onSelectOutfit={onSelectOutfit}
          />
        ))}
      </div>
    </section>
  );
}

function OutfitCard({
  outfit,
  idx,
  itemById,
  onSelectOutfit,
  primary = false,
}: {
  outfit: ClaudeOutfitOption;
  idx: number;
  itemById: Record<string, Garment>;
  onSelectOutfit: (outfit: ClaudeOutfitOption) => void;
  primary?: boolean;
}) {
  return (
    <div
      className={`rounded-2xl border p-3 transition-colors ${
        primary
          ? "border-accent/40 bg-accent/5 ring-1 ring-accent/20"
          : "border-border bg-muted/20"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex flex-col gap-1">
          {primary && (
            <span className="inline-flex items-center gap-1 rounded-full bg-accent px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-accent-foreground">
              <Star className="h-2.5 w-2.5 fill-current" />
              Highly recommended
            </span>
          )}
          <p className="text-sm font-medium text-foreground">{outfit.label || `Look ${idx + 1}`}</p>
        </div>
        <button
          type="button"
          onClick={() => onSelectOutfit(outfit)}
          className="shrink-0 rounded-full bg-accent px-3 py-1 text-[11px] font-medium text-accent-foreground transition hover:bg-accent/90"
        >
          Wear &amp; try-on
        </button>
      </div>

      <div className="mt-2 flex flex-wrap gap-1.5">
        {SLOTS.map(({ key, label }) => {
          const id = outfit[key];
          const g = id ? itemById[id] : null;
          if (!g) return null;
          return (
            <span
              key={key}
              className="inline-flex items-center gap-1 rounded-full border border-border bg-background/80 px-2 py-0.5 text-[10px] text-foreground"
            >
              <img src={g.image} alt="" className="h-5 w-5 rounded object-cover" />
              <span className="max-w-[120px] truncate">{g.name}</span>
              <span className="text-muted-foreground">({label})</span>
            </span>
          );
        })}
      </div>

      {outfit.why && (
        <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
          <span className="font-medium text-foreground/80">Why: </span>
          {outfit.why}
        </p>
      )}
    </div>
  );
}
