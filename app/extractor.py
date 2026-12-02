"""Extraction des champs (nom, matricule fiscal, adresse) à partir du texte OCR.

Principe : repérer l'étiquette du champ (recherche approximative, tolérante aux
erreurs OCR), puis prendre la valeur qui suit sur la même ligne ou la suivante.
L'adresse peut s'étendre sur plusieurs lignes, jusqu'à la prochaine étiquette.
Le matricule fiscal est en plus recherché par expression régulière dans tout le texte.
"""
import re
import unicodedata

from rapidfuzz import fuzz

# Étiquettes possibles pour chaque champ recherché
LABELS = {
    "nom_entreprise": {
        "fr": ["raison sociale", "denomination", "nom de l'entreprise", "nom commercial"],
        "ar": ["الاسم التجاري", "اسم الشركة", "التسمية", "اسم المؤسسة"],
    },
    "matricule_fiscal": {
        "fr": ["matricule fiscal", "mf", "identifiant fiscal"],
        "ar": ["المعرف الجبائي", "المعرّف الجبائي", "الرقم الجبائي"],
    },
    "adresse": {
        "fr": ["adresse", "siege social", "adresse du siege"],
        "ar": ["العنوان", "المقر الاجتماعي", "عنوان المقر"],
    },
}

LABEL_THRESHOLD = 80

# Matricule fiscal tunisien : 7 chiffres / lettre clé / code TVA / catégorie / 3 chiffres
MF_PATTERN = re.compile(
    r"(\d{7})\s*/?\s*([A-Z])\s*/\s*([A-Z])\s*/\s*([A-Z])\s*/\s*(\d{3})"
)

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
# Confusions OCR fréquentes dans une zone censée contenir des chiffres
# (appliquées après passage en majuscules : « l » minuscule y devient « L »)
DIGIT_FIXES = str.maketrans({"O": "0", "D": "0", "Q": "0", "I": "1", "L": "1", "|": "1",
                             "Z": "2", "S": "5", "B": "8"})
BIDI_MARKS = re.compile(r"[‎‏‪-‮⁦-⁩]")


def _strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def _norm_label(text: str) -> str:
    """Forme comparable d'une étiquette : minuscules, sans accents ni tashkil."""
    text = _strip_accents(text.lower())
    text = re.sub(r"[أإآ]", "ا", text)
    text = text.replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", text).strip(" :.-")


def clean_text(text: str) -> list[str]:
    text = BIDI_MARKS.sub("", text).translate(ARABIC_DIGITS)
    return [re.sub(r"\s+", " ", line).strip() for line in text.splitlines() if line.strip()]


def _split_label(line: str) -> tuple[str, str] | None:
    """Sépare « étiquette : valeur ». Retourne None si la ligne n'a pas de « : »."""
    if ":" not in line:
        return None
    label, value = line.split(":", 1)
    return label.strip(), value.strip()


def _label_score(candidate: str, field: str, langue: str) -> float:
    cand = _norm_label(candidate)
    if not cand:
        return 0.0
    return max(fuzz.ratio(cand, _norm_label(lbl)) for lbl in LABELS[field][langue])


def _find_label(lines: list[str], field: str, langue: str) -> tuple[int, str, float] | None:
    """Ligne dont l'étiquette ressemble le plus à celle du champ : (index, valeur, score)."""
    best = None
    for i, line in enumerate(lines):
        parts = _split_label(line)
        if not parts:
            continue
        score = _label_score(parts[0], field, langue)
        if score >= LABEL_THRESHOLD and (best is None or score > best[2]):
            best = (i, parts[1], score)
    return best


def _value_after_label(lines: list[str], field: str, langue: str, multiline: bool = False):
    found = _find_label(lines, field, langue)
    if not found:
        return None, 0.0
    idx, value, score = found
    parts = [value] if value else []
    j = idx + 1
    # Valeur absente sur la ligne de l'étiquette -> ligne suivante
    if not parts and j < len(lines) and not _split_label(lines[j]):
        parts.append(lines[j])
        j += 1
    # Adresse : on continue tant qu'on ne rencontre pas une nouvelle étiquette
    if multiline:
        while j < len(lines) and not _split_label(lines[j]):
            parts.append(lines[j])
            j += 1
    if not parts:
        return None, score
    return parts, score


def normalize_mf(raw: str) -> str | None:
    """Remet un matricule fiscal au format 1234567/X/X/X/000 si possible."""
    text = raw.upper().replace(" ", "")
    text = text.replace("\\", "/").replace("|", "/")
    match = MF_PATTERN.search(text)
    if not match:
        # Deuxième essai : corriger les confusions lettres/chiffres sur la partie numérique
        head, _, tail = text.partition("/")
        fixed = head[:7].translate(DIGIT_FIXES) + head[7:]
        if tail:
            *letters, last = tail.split("/")
            fixed += "/" + "/".join(letters + [last.translate(DIGIT_FIXES)])
        match = MF_PATTERN.search(fixed)
    if not match:
        return None
    digits, key, tva, cat, etab = match.groups()
    return f"{digits}/{key}/{tva}/{cat}/{etab}"


def _join_address(parts: list[str], langue: str) -> str:
    if langue == "ar":
        # Le modèle arabe lit souvent la virgule « ، » comme un point-virgule « ؛ »
        parts = [p.replace("؛", "،").strip(" ،") for p in parts]
        return "، ".join(parts)
    return ", ".join(p.strip(" ,") for p in parts)


def extract_fields(text: str, langue: str) -> dict:
    lines = clean_text(text)
    result = {"nom_entreprise": None, "matricule_fiscal": None, "adresse": None}
    details = {}

    # Nom de l'entreprise
    parts, score = _value_after_label(lines, "nom_entreprise", langue)
    if parts:
        result["nom_entreprise"] = parts[0]
        details["nom_entreprise"] = {"methode": "etiquette", "score_etiquette": round(score, 1)}

    # Matricule fiscal : étiquette d'abord, sinon recherche par motif dans tout le texte
    parts, score = _value_after_label(lines, "matricule_fiscal", langue)
    mf = normalize_mf(parts[0]) if parts else None
    if mf:
        details["matricule_fiscal"] = {"methode": "etiquette", "score_etiquette": round(score, 1)}
    else:
        for line in lines:
            mf = normalize_mf(line)
            if mf:
                details["matricule_fiscal"] = {"methode": "regex"}
                break
    result["matricule_fiscal"] = mf

    # Adresse (multi-lignes)
    parts, score = _value_after_label(lines, "adresse", langue, multiline=True)
    if parts:
        result["adresse"] = _join_address(parts, langue)
        details["adresse"] = {"methode": "etiquette", "score_etiquette": round(score, 1), "lignes": len(parts)}

    return {"champs": result, "details": details}
