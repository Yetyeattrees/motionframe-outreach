"""Cherche l'email publié par chaque prospect qualifié qui n'en a pas encore (zéro token).

1. Pages publiques liées à la fiche Google (Google Sites, Linktree...) : on les lit directement.
2. Recherche web "<entreprise> <ville>" via Serper (clé gratuite SERPER_API_KEY dans ~/.motionframe/.env) :
   on lit les extraits Google et les pages d'annuaires trouvées.
Un email n'est gardé que s'il ressemble à celui de l'entreprise (son nom dans l'adresse ou le domaine),
qu'il a été VU sur une page (jamais deviné), et qu'il n'est pas dans les Exclusions. La page source est notée.
Facebook et Instagram ne sont jamais lus (interdit par leurs conditions d'utilisation).
Usage : .venv/bin/python scripts/find_emails.py [--max 50]
"""
import argparse
import re
import unicodedata
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from common import env, notifier, read_exclusions, read_pipeline, update_cells, open_sheet

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; SiteCheck/1.0)"}
JAMAIS_LIRE = ("facebook.com", "instagram.com", "fb.com", "tiktok.com", "linkedin.com")
# Mots trop courants pour prouver qu'un email appartient à l'entreprise
MOTS_VIDES = {"plomberie", "plombier", "electricite", "electricien", "garage", "auto", "restaurant", "services",
              "service", "nettoyage", "couverture", "couvreur", "chauffage", "lyon", "bordeaux", "nantes", "paris",
              "the", "and", "des", "les", "sarl", "sas", "entreprise", "artisan", "repair", "plumbing", "electric"}


def normaliser(texte):
    return unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()


def mots_du_nom(nom):
    """Mots distinctifs du nom de l'entreprise (4 lettres ou plus, hors mots de métier)."""
    return {m for m in re.findall(r"[a-z0-9]+", normaliser(nom)) if len(m) >= 4 and m not in MOTS_VIDES}


def appartient(email, nom):
    """Vrai si l'adresse contient un mot distinctif du nom (ex. bcplomberie69@gmail.com pour BC Plomberie)."""
    local, _, domaine = email.lower().partition("@")
    compact = re.sub(r"[^a-z0-9]", "", local + domaine.split(".")[0])
    mots = mots_du_nom(nom)
    if not mots:  # nom fait seulement de mots courants : on exige le nom collé (ex. "bcplomberie")
        mots = {re.sub(r"[^a-z0-9]", "", normaliser(nom))}
    return any(m in compact for m in mots if len(m) >= 4)


EXTENSIONS_PAYS = {".fr": "FR", ".co.uk": "UK", ".uk": "UK", ".ca": "CA", ".au": "AU", ".de": "DE", ".be": "BE",
                   ".ch": "CH", ".es": "ES", ".it": "IT", ".nl": "NL"}


def mauvais_pays(email, pays):
    """Vrai si l'adresse finit par l'extension d'un autre pays (ex. hotmail.co.uk pour un électricien de San Jose)."""
    dom = email.lower().rsplit("@", 1)[-1]
    for ext, code in EXTENSIONS_PAYS.items():
        if dom.endswith(ext):
            return code != pays
    return False


def emails_dans(texte):
    return {e.strip(".").lower() for e in EMAIL_RE.findall(texte or "")
            if not e.lower().endswith((".png", ".jpg", ".webp", ".gif", ".svg"))}


def lire_page(url):
    """Texte et liens mailto d'une page publique (jamais Facebook ni Instagram)."""
    if any(d in urlparse(url).netloc.lower() for d in JAMAIS_LIRE):
        return ""
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code >= 400:
            return ""
        soup = BeautifulSoup(r.text, "html.parser")
        mailtos = " ".join(a["href"][7:] for a in soup.select('a[href^="mailto:"]'))
        return soup.get_text(" ") + " " + mailtos
    except requests.RequestException:
        return ""


class SerperLent(Exception):
    """Serper n'a pas répondu à temps : on passe ce prospect, il sera revu au prochain passage."""


class SerperRefuse(Exception):
    """La clé Serper est refusée (email non vérifié, crédits épuisés...)."""


def serper(requete, pays):
    """Recherche Google via Serper. 2 tentatives ; si Serper reste lent, renvoie {} (prospect revu au prochain passage)."""
    for essai in (1, 2):
        try:
            return _serper(requete, pays)
        except (requests.Timeout, requests.ConnectionError):
            if essai == 2:
                return {"_echec": True}


def _serper(requete, pays):
    r = requests.post("https://google.serper.dev/search", timeout=20, headers={"X-API-KEY": env("SERPER_API_KEY")},
                      json={"q": requete, "gl": "fr" if pays == "FR" else "us", "hl": "fr" if pays == "FR" else "en", "num": 10})
    if r.status_code in (401, 403, 429):
        return None
    r.raise_for_status()
    return r.json()


def chercher(r, exclusions):
    """Renvoie (email, page source) ou ("", "")."""
    def valide(e):
        if mauvais_pays(e, r["pays"]):
            return False
        return appartient(e, r["entreprise"]) and e not in exclusions and e.split("@")[-1] not in exclusions

    # 0. Site vieux : l'email est sur son propre site (accueil puis pages contact), gratuit, jamais Serper
    if r["situation"] == "SITE_OBSOLÈTE":
        base = r["site_actuel"].split("?")[0].rstrip("/")
        domaine = urlparse(base).netloc.lower().removeprefix("www.")
        for page in ("", "/contact", "/nous-contacter", "/contact.html", "/contact-us", "/contactez-nous"):
            for e in emails_dans(lire_page(base + page)):
                if e not in exclusions and (e.endswith("@" + domaine) or appartient(e, r["entreprise"])):
                    return e, base + page
        return "", ""
    # 1. La page liée à la fiche Google, si ce n'est pas un réseau social fermé
    if r["site_actuel"]:
        for e in emails_dans(lire_page(r["site_actuel"])):
            if valide(e):
                return e, r["site_actuel"]
    # 2. Recherche web
    if not env("SERPER_API_KEY"):
        return "", ""
    data = serper(f"\"{r['entreprise']}\" {r['ville']} email", r["pays"])
    if data is None:
        raise SerperRefuse()
    if data.get("_echec"):
        raise SerperLent()
    resultats = data.get("organic", [])
    for res in resultats:  # d'abord les extraits Google eux-mêmes
        for e in emails_dans(res.get("snippet", "") + " " + res.get("title", "")):
            if valide(e):
                return e, res.get("link", "")
    for res in resultats[:4]:  # puis les pages trouvées (annuaires, sites de mairie...)
        for e in emails_dans(lire_page(res.get("link", ""))):
            if valide(e):
                return e, res["link"]
    return "", ""


FOURNISSEURS = ("gmail.", "yahoo.", "hotmail.", "outlook.", "live.", "orange.fr", "wanadoo.fr", "free.fr", "sfr.fr",
                "laposte.net", "icloud.com", "aol.com", "comcast.net", "msn.com", "mailo.com", "neuf.fr", "bbox.fr", "gmx.",
                "ymail.", "rocketmail.", "aliceadsl.fr", "numericable.fr", "me.com", "protonmail.", "proton.me")


def site_du_domaine(email):
    """Si l'email est sur un nom de domaine propre, renvoie l'adresse du site s'il existe et marche, sinon ""."""
    domaine = email.split("@")[-1].lower()
    if domaine.startswith(FOURNISSEURS):
        return ""
    for url in (f"https://{domaine}", f"https://www.{domaine}"):
        try:
            r = requests.get(url, headers=HEADERS, timeout=10)
            hote = requests.utils.urlparse(r.url).hostname or ""
            # Une redirection vers un autre domaine (ex. webmail Yahoo) n'est pas le site de l'entreprise
            if r.ok and len(r.text) > 2000 and hote.removeprefix("www.").endswith(domaine):
                return r.url
        except requests.RequestException:
            continue
    return ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max", type=int, default=50, help="prospects à traiter (1 recherche Serper chacun)")
    args = parser.parse_args()
    sh = open_sheet()
    ws, rows = read_pipeline(sh)
    exclusions = read_exclusions(sh)
    todo = [r for r in rows if r["statut"] == "QUALIFIÉ" and not r["email"] and "email cherché" not in r["notes"]][:args.max]
    if not env("SERPER_API_KEY"):
        print("Pas de SERPER_API_KEY : seules les pages liées aux fiches Google seront lues.")
    print(f"{len(todo)} prospects à chercher.")
    trouves, updates = 0, []
    for r in todo:
        try:
            email, source = chercher(r, exclusions)
        except SerperRefuse:
            print("ARRÊT : Serper refuse la clé (email Serper non vérifié ou crédits épuisés). Le reste sera fait au prochain passage.")
            notifier("Recherche d'emails bloquée", "Serper refuse la clé : vérifie ton email Serper (lien reçu par email) ou tes crédits.")
            break
        except SerperLent:
            print(f"  ... {r['entreprise'][:40]:40} Serper trop lent, revu au prochain passage")
            continue
        except requests.RequestException:
            print(f"  ... {r['entreprise'][:40]:40} réseau coupé, revu au prochain passage")
            continue
        if len(updates) > 60:  # on enregistre par paquets : rien de perdu si le script s'arrête
            update_cells(ws, updates)
            updates = []
        notes = r["notes"]
        site = site_du_domaine(email) if email and r["situation"] != "SITE_OBSOLÈTE" else ""
        if site:
            # L'entreprise a en fait un site (sur le domaine de son email) : hors cible
            updates += [(r["_row"], "statut", "REJETÉ"), (r["_row"], "situation", "SITE_OK_REJETÉ"),
                        (r["_row"], "preuve_situation", f"site trouvé via l'email : {site}"), (r["_row"], "prochaine_action", "")]
            print(f"  REJ {r['entreprise'][:40]:40} a un site : {site}")
            continue
        if email:
            trouves += 1
            notes = f"{notes} || email trouvé sur {source}".strip(" |")
            updates += [(r["_row"], "email", email), (r["_row"], "canal", "email"),
                        (r["_row"], "prochaine_action", "écrire l'email")]
            print(f"  OK  {r['entreprise'][:40]:40} {email}")
        elif r["situation"] == "SITE_OBSOLÈTE":
            notes = f"{notes} || email cherché sur son site, rien".strip(" |")
            updates.append((r["_row"], "prochaine_action", "appeler (pas d'email sur son site)"))
        elif env("SERPER_API_KEY"):  # on ne marque "cherché" que si la recherche web a vraiment eu lieu
            notes = f"{notes} || email cherché, rien de publié".strip(" |")
        if notes != r["notes"]:
            updates.append((r["_row"], "notes", notes))
    update_cells(ws, updates)
    print(f"Bilan : {trouves} emails trouvés sur {len(todo)}.")


if __name__ == "__main__":
    main()
