import os
import shutil
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "output"

# Modèles Tesseract (tessdata_best) placés dans le projet : ara + fra
TESSDATA_DIR = Path(os.getenv("TESSDATA_DIR", ROOT_DIR / "tessdata"))

_WINDOWS_DEFAULT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSERACT_CMD = os.getenv("TESSERACT_CMD") or shutil.which("tesseract") or _WINDOWS_DEFAULT
