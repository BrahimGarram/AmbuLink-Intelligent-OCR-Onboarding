"""Mesure la précision de l'extraction par rapport à la vérité terrain.

Pour chaque image (propre et dégradée) et chaque champ :
  - exact     : la valeur extraite est identique à la valeur attendue
                (espaces multiples ignorés) ;
  - similarite: 1 - taux d'erreur caractère (distance de Levenshtein normalisée).

Sortie  : output/evaluation.md
Usage   : python scripts/evaluate.py
"""
import json
import re
import sys
from pathlib import Path

from rapidfuzz.distance import Levenshtein

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import DATA_DIR, OUTPUT_DIR  # noqa: E402
from app.pipeline import process_image  # noqa: E402

FIELDS = ["nom_entreprise", "matricule_fiscal", "adresse"]


def normalize(value: str | None) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def score_field(predicted: str | None, expected: str) -> dict:
    p, e = normalize(predicted), normalize(expected)
    return {
        "attendu": expected,
        "extrait": predicted,
        "exact": p == e,
        "similarite": round(Levenshtein.normalized_similarity(p, e), 3),
    }


def list_images(ground_truth: dict) -> list[tuple[Path, str, str]]:
    """(chemin, fiche de référence, type de dégradation)."""
    items = [(DATA_DIR / name, name, "propre") for name in ground_truth]
    for path in sorted((DATA_DIR / "degraded").glob("*.png")):
        base, _, degradation = path.stem.partition("__")
        ref = f"{base}.png"
        if ref in ground_truth:
            items.append((path, ref, degradation))
    return items


def pct(values: list[bool | float]) -> float:
    return round(100 * sum(values) / len(values), 1) if values else 0.0


def build_markdown(rows: list[dict]) -> str:
    lines = ["# Résultats de l'évaluation", ""]

    # Tableau de synthèse par langue et condition
    lines += ["## Synthèse (champs exacts / similarité moyenne)", "",
              "| Langue | Condition | Nom | Matricule | Adresse | Exactitude globale | Similarité moyenne |",
              "|---|---|---|---|---|---|---|"]
    for row in rows:
        cells = []
        for f in FIELDS:
            r = row["champs"][f]
            cells.append(("✅" if r["exact"] else "❌") + f" {r['similarite']:.2f}")
        lines.append(f"| {row['langue_attendue']} | {row['condition']} | " + " | ".join(cells)
                     + f" | {row['exactitude']}% | {row['similarite_moyenne']}% |")

    # Agrégats
    lines += ["", "## Précision agrégée", "", "| Périmètre | Champs exacts | Similarité moyenne |", "|---|---|---|"]
    for label, results in aggregate_groups(rows):
        exact = [r["exact"] for r in results]
        sim = [r["similarite"] for r in results]
        lines.append(f"| {label} | {sum(exact)}/{len(exact)} ({pct(exact)}%) | {pct(sim)}% |")

    # Erreurs détaillées
    errors = [(row, f) for row in rows for f in FIELDS if not row["champs"][f]["exact"]]
    if errors:
        lines += ["", "## Détail des erreurs", "", "| Image | Champ | Attendu | Extrait |", "|---|---|---|---|"]
        for row, f in errors:
            r = row["champs"][f]
            lines.append(f"| {row['image']} | {f} | {r['attendu']} | {r['extrait'] or '(vide)'} |")
    return "\n".join(lines) + "\n"


def aggregate_groups(rows: list[dict]):
    """(libellé, liste des résultats de champs) pour chaque périmètre agrégé."""
    def fields_of(subset, fields=FIELDS):
        return [r["champs"][f] for r in subset for f in fields]

    yield "Toutes les images", fields_of(rows)
    for lang in ("fr", "ar"):
        yield f"{lang.upper()} - propres", fields_of([r for r in rows if r["langue_attendue"] == lang and r["condition"] == "propre"])
        yield f"{lang.upper()} - dégradées", fields_of([r for r in rows if r["langue_attendue"] == lang and r["condition"] != "propre"])
    for f in FIELDS:
        yield f"Champ {f} (toutes images)", fields_of(rows, [f])


def main() -> None:
    ground_truth = json.loads((DATA_DIR / "ground_truth.json").read_text(encoding="utf-8"))
    rows = []
    for path, ref, condition in list_images(ground_truth):
        expected = ground_truth[ref]
        result = process_image(path.read_bytes(), path.name)  # langue détectée automatiquement
        champs = {f: score_field(result.get(f), expected[f]) for f in FIELDS}
        row = {
            "image": str(path.relative_to(DATA_DIR)).replace("\\", "/"),
            "langue_attendue": expected["langue"],
            "langue_detectee": result["langue"],
            "condition": condition,
            "champs": champs,
            "exactitude": pct([c["exact"] for c in champs.values()]),
            "similarite_moyenne": pct([c["similarite"] for c in champs.values()]),
        }
        rows.append(row)
        print(f"{row['image']:<45} langue={row['langue_detectee']}  exact={row['exactitude']:>5}%  "
              f"similarité={row['similarite_moyenne']:>5}%")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "evaluation.md").write_text(build_markdown(rows), encoding="utf-8")
    print(f"\nRapport : {OUTPUT_DIR / 'evaluation.md'}")


if __name__ == "__main__":
    main()
