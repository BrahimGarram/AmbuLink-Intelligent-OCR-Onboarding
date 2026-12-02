"""Prétraitement d'image et lecture OCR avec Tesseract."""
import os
import re

import cv2
import numpy as np
import pytesseract

from app.config import TESSDATA_DIR, TESSERACT_CMD

pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
os.environ["TESSDATA_PREFIX"] = str(TESSDATA_DIR)

# Pour la fiche arabe on ajoute "fra" : le matricule fiscal contient des lettres latines
TESS_LANGS = {"fr": "fra", "ar": "ara+fra"}
TESS_CONFIG = "--oem 1 --psm 6"

ARABIC_CHARS = re.compile(r"[؀-ۿ]")
BIDI_MARKS = re.compile(r"[‎‏‪-‮⁦-⁩]")
LATIN_TOKEN = re.compile(r"^[0-9A-Za-z+/.\-]+$")
TARGET_WIDTH = 2800
MIN_DIGIT_CONF = 80


def load_image(data: bytes) -> np.ndarray:
    array = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(array, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Image illisible ou format non supporté")
    return img


def normalize_light(gray: np.ndarray, min_range: int = 40) -> np.ndarray:
    """Corrige un éclairage inégal : division par le fond estimé (flou très large).

    Appliquée seulement si le fond varie réellement : sur une image bruitée mais
    bien éclairée, la division amplifie le bruit et fait chuter l'OCR arabe.
    Le fond est estimé par un filtre maximum (dilatation) : il efface le texte et
    les bandeaux de couleur, qui ne doivent pas être pris pour de l'ombre.
    """
    small = cv2.resize(gray, None, fx=0.25, fy=0.25)
    background = cv2.dilate(small, np.ones((41, 41), np.uint8))
    background = cv2.GaussianBlur(background, (0, 0), 15)
    if int(np.percentile(background, 95)) - int(np.percentile(background, 5)) < min_range:
        return gray
    background = cv2.resize(background, (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_LINEAR)
    return cv2.divide(gray, background, scale=255)


def estimate_skew(gray: np.ndarray, max_angle: float = 6.0, step: float = 0.25) -> float:
    """Angle d'inclinaison par profil de projection : l'angle qui rend les lignes
    de texte les plus « nettes » maximise la variance des sommes par ligne."""
    small = cv2.resize(gray, None, fx=0.25, fy=0.25)
    _, binary = cv2.threshold(small, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    h, w = binary.shape
    best_angle, best_score = 0.0, -1.0
    for angle in np.arange(-max_angle, max_angle + step, step):
        m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
        rotated = cv2.warpAffine(binary, m, (w, h))
        score = float(np.var(rotated.sum(axis=1)))
        if score > best_score:
            best_angle, best_score = float(angle), score
    return best_angle


def deskew(gray: np.ndarray) -> np.ndarray:
    angle = estimate_skew(gray)
    if abs(angle) < 0.3:
        return gray
    h, w = gray.shape
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(gray, m, (w, h), flags=cv2.INTER_CUBIC, borderValue=255)


def sharpen(gray: np.ndarray) -> np.ndarray:
    """Masque flou (unsharp mask) : redonne du contraste aux bords après agrandissement."""
    blurred = cv2.GaussianBlur(gray, (0, 0), 3)
    return cv2.addWeighted(gray, 1.5, blurred, -0.5, 0)


def preprocess(img: np.ndarray) -> np.ndarray:
    """Niveaux de gris, correction d'éclairage, redressement, agrandissement.

    Tesseract préfère des caractères d'au moins 30 px. Pas de binarisation :
    elle fusionne les points des lettres arabes et dégrade la lecture.
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    gray = normalize_light(gray)
    gray = deskew(gray)
    if gray.shape[1] < TARGET_WIDTH:
        upscale = TARGET_WIDTH / gray.shape[1]
        gray = cv2.resize(gray, None, fx=upscale, fy=upscale, interpolation=cv2.INTER_CUBIC)
        if upscale > 3:  # image d'origine très petite : contours très flous
            gray = sharpen(gray)
    return gray


def detect_language(img: np.ndarray) -> str:
    """Lecture rapide bilingue puis choix selon la proportion de caractères arabes."""
    text = pytesseract.image_to_string(img, lang="ara+fra", config=TESS_CONFIG)
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return "fr"
    ratio = len(ARABIC_CHARS.findall(text)) / len(letters)
    return "ar" if ratio > 0.3 else "fr"


def _words(img: np.ndarray, lang: str) -> list[dict]:
    data = pytesseract.image_to_data(img, lang=lang, config=TESS_CONFIG, output_type=pytesseract.Output.DICT)
    words = []
    for i, text in enumerate(data["text"]):
        text = BIDI_MARKS.sub("", text).strip()
        if not text:
            continue
        words.append({
            "text": text,
            "conf": float(data["conf"][i]),
            "line": (data["block_num"][i], data["par_num"][i], data["line_num"][i]),
            "box": (data["left"][i], data["top"][i], data["width"][i], data["height"][i]),
        })
    return words


def _overlap(a: tuple, b: tuple) -> float:
    """Part de la boîte a recouverte par la boîte b."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    return (ix * iy) / max(1, aw * ah)


def _fix_numbers(arabic_words: list[dict], latin_words: list[dict]) -> None:
    """Le modèle arabe perd des chiffres en début de ligne (« 25 » lu « 5 »).

    Chaque mot contenant des chiffres est remplacé par la lecture du modèle latin
    si celle-ci est fiable, purement latine/numérique et couvre la même zone.
    """
    reliable = [w for w in latin_words if w["conf"] >= MIN_DIGIT_CONF and LATIN_TOKEN.match(w["text"])]
    for word in arabic_words:
        if not any(c.isdigit() for c in word["text"]):
            continue
        for cand in reliable:
            if _overlap(word["box"], cand["box"]) > 0.5 and len(cand["text"]) >= len(word["text"]):
                word["text"] = cand["text"]
                break


def _to_text(words: list[dict]) -> str:
    lines: dict[tuple, list[str]] = {}
    for w in words:
        lines.setdefault(w["line"], []).append(w["text"])
    return "\n".join(" ".join(ws) for ws in lines.values())


def run_ocr(img: np.ndarray, langue: str) -> str:
    if langue == "fr":
        text = pytesseract.image_to_string(img, lang=TESS_LANGS["fr"], config=TESS_CONFIG)
        return BIDI_MARKS.sub("", text)

    arabic_words = _words(img, TESS_LANGS["ar"])
    latin_words = _words(img, "fra")
    _fix_numbers(arabic_words, latin_words)
    return _to_text(arabic_words)
