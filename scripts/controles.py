"""Contrôles automatiques d'un email écrit, avant approbation (zéro token).

Reprend les vérifications que Claude faisait à la main : le prospect n'a pas déjà un site qui marche,
l'email est bien le sien (pas celui d'un annuaire ni d'un homonyme d'un autre pays), et le défaut cité
dans un email "refonte" est vrai. Utilisé par write_emails.py quand l'approbation automatique est active.
"""
import re
from urllib.parse import urlparse

import requests

from find_emails import FOURNISSEURS, appartient, mauvais_pays, mots_du_nom

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
# Pages où l'on trouve des emails sans que ce soit le site de l'entreprise
ANNUAIRES = ("nextdoor.", "facebook.", "instagram.", "yelp.", "pagesjaunes.", "societe.com", "visit", "linktr", "google.",
             "bbb.org", "angi.", "houzz.", "thumbtack.", "mapquest.", "manta.", "alpes-isere", "jardin-et-paysagiste",
             "pat-testing", "annuaire", "kompass", "infogreffe", "pappers", "118712", "mairie", "ville-")


def site_qui_marche(url, essais=2):
    """Vrai si l'adresse affiche un vrai site (une page anti-robot de Cloudflare compte comme un site)."""
    for _ in range(essais):
        try:
            r = requests.get(url, headers=HEADERS, timeout=15)
            if r.status_code in (403, 503) and ("Just a moment" in r.text or "cloudflare" in r.text.lower()):
                return True
            return r.ok and len(r.text) > 2000
        except requests.RequestException:
            continue
    return False


def https_marche(host):
    for _ in range(2):
        try:
            r = requests.get(f"https://{host}/", headers=HEADERS, timeout=15)
            return r.ok and r.url.startswith("https://")
        except requests.RequestException:
            continue
    return False


def a_un_viewport(url):
    try:
        html = requests.get(url, headers=HEADERS, timeout=15).text
        return bool(re.search(r"<meta[^>]+name=[\"']?viewport", html, re.I))
    except requests.RequestException:
        return True  # dans le doute, on ne prétend pas que le site est illisible


def source_de(r):
    m = re.search(r"email trouvé sur (\S+)", r["notes"])
    return m.group(1) if m else ""


def controler(r):
    """Liste des problèmes (vide = l'email peut partir). Chaque problème commence par 'SITE' s'il faut rejeter le prospect."""
    pb = []
    email = r["email"].lower()
    domaine = email.split("@")[-1]
    if mauvais_pays(email, r["pays"]):
        pb.append("email d'un autre pays")
    if re.search("[–—]", r["email_envoyé"]):
        pb.append("tiret long dans l'email")
    if r["version_email"] == "A" and not r["lien_démo"]:
        pb.append("pas de lien de démo")
    webmail = domaine.startswith(FOURNISSEURS)
    if not webmail and not appartient(email, r["entreprise"]) and r["situation"] != "SITE_OBSOLÈTE":
        pb.append(f"email d'un annuaire ou d'une autre entreprise ({domaine})")
    if r["situation"] != "SITE_OBSOLÈTE":
        # Le prospect ne doit pas avoir de site qui marche, ni sur le domaine de son email, ni sur la page source
        if not webmail and site_qui_marche(f"https://{domaine}"):
            pb.append(f"SITE : {domaine} est en ligne")
        src = source_de(r)
        hote = urlparse(src).netloc.lower().removeprefix("www.")
        compact = re.sub(r"[^a-z0-9]", "", hote.split(".")[0])
        if hote and not any(a in hote for a in ANNUAIRES) and any(m in compact for m in mots_du_nom(r["entreprise"])) \
                and site_qui_marche(f"https://{hote}"):
            pb.append(f"SITE : l'email vient de son propre site ({hote})")
        if "site mort" in r["preuve_situation"] and r["site_actuel"] and site_qui_marche(r["site_actuel"]):
            pb.append("SITE : le site donné pour mort remarche")
    else:
        hote = urlparse(r["site_actuel"]).netloc.lower()
        p = r["preuve_situation"]
        if "pas adapté au mobile" in p:
            if a_un_viewport(r["site_actuel"]) or a_un_viewport(f"https://{hote}/"):
                pb.append("SITE : le site est en fait adapté au mobile")
        elif "pas de HTTPS" in p:
            if https_marche(hote):
                pb.append("SITE : le site marche en https")
    return pb
