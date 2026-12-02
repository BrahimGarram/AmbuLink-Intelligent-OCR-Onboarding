"""Chaîne complète : image -> prétraitement -> OCR -> extraction -> JSON."""
import time

from app.extractor import extract_fields
from app.ocr import detect_language, load_image, preprocess, run_ocr

LANGUES = {"auto", "fr", "ar"}


def process_image(data: bytes, filename: str, langue: str = "auto", include_text: bool = False) -> dict:
    if langue not in LANGUES:
        raise ValueError(f"Langue inconnue : {langue} (attendu : {sorted(LANGUES)})")

    start = time.perf_counter()
    img = preprocess(load_image(data))
    detected = detect_language(img)
    # Langue imposée par l'utilisateur : on la respecte, mais on signale un désaccord
    # (simple avertissement, car la détection peut elle-même se tromper)
    warning = None
    if langue == "auto":
        langue = detected
    elif langue != detected:
        warning = (f"La langue choisie ({langue}) ne correspond pas à la langue détectée ({detected}). "
                   f"Relancez avec langue={detected} ou langue=auto.")
    text = run_ocr(img, langue)
    extraction = extract_fields(text, langue)

    result = {
        "fichier": filename,
        "langue": langue,
        **extraction["champs"],
        "details": extraction["details"],
        "duree_secondes": round(time.perf_counter() - start, 2),
    }
    if warning:
        result["avertissement"] = warning
    if include_text:
        result["texte_ocr"] = text
    return result
