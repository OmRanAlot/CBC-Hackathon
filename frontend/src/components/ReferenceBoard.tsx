import { motion, AnimatePresence } from "framer-motion";
import { Heart, X, Image as ImageIcon, Wand2, Check } from "lucide-react";
import { useState } from "react";
import { UploadDrop } from "./UploadDrop";
import { API_BASE } from "@/lib/api";

export type RefImage = {
  id: string;
  image: string;
  source: string;
  note?: string | null;
  aesthetic?: string[];
  colors?: string[];
};

type Props = {
  references: RefImage[];
  onAdd: (file: File, dataUrl: string) => void;
  onRemove: (id: string, imageUrl: string) => void;
  onMatch?: (ids: string[]) => void;
  matching?: boolean;
  uploading?: boolean;
};

export function ReferenceBoard({ references, onAdd, onRemove, onMatch, matching, uploading }: Props) {
  const [selected, setSelected] = useState<Set<string>>(new Set());

  const toggle = (id: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  };

  const handleMatch = () => {
    if (!onMatch || selected.size === 0) return;
    onMatch(Array.from(selected));
    setSelected(new Set());
  };

  return (
    <section
      className="rounded-3xl bg-card p-5 sm:p-6"
      style={{ boxShadow: "var(--shadow-card)" }}
    >
      <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-muted-foreground">
        <Heart className="h-3.5 w-3.5" />
        Inspiration · {references.length}
      </div>
      <h2 className="mt-1 text-2xl font-medium tracking-tight text-foreground">
        Mood Board
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Tap images to select, then create a look inspired by your picks.
      </p>

      <div className="mt-4">
        <UploadDrop
          title="Drop a reference image"
          subtitle="Screenshot from Pinterest, IG, anywhere"
          icon={ImageIcon}
          accent
          onFile={onAdd}
          loading={uploading}
        />
      </div>

      {references.length > 0 && (
        <div className="mt-4 flex justify-end">
          <button
            onClick={handleMatch}
            disabled={matching || selected.size === 0}
            className="inline-flex items-center gap-2 rounded-full bg-accent px-4 py-2 text-sm font-medium text-accent-foreground transition hover:bg-accent/90 disabled:opacity-40"
          >
            <Wand2 className="h-4 w-4" />
            {matching ? "Analyzing…" : selected.size > 0 ? `Create from ${selected.size} ref${selected.size > 1 ? "s" : ""}` : "Select refs to match"}
          </button>
        </div>
      )}

      <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3">
        <AnimatePresence mode="popLayout">
          {references.map((r) => {
            const isSelected = selected.has(r.id);
            return (
              <motion.div
                key={r.id}
                layout
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.9 }}
                className={`group relative cursor-pointer overflow-hidden rounded-2xl bg-muted ring-1 transition-all ${
                  isSelected ? "ring-accent" : "ring-border"
                }`}
                style={{ boxShadow: "var(--shadow-soft)" }}
                onClick={() => toggle(r.id)}
              >
                <div className="aspect-[4/5] overflow-hidden">
                  <img
                    src={r.image}
                    alt={r.note ?? "Reference"}
                    loading="lazy"
                    className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                  />
                </div>
                <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-black/70 to-transparent p-2.5">
                  <p className="text-[10px] uppercase tracking-wider text-white/80">
                    {r.source}
                  </p>
                  {r.note && (
                    <p className="truncate text-xs font-medium text-white">{r.note}</p>
                  )}
                </div>
                <div className="absolute right-2 top-2 flex items-center gap-1">
                  <div
                    className={`flex h-6 w-6 items-center justify-center rounded-full border-2 transition-all ${
                      isSelected
                        ? "border-accent bg-accent text-accent-foreground"
                        : "border-white/50 bg-black/30 text-white/0 group-hover:border-white/70"
                    }`}
                  >
                    <Check className="h-3.5 w-3.5" />
                  </div>
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onRemove(r.id, r.image);
                    setSelected((prev) => {
                      const next = new Set(prev);
                      next.delete(r.id);
                      return next;
                    });
                  }}
                  className="absolute left-2 top-2 rounded-full bg-background/90 p-1.5 opacity-0 backdrop-blur transition group-hover:opacity-100"
                  aria-label="Remove"
                >
                  <X className="h-3 w-3" />
                </button>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
    </section>
  );
}
