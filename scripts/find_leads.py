"""Cherche des entreprises locales sur Google Places (Text Search) et ajoute les bonnes dans la Sheet.

Garde seulement : ouvertes, note >= 4,3, au moins 30 avis, pas une chaîne, pas déjà connues.
Usage : .venv/bin/python scripts/find_leads.py            (30 recherches maximum)
        .venv/bin/python scripts/find_leads.py --max 5    (petit test)
        .venv/bin/python scripts/find_leads.py --dry-run  (affiche sans écrire dans la Sheet)
"""
import argparse
import datetime
import re
from pathlib import Path

import requests

from common import digits, env, open_sheet, read_exclusions, read_pipeline, PIPELINE_COLUMNS
from config import (CHAINES, MAX_PLACES_PAR_MOIS, MAX_SEARCHES_PER_RUN, METIERS, MIN_RATING, MIN_REVIEWS, PAYS,
                    US_ETATS_EXCLUS)

URL = "https://places.googleapis.com/v1/places:searchText"
# Champs demandés à Google (on ne paie que ceux-là)
FIELDS = ",".join("places." + f for f in [
    "id", "displayName", "formattedAddress", "nationalPhoneNumber", "internationalPhoneNumber",
    "websiteUri", "rating", "userRatingCount", "businessStatus", "googleMapsUri",
])
# Liste des recherches déjà faites, pour ne jamais refaire la même (dossier logs/, hors git)
DONE_FILE = Path(__file__).resolve().parents[1] / "logs" / "recherches_faites.txt"


def all_queries():
    """Toutes les recherches possibles, dans un ordre qui fait tourner métiers et pays :
    d'abord tous les métiers dans la 1re ville de chaque pays, puis la 2e ville, etc."""
    queries = []
    nb_villes = max(len(p["villes"]) for p in PAYS.values())
    for i in range(nb_villes):
        for metier, mots in METIERS.items():
            for code, pays in PAYS.items():
                if not pays["enabled"] or i >= len(pays["villes"]):
                    continue
                ville = pays["villes"][i]
                texte = f"{mots[pays['langue']]} {'à' if pays['langue'] == 'fr' else 'in'} {ville}"
                queries.append((code, ville.split(",")[0], metier, texte))
    return queries


def search(texte, code, langue):
    """Une recherche Google Places : renvoie jusqu'à 20 entreprises."""
    r = requests.post(URL, timeout=30, json={"textQuery": texte, "regionCode": code,
                                              "languageCode": langue, "pageSize": 20},
                      headers={"X-Goog-Api-Key": env("GOOGLE_PLACES_API_KEY"), "X-Goog-FieldMask": FIELDS})
    r.raise_for_status()
    return r.json().get("places", [])


def is_chain(name):
    """Vrai si le nom contient une chaîne connue (mot entier)."""
    name = name.lower()
    return any(re.search(r"(?<!\w)" + re.escape(c) + r"(?!\w)", name) for c in CHAINES)


def reject_reason(p, code):
    """Raison de rejet d'une entreprise, ou "" si elle est bonne."""
    if p.get("businessStatus") != "OPERATIONAL":
        return "fermée"
    if p.get("rating", 0) < MIN_RATING:
        return "note trop basse"
    if p.get("userRatingCount", 0) < MIN_REVIEWS:
        return "pas assez d'avis"
    if is_chain(p.get("displayName", {}).get("text", "")):
        return "chaîne"
    if code == "US":
        etat = re.search(r",\s([A-Z]{2})\s\d{5}", p.get("formattedAddress", ""))
        if etat and etat.group(1) in US_ETATS_EXCLUS:
            return "État exclu"
    return ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max", type=int, default=MAX_SEARCHES_PER_RUN, help="nombre de recherches")
    parser.add_argument("--dry-run", action="store_true", help="ne rien écrire")
    args = parser.parse_args()

    sh = open_sheet()
    ws, rows = read_pipeline(sh)
    exclusions = read_exclusions(sh)
    known_ids = {r["id"] for r in rows}
    known_phones = {digits(r["téléphone"]) for r in rows if r["téléphone"]} | {digits(e) for e in exclusions if digits(e) and len(digits(e)) >= 8}

    DONE_FILE.parent.mkdir(exist_ok=True)
    done = set(DONE_FILE.read_text(encoding="utf-8").splitlines()) if DONE_FILE.exists() else set()
    # Compteur mensuel (etat/, gardé par le cloud) : jamais plus de MAX_PLACES_PAR_MOIS recherches par mois
    import json
    compteur_f = Path(__file__).resolve().parents[1] / "etat" / "compteur_places.json"
    compteur = json.loads(compteur_f.read_text()) if compteur_f.exists() else {}
    mois = datetime.date.today().strftime("%Y-%m")
    reste_mois = MAX_PLACES_PAR_MOIS - compteur.get(mois, 0)
    if reste_mois <= 0:
        print(f"Plafond mensuel atteint ({MAX_PLACES_PAR_MOIS} recherches) : aucune recherche Google Places ce mois-ci.")
        return
    todo = [q for q in all_queries() if q[3] not in done][:min(args.max, reste_mois)]
    compteur[mois] = compteur.get(mois, 0) + len(todo)
    compteur_f.parent.mkdir(exist_ok=True)
    compteur_f.write_text(json.dumps(compteur))
    if not todo:
        print("Toutes les recherches ont été faites. Ajoute des villes ou des métiers dans scripts/config.py.")
        return

    today = datetime.date.today().isoformat()
    new_rows, rejets = [], {}
    for code, ville, metier, texte in todo:
        places = search(texte, code, PAYS[code]["langue"])
        for p in places:
            phone = p.get("internationalPhoneNumber") or p.get("nationalPhoneNumber", "")
            if p["id"] in known_ids or (phone and digits(phone) in known_phones):
                rejets["déjà connue"] = rejets.get("déjà connue", 0) + 1
                continue
            raison = reject_reason(p, code)
            if raison:
                rejets[raison] = rejets.get(raison, 0) + 1
                continue
            known_ids.add(p["id"])
            known_phones.add(digits(phone))
            row = dict.fromkeys(PIPELINE_COLUMNS, "")
            row.update({
                "id": p["id"], "date_ajout": today, "pays": code, "ville": ville,
                "entreprise": p["displayName"]["text"], "métier": metier, "téléphone": phone,
                "site_actuel": p.get("websiteUri", ""), "note_google": p.get("rating", ""),
                "nb_avis": p.get("userRatingCount", ""), "lien_maps": p.get("googleMapsUri", ""),
                "signal_budget": f"{p.get('userRatingCount')} avis, {p.get('rating')}/5",
                "statut": "À_VÉRIFIER",
            })
            new_rows.append([row[c] for c in PIPELINE_COLUMNS])
        print(f"  {texte} : {len(places)} résultats")
        if not args.dry_run:
            done.add(texte)

    if not args.dry_run:
        if new_rows:
            ws.append_rows(new_rows, value_input_option="RAW")
        DONE_FILE.write_text("\n".join(sorted(done)) + "\n", encoding="utf-8")
    print(f"\n{len(new_rows)} nouveaux prospects {'(non écrits, dry-run)' if args.dry_run else 'ajoutés'}.")
    print("Écartés :", ", ".join(f"{k} {v}" for k, v in sorted(rejets.items())) or "aucun")
    print(f"Recherches restantes : {len(all_queries()) - len(done)}")


if __name__ == "__main__":
    main()
