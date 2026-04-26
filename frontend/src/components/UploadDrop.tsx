import { useRef, useState } from "react";
import { Loader2, Upload, type LucideIcon } from "lucide-react";

type Props = {
  title: string;
  subtitle: string;
  icon: LucideIcon;
  accent?: boolean;
  loading?: boolean;
  onFile: (file: File, dataUrl: string) => void;
};

export function UploadDrop({ title, subtitle, icon: Icon, accent, loading, onFile }: Props) {
  const [drag, setDrag] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const handle = (file: File) => {
    if (!file.type.startsWith("image/")) return;
    const reader = new FileReader();
    reader.onload = (ev) => onFile(file, ev.target?.result as string);
    reader.readAsDataURL(file);
  };

  return (
    <button
      type="button"
      disabled={loading}
      onClick={() => !loading && inputRef.current?.click()}
      onDragOver={(e) => {
        e.preventDefault();
        if (!loading) setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        if (loading) return;
        const f = e.dataTransfer.files?.[0];
        if (f) handle(f);
      }}
      className={`group flex w-full flex-col items-center justify-center rounded-2xl border-2 border-dashed bg-card p-6 text-center transition-all ${
        loading
          ? "cursor-not-allowed opacity-60"
          : drag
            ? "border-accent bg-accent/5"
            : accent
              ? "border-accent/40 hover:border-accent hover:bg-accent/5"
              : "border-border hover:border-foreground/40 hover:bg-muted/40"
      }`}
      style={{ boxShadow: "var(--shadow-soft)" }}
    >
      <div
        className={`flex h-11 w-11 items-center justify-center rounded-xl transition-transform ${
          loading ? "" : "group-hover:scale-105"
        } ${accent ? "bg-accent/15 text-accent" : "bg-muted text-muted-foreground"}`}
      >
        {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : <Icon className="h-5 w-5" />}
      </div>
      <p className="mt-3 text-sm font-medium text-foreground">{title}</p>
      <p className="mt-0.5 text-xs text-muted-foreground">
        {loading ? "Processing…" : subtitle}
      </p>
      {!loading && (
        <div className="mt-3 inline-flex items-center gap-1.5 text-[11px] text-muted-foreground">
          <Upload className="h-3 w-3" />
          Drop or click
        </div>
      )}
      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) handle(f);
          e.target.value = "";
        }}
      />
    </button>
  );
}
