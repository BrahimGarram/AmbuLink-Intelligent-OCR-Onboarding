"""Télécharge les modèles Tesseract (tessdata_best) français et arabe dans ./tessdata."""
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import TESSDATA_DIR  # noqa: E402

BASE_URL = "https://github.com/tesseract-ocr/tessdata_best/raw/main/{lang}.traineddata"
LANGS = ["fra", "ara"]


def main() -> None:
    TESSDATA_DIR.mkdir(parents=True, exist_ok=True)
    for lang in LANGS:
        target = TESSDATA_DIR / f"{lang}.traineddata"
        if target.exists():
            print(f"[ok] {target.name} déjà présent")
            continue
        print(f"[..] téléchargement de {lang}.traineddata")
        urllib.request.urlretrieve(BASE_URL.format(lang=lang), target)
        print(f"[ok] {target}")


if __name__ == "__main__":
    main()
