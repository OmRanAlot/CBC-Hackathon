import { motion, AnimatePresence } from "framer-motion";
import { Plus, Shirt, Trash2, Sparkles } from "lucide-react";
import { CATEGORIES, type Category, type Garment } from "@/lib/mock-data";

type Props = {
  items: Garment[];
  equipped: Record<Category, string | null>;
  filter: Category | "All";
  onFilterChange: (filter: Category | "All") => void;
  onEquip: (id: string) => void;
  onRemove: (id: string) => void;
  onAddClick: () => void;
};

export function WardrobeCloset({ items, equipped, filter, onFilterChange, onEquip, onRemove, onAddClick }: Props) {
  const filtered = filter === "All" ? items : items.filter((i) => i.category === filter);
  const equippedIds = new Set(Object.values(equipped).filter(Boolean) as string[]);

  return (
    <section
      className="rounded-3xl bg-card p-5 sm:p-6"
      style={{ boxShadow: "var(--shadow-card)" }}
    >
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-muted-foreground">
            <Shirt className="h-3.5 w-3.5" />
            Wardrobe · {items.length} items
          </div>
          <h2 className="mt-1 text-2xl font-medium tracking-tight text-foreground">
            Your Closet
          </h2>
        </div>
        <button
          onClick={onAddClick}
          className="inline-flex items-center gap-2 rounded-full bg-foreground px-4 py-2 text-sm font-medium text-background transition hover:bg-foreground/90"
        >
          <Plus className="h-4 w-4" />
          Add item
        </button>
      </div>

      {/* Filter pills */}
      <div className="mt-4 flex flex-wrap gap-1.5">
        {(["All", ...CATEGORIES] as const).map((c) => {
          const active = filter === c;
          return (
            <button
              key={c}
              onClick={() => onFilterChange(c)}
              className={`rounded-full border px-3 py-1 text-xs transition ${
                active
                  ? "border-foreground bg-foreground text-background"
                  : "border-border bg-background text-muted-foreground hover:text-foreground"
              }`}
            >
              {c}
            </button>
          );
        })}
      </div>

      {/* Grid */}
      <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        <AnimatePresence mode="popLayout">
          {filtered.map((g) => {
            const isEquipped = equippedIds.has(g.id);
            return (
              <motion.div
                key={g.id}
                layout
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.9 }}
                transition={{ duration: 0.25 }}
                className={`group relative overflow-hidden rounded-2xl bg-card transition-all ${
                  isEquipped ? "ring-2 ring-accent" : "ring-1 ring-border"
                }`}
                style={{ boxShadow: "var(--shadow-soft)" }}
              >
                <button
                  onClick={() => onEquip(g.id)}
                  className="block w-full"
                  aria-label={`Equip ${g.name}`}
                >
                  <div className="aspect-square overflow-hidden bg-muted">
                    <img
                      src={g.image}
                      alt={g.name}
                      loading="lazy"
                      className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                    />
                  </div>
                  <div className="p-2.5 text-left">
                    <p className="text-[10px] uppercase tracking-wider text-muted-foreground">
                      {g.category}
                    </p>
                    <p className="truncate text-xs font-medium text-foreground">
                      {g.name}
                    </p>
                  </div>
                </button>
                {isEquipped && (
                  <div className="absolute left-2 top-2 flex items-center gap-1 rounded-full bg-accent px-2 py-0.5 text-[10px] font-medium text-accent-foreground">
                    <Sparkles className="h-2.5 w-2.5" />
                    Equipped
                  </div>
                )}
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onRemove(g.id);
                  }}
                  className="absolute right-2 top-2 rounded-full bg-background/90 p-1.5 opacity-0 backdrop-blur transition group-hover:opacity-100"
                  aria-label="Remove"
                >
                  <Trash2 className="h-3 w-3 text-foreground" />
                </button>
              </motion.div>
            );
          })}
        </AnimatePresence>
        {filtered.length === 0 && (
          <div className="col-span-full rounded-2xl border border-dashed border-border p-10 text-center text-sm text-muted-foreground">
            No {filter.toLowerCase()} items yet. Add one to your closet.
          </div>
        )}
      </div>
    </section>
  );
}
