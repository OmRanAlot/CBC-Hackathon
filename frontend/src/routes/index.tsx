import { useEffect, useMemo, useState, useCallback } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { Sparkles, UserCircle2, Shirt, RotateCcw } from "lucide-react";
import { WardrobeCloset } from "@/components/WardrobeCloset";
import { ReferenceBoard } from "@/components/ReferenceBoard";
import type { RefImage } from "@/components/ReferenceBoard";
import { Mannequin } from "@/components/Mannequin";
import { StylistThinkingPanel } from "@/components/StylistThinkingPanel";
import { UploadDrop } from "@/components/UploadDrop";
import {
  CATEGORIES,
  seedWardrobe,
  type Category,
  type Garment,
} from "@/lib/mock-data";
import {
  uploadWardrobeImage,
  fetchWardrobeLibrary,
  deleteWardrobeItem,
  requestTryOnWithOutfit,
  matchWardrobe,
  matchWardrobeWithClaude,
  uploadReference,
  fetchReferences,
  deleteReference,
  type MatchResult,
  type ClaudeMatchResult,
  type ClaudeOutfitOption,
  API_BASE,
  type WardrobeItemAPI,
} from "@/lib/api";
// ---------------------------------------------------------------------------
// Try-on cache — keyed by a hash of (base image fingerprint + item IDs + ref paths)
// Stored in localStorage so it survives page refreshes.
// ---------------------------------------------------------------------------
const TRYON_CACHE_INDEX_KEY = "atelier_tryon_cache_index";
const TRYON_CACHE_MAX = 20;

function _simpleHash(s: string): string {
  let h = 0;
  for (let i = 0; i < s.length; i++) {
    h = (Math.imul(31, h) + s.charCodeAt(i)) | 0;
  }
  return (h >>> 0).toString(36);
}

function tryonCacheKey(
  baseFingerprint: string,
  itemIds: string[],
  refPaths: string[],
): string {
  const raw = [
    "v1",
    baseFingerprint,
    [...itemIds].sort().join(","),
    [...refPaths].sort().join(","),
  ].join("|");
  return "atelier_tryon_" + _simpleHash(raw);
}

function cacheGet(key: string): string | null {
  try { return localStorage.getItem(key); } catch { return null; }
}

function cacheSet(key: string, url: string): void {
  try {
    localStorage.setItem(key, url);
    const index: string[] = JSON.parse(localStorage.getItem(TRYON_CACHE_INDEX_KEY) ?? "[]");
    const updated = [key, ...index.filter((k) => k !== key)].slice(0, TRYON_CACHE_MAX);
    // Evict entries that fell off the end
    for (const old of index.slice(TRYON_CACHE_MAX - 1)) {
      if (!updated.includes(old)) localStorage.removeItem(old);
    }
    localStorage.setItem(TRYON_CACHE_INDEX_KEY, JSON.stringify(updated));
  } catch { /* localStorage full or unavailable */ }
}

/** Demo reset: wipe try-on persistence only (no server deletes). */
function clearTryonLocalStorage(): void {
  try {
    for (let i = localStorage.length - 1; i >= 0; i--) {
      const key = localStorage.key(i);
      if (key?.startsWith("atelier_tryon")) localStorage.removeItem(key);
    }
  } catch { /* localStorage unavailable */ }
}

const TYPE_TO_CATEGORY: Record<string, Category> = {
  top: "Top", shirt: "Top", blouse: "Top", tshirt: "Top",
  bottom: "Bottom", pants: "Bottom", jeans: "Bottom", skirt: "Bottom", shorts: "Bottom", trousers: "Bottom",
  shoes: "Shoes", sneakers: "Shoes", boots: "Shoes", heels: "Shoes", sandals: "Shoes",
  outerwear: "Outerwear", jacket: "Outerwear", coat: "Outerwear", blazer: "Outerwear", bomber: "Outerwear",
  accessory: "Accessory", hat: "Accessory", bag: "Accessory", belt: "Accessory", scarf: "Accessory",
};

function mapType(type: string): Category {
  return TYPE_TO_CATEGORY[type.toLowerCase()] ?? "Accessory";
}

function apiItemToGarment(item: WardrobeItemAPI): Garment {
  return {
    id: item.id,
    name: item.name,
    category: mapType(item.type),
    image: item.image_url ? `${API_BASE}${item.image_url}` : item.image,
    source: "upload",
  };
}

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Atelier — Build Your Style Character" },
      {
        name: "description",
        content:
          "Upload your wardrobe, drop in inspiration from Pinterest or Instagram, and dress a virtual try-on character with your AI stylist.",
      },
      { property: "og:title", content: "Atelier — Build Your Style Character" },
      {
        property: "og:description",
        content: "Your wardrobe, your inspiration, your AI stylist.",
      },
    ],
  }),
  component: Index,
});

const emptyEquipped: Record<Category, string | null> = {
  Top: null,
  Bottom: null,
  Shoes: null,
  Outerwear: null,
  Accessory: null,
};

function Index() {
  const [wardrobe, setWardrobe] = useState<Garment[]>(seedWardrobe);
  const [references, setReferences] = useState<RefImage[]>([]);
  const [equipped, setEquipped] = useState<Record<Category, string | null>>(emptyEquipped);
  const [wardrobeFilter, setWardrobeFilter] = useState<Category | "All">("All");
  const [userPhoto, setUserPhoto] = useState<string | null>(null);
  const [rendering, setRendering] = useState(false);
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [uploading, setUploading] = useState(false);
  const [tryonUrl, setTryonUrl] = useState<string | null>(null);

  useEffect(() => {
    const stored = localStorage.getItem("atelier_tryon_url");
    if (stored) setTryonUrl(stored);
  }, []);
  const [matching, setMatching] = useState(false);
  const [stylistLog, setStylistLog] = useState<string[]>([]);
  const [claudeOutfits, setClaudeOutfits] = useState<ClaudeOutfitOption[] | null>(null);
  const [stylistSummary, setStylistSummary] = useState<string | null>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) return;
      const el = document.activeElement;
      if (
        el &&
        (el.tagName === "INPUT" ||
          el.tagName === "TEXTAREA" ||
          (el as HTMLElement).isContentEditable)
      ) {
        return;
      }
      e.preventDefault();
      clearTryonLocalStorage();
      setReferences([]);
      setWardrobe([]);
      setEquipped({ ...emptyEquipped });
      setUserPhoto(null);
      setTryonUrl(null);
      setSessionId(undefined);
      setStylistLog([]);
      setClaudeOutfits(null);
      setStylistSummary(null);
      setMatching(false);
      setRendering(false);
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  const itemById = useMemo(
    () => Object.fromEntries(wardrobe.map((g) => [g.id, g])),
    [wardrobe],
  );

  // Compute a stable cache key for the current try-on inputs.
  const currentCacheKey = useMemo(() => {
    const base = tryonUrl ?? (userPhoto ? `p:${userPhoto.length}:${userPhoto.slice(-20)}` : "");
    if (!base) return null;
    const itemIds = Object.values(equipped).filter(Boolean) as string[];
    if (itemIds.length === 0) return null;
    const refPaths = references.map((r) => r.image);
    return tryonCacheKey(base, itemIds, refPaths);
  }, [tryonUrl, userPhoto, equipped, references]);

  const hasCachedTryon = useMemo(
    () => (currentCacheKey ? !!cacheGet(currentCacheKey) : false),
    // Re-evaluate whenever the key changes (which covers item/ref/base changes).
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [currentCacheKey, tryonUrl],
  );

  // Refill wardrobe from server disk manifest (survives refresh; images served from /assets/uploads)
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { items } = await fetchWardrobeLibrary();
        if (cancelled || !items.length) return;
        const fromDisk = items.map(apiItemToGarment);
        setWardrobe((prev) => {
          const seen = new Set(fromDisk.map((g) => g.id));
          return [...fromDisk, ...prev.filter((g) => !seen.has(g.id))];
        });
      } catch (e) {
        console.error("[wardrobe library]", e);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // Load references from server
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const refs = await fetchReferences();
        if (cancelled || !refs.length) return;
        const processedRefs = refs.map((r) => ({
          ...r,
          image: r.image.startsWith("/") ? `${API_BASE}${r.image}` : r.image,
        }));
        setReferences(processedRefs);
      } catch (e) {
        console.error("[references]", e);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const triggerRender = () => {
    setRendering(true);
    setTimeout(() => setRendering(false), 900);
  };

  const handleEquip = (id: string) => {
    const item = itemById[id];
    if (!item) return;
    setEquipped((prev) => ({
      ...prev,
      [item.category]: prev[item.category] === id ? null : id,
    }));
  };

  const handleRemove = (id: string) => {
    setWardrobe((w) => w.filter((g) => g.id !== id));
    setEquipped((prev) => {
      const next = { ...prev };
      for (const k of CATEGORIES) if (next[k] === id) next[k] = null;
      return next;
    });
    deleteWardrobeItem(id).catch((err) => console.error("[wardrobe delete]", err));
  };

  const findMatchingGarment = (dataUrl: string, targetCategory?: Category): Garment | null => {
    const img = new window.Image();
    img.src = dataUrl;
    const aspect = img.width && img.height ? img.width / img.height : 1;
    for (const item of wardrobe) {
      if (targetCategory && item.category !== targetCategory) continue;
      return item;
    }
    return wardrobe[0] ?? null;
  };

  const addWardrobeItem = (_file: File, dataUrl: string) => {
    setUploading(true);
    uploadWardrobeImage(dataUrl, sessionId, "single")
      .then((result) => {
        setSessionId(result.session_id);
        const newItems = result.items.map(apiItemToGarment);
        const hasSimilar = newItems.some((newItem) =>
          wardrobe.some((w) => w.category === newItem.category)
        );
        if (hasSimilar && wardrobe.length > 0) {
          const detectedType = result.items[0]?.type ?? "";
          const detectedCategory = TYPE_TO_CATEGORY[detectedType] ?? "Accessory";
          const existing = wardrobe.find((w) => w.category === detectedCategory);
          if (existing) {
            setEquipped((prev) => ({ ...prev, [detectedCategory]: existing.id }));
            return;
          }
        }
        setWardrobe((w) => [...newItems, ...w]);
      })
      .catch((err) => {
        console.error("[upload]", err);
      })
      .finally(() => {
        setUploading(false);
      });
  };

  const addOutfitItems = (_file: File, dataUrl: string) => {
    setUploading(true);
    uploadWardrobeImage(dataUrl, sessionId, "outfit")
      .then((result) => {
        setSessionId(result.session_id);
        const newItems = result.items.map(apiItemToGarment);
        setWardrobe((w) => [...newItems, ...w]);
      })
      .catch((err) => {
        console.error("[upload outfit]", err);
      })
      .finally(() => {
        setUploading(false);
      });
  };

  const addReference = async (_file: File, dataUrl: string) => {
    setUploading(true);
    try {
      const ref = await uploadReference(dataUrl);
      setReferences((r) => [ref, ...r]);
    } catch (err) {
      console.error("[add reference]", err);
    } finally {
      setUploading(false);
    }
  };

  const addReferenceUrl = (url: string) => {
    setReferences((r) => [
      {
        id: crypto.randomUUID(),
        image: url,
        source: /pinterest/i.test(url) ? "Pinterest" : "Instagram",
        note: "From link",
      },
      ...r,
    ]);
  };

  const handleRemoveReference = async (id: string, imageUrl: string) => {
    setReferences((r) => r.filter((x) => x.id !== id));
    try {
      await deleteReference(id);
    } catch (err) {
      console.error("[delete reference]", err);
    }
  };

  const handleUserPhoto = (_f: File, dataUrl: string) => {
    setUserPhoto(null);
  };

  const handleResetDefault = () => {
    setUserPhoto(null);
    setTryonUrl(null);
    localStorage.removeItem("atelier_tryon_url");
  };

  /**
   * Outfit try-on. Pass `equippedOverride` when the sidebar state has not flushed yet
   * (e.g. immediately after choosing a stylist look).
   */
  const runOutfitTryOn = useCallback(
    async (equippedOverride?: Record<Category, string | null>) => {
      const eq = equippedOverride ?? equipped;
      const baseImage = tryonUrl ?? userPhoto;
      if (!baseImage || !Object.values(eq).some(Boolean)) return;

      const equippedItems = Object.entries(eq)
        .filter(([, id]) => id)
        .map(([category, id]) => {
          const item = itemById[id!];
          return item ? { category, name: item.name, image: item.image } : null;
        })
        .filter(Boolean) as { category: string; name: string; image: string }[];

      const refImages = references.map((r) => r.image).filter(Boolean);

      const base = tryonUrl ?? (userPhoto ? `p:${userPhoto.length}:${userPhoto.slice(-20)}` : "");
      const itemIds = Object.values(eq).filter(Boolean) as string[];
      const cacheKey = base && itemIds.length ? tryonCacheKey(base, itemIds, refImages) : null;

      if (cacheKey) {
        const cached = cacheGet(cacheKey);
        if (cached) {
          console.log("[tryon:outfit] cache HIT →", cached);
          localStorage.setItem("atelier_tryon_url", cached);
          setTryonUrl(cached);
          return;
        }
      }

      setRendering(true);
      try {
        console.log(
          "[tryon:outfit] cache MISS — base=",
          tryonUrl ? "model" : "raw-photo",
          "items=",
          equippedItems.length,
          "refs=",
          refImages.length,
        );

        const result = await requestTryOnWithOutfit(
          baseImage,
          sessionId,
          equippedItems,
          "outfit",
          refImages,
        );
        const url = `${API_BASE}${result.image_url}`;
        localStorage.setItem("atelier_tryon_url", url);
        setTryonUrl(url);

        if (cacheKey) cacheSet(cacheKey, url);
      } catch (err) {
        console.error("[tryon:outfit]", err);
      } finally {
        setRendering(false);
      }
    },
    [tryonUrl, userPhoto, equipped, references, sessionId, itemById],
  );

  const handleApplyOutfit = useCallback(() => runOutfitTryOn(), [runOutfitTryOn]);

  const handleTryOn = handleApplyOutfit;

  const handleSelectStylistOutfit = useCallback(
    async (outfit: ClaudeOutfitOption) => {
      const next: Record<Category, string | null> = { ...emptyEquipped };
      const slotToCategory: Record<string, Category> = {
        top: "Top",
        bottom: "Bottom",
        shoes: "Shoes",
        outerwear: "Outerwear",
      };
      for (const [slot, cat] of Object.entries(slotToCategory)) {
        const id = outfit[slot as keyof ClaudeOutfitOption];
        if (typeof id === "string" && id && itemById[id]) next[cat] = id;
      }
      setEquipped(next);
      await runOutfitTryOn(next);
    },
    [itemById, runOutfitTryOn],
  );

  const randomize = () => {
    const next: Record<Category, string | null> = { ...emptyEquipped };
    for (const cat of CATEGORIES) {
      const pool = wardrobe.filter((g) => g.category === cat);
      if (pool.length) next[cat] = pool[Math.floor(Math.random() * pool.length)].id;
    }
    setEquipped(next);
    triggerRender();
  };

  const clearEquipped = () => setEquipped(emptyEquipped);

  const handleMatch = async (refIds: string[]) => {
    if (refIds.length === 0 || wardrobe.length === 0) return;
    setMatching(true);
    setStylistLog([]);
    setClaudeOutfits(null);
    setStylistSummary(null);
    try {
      if (sessionId) {
        const result: ClaudeMatchResult = await matchWardrobeWithClaude(sessionId, refIds);
        setStylistLog(result.thinking_log ?? []);
        setClaudeOutfits(result.outfits ?? []);
        setStylistSummary(result.reasoning?.trim() ? result.reasoning : null);
      } else {
        const urls = references
          .filter((r) => refIds.includes(r.id))
          .map((r) => r.image);
        const result: MatchResult = await matchWardrobe(wardrobe, urls);

        // Map heuristic suggestions into the sidebar's ClaudeOutfitOption format
        const mapped: ClaudeOutfitOption[] = result.suggestions.slice(0, 3).map((s, i) => {
          const slots: Record<string, string> = {};
          for (const item of s.items) {
            const cat = (TYPE_TO_CATEGORY[item.type] ?? "Accessory").toLowerCase();
            const slot = cat === "top" ? "top" : cat === "bottom" ? "bottom" : cat === "shoes" ? "shoes" : cat === "outerwear" ? "outerwear" : null;
            if (slot && !slots[slot]) slots[slot] = item.id;
          }
          return {
            label: i === 0 ? "Best match" : `Alternative ${i}`,
            top: slots["top"] ?? "",
            bottom: slots["bottom"] ?? "",
            shoes: slots["shoes"] ?? "",
            outerwear: slots["outerwear"] ?? "",
            why: s.reasoning,
          };
        });

        const aesthetics = result.analysis.aesthetic.join(", ");
        setStylistLog([
          `Analyzing your ${refIds.length} reference image${refIds.length > 1 ? "s" : ""}…`,
          `Detected aesthetic: ${aesthetics || "casual"}.`,
          `Color palette: ${result.analysis.colors.join(", ") || "mixed"}.`,
          `Scanning wardrobe for matches…`,
          `Found ${result.suggestions.length} potential look${result.suggestions.length !== 1 ? "s" : ""}.`,
        ]);
        setClaudeOutfits(mapped.length ? mapped : null);
        setStylistSummary(
          mapped.length
            ? `${result.analysis.mood ? result.analysis.mood + " · " : ""}${result.analysis.silhouette ? result.analysis.silhouette + " silhouette · " : ""}Based on your ${aesthetics} references.`
            : null,
        );
      }
    } catch (err) {
      console.error("[match]", err);
    } finally {
      setMatching(false);
    }
  };

  const scrollToAdd = () => {
    document.getElementById("add-zone")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-border/60 bg-background/80 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-foreground text-background">
              <Sparkles className="h-4 w-4" />
            </div>
            <span className="text-lg font-medium tracking-tight text-foreground">
              Atelier
            </span>
          </div>
          <div className="hidden items-center gap-4 text-xs text-muted-foreground sm:flex">
            <span className="inline-flex items-center gap-1.5">
              <Shirt className="h-3.5 w-3.5" /> {wardrobe.length} items
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Sparkles className="h-3.5 w-3.5" /> {references.length} refs
            </span>
            <span className="text-muted-foreground/80">
              Demo reset{" "}
              <kbd className="rounded border border-border bg-muted px-1 py-px font-mono text-[10px]">
                /
              </kbd>
            </span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-8">
        {/* Hero */}
        <div className="mb-6 sm:mb-8">
          <h1 className="text-balance text-3xl font-medium tracking-tight text-foreground sm:text-5xl">
            Dress your <span className="italic text-accent">character.</span>
          </h1>
          <p className="mt-2 max-w-xl text-sm text-muted-foreground sm:text-base">
            Build a digital wardrobe, save the looks that inspire you, and try
            everything on — all in one place.
          </p>
        </div>

        {/* Two-column workspace: closet/refs on left, mannequin + chat on right */}
        <div className="grid gap-6 lg:grid-cols-[1.5fr_1fr]">
          {/* LEFT: add zone, wardrobe, references */}
          <div className="space-y-6">
            {/* Add zone */}
            <section
              id="add-zone"
              className="rounded-3xl bg-card p-5 sm:p-6"
              style={{ boxShadow: "var(--shadow-card)" }}
            >
              <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                <UserCircle2 className="h-3.5 w-3.5" />
                Add to your world
              </div>
              <h2 className="mt-1 text-2xl font-medium tracking-tight text-foreground">
                Upload
              </h2>
              <div className="mt-4 grid gap-3 sm:grid-cols-3">
                <UploadDrop
                  title="Yourself"
                  subtitle="A clear photo for try-on"
                  icon={UserCircle2}
                  onFile={handleUserPhoto}
                />
                <UploadDrop
                  title="Clothing item"
                  subtitle="Single piece to add"
                  icon={Shirt}
                  loading={uploading}
                  onFile={addWardrobeItem}
                />
                <UploadDrop
                  title="Full outfit"
                  subtitle="We'll split it into pieces"
                  icon={Sparkles}
                  loading={uploading}
                  onFile={addOutfitItems}
                />
              </div>
            </section>

            <WardrobeCloset
              items={wardrobe}
              equipped={equipped}
              filter={wardrobeFilter}
              onFilterChange={setWardrobeFilter}
              onEquip={handleEquip}
              onRemove={handleRemove}
              onAddClick={scrollToAdd}
            />

            <ReferenceBoard
              references={references}
              onAdd={addReference}
              onAddUrl={addReferenceUrl}
              onRemove={handleRemoveReference}
              onMatch={handleMatch}
              matching={matching}
              uploading={uploading}
            />
          </div>
          {/* RIGHT: sticky mannequin + chat */}
          <div className="space-y-6 lg:sticky lg:top-20 lg:self-start">
            <Mannequin
              equipped={equipped}
              items={wardrobe}
              userPhoto={userPhoto}
              rendering={rendering}
              tryonUrl={tryonUrl}
              hasCachedTryon={hasCachedTryon}
              onTryOn={handleTryOn}
              onApply={handleApplyOutfit}
              onRandomize={randomize}
              onClear={clearEquipped}
              onReset={handleResetDefault}
            />
            <StylistThinkingPanel
              thinkingLog={stylistLog}
              outfits={claudeOutfits}
              summary={stylistSummary}
              matching={matching}
              itemById={itemById}
              onSelectOutfit={handleSelectStylistOutfit}
            />
          </div>
        </div>
      </main>

      <footer className="border-t border-border/60 py-8 text-center text-xs text-muted-foreground">
        Atelier · Mock demo · Build your style
      </footer>

    </div>
  );
}
