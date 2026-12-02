<div align="center">

<img src="docs/banner.svg" alt="AmbuLink – Onboarding par OCR" width="100%">

<br>

### Lire une fiche d'entreprise et en extraire automatiquement les informations clés

À partir de l'**image** d'une fiche d'entreprise, en **français** ou en **arabe**, l'application extrait
le **nom de l'entreprise**, le **matricule fiscal** et l'**adresse**, puis renvoie le résultat en **JSON**.
La précision est **mesurée** sur 16 images, propres et dégradées comme de vrais scans.

<br>

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Tesseract](https://img.shields.io/badge/Tesseract-5.5%20LSTM-4B8BBE?style=for-the-badge)
![OpenCV](https://img.shields.io/badge/OpenCV-Prétraitement-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)

![Précision](https://img.shields.io/badge/Précision-97%2C9%20%25-25F4EE?style=for-the-badge&logo=checkmarx&logoColor=black)
![Tests](https://img.shields.io/badge/Tests-9%20réussis-25F4EE?style=for-the-badge&logo=pytest&logoColor=black)
![Langues](https://img.shields.io/badge/Langues-FR%20%7C%20AR-EE1D52?style=for-the-badge&logo=googletranslate&logoColor=white)
![Données](https://img.shields.io/badge/Données-100%20%25%20fictives-F7B93E?style=for-the-badge&logo=databricks&logoColor=black)

<br>

[En bref](#-en-bref) •
[Fiches](#-les-fiches-de-test) •
[Démarche](#-démarche) •
[Résultats](#-résultats) •
[Difficultés](#-difficultés-rencontrées) •
[Limites](#-limites-et-améliorations) •
[Installation](#-installation) •
[API](#-api-fastapi)

</div>

---

## 🎯 En bref

<table>
<tr>
<td width="50%" valign="top">

### 📥 En entrée

- 🖼️ Une **image** de fiche d'entreprise (PNG, JPEG, TIFF…)
- 🌍 En **français** ou en **arabe**, langue détectée automatiquement
- 📄 Propre, ou dégradée : **floue, bruitée, tournée, mal éclairée, compressée**

</td>
<td width="50%" valign="top">

### 📤 En sortie

- 🏢 **Nom** de l'entreprise
- 🔢 **Matricule fiscal**, au format tunisien `1234567/X/X/X/000`
- 📍 **Adresse**, même sur plusieurs lignes
- 🔎 Un bloc `details` qui explique **comment** chaque champ a été trouvé

</td>
</tr>
<tr>
<td colspan="2" valign="top">

### 📊 Précision obtenue

| | Périmètre | Champs exacts | Similarité moyenne |
|:-:|---|:-:|:-:|
| 🟢 | Fiches propres (FR + AR) | **6/6 · 100 %** | 100 % |
| 🟢 | Fiches dégradées en français | **21/21 · 100 %** | 100 % |
| 🟡 | Fiches dégradées en arabe | **20/21 · 95,2 %** | 99,6 % |
| ⭐ | **Total : 16 images, 48 champs** | **47/48 · 97,9 %** | **99,8 %** |

⏱️ Environ **1,3 s** par fiche française et **2,3 s** par fiche arabe, sur CPU, sans GPU.

</td>
</tr>
</table>

<details>
<summary><b>📦 Exemple de sortie JSON (fiche arabe)</b></summary>

<br>

```json
{
  "fichier": "fiche_ar.png",
  "langue": "ar",
  "nom_entreprise": "شركة النخيل للخدمات الصحية",
  "matricule_fiscal": "7654321/K/A/M/000",
  "adresse": "25 نهج الياسمين، حي النصر، 1082 أريانة، تونس",
  "details": {
    "nom_entreprise":   { "methode": "etiquette", "score_etiquette": 100.0 },
    "matricule_fiscal": { "methode": "etiquette", "score_etiquette": 100.0 },
    "adresse":          { "methode": "etiquette", "score_etiquette": 100.0, "lignes": 2 }
  },
  "duree_secondes": 2.31
}
```

| Clé | Signification |
|---|---|
| `methode` | `etiquette` : la valeur suit son libellé · `regex` : le matricule a été retrouvé uniquement grâce à son format |
| `score_etiquette` | De 0 à 100 : ressemblance entre le libellé lu par l'OCR et le libellé attendu |
| `lignes` | Nombre de lignes utilisées pour l'adresse |

> 💡 En production, un score faible ou la méthode `regex` peuvent servir à envoyer la fiche en **vérification manuelle**.

</details>

---

## 📸 Les fiches de test

<div align="center">

<table>
<tr>
<td align="center" width="50%"><img src="data/fiche_fr.png" alt="Fiche française"><br><b>Fiche française</b></td>
<td align="center" width="50%"><img src="data/fiche_ar.png" alt="Fiche arabe"><br><b>Fiche arabe</b></td>
</tr>
</table>

</div>

- Les deux fiches ont été **dessinées avec Pillow**. La fiche arabe est mise en forme de droite à gauche avec le moteur *raqm*.
- 🪤 Elles contiennent des **champs pièges** : l'identifiant RNE (`1234567B`), qui ressemble au matricule fiscal, ainsi que le téléphone, la date et l'activité.
- 📍 L'adresse tient sur **deux lignes**.
- ✅ Les valeurs attendues sont enregistrées dans [`data/ground_truth.json`](data/ground_truth.json).

Sur des images parfaites, un OCR obtient facilement 100 %. Pour que la mesure ait un sens, chaque fiche a été déclinée en **7 versions dégradées** avec OpenCV ([`data/degraded/`](data/degraded)) :

<div align="center">

<table>
<tr>
<td align="center" width="25%"><img src="data/degraded/fiche_ar__rotation_3deg.png" width="200" alt="Rotation"><br><b>Rotation 3°</b><br><sub>feuille mal posée</sub></td>
<td align="center" width="25%"><img src="data/degraded/fiche_ar__eclairage.png" width="200" alt="Éclairage"><br><b>Éclairage inégal</b><br><sub>ombre sur la photo</sub></td>
<td align="center" width="25%"><img src="data/degraded/fiche_ar__bruit.png" width="200" alt="Bruit"><br><b>Bruit</b><br><sub>capteur, σ = 25</sub></td>
<td align="center" width="25%"><img src="data/degraded/fiche_ar__scan_realiste.png" width="200" alt="Scan réaliste"><br><b>Scan réaliste</b><br><sub>rotation + flou + bruit + JPEG</sub></td>
</tr>
</table>

</div>

| | Dégradation | Ce qu'elle simule |
|:-:|---|---|
| 🔄 | `rotation_3deg` | Feuille mal posée sur le scanner |
| 🌫️ | `flou` | Photo légèrement floue |
| 📶 | `bruit` | Bruit de capteur (gaussien, σ = 25) |
| 🔍 | `basse_resolution` | Image réduite à 40 % (≈ 560 px de large) |
| 🗜️ | `jpeg_q15` | Forte compression (envoi par messagerie) |
| 💡 | `eclairage` | Photo avec ombre : le côté droit est 55 % plus sombre |
| 🖨️ | `scan_realiste` | Rotation de 1,5°, flou, bruit et JPEG combinés |

---

## 🧭 Démarche

### Chaîne de traitement

```mermaid
flowchart LR
    A([🖼️ Image]) --> B["🧹 Prétraitement<br/>OpenCV"]
    B --> C{"🌍 Langue ?"}
    C -- fr --> D["🔤 OCR fra"]
    C -- ar --> E["🔤 OCR ara+fra"]
    E --> F["🔢 Seconde lecture fra<br/>pour les nombres"]
    F --> G["🧩 Fusion par position"]
    D --> H["🔎 Extraction<br/>des 3 champs"]
    G --> H
    H --> I([📦 JSON])
```

<details>
<summary><b>🔤 Pourquoi Tesseract ?</b></summary>

<br>

**Tesseract 5 (LSTM)**, avec les modèles `tessdata_best` `fra` et `ara` :

- ✅ gratuit, hors ligne, et l'arabe est officiellement supporté ;
- ✅ léger : pas de GPU, le modèle arabe pèse 12 Mo ;
- ✅ il donne la **position de chaque mot** (`image_to_data`), ce qui permet de combiner deux lectures.

| Alternative | Pourquoi elle a été écartée pour ce test |
|---|---|
| **PaddleOCR** | Plus robuste sur les photos, mais beaucoup plus lourd à installer, et son modèle arabe rend souvent les caractères dans l'ordre inverse |
| **LLM multimodaux** | Très performants, mais non déterministes, payants à chaque appel, et ils envoient les données à un service externe, ce qui est sensible pour des données d'entreprise |

</details>

<details>
<summary><b>🧹 Prétraitement de l'image</b> (<code>app/ocr.py</code>)</summary>

<br>

| Étape | Ce qu'elle fait | Pourquoi |
|:-:|---|---|
| 1️⃣ | Passage en **niveaux de gris** | La couleur n'aide pas l'OCR |
| 2️⃣ | **Correction d'éclairage** : division par le fond estimé | Seulement si le fond varie réellement (voir les difficultés 4 et 5) |
| 3️⃣ | **Redressement** par profil de projection, entre −6° et +6° | On garde l'angle qui rend les lignes de texte les plus nettes |
| 4️⃣ | **Agrandissement** à 2 800 px de large, plus de netteté si l'image est très petite | Tesseract est plus fiable avec des caractères de plus de 30 px |

</details>

<details>
<summary><b>🌍 Détection de la langue</b></summary>

<br>

- Une lecture rapide en `ara+fra`, puis on regarde la **proportion de lettres arabes** : au-delà de **30 %**, la fiche est considérée comme arabe.
- Le seuil est bas parce qu'une fiche arabe contient toujours des parties latines : le matricule, le téléphone et les dates.
- Si l'utilisateur **impose** une langue (`fr` ou `ar`) différente de la langue détectée, son choix est respecté, mais la réponse contient un champ **`avertissement`**.
- C'est un avertissement et non une erreur bloquante, car la détection peut elle-même se tromper, par exemple sur une fiche bilingue.

</details>

### Extraction des champs (`app/extractor.py`)

```mermaid
flowchart TB
    T["📝 Texte OCR"] --> N["🧽 Nettoyage<br/>marques de direction, chiffres arabes"]
    N --> L{"🔎 Libellé trouvé ?<br/>similarité ≥ 80"}
    L -- oui --> V["Valeur après « : »<br/>ou sur la ligne suivante"]
    V --> AD["📍 Adresse : lignes suivantes<br/>jusqu'au prochain libellé"]
    V --> MF{"🔢 Format du<br/>matricule valide ?"}
    L -- non --> RX["🧪 Recherche du matricule<br/>par son format dans tout le texte"]
    MF -- non --> RX
    MF -- oui --> OK([✅ Champ extrait])
    AD --> OK
    RX --> OK
```

- 🔤 **Libellés approximatifs** (rapidfuzz) : une liste de synonymes en français et en arabe. Les fautes de l'OCR sont tolérées, par exemple `Raisun socia1e` ou `المعرف الجباني`.
- 🔢 **Matricule fiscal** : vérifié par une expression régulière. Les confusions de l'OCR (`O`/`0`, `l`/`1`, `S`/`5`…) sont corrigées dans les parties numériques. Le **format complet** est exigé, ce qui écarte l'identifiant RNE.
- 📍 **Adresse** : elle continue sur les lignes suivantes jusqu'à la prochaine ligne qui contient un libellé.

### Méthode d'évaluation

[`scripts/evaluate.py`](scripts/evaluate.py) traite les 16 images en **détection de langue automatique**, puis compare chaque champ à la vérité terrain :

| Mesure | Définition |
|---|---|
| **Exact** | La valeur extraite est identique à la valeur attendue (seuls les espaces multiples sont ignorés) |
| **Similarité** | 1 − taux d'erreur caractère (distance de Levenshtein normalisée) : distingue une petite faute d'un champ manquant |

📄 Le rapport complet se trouve dans [`output/evaluation.md`](output/evaluation.md).

---

## 📈 Résultats

### Les améliorations, version après version

| Version | Changement | Champs exacts | Arabe dégradé |
|:-:|---|:-:|:-:|
| v0 | Binarisation d'Otsu, OCR simple | fiche arabe propre : adresse fausse (`25` lu `5`) | – |
| v1 | Niveaux de gris, agrandissement, fusion des nombres | 43/48 · 89,6 % | 16/21 · 76,2 % |
| v2 | + correction d'éclairage systématique, redressement, netteté | 44/48 · 91,7 % | 17/21 · ⚠️ le bruit et le flou **régressent** |
| **v3** | Correction d'éclairage **conditionnelle** (fond estimé par dilatation) | **47/48 · 97,9 %** | **20/21 · 95,2 %** |

### Détail par dégradation

| Condition | Français : Nom · MF · Adresse | Arabe : Nom · MF · Adresse |
|---|:-:|:-:|
| Propre | ✅ ✅ ✅ | ✅ ✅ ✅ |
| Rotation 3° | ✅ ✅ ✅ | ✅ ✅ ✅ |
| Flou | ✅ ✅ ✅ | ✅ ✅ ✅ |
| Bruit | ✅ ✅ ✅ | ✅ ✅ ✅ |
| Basse résolution | ✅ ✅ ✅ | ✅ ✅ ❌ <sub>(similarité 0,91)</sub> |
| JPEG q15 | ✅ ✅ ✅ | ✅ ✅ ✅ |
| Éclairage inégal | ✅ ✅ ✅ | ✅ ✅ ✅ |
| Scan réaliste | ✅ ✅ ✅ | ✅ ✅ ✅ |

> 🔍 **Erreur restante** (arabe, basse résolution) : `حي النصر، أريانة، تونس` est lu `حي التصر، أآريائة، توتس`.
> À 40 % de la taille d'origine, les **points des lettres arabes** (ن / ت / ي) ne font plus qu'un ou deux pixels :
> l'information a disparu de l'image, et aucun prétraitement ne peut la reconstituer.

---

## 🧩 Difficultés rencontrées

| | Difficulté | Exemple | Solution |
|:-:|---|---|---|
| 1 | **Chiffres perdus en arabe** | `25` lu `5`, `1082` lu `2` | Seconde lecture `fra` et fusion par position |
| 2 | **Deux sens d'écriture mélangés** | matricule affiché `K/A/M/000/7654321` | Affichage forcé de gauche à droite, modèle `ara+fra` |
| 3 | **Fautes sur les libellés arabes** | `الجبائي` lu `الجباني`, `،` lu `؛` | Libellés approximatifs, normalisation des lettres |
| 4 | **La binarisation abîme l'arabe** | `حي` lu `حى` | Niveaux de gris agrandis, sans binarisation |
| 5 | **Une correction crée une régression** | bruit : 100 % → 33 % | Correction d'éclairage seulement si l'ombre est réelle |
| 6 | **Adresse sur plusieurs lignes** | rue puis ville | Lecture jusqu'au prochain libellé |
| 7 | **Champ piège** | RNE `1234567B` | Format complet du matricule exigé |

<details>
<summary><b>1️⃣ Chiffres perdus en arabe : la fusion de deux lectures</b></summary>

<br>

Avec le modèle `ara`, un nombre placé en début de ligne arabe perd des chiffres. Le modèle `fra` lit ces mêmes nombres correctement, avec une confiance de 94 à 96 %.

```mermaid
flowchart LR
    I([🖼️ Fiche arabe]) --> A["Lecture ara+fra<br/>texte arabe ✅ · nombre « 5 » ❌"]
    I --> F["Lecture fra<br/>texte arabe ❌ · nombre « 25 » ✅"]
    A --> M{"Même position ?<br/>recouvrement > 50 %<br/>confiance ≥ 80"}
    F --> M
    M -- oui --> R(["« 25 » remplace « 5 »"])
```

| | Texte lu | Position (x, y) | Taille | Confiance |
|---|:-:|:-:|:-:|:-:|
| Modèle arabe | `5` | 1876, 964 | 61 × 44 | 96 |
| Modèle français | `25` | 1876, 964 | 61 × 44 | **94** |

Le remplacement n'a lieu que si le mot arabe contient des chiffres et si la lecture française est fiable et uniquement numérique ou latine.

</details>

<details>
<summary><b>2️⃣ Deux sens d'écriture dans la même ligne</b></summary>

<br>

Le matricule (`7654321/K/A/M/000`) et le téléphone s'écrivent de gauche à droite au milieu d'une ligne arabe :

- à la **création des fiches**, l'algorithme d'affichage bidirectionnel affichait le matricule `K/A/M/000/7654321`. Il a fallu forcer l'affichage de gauche à droite pour ces valeurs ;
- à la **lecture**, le modèle arabe seul ne lit pas les lettres latines, d'où l'utilisation de `ara+fra`. Tesseract ajoute aussi des marques de direction invisibles (U+200E et U+200F), qu'il faut supprimer.

</details>

<details>
<summary><b>3️⃣ Fautes de lecture sur les libellés et la ponctuation arabes</b></summary>

<br>

Exemples : `الجبائي` lu `الجباني`, la virgule `،` lue comme un point-virgule `؛`, `حي` lu `حى`.

- recherche **approximative** des libellés ;
- **normalisation** des lettres que l'OCR confond (`أ إ آ` en `ا`, `ى` en `ي`, `ة` en `ه`), uniquement pour comparer les libellés ;
- remplacement de `؛` par `،` dans l'adresse.

</details>

<details>
<summary><b>4️⃣ La binarisation abîmait l'arabe</b></summary>

<br>

La binarisation d'Otsu fusionne les **points des lettres arabes** avec le corps de la lettre. Les niveaux de gris agrandis donnent de meilleurs résultats : la binarisation a donc été abandonnée.

</details>

<details>
<summary><b>5️⃣ Une correction qui a créé une régression</b></summary>

<br>

Appliquée à toutes les images, la correction d'éclairage **amplifiait le bruit** et faisait chuter les images « bruit » et « flou » à 33 % et 67 %.

- **Cause** : le **bandeau bleu du titre** était pris pour une zone d'ombre, donc la correction s'appliquait partout.
- **Solution** : estimer le fond avec un **filtre maximum** (dilatation), qui efface le texte et le bandeau, et n'appliquer la correction que si le fond varie de plus de 40 niveaux de gris.

C'est cette étape qui fait passer le total de **91,7 % à 97,9 %**. Elle montre l'intérêt de **mesurer après chaque modification**.

</details>

---

## 🚧 Limites et améliorations

<table>
<tr>
<td width="50%" valign="top">

### ⚠️ Limites

- 🎯 **Petit jeu de test, réglé sur lui-même** : les seuils (similarité de 80, éclairage de 40, recouvrement de 50 %) ont été ajustés sur les mêmes 16 images que celles de l'évaluation. Le score de 97,9 % est donc probablement **optimiste**.
- 📐 **Une seule mise en page** : l'extraction suppose une fiche en « libellé : valeur ».
- 🌍 **Fiches bilingues** : la langue est détectée pour l'image entière.
- 🔍 **Images très petites** : en dessous d'environ 25 px par ligne, l'arabe se dégrade fortement.
- 🔢 Le matricule est validé par son **format**, pas par sa **lettre clé**.

</td>
<td width="50%" valign="top">

### 🚀 Améliorations possibles

- 🧪 Un **jeu de test séparé**, avec de vrais scans anonymisés.
- 🌍 Détecter la langue **par bloc** de texte.
- ⚖️ Comparer avec **PaddleOCR** sur les photos et la basse résolution.
- 🧠 Un modèle de compréhension de documents (**LayoutLMv3**, **Donut**) pour extraire sans règles.
- 🔍 De la **super-résolution** (Real-ESRGAN) pour les petites images.
- 🗺️ Valider l'adresse avec la liste des **gouvernorats et codes postaux** tunisiens.
- 👀 Envoyer en **vérification manuelle** les fiches incertaines.

</td>
</tr>
</table>

---

## 🚀 Installation

### Prérequis

| Outil | Version | Lien |
|---|---|---|
| ![Python](https://img.shields.io/badge/-Python-3776AB?logo=python&logoColor=white) | 3.10 ou plus récent | [python.org](https://www.python.org/downloads/) |
| ![Tesseract](https://img.shields.io/badge/-Tesseract-4B8BBE) | 5.x · Windows : installateur UB Mannheim · Linux : `sudo apt install tesseract-ocr` | [UB Mannheim](https://github.com/UB-Mannheim/tesseract/wiki) |

### 1️⃣ Cloner le dépôt

```bash
git clone https://github.com/BrahimGarram/AmbuLink-Intelligent-OCR-Onboarding.git
cd AmbuLink-Intelligent-OCR-Onboarding
```

### 2️⃣ Installer les dépendances et les modèles

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate   |   Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_models.py      # modèles tessdata_best fra + ara -> ./tessdata
```

> 💡 Si `tesseract` n'est pas dans le PATH, définir la variable d'environnement `TESSERACT_CMD` avec le chemin de l'exécutable.

### 3️⃣ Lancer

```bash
python scripts/run_extraction.py       # écrit output/fiche_fr.json et output/fiche_ar.json (--texte : ajoute le texte OCR)
python scripts/evaluate.py             # écrit output/evaluation.md
```

---

## 🔌 API FastAPI

```bash
uvicorn app.main:app --reload
```

📖 Documentation interactive : **http://127.0.0.1:8000/docs**

| Méthode | Route | Description |
|:-:|---|---|
| ![GET](https://img.shields.io/badge/GET-2ECC71?style=flat-square) | `/health` | État du service |
| ![POST](https://img.shields.io/badge/POST-F7B93E?style=flat-square) | `/ocr/extract` | Envoi d'une image (multipart, champ `file`) et réponse en JSON |

| Paramètre | Valeurs | Rôle |
|---|---|---|
| `langue` | `auto` (par défaut), `fr`, `ar` | Langue de la fiche. Si la langue imposée ne correspond pas à celle détectée, la réponse contient un champ `avertissement` |
| `texte_ocr` | `true` / `false` | Inclure le texte brut lu par l'OCR |

```bash
curl -F "file=@data/fiche_ar.png;type=image/png" "http://127.0.0.1:8000/ocr/extract?langue=auto"
```

<details>
<summary><b>⚠️ Exemple : mauvaise langue choisie</b></summary>

<br>

La fiche arabe envoyée avec `langue=fr`. Le choix est respecté, le matricule est retrouvé grâce à son format, et la réponse signale le désaccord de langue :

```bash
curl -F "file=@data/fiche_ar.png;type=image/png" "http://127.0.0.1:8000/ocr/extract?langue=fr"
```
```json
{
  "fichier": "fiche_ar.png",
  "langue": "fr",
  "nom_entreprise": null,
  "matricule_fiscal": "7654321/K/A/M/000",
  "adresse": null,
  "details": { "matricule_fiscal": { "methode": "regex" } },
  "duree_secondes": 1.34,
  "avertissement": "La langue choisie (fr) ne correspond pas à la langue détectée (ar). Relancez avec langue=ar ou langue=auto."
}
```

</details>

---

## 🧪 Tests

```bash
pytest      # 9 tests
```

| Test | Ce qui est vérifié |
|---|---|
| `test_mf_formats` | Matricule reconnu avec ou sans espaces, avec ou sans `/` après les chiffres |
| `test_mf_corrige_confusions_ocr` | `l234567/B/A/M/OOO` corrigé en `1234567/B/A/M/000` |
| `test_mf_refuse_identifiant_rne` | L'identifiant RNE n'est pas pris pour un matricule |
| `test_fr_complet_avec_adresse_multiligne` | Les 3 champs d'une fiche française, adresse sur 2 lignes |
| `test_fr_etiquette_mal_lue` | Libellés mal lus (`Raisun socia1e`) quand même reconnus |
| `test_valeur_sur_la_ligne_suivante` | Valeur placée sous son libellé |
| `test_mf_trouve_par_regex_sans_etiquette` | Matricule retrouvé par son format, méthode `regex` |
| `test_ar_chiffres_arabes_et_ponctuation` | Chiffres `٠-٩` convertis, `؛` remplacé, libellé arabe mal lu reconnu |
| `test_champ_absent` | Aucun libellé : `null` pour les 3 champs, sans erreur |

Les tests unitaires portent sur l'**extraction** à partir d'un texte, sans lancer Tesseract. La chaîne complète, de l'image au JSON, est vérifiée par [`scripts/evaluate.py`](scripts/evaluate.py).

---

## 📁 Structure du projet

```
app/
├── config.py          # chemins : données, modèles, exécutable Tesseract
├── ocr.py             # prétraitement OpenCV, détection de langue, OCR, fusion des nombres
├── extractor.py       # extraction des 3 champs : libellés approximatifs, regex du matricule
├── pipeline.py        # chaîne complète image -> JSON (partagée par l'API et les scripts)
├── api.py             # routes OCR FastAPI (POST /ocr/extract)
└── main.py            # application FastAPI (assemble les routes, GET /health)
scripts/
├── run_extraction.py  # extraction en ligne de commande
├── evaluate.py        # calcul de la précision
└── download_models.py # téléchargement des modèles Tesseract
tests/
└── test_extractor.py  # 9 tests unitaires de l'extraction
data/
├── fiche_fr.png · fiche_ar.png
├── degraded/          # 14 versions dégradées
└── ground_truth.json  # valeurs attendues
output/                # JSON extraits et rapport d'évaluation
docs/                  # bannière du README
```

---

<div align="center">

Réalisé par **[Mohamed Brahim Garram](https://github.com/BrahimGarram)**

<sub>Test PFE AmbuLink · ING-02 · 2026-2027 · Toutes les données sont fictives</sub>

</div>
