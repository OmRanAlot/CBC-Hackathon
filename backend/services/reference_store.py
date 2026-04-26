"""In-memory + disk store for reference images (mood board)."""

import base64
import json
import re
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv

ASSETS_REFS_DIR = Path(__file__).parent.parent / "assets" / "references"
MANIFEST_PATH = ASSETS_REFS_DIR / "manifest.json"


def decode_data_url(data_url: str) -> bytes:
    match = re.search(r"data:image/[^;]+;base64,(.+)", data_url, re.DOTALL)
    if match:
        return base64.b64decode(match.group(1).strip())
    return base64.b64decode(data_url.strip())


def save_reference_image(data_url: str) -> tuple[str, str]:
    """Write a reference image to assets/references/. Returns (abs_path, public_url)."""
    ASSETS_REFS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.jpg"
    file_path = ASSETS_REFS_DIR / filename
    file_path.write_bytes(decode_data_url(data_url))
    return str(file_path), f"/assets/references/{filename}"


def load_reference_manifest() -> list[dict]:
    if not MANIFEST_PATH.exists():
        return []
    try:
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8")).get(
            "references", []
        )
    except Exception as e:
        print(f"[reference manifest] read error: {e}")
        return []


def append_reference(item: dict) -> None:
    """Persist a reference entry to manifest."""
    ASSETS_REFS_DIR.mkdir(parents=True, exist_ok=True)
    refs = load_reference_manifest()
    refs = [r for r in refs if r["id"] != item["id"]]
    refs.append(item)
    MANIFEST_PATH.write_text(
        json.dumps({"references": refs}, indent=2),
        encoding="utf-8",
    )


def remove_reference(id: str) -> None:
    """Remove a reference from manifest and delete its image file."""
    refs = load_reference_manifest()
    refs = [r for r in refs if r["id"] != id]
    MANIFEST_PATH.write_text(
        json.dumps({"references": refs}, indent=2),
        encoding="utf-8",
    )


class ReferenceStore:
    def __init__(self) -> None:
        self._store: dict[str, dict] = {}

    def add(self, item: dict) -> dict:
        item = dict(item)
        item.setdefault("id", uuid4().hex)
        self._store[item["id"]] = item
        append_reference(item)
        return item

    def get(self, id: str) -> dict | None:
        return self._store.get(id)

    def get_all(self) -> list[dict]:
        return list(self._store.values())

    def remove(self, id: str) -> bool:
        if id in self._store:
            del self._store[id]
            remove_reference(id)
            return True
        return False

    def load_from_disk(self) -> None:
        for r in load_reference_manifest():
            self._store[r["id"]] = r


reference_store = ReferenceStore()
reference_store.load_from_disk()
