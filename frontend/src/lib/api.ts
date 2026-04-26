export const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? "http://localhost:8000";

export interface WardrobeItemAPI {
  id: string;
  type: string;
  name: string;
  aesthetic: string[];
  tags: string[];
  image: string;
  image_url: string | null;
}

export interface WardrobeUploadResult {
  session_id: string;
  items: WardrobeItemAPI[];
}

export interface TryOnResult {
  image_url: string;
  version: number;
}

export interface TryOnWithOutfitRequest {
  image: string;
  session_id?: string;
  equipped_items: { category: string; name: string; image: string }[];
  mode?: "photo" | "outfit";
  reference_images?: string[];
}

export async function requestTryOn(
  imageDataUrl: string,
  sessionId?: string,
  mode: "photo" | "outfit" = "photo",
): Promise<TryOnResult> {
  const res = await fetch(`${API_BASE}/tryon`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ image: imageDataUrl, session_id: sessionId ?? null, mode }),
  });
  if (!res.ok) {
    const msg = await res.text().catch(() => String(res.status));
    throw new Error(`Try-on failed (${res.status}): ${msg}`);
  }
  return res.json() as Promise<TryOnResult>;
}

export async function requestTryOnWithOutfit(
  imageDataUrl: string,
  sessionId: string | undefined,
  equippedItems: { category: string; name: string; image: string }[],
  mode: "photo" | "outfit" = "outfit",
  referenceImages: string[] = [],
): Promise<TryOnResult> {
  const res = await fetch(`${API_BASE}/tryon`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      image: imageDataUrl,
      session_id: sessionId ?? null,
      equipped_items: equippedItems,
      mode,
      reference_images: referenceImages,
    }),
  });
  if (!res.ok) {
    const msg = await res.text().catch(() => String(res.status));
    throw new Error(`Try-on failed (${res.status}): ${msg}`);
  }
  return res.json() as Promise<TryOnResult>;
}

export async function uploadWardrobeImage(
  dataUrl: string,
  sessionId?: string,
  mode: "single" | "outfit" = "single",
): Promise<WardrobeUploadResult> {
  const res = await fetch(`${API_BASE}/wardrobe/upload`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ image: dataUrl, session_id: sessionId ?? null, mode }),
  });
  if (!res.ok) {
    const msg = await res.text().catch(() => String(res.status));
    throw new Error(`Upload failed (${res.status}): ${msg}`);
  }
  return res.json() as Promise<WardrobeUploadResult>;
}

export async function fetchWardrobeLibrary(): Promise<WardrobeUploadResult> {
  const res = await fetch(`${API_BASE}/wardrobe/library`);
  if (!res.ok) {
    const msg = await res.text().catch(() => String(res.status));
    throw new Error(`Wardrobe library failed (${res.status}): ${msg}`);
  }
  return res.json() as Promise<WardrobeUploadResult>;
}

export interface OutfitSuggestion {
  id: string;
  type: string;
  name: string;
  score: number;
}

export interface ReferenceItem {
  id: string;
  image: string;
  source: string;
  note: string | null;
  aesthetic: string[];
  colors: string[];
}

export interface MatchResult {
  analysis: {
    colors: string[];
    aesthetic: string[];
    silhouette: string;
    mood: string;
  };
  suggestions: {
    items: OutfitSuggestion[];
    total_score: number;
    reasoning: string;
  }[];
  matched_items: {
    id: string;
    name: string;
    category: string;
    color: string;
    image: string;
    score: number;
  }[];
}

export async function matchWardrobe(
  wardrobe: { id: string; name: string; category: string; color?: string; image: string }[],
  referenceUrls: string[],
): Promise<MatchResult> {
  const wardrobePayload = wardrobe.map((item) => ({
    id: item.id,
    type: item.category.toLowerCase(),
    name: item.name,
    aesthetic: [],
    tags: [],
    image: item.image,
  }));
  const res = await fetch(`${API_BASE}/match`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ wardrobe: wardrobePayload, reference_urls: referenceUrls }),
  });
  if (!res.ok) {
    const msg = await res.text().catch(() => String(res.status));
    throw new Error(`Match failed (${res.status}): ${msg}`);
  }
  return res.json() as Promise<MatchResult>;
}

export async function uploadReference(
  imageDataUrl: string,
  note?: string,
  source: string = "Upload",
): Promise<ReferenceItem> {
  const res = await fetch(
    `${API_BASE}/references?note=${encodeURIComponent(note ?? "")}&source=${encodeURIComponent(source)}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image: imageDataUrl }),
    },
  );
  if (!res.ok) {
    const msg = await res.text().catch(() => String(res.status));
    throw new Error(`Reference upload failed (${res.status}): ${msg}`);
  }
  return res.json() as Promise<ReferenceItem>;
}

export async function fetchReferences(): Promise<ReferenceItem[]> {
  const res = await fetch(`${API_BASE}/references`);
  if (!res.ok) {
    const msg = await res.text().catch(() => String(res.status));
    throw new Error(`Fetch references failed (${res.status}): ${msg}`);
  }
  return res.json() as Promise<ReferenceItem[]>;
}

export async function deleteReference(refId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/references/${refId}`, { method: "DELETE" });
  if (!res.ok) {
    const msg = await res.text().catch(() => String(res.status));
    throw new Error(`Delete reference failed (${res.status}): ${msg}`);
  }
}

export async function deleteWardrobeItem(itemId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/wardrobe/items/${itemId}`, { method: "DELETE" });
  if (!res.ok && res.status !== 404) {
    const msg = await res.text().catch(() => String(res.status));
    throw new Error(`Delete wardrobe item failed (${res.status}): ${msg}`);
  }
}

// ── Claude-driven reference → wardrobe matching ────────────────────────────

export interface ClaudeOutfitOption {
  label: string;
  top: string;
  bottom: string;
  shoes: string;
  outerwear: string;
  why: string;
}

export interface ClaudeMatchResult {
  outfits: ClaudeOutfitOption[];
  reasoning: string;
  thinking_log: string[];
  reference_ids: string[];
  invalid_ids: string[];
  candidates: {
    id: string;
    type: string;
    name: string;
    image?: string;
    image_url?: string | null;
  }[];
}

/**
 * Ask Claude to pick wardrobe items that best recreate the selected reference looks.
 * Returns IDs that can be mapped to equipped slots in the wardrobe closet.
 */
export async function matchWardrobeWithClaude(
  sessionId: string,
  referenceIds: string[],
): Promise<ClaudeMatchResult> {
  const res = await fetch(`${API_BASE}/match-claude`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      reference_ids: referenceIds,
      server_base_url: API_BASE,
    }),
  });
  if (!res.ok) {
    const msg = await res.text().catch(() => String(res.status));
    throw new Error(`Claude match failed (${res.status}): ${msg}`);
  }
  return res.json() as Promise<ClaudeMatchResult>;
}
