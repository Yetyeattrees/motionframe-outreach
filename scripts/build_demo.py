"""Crée la démo d'un prospect : remplit un modèle de site avec ses vraies données Google (avis, horaires, photos).

Le résultat va dans demos/build/<slug>/ (hors git du projet). publish_demos.py le met ensuite en ligne.
Usage : .venv/bin/python scripts/build_demo.py <place_id>
        .venv/bin/python scripts/build_demo.py --rendu [place_id]   (refait le HTML sans rappeler Google)
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

import requests
from jinja2 import Environment, FileSystemLoader, select_autoescape

from common import env, read_pipeline
from photos import choisir_photos

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "demos" / "templates"
BUILD = ROOT / "demos" / "build"
# Métier -> (structure de page, thème). La structure "artisan" sert aussi aux services et aux garages.
MODELES = {m: ("artisan", "artisan") for m in ["plombier", "électricien", "couvreur", "chauffagiste",
                                               "menuisier", "peintre", "maçon", "carreleur"]}
MODELES.update({m: ("artisan", "services") for m in ["paysagiste", "déménageur", "nettoyage"]})
MODELES.update({"garage auto": ("artisan", "garage"), "restaurant": ("restaurant", "restaurant")})
MODELES.update({m: ("restaurant", "restaurant") for m in ["chambre d'hôtes", "gîte", "traiteur"]})
DETAILS_FIELDS = "formattedAddress,regularOpeningHours,reviews,photos,googleMapsUri,editorialSummary,primaryTypeDisplayName"
NB_PHOTOS = 5  # 1 pour le haut de page, 4 pour la galerie


def propre(texte):
    """Enlève les tirets longs (règle MotionFrame) des textes venus de Google."""
    return re.sub(r"\s*[\u2013\u2014]\s*", " - ", texte or "").strip()


def slug(nom):
    """'BC Plomberie' -> 'bc-plomberie' (pour le nom du dossier et l'adresse de la démo)."""
    s = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def telephone(numero, pays):
    """Renvoie (affichage local, lien tel:). Ex. '+33 6 58 18 14 76' -> ('06 58 18 14 76', '+33658181476')."""
    chiffres = re.sub(r"[^\d+]", "", numero)
    if pays == "FR" and chiffres.startswith("+33"):
        local = "0" + chiffres[3:]
        return " ".join(local[i:i + 2] for i in range(0, 10, 2)), chiffres
    if chiffres.startswith("+1") and len(chiffres) == 12:
        d = chiffres[2:]
        return f"({d[:3]}) {d[3:6]}-{d[6:]}", chiffres
    return numero, chiffres


def details(place_id, langue):
    """Fiche Google détaillée : adresse, horaires, avis, photos."""
    r = requests.get(f"https://places.googleapis.com/v1/places/{place_id}", timeout=30,
                     params={"languageCode": langue},
                     headers={"X-Goog-Api-Key": env("GOOGLE_PLACES_API_KEY"), "X-Goog-FieldMask": DETAILS_FIELDS})
    r.raise_for_status()
    return r.json()


def rendre(dossier, data, structure):
    """Remplit le modèle HTML avec les données et écrit index.html."""
    jinja = Environment(loader=FileSystemLoader([TEMPLATES / structure, TEMPLATES]), autoescape=select_autoescape())
    (dossier / "index.html").write_text(jinja.get_template("index.html").render(**data), encoding="utf-8")


def rendu_seul(place_id):
    """Refait seulement le HTML d'une démo existante (après un changement de modèle), sans appel à Google."""
    for f in BUILD.glob("*/_donnees.json"):
        sauve = json.loads(f.read_text(encoding="utf-8"))
        if place_id in ("--tout", sauve["_place_id"]):
            textes = json.loads((TEMPLATES / "textes.json").read_text(encoding="utf-8"))
            sauve["data"]["txt"] = textes["interface"][sauve["data"]["langue"]]  # textes d'interface à jour
            sauve["data"]["theme"] = json.loads((TEMPLATES / sauve["theme"] / "theme.json").read_text(encoding="utf-8"))
            rendre(f.parent, sauve["data"], sauve["structure"])
            print(f"  rendu refait : {f.parent.name}")


def main():
    if sys.argv[1] == "--rendu":
        rendu_seul(sys.argv[2] if len(sys.argv) > 2 else "--tout")
        return
    place_id = sys.argv[1]
    _, rows = read_pipeline()
    row = next((r for r in rows if r["id"] == place_id), None)
    if not row:
        sys.exit(f"Prospect introuvable : {place_id}")
    structure, theme = MODELES.get(row["métier"], (None, None))
    if not structure:
        sys.exit(f"Pas encore de modèle pour le métier {row['métier']}.")

    langue = "fr" if row["pays"] == "FR" else "en"
    textes = json.loads((TEMPLATES / "textes.json").read_text(encoding="utf-8"))
    txt = textes["interface"][langue]
    metier = textes["metiers"][row["métier"]][langue]
    ville = row["ville"]

    dossier = BUILD / slug(row["entreprise"])
    dossier.mkdir(parents=True, exist_ok=True)
    fiche = details(place_id, langue)
    # Réglages par prospect (facultatif) : demos/data/<place_id>.json
    #   "ordre_photos": [3, 4, 1, 5]  après contrôle de la planche contact
    #   "titre", "presentation", "services", "zone" : textes personnalisés par le writer
    perso_fichier = ROOT / "demos" / "data" / f"{place_id}.json"
    perso = json.loads(perso_fichier.read_text(encoding="utf-8")) if perso_fichier.exists() else {}
    planches = ROOT / "logs" / "planches"
    planches.mkdir(parents=True, exist_ok=True)

    # Avis : les 3 meilleurs avis récents avec du texte
    avis = []
    for a in fiche.get("reviews", []):
        texte = propre(a.get("text", {}).get("text", ""))
        if a.get("rating", 0) >= 4 and 40 <= len(texte) <= 420:
            avis.append({"texte": texte, "auteur": propre(a.get("authorAttribution", {}).get("displayName", "")).title(),
                         "date": propre(a.get("relativePublishTimeDescription", ""))})
    avis = avis[:3]

    horaires = []
    for ligne in fiche.get("regularOpeningHours", {}).get("weekdayDescriptions", []):
        jour, _, heures = propre(ligne).partition(":")
        horaires.append({"jour": jour.strip().capitalize(), "heures": heures.strip()})

    # Jours d'ouverture : on compte les jours qui ne sont pas "Fermé" / "Closed"
    ouverts = sum(1 for h in horaires if h["heures"] and not re.search(r"ferm|closed", h["heures"], re.I))
    if len(horaires) == 7 and ouverts:
        jours_ouverts = ("7j/7" if ouverts == 7 else f"{ouverts}/7") if langue == "fr" else ("7 days" if ouverts == 7 else f"{ouverts}/7")
    else:
        jours_ouverts = ""

    note = float(str(row["note_google"]).replace(",", ".") or 0)
    tel_affiche, tel_lien = telephone(row["téléphone"], row["pays"])
    data = {
        "langue": langue, "entreprise": row["entreprise"], "ville": ville,
        "metier_label": metier["label"],
        "titre": f"{metier['label']} {txt['a']} {ville}",
        "presentation": metier["presentation"].format(ville=ville),
        "services": metier["services"],
        "zone": txt["zone_defaut"].format(ville=ville),
        "telephone": tel_affiche, "telephone_lien": tel_lien,
        "note": note, "note_affichee": (f"{note:.1f}".replace(".", ",") if langue == "fr" else f"{note:.1f}"),
        "note_pourcent": round(note / 5 * 100), "nb_avis": int(row["nb_avis"] or 0),
        # 41928 -> "41 928" en français, "41,928" en anglais
        "nb_avis_affiche": (f"{int(row['nb_avis'] or 0):,}".replace(",", "\u202f") if langue == "fr"
                            else f"{int(row['nb_avis'] or 0):,}"),
        "avis": avis, "horaires": horaires,
        "photos": choisir_photos(fiche, row["entreprise"], dossier, NB_PHOTOS, perso.pop("ordre_photos", None),
                                 planches / f"{slug(row['entreprise'])}.jpg"),
        "adresse": propre(fiche.get("formattedAddress", "")), "lien_maps": fiche.get("googleMapsUri", row["lien_maps"]),
        "txt": txt,
        "theme": json.loads((TEMPLATES / theme / "theme.json").read_text(encoding="utf-8")),
        "etapes": textes.get("etapes", {}).get(theme, {}).get(langue, []),
        "jours_ouverts": jours_ouverts,
    }
    # Restaurant : Google donne souvent le type exact ("Restaurant italien") et parfois un résumé
    if structure == "restaurant":
        sorte = fiche.get("primaryTypeDisplayName", {}).get("text")
        if sorte and row["métier"] == "restaurant":  # pour les hébergements, Google se trompe souvent ("Travel agency")
            data["titre"] = f"{sorte} {txt['a']} {ville}"
        resume = propre(fiche.get("editorialSummary", {}).get("text", ""))
        if resume:
            data["presentation"] = resume
    data.update(perso)

    rendre(dossier, data, structure)
    # Données gardées (hors ligne grâce à .assetsignore) pour pouvoir refaire le HTML sans rappeler Google
    (dossier / "_donnees.json").write_text(json.dumps({"_place_id": place_id, "structure": structure, "theme": theme,
                                                      "data": data}, ensure_ascii=False), encoding="utf-8")
    # Note la démo pour publish_demos.py, qui écrira son lien dans la Sheet après la mise en ligne
    a_publier = ROOT / "logs" / "demos_a_publier.txt"
    deja = a_publier.read_text(encoding="utf-8").splitlines() if a_publier.exists() else []
    ligne = f"{place_id};{dossier.name}"
    if ligne not in deja:
        a_publier.write_text("\n".join(deja + [ligne]) + "\n", encoding="utf-8")
    print(f"Démo créée : {dossier / 'index.html'}")
    print(f"  Planche contact des photos : logs/planches/{slug(row['entreprise'])}.jpg")
    print(f"  {len(avis)} avis, {len(horaires)} lignes d'horaires, {len(data['photos'])} photos")


if __name__ == "__main__":
    main()
