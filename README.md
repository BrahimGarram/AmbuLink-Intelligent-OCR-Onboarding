# ING-02 – Onboarding intelligent par OCR

Extraction automatique du **nom de l'entreprise**, du **matricule fiscal** et de l'**adresse**
à partir de l'image d'une fiche d'entreprise, en **français** et en **arabe**, avec un résultat au format **JSON**.

Le projet comprend :
- deux fiches fictives (FR / AR) et 14 versions dégradées (scan, photo), avec leur vérité terrain ;
- une chaîne OCR (OpenCV + Tesseract) et un extracteur de champs ;
- une **API FastAPI** et un script en ligne de commande ;
- une **évaluation chiffrée** par rapport à une vérité terrain.

> Toutes les données (noms, matricules, adresses, téléphones) sont **fictives**.

---

## 1. Résultat en bref

| Périmètre | Champs exacts | Similarité moyenne |
|---|---|---|
| Fiches propres (FR + AR) | **6/6 (100 %)** | 100 % |
| Fiches dégradées – français | **21/21 (100 %)** | 100 % |
| Fiches dégradées – arabe | **20/21 (95,2 %)** | 99,6 % |
| **Total (16 images, 48 champs)** | **47/48 (97,9 %)** | **99,8 %** |

Temps de traitement : environ 1,3 s pour une fiche française et 2,3 s pour une fiche arabe (CPU, sans GPU).

| Fiche française | Fiche arabe |
|---|---|
| ![fiche FR](data/fiche_fr.png) | ![fiche AR](data/fiche_ar.png) |

Exemple de sortie (`output/fiche_ar.json`) :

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

Le bloc `details` rend l'extraction traçable :
- `methode` : `etiquette` si la valeur a été trouvée après son libellé, `regex` si le matricule
  a été retrouvé uniquement grâce à son format ;
- `score_etiquette` (0 à 100) : ressemblance entre le libellé lu et le libellé attendu ;
- `lignes` : nombre de lignes utilisées pour l'adresse.

En production, un score faible ou la méthode `regex` peuvent servir à envoyer la fiche en
vérification manuelle.

---

## 2. Démarche

### 2.1 Création des données de test
- Les deux fiches (`data/fiche_fr.png`, `data/fiche_ar.png`) ont été dessinées avec Pillow. La fiche arabe est mise en forme de droite à gauche avec le moteur *raqm*.
- Les fiches contiennent volontairement des **champs pièges** : l'identifiant RNE (`1234567B`), qui ressemble au matricule fiscal, ainsi que le téléphone, la date et l'activité.
- L'adresse tient sur **deux lignes**.
- La vérité terrain est enregistrée dans `data/ground_truth.json`.
- Le matricule fiscal suit le format tunisien `1234567/X/X/X/000` : 7 chiffres, une lettre clé, le code TVA, la catégorie et le numéro d'établissement.

Sur des images parfaites, un OCR obtient facilement 100 %. Pour que la mesure ait un sens,
chaque fiche a été déclinée en **7 versions dégradées** avec OpenCV (`data/degraded/`) :

| Dégradation | Ce qu'elle simule |
|---|---|
| `rotation_3deg` | feuille mal posée sur le scanner |
| `flou` | photo légèrement floue |
| `bruit` | bruit de capteur (gaussien, σ = 25) |
| `basse_resolution` | image réduite à 40 % (≈ 560 px de large) |
| `jpeg_q15` | forte compression (envoi par messagerie) |
| `eclairage` | photo avec ombre : le côté droit est 55 % plus sombre |
| `scan_realiste` | combinaison : rotation de 1,5°, flou, bruit et JPEG |

### 2.2 Chaîne de traitement

```
image ─► prétraitement ─► détection de langue ─► OCR ─► extraction des champs ─► JSON
          (OpenCV)          (fr / ar)            (Tesseract)  (règles + regex)
```

**Choix du moteur OCR : Tesseract 5 (LSTM)** avec les modèles `tessdata_best` `fra` et `ara`.
- Il est gratuit, fonctionne hors ligne et supporte officiellement l'arabe.
- Il est léger : pas de GPU, et le modèle arabe pèse 12 Mo.
- Il donne les positions des mots (`image_to_data`), ce qui permet de combiner deux lectures.

Alternatives écartées pour ce test :
- *PaddleOCR* : plus robuste sur les photos, mais beaucoup plus lourd à installer, et son modèle arabe rend souvent les caractères dans l'ordre inverse.
- Les *LLM multimodaux* : très performants, mais ils ne sont pas déterministes, ont un coût par appel et envoient les données à un service externe, ce qui est sensible pour des données d'entreprise.

**Prétraitement** (`app/ocr.py`) :
1. Passage en niveaux de gris.
2. **Correction d'éclairage** par division par le fond estimé. Elle n'est appliquée que si le fond varie réellement (voir les difficultés 4 et 5).
3. **Redressement** automatique par profil de projection : on cherche l'angle, entre −6° et +6°, qui rend les lignes de texte les plus nettes.
4. **Agrandissement** à 2 800 px de large, car Tesseract est plus fiable avec des caractères de plus de 30 px. Un renforcement de netteté est ajouté si l'image d'origine est très petite.

**Détection de langue** : une lecture rapide en `ara+fra`, puis on regarde la proportion de lettres arabes. Au-delà de 30 %, la fiche est considérée comme arabe. Le seuil est bas parce qu'une fiche arabe contient toujours des parties latines : le matricule, le téléphone et les dates.
Si l'utilisateur impose une langue (`fr` ou `ar`) différente de la langue détectée, son choix est respecté, mais la réponse contient un champ `avertissement`. Ce n'est pas une erreur bloquante, car la détection peut elle-même se tromper, par exemple sur une fiche bilingue. Avec la mauvaise langue, le nom et l'adresse ne sont pas trouvés ; seul le matricule l'est, grâce à son format.

**OCR** :
- fiche française : modèle `fra` ;
- fiche arabe : modèle `ara+fra` (le matricule contient des lettres latines), plus une **seconde lecture `fra` qui corrige les nombres** (voir la difficulté 1).

**Extraction** (`app/extractor.py`) :
1. Nettoyage du texte : suppression des marques de direction invisibles et conversion des chiffres arabes (`٠١٢` en `012`).
2. Recherche du **libellé** de chaque champ par **similarité approximative** (rapidfuzz, seuil de 80/100), parmi une liste de synonymes en français et en arabe. Cela tolère les fautes de l'OCR, par exemple `Raisun socia1e` ou `المعرف الجباني`.
3. La valeur est prise **après le « : »**. Si cette partie est vide, on prend la **ligne suivante**.
4. **L'adresse** continue sur les lignes suivantes, jusqu'à la prochaine ligne qui contient un libellé.
5. **Le matricule fiscal** est vérifié par une expression régulière. Les confusions courantes de l'OCR (`O`/`0`, `l`/`1`, `S`/`5`…) sont corrigées dans les parties numériques. Si le libellé n'est pas trouvé, le matricule est recherché **dans tout le texte** grâce à son format. Le format complet est exigé, ce qui écarte l'identifiant RNE.

### 2.3 Méthode d'évaluation
`scripts/evaluate.py` traite les 16 images en **détection de langue automatique**, puis compare chaque champ à la vérité terrain :
- **exact** : la valeur extraite est identique à la valeur attendue (seuls les espaces multiples sont ignorés) ;
- **similarité** : 1 − taux d'erreur caractère (distance de Levenshtein normalisée). Elle distingue une petite faute d'un champ manquant.

Le rapport complet se trouve dans [`output/evaluation.md`](output/evaluation.md).

---

## 3. Résultats et itérations

| Version | Changement | Champs exacts | Arabe dégradé |
|---|---|---|---|
| v0 | Binarisation d'Otsu, OCR simple | fiche arabe propre : adresse fausse (`25` lu `5`) | – |
| v1 | Niveaux de gris + agrandissement + fusion des nombres | 43/48 (89,6 %) | 16/21 (76,2 %) |
| v2 | + correction d'éclairage systématique, redressement, netteté | 44/48 (91,7 %) | 17/21 ; le **bruit** et le **flou régressent** |
| **v3** | Correction d'éclairage **conditionnelle** (fond estimé par dilatation) | **47/48 (97,9 %)** | **20/21 (95,2 %)** |

Détail final par dégradation (✅ = champ exact) :

| Condition | FR : nom / MF / adresse | AR : nom / MF / adresse |
|---|---|---|
| propre | ✅ ✅ ✅ | ✅ ✅ ✅ |
| rotation 3° | ✅ ✅ ✅ | ✅ ✅ ✅ |
| flou | ✅ ✅ ✅ | ✅ ✅ ✅ |
| bruit | ✅ ✅ ✅ | ✅ ✅ ✅ |
| basse résolution | ✅ ✅ ✅ | ✅ ✅ ❌ (similarité 0,91) |
| JPEG q15 | ✅ ✅ ✅ | ✅ ✅ ✅ |
| éclairage inégal | ✅ ✅ ✅ | ✅ ✅ ✅ |
| scan réaliste | ✅ ✅ ✅ | ✅ ✅ ✅ |

Erreur restante (arabe, basse résolution) : `حي النصر، أريانة، تونس` est lu `حي التصر، أآريائة، توتس`.
À 40 % de la taille d'origine, les **points des lettres arabes** (ن / ت / ي) ne font plus qu'un ou deux pixels : l'information a disparu de l'image, et aucun prétraitement ne peut la reconstituer.

---

## 4. Difficultés rencontrées

1. **Des chiffres disparaissent en arabe.** Avec le modèle `ara`, un nombre placé en début de ligne arabe perd des chiffres : `25` est lu `5` et `1082` est lu `2`. Le modèle `fra` lit ces mêmes nombres correctement, avec une confiance de 94 à 96 %. **Solution** : deux lectures. Le texte vient du modèle `ara+fra`, et chaque mot contenant des chiffres est remplacé par la lecture `fra` qui occupe **la même position** dans l'image (recouvrement de plus de 50 %), à condition que cette lecture soit fiable (confiance d'au moins 80) et uniquement numérique ou latine.

2. **Le texte mélange les deux sens d'écriture.** Le matricule (`7654321/K/A/M/000`) et le téléphone sont écrits de gauche à droite au milieu d'une ligne arabe. Cela pose deux problèmes :
   - à la **génération**, l'algorithme d'affichage bidirectionnel affichait le matricule `K/A/M/000/7654321`. Il a fallu forcer l'affichage de gauche à droite pour ces valeurs ;
   - à la **lecture**, le modèle arabe seul ne lit pas les lettres latines, d'où l'utilisation de `ara+fra`. Tesseract ajoute aussi des marques de direction invisibles (U+200E et U+200F), qu'il faut supprimer avant de comparer.

3. **Des fautes de lecture sur les libellés et la ponctuation arabes.** Exemples : `الجبائي` lu `الجباني`, la virgule `،` lue comme un point-virgule `؛`, `حي` lu `حى`. **Solutions** :
   - recherche approximative des libellés ;
   - normalisation des lettres que l'OCR confond (`أ إ آ` en `ا`, `ى` en `ي`, `ة` en `ه`), uniquement pour comparer les libellés ;
   - remplacement de `؛` par `،` dans l'adresse.

4. **La binarisation abîmait l'arabe.** La binarisation d'Otsu fusionne les points des lettres arabes avec le corps de la lettre. Les niveaux de gris agrandis donnent de meilleurs résultats : la binarisation a donc été abandonnée.

5. **Une correction a créé une régression.** La correction d'éclairage, appliquée à toutes les images, **amplifiait le bruit** et faisait chuter les images « bruit » et « flou » à 33 % et 67 %. Cause : le **bandeau bleu du titre** était pris pour une zone d'ombre, donc la correction s'appliquait partout. **Solution** : estimer le fond avec un **filtre maximum** (dilatation), qui efface le texte et le bandeau, et n'appliquer la correction que si le fond varie de plus de 40 niveaux de gris. C'est cette étape qui fait passer le total de 91,7 % à 97,9 %, et elle montre l'intérêt de **mesurer après chaque modification**.

6. **L'adresse tient sur plusieurs lignes.** Il fallait décider où elle s'arrête. La règle retenue : continuer jusqu'à la prochaine ligne qui contient un libellé (« : »).

7. **Un champ piège ressemble au matricule.** L'identifiant RNE (`1234567B`) commence comme le matricule. Exiger le format complet (`/X/X/X/000`) évite de le confondre avec le matricule.

---

## 5. Limites et améliorations possibles

**Limites**
- **Petit jeu de test, réglé sur lui-même.** Les seuils (similarité de 80, éclairage de 40, recouvrement de 50 %) ont été ajustés en regardant les mêmes 16 images que celles de l'évaluation. Le score de 97,9 % est donc probablement **optimiste**. Une vraie mesure demanderait un jeu de test séparé, idéalement avec de vrais scans anonymisés.
- **Une seule mise en page.** L'extraction suppose une fiche structurée en « libellé : valeur ». Un document libre, comme un extrait du registre de commerce ou une facture, ou un libellé sans « : », demanderait une approche par position dans la page.
- **Fiches bilingues.** La langue est détectée pour l'image entière. Une fiche qui mélange le français et l'arabe côte à côte serait traitée dans une seule langue.
- **Images très petites.** En dessous d'environ 25 px par ligne, l'arabe se dégrade fortement (voir la section 3).
- Le matricule fiscal est validé par son **format**, pas par sa **lettre clé** : l'algorithme de contrôle n'est pas utilisé ici.

**Améliorations possibles**
1. Détecter la langue **par bloc** de texte pour gérer les fiches bilingues.
2. Comparer avec **PaddleOCR**, en particulier sur les photos et la basse résolution.
3. Utiliser un modèle de compréhension de documents (par exemple LayoutLMv3 ou Donut) pour extraire les champs sans règles, quand on aura des documents réels annotés.
4. Faire de la super-résolution (par exemple Real-ESRGAN) avant l'OCR pour les images très petites.
5. Valider l'adresse avec la liste officielle des gouvernorats, délégations et codes postaux tunisiens.
6. Envoyer en **vérification manuelle** les fiches dont un champ est vide, dont la méthode est `regex` ou dont le score de libellé est inférieur à 90.

---

## 6. Installation et utilisation

### Prérequis
- Python 3.10 ou plus récent ;
- **Tesseract 5** :
  - Windows : installateur [UB Mannheim](https://github.com/UB-Mannheim/tesseract/wiki) ;
  - Linux : `sudo apt install tesseract-ocr`.

### Installation
```bash
python -m venv .venv
# Windows : .venv\Scripts\activate   |   Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_models.py      # modèles tessdata_best fra + ara -> ./tessdata
```

Si `tesseract` n'est pas dans le PATH, définir la variable d'environnement `TESSERACT_CMD` avec le chemin de l'exécutable.

### Commandes
```bash
python scripts/run_extraction.py       # écrit output/fiche_fr.json et output/fiche_ar.json (--texte : ajoute le texte OCR)
python scripts/evaluate.py             # écrit output/evaluation.md
pytest                                 # tests de l'extracteur
```

### API FastAPI
```bash
uvicorn app.main:app --reload
```
- Documentation interactive : http://127.0.0.1:8000/docs
- `GET /health` : état du service
- `POST /ocr/extract` : envoi d'une image (multipart, champ `file`). Paramètres :
  - `langue` : `auto` (par défaut), `fr` ou `ar`. Si la langue imposée ne correspond pas à celle détectée, la réponse contient un champ `avertissement` ;
  - `texte_ocr` : `true` pour inclure le texte brut lu.

```bash
curl -F "file=@data/fiche_ar.png;type=image/png" "http://127.0.0.1:8000/ocr/extract?langue=auto"
```

Exemple : la fiche arabe envoyée avec `langue=fr`. Le choix est respecté, le matricule est retrouvé
grâce à son format, et la réponse signale le désaccord de langue :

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

---

## 7. Structure du projet

```
app/
  config.py        chemins (données, modèles, exécutable Tesseract)
  ocr.py           prétraitement OpenCV, détection de langue, OCR, fusion des nombres
  extractor.py     extraction des 3 champs (libellés approximatifs, regex du matricule)
  pipeline.py      chaîne complète image -> JSON (partagée par l'API et les scripts)
  api.py           routes OCR FastAPI (POST /ocr/extract)
  main.py          application FastAPI (assemble les routes, GET /health)
scripts/
  run_extraction.py    extraction en ligne de commande
  evaluate.py          calcul de la précision
  download_models.py   téléchargement des modèles Tesseract
tests/
  test_extractor.py    tests unitaires de l'extraction
data/                  fiches fictives, versions dégradées (degraded/), vérité terrain
output/                JSON extraits et rapport d'évaluation
```
