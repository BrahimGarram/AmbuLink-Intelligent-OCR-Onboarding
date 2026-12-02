"""Traite toutes les images de data/ et écrit un JSON par fiche dans output/.

Usage :  python scripts/run_extraction.py [--texte]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import DATA_DIR, OUTPUT_DIR  # noqa: E402
from app.pipeline import process_image  # noqa: E402

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--texte", action="store_true", help="inclure le texte OCR brut")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    images = sorted(p for p in DATA_DIR.iterdir() if p.suffix.lower() in IMAGE_EXT)
    for path in images:
        result = process_image(path.read_bytes(), path.name, include_text=args.texte)
        out = OUTPUT_DIR / f"{path.stem}.json"
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{path.name} -> {out.relative_to(OUTPUT_DIR.parent)}")


if __name__ == "__main__":
    main()
