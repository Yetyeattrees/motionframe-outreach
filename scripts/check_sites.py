"""Contrôle le site de chaque prospect À_VÉRIFIER et ne garde que ceux SANS site qui marche.

Aucun token : tout est déterministe. Les prospects gardés partent au vérificateur Claude (10 par jour maximum),
qui cherche un email publié (Facebook, annuaire).
Usage : .venv/bin/python scripts/check_sites.py            (tous les À_VÉRIFIER)
        .venv/bin/python scripts/check_sites.py --dry-run  (affiche sans écrire)
"""
import argparse
import re
import time
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from common import read_exclusions, read_pipeline, update_cells, open_sheet
from config import SOCIAUX, SOUS_DOMAINES_GRATUITS

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; SiteCheck/1.0)"}
ANNEE_LIMITE = 2019  # copyright 2019 ou avant = site obsolète


def fetch_once(url):
    """Un essai de téléchargement. Renvoie (html, adresse finale, erreur, sûr) ; sûr = l'erreur prouve un site mort."""
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code in (404, 410):
            return "", r.url, f"page en erreur (code {r.status_code})", True
        if r.status_code >= 400:
            return "", r.url, f"site non vérifiable (code {r.status_code})", False
        return r.text, r.url, "", True
    except requests.exceptions.SSLError:
        return "", url, "certificat HTTPS invalide", True
    except requests.exceptions.ConnectionError as e:
        if "NameResolution" in repr(e) or "nodename nor servname" in repr(e):
            return "", url, "domaine introuvable (site mort)", True
        return "", url, "site non vérifiable (connexion refusée)", False
    except requests.RequestException as e:
        return "", url, f"site non vérifiable ({type(e).__name__})", False


def fetch(url):
    """Télécharge une page, avec un 2e essai si l'erreur peut être passagère. Renvoie (html, adresse finale, erreur)."""
    html, final, err, sur = fetch_once(url)
    if err and not sur:
        time.sleep(3)
        html, final, err, sur = fetch_once(url)
    return html, final, err


def https_marche(host):
    """Vrai si le site répond aussi en https (la fiche Google pointe souvent vers une vieille adresse en http)."""
    try:
        r = requests.get(f"https://{host}/", timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        return r.ok and r.url.startswith("https://")
    except requests.RequestException:
        return False


def obsolete_reasons(url, html):
    """Liste des raisons pour lesquelles le site est obsolète (vide si le site est correct)."""
    raisons = []
    host = urlparse(url).netloc.lower()
    if any(host.endswith(d) for d in SOUS_DOMAINES_GRATUITS):
        raisons.append(f"sous-domaine gratuit ({host})")
    if not url.lower().startswith("https://") and not https_marche(host):
        raisons.append("pas de HTTPS")
    soup = BeautifulSoup(html, "html.parser")
    if not soup.find("meta", attrs={"name": re.compile("^viewport$", re.I)}):
        raisons.append("pas adapté au mobile (pas de meta viewport)")
    # Copyright : seulement dans le texte visible (pas dans le code des bibliothèques)
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    texte = soup.get_text(" ")
    annees = []
    for m in re.finditer(r"©|copyright", texte, re.I):
        annees += [int(a) for a in re.findall(r"(?:19|20)\d{2}", texte[m.end():m.end() + 40])]
    if annees and max(annees) <= ANNEE_LIMITE:
        raisons.append(f"copyright {max(annees)}")
    return raisons


def site_vieux_cible(raisons, row):
    """Vrai si le site a un défaut que le prospect peut voir lui-même et que l'entreprise n'est pas trop grosse."""
    from config import DEFAUTS_FORTS, MAX_AVIS_SITE_VIEUX
    fort = any(r.startswith(DEFAUTS_FORTS) for r in raisons)
    return fort and int(row.get("nb_avis") or 0) <= MAX_AVIS_SITE_VIEUX and row.get("métier") not in ("barbier", "coiffeur")


def looks_like_lead_network(row):
    """Vrai si le nom ressemble à un réseau de génération de leads ("Plombier Lyon 3", "Plombier Nantes Urgence").

    Ces sites appartiennent souvent à des plateformes qui revendent les appels, pas à un vrai artisan.
    """
    nom = row["entreprise"].lower()
    ville = row["ville"].lower()
    mots_metier = ("plombier", "électricien", "electricien", "serrurier", "couvreur", "chauffagiste",
                   "plumber", "electrician", "roofer", "locksmith", "hvac")
    return ville in nom and any(nom.startswith(m) or f" {m}" in nom for m in mots_metier)


def check(row, exclusions):
    """Décide la situation d'un prospect. Renvoie un dict des colonnes à mettre à jour."""
    url = row["site_actuel"].strip()
    if not url:
        return {"situation": "AUCUN_SITE", "preuve_situation": "aucun site sur la fiche Google",
                "statut": "QUALIFIÉ", "canal": "téléphone", "prochaine_action": "vérifier (Claude)"}
    host = urlparse(url).netloc.lower()
    if any(s in host for s in SOCIAUX) or "sites.google.com" in url:
        return {"situation": "RÉSEAU_SOCIAL_SEUL", "preuve_situation": f"le lien Google mène à {host}",
                "statut": "QUALIFIÉ", "canal": "téléphone", "prochaine_action": "vérifier (Claude)"}

    html, final_url, err = fetch(url)
    if err.startswith("site non vérifiable"):
        if row["preuve_situation"].startswith("site non vérifiable"):
            # Déjà raté au passage précédent : on écarte (un site qui bloque est souvent un site récent)
            return {"situation": "SITE_OK_REJETÉ", "preuve_situation": err + ", 2 passages",
                    "statut": "REJETÉ", "prochaine_action": ""}
        # On ne peut pas juger : on laisse À_VÉRIFIER, le prochain passage réessaiera
        return {"situation": "", "preuve_situation": err, "statut": "À_VÉRIFIER",
                "prochaine_action": "réessayer check_sites"}
    raisons = [err] if err else obsolete_reasons(final_url, html)
    url = final_url
    if not raisons:
        return {"situation": "SITE_OK_REJETÉ", "preuve_situation": "site récent, mobile et en HTTPS",
                "statut": "REJETÉ", "prochaine_action": ""}

    # Règle d'Elias (1er décembre 2026) : on ne garde que les entreprises SANS site qui marche.
    # Un site mort (domaine introuvable, page 404) compte comme pas de site. Un site vieux mais en ligne : rejeté.
    site_mort = err.startswith(("domaine introuvable", "page en erreur"))
    if not site_mort:
        # Mise à jour du 2 décembre 2026 : un site vieux avec un défaut concret est une cible "refonte" (30 % des envois)
        if site_vieux_cible(raisons, row):
            return {"situation": "SITE_OBSOLÈTE", "preuve_situation": " ; ".join(raisons), "statut": "QUALIFIÉ",
                    "canal": "téléphone", "prochaine_action": "chercher l'email (sur son site)"}
        return {"situation": "SITE_OBSOLÈTE", "preuve_situation": " ; ".join(raisons), "statut": "REJETÉ",
                "prochaine_action": "", "notes": "site ancien sans défaut concret"}
    maj = {"situation": "AUCUN_SITE", "preuve_situation": f"site mort : {err} ({url})", "statut": "QUALIFIÉ",
           "canal": "téléphone", "prochaine_action": "vérifier (Claude)"}
    if looks_like_lead_network(row):
        maj["prochaine_action"] = "vérifier (Claude) : réseau de leads ?"
    return maj


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="ne rien écrire")
    args = parser.parse_args()

    sh = open_sheet()
    ws, rows = read_pipeline(sh)
    exclusions = read_exclusions(sh)
    todo = [r for r in rows if r["statut"] == "À_VÉRIFIER"]
    print(f"{len(todo)} prospects à contrôler.")

    compte, updates = {}, []
    for r in todo:
        try:
            maj = check(r, exclusions)
        except requests.RequestException as e:
            # Coupure réseau sur un site : on passe au suivant, il sera revu au prochain passage
            print(f"  {r['entreprise'][:40]:40} réseau coupé, revu plus tard ({type(e).__name__})")
            continue
        cle = maj["situation"] or "NON_VÉRIFIABLE"
        compte[cle] = compte.get(cle, 0) + 1
        print(f"  {r['entreprise'][:40]:40} {maj['situation'] or 'NON_VÉRIFIABLE':18} {maj.get('email', '')}")
        updates += [(r["_row"], col, val) for col, val in maj.items()]
        if not args.dry_run and len(updates) > 60:  # on écrit par petits paquets : rien de perdu en cas de plantage
            update_cells(ws, updates)
            updates = []
    if not args.dry_run:
        update_cells(ws, updates)
    print("\nBilan :", ", ".join(f"{k} {v}" for k, v in sorted(compte.items())))


if __name__ == "__main__":
    main()
