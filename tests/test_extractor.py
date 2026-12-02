"""Tests de l'extraction des champs (sans OCR : on part directement du texte)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.extractor import extract_fields, normalize_mf  # noqa: E402


def test_mf_formats():
    assert normalize_mf("1234567/B/A/M/000") == "1234567/B/A/M/000"
    assert normalize_mf("1234567 / B / A / M / 000") == "1234567/B/A/M/000"
    assert normalize_mf("1234567B/A/M/000") == "1234567/B/A/M/000"


def test_mf_corrige_confusions_ocr():
    # O lu à la place de 0, l à la place de 1
    assert normalize_mf("l234567/B/A/M/OOO") == "1234567/B/A/M/000"


def test_mf_refuse_identifiant_rne():
    # L'identifiant RNE ressemble au matricule mais n'en a pas le format complet
    assert normalize_mf("1234567B") is None


def test_fr_complet_avec_adresse_multiligne():
    text = """FICHE D'IDENTIFICATION
Raison sociale : Atlas SARL
Matricule fiscal : 1234567/B/A/M/000
Identifiant RNE : 1234567B
Adresse : 15 Rue des Oliviers
2080 Ariana, Tunisie
Téléphone : +216 71 000 111"""
    champs = extract_fields(text, "fr")["champs"]
    assert champs == {
        "nom_entreprise": "Atlas SARL",
        "matricule_fiscal": "1234567/B/A/M/000",
        "adresse": "15 Rue des Oliviers, 2080 Ariana, Tunisie",
    }


def test_fr_etiquette_mal_lue():
    text = "Raisun socia1e : Atlas SARL\nMatricu1e fiscai : 1234567/B/A/M/000"
    champs = extract_fields(text, "fr")["champs"]
    assert champs["nom_entreprise"] == "Atlas SARL"
    assert champs["matricule_fiscal"] == "1234567/B/A/M/000"


def test_valeur_sur_la_ligne_suivante():
    text = "Raison sociale :\nAtlas SARL\nAdresse : Tunis"
    assert extract_fields(text, "fr")["champs"]["nom_entreprise"] == "Atlas SARL"


def test_mf_trouve_par_regex_sans_etiquette():
    text = "Raison sociale : Atlas SARL\n???? : 1234567/B/A/M/000"
    result = extract_fields(text, "fr")
    assert result["champs"]["matricule_fiscal"] == "1234567/B/A/M/000"
    assert result["details"]["matricule_fiscal"]["methode"] == "regex"


def test_ar_chiffres_arabes_et_ponctuation():
    text = """الاسم التجاري: شركة النخيل
المعرف الجباني: ٧٦٥٤٣٢١/K/A/M/٠٠٠
العنوان: 25 نهج الياسمين؛ حي النصر
1082 أريانة؛ تونس
الهاتف: 333"""
    champs = extract_fields(text, "ar")["champs"]
    assert champs["nom_entreprise"] == "شركة النخيل"
    assert champs["matricule_fiscal"] == "7654321/K/A/M/000"
    assert champs["adresse"] == "25 نهج الياسمين، حي النصر، 1082 أريانة، تونس"


def test_champ_absent():
    champs = extract_fields("Texte sans aucune étiquette", "fr")["champs"]
    assert champs == {"nom_entreprise": None, "matricule_fiscal": None, "adresse": None}
