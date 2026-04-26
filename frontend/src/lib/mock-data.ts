import refStreet from "@/assets/ref-street.jpg";
import refMinimal from "@/assets/ref-minimal.jpg";

export type Category = "Top" | "Bottom" | "Shoes" | "Outerwear" | "Accessory";
export const CATEGORIES: Category[] = ["Top", "Bottom", "Shoes", "Outerwear", "Accessory"];

export type Garment = {
  id: string;
  name: string;
  category: Category;
  image: string;
  color?: string;
  source?: "upload" | "seed";
};

export type Reference = {
  id: string;
  image: string;
  source: "Pinterest" | "Instagram" | "Upload";
  note?: string;
};

export const seedWardrobe: Garment[] = [];

export const seedReferences: Reference[] = [
  { id: "r1", image: refStreet, source: "Pinterest", note: "Oversized neutrals" },
  { id: "r2", image: refMinimal, source: "Instagram", note: "Tonal tailoring" },
];

export const occasions = ["Casual", "Date", "Interview", "Party"] as const;
export type Occasion = (typeof occasions)[number];

export const mockChatReplies = [
  "Love it — pairing the bomber with the indigo denim and chelsea boots. Sharper edge.",
  "Going monochrome. All cream up top, black on the bottom. Very clean.",
  "Swapped sneakers for boots, kept the cargos. More versatile for evening.",
  "Layering the hoodie under the bomber. Reads street, but elevated.",
];
