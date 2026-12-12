"""Écrit l'email de chaque prospect qualifié qui a un email, à partir du modèle validé par Elias (zéro token).

Remplit version_email (A ou B, en alternance pour un test 50/50) et email_envoyé ("objet || corps").
Pour la version A, la démo doit exister : le script la construit avec build_demo.py.
Le statut reste QUALIFIÉ : c'est Elias qui approuve (APPROUVÉ) avant tout envoi.
Usage : .venv/bin/python scripts/write_emails.py
"""
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

from common import read_pipeline, update_cells
from config import AUTO_APPROBATION_JUSQUAU, DEMOS_PAR_JOUR, MODELE_REFONTE_VALIDE, VERSION_UNIQUE

ROOT = Path(__file__).resolve().parents[1]
MAX_MOTS = 90

# Comment on appelle le métier dans la 1re phrase ("Je fais des sites pour des ...")
PROS = {"fr": {"restaurant": "restaurants", "garage auto": "garages", "chambre d'hôtes": "chambres d'hôtes",
               "gîte": "gîtes", "traiteur": "traiteurs"},
        "en": {"restaurant": "restaurants", "garage auto": "auto shops", "chambre d'hôtes": "B&Bs",
               "gîte": "vacation rentals", "traiteur": "caterers"}}
PRO_DEFAUT = {"fr": "artisans", "en": "local contractors"}
HEBERGEMENT = {"chambre d'hôtes", "gîte"}


def nombre(n, langue):
    n = int(n or 0)
    return f"{n:,}".replace(",", " ") if langue == "fr" else f"{n:,}"


def note(x, langue):
    x = str(x).replace(",", ".")
    return x.replace(".", ",") if langue == "fr" else x


def plateforme(url, langue):
    """Ce vers quoi mène le lien Google ('votre page Facebook', 'une page Google Sites assez basique'...)."""
    h = urlparse(url).netloc.lower()
    fr = {"facebook": "votre page Facebook", "instagram": "votre Instagram", "sites.google": "une page Google Sites assez basique",
          "linktr": "une page Linktree", "business.site": "une page Google assez basique", "pagesjaunes": "votre fiche PagesJaunes"}
    en = {"facebook": "your Facebook page", "instagram": "your Instagram", "sites.google": "a pretty basic Google Sites page",
          "linktr": "a Linktree page", "business.site": "a pretty basic Google page", "yelp": "your Yelp page"}
    for cle, texte in (fr if langue == "fr" else en).items():
        if cle in h or cle in url:
            return texte
    return "une page de réseau social" if langue == "fr" else "a social media page"


def defaut_site(r, langue):
    """Site vieux : le défaut concret que le prospect peut constater lui-même."""
    p = r["preuve_situation"]
    hote = urlparse(r["site_actuel"]).netloc.lower().removeprefix("www.")
    if "pas adapté au mobile" in p:
        return ("Par contre votre site s'affiche en tout petit sur téléphone, il faut zoomer pour lire."
                if langue == "fr" else "Your website shows up tiny on a phone though, people have to zoom in to read it.")
    if "pas de HTTPS" in p:
        return ("Par contre quand on ouvre votre site, Chrome affiche \"Non sécurisé\" à côté de l'adresse."
                if langue == "fr" else "When I open your website though, Chrome shows \"Not secure\" next to the address.")
    gratuit = ".".join(hote.split(".")[-2:])
    return (f"Par contre votre site est sur une adresse {gratuit}, ça fait moins pro qu'une vraie adresse."
            if langue == "fr" else f"Your website is on a {gratuit} address though, which looks less pro than your own domain.")


def manque(r, langue):
    """La 2e phrase : ce qui manque, dit sans critiquer."""
    if r["situation"] == "SITE_OBSOLÈTE":
        return defaut_site(r, langue)
    if "site mort" in r["preuve_situation"]:
        return ("Par contre le lien vers votre site ne marche plus, les gens tombent sur une erreur."
                if langue == "fr" else "The website link on it is broken though, so people who click it hit an error.")
    if r["situation"] == "RÉSEAU_SOCIAL_SEUL":
        return (f"Par contre le lien mène seulement vers {plateforme(r['site_actuel'], 'fr')}."
                if langue == "fr" else f"The link only goes to {plateforme(r['site_actuel'], 'en')} though.")
    return ("Par contre il n'y a pas de site derrière."
            if langue == "fr" else "There's no website behind it though.")


def ecrire(r, version):
    """Renvoie (objet, corps) selon le modèle validé (playbook, Version A et B)."""
    fr = r["pays"] == "FR"
    langue = "fr" if fr else "en"
    nom = re.split(r"\s+[-|]\s+", r["entreprise"])[0].strip()
    pro = PROS[langue].get(r["métier"], PRO_DEFAUT[langue])
    if r["métier"] in HEBERGEMENT:
        contenu = "avec vos avis, vos photos et un bouton pour réserver en direct" if fr else "with your reviews, your photos and a book-direct button"
    else:
        contenu = "avec vos avis et un bouton pour appeler direct" if fr else "with your reviews and a call button"
    if fr:
        objet = f"site pour {nom}"
        debut = (f"Bonjour,\n\nJe fais des sites pour des {pro} à {r['ville']} et je suis tombé sur votre fiche Google. "
                 f"{nombre(r['nb_avis'], 'fr')} avis à {note(r['note_google'], 'fr')}, c'est solide.\n\n{manque(r, 'fr')} ")
        if r["situation"] == "SITE_OBSOLÈTE" and version == "A":
            milieu = f"Du coup je vous ai fait une démo rapide d'une version plus actuelle, {contenu} : <lien_démo>"
        else:
          milieu = (f"Du coup je vous ai fait une démo rapide, {contenu} : <lien_démo>\n\nC'est une première version, le vrai se fait avec vos photos."
                  if version == "A" else
                  f"Du coup je peux vous monter une démo{" d'une version plus actuelle" if r['situation'] == 'SITE_OBSOLÈTE' else ''} gratuitement, {contenu}, pour que vous voyiez ce que ça donne.")
        fin = "\n\nSi ça vous plaît on en parle, sinon vous ne me devez rien.\n\n" + \
              ("Vous en pensez quoi ?" if version == "A" else "Je vous la prépare ?") + "\n\nElias"
    else:
        objet = f"site for {nom}"
        debut = (f"Hi,\n\nI build websites for {pro} in {r['ville']} and came across your Google listing. "
                 f"{nombre(r['nb_avis'], 'en')} reviews at {note(r['note_google'], 'en')} is no small thing.\n\n{manque(r, 'en')} ")
        if r["situation"] == "SITE_OBSOLÈTE" and version == "A":
            milieu = f"So I put together a quick demo of a more up-to-date version, {contenu}: <demo_link>"
        else:
          milieu = (f"So I put together a quick demo for you, {contenu}: <demo_link>\n\nIt's a first draft, the real one gets your photos."
                  if version == "A" else
                  f"So I can put together a free demo{' of a more up-to-date version' if r['situation'] == 'SITE_OBSOLÈTE' else ''} for you, {contenu}, so you can see what it looks like.")
        fin = "\n\nIf you like it we can talk, if not you owe me nothing.\n\n" + \
              ("What do you think?" if version == "A" else "Want me to put it together?") + "\n\nElias"
    return objet, debut + milieu + fin


def main():
    ws, rows = read_pipeline()
    versions = [r["version_email"] for r in rows if r["version_email"] in ("A", "B")]
    nb_a, nb_b = versions.count("A"), versions.count("B")
    a_faire = [r for r in rows if r["statut"] == "QUALIFIÉ" and r["canal"] == "email" and r["email"] and not r["email_envoyé"]
               and (r["situation"] != "SITE_OBSOLÈTE" or MODELE_REFONTE_VALIDE)]
    print(f"{len(a_faire)} emails à écrire.")
    # Les meilleurs prospects (le plus d'avis, la meilleure note) ont une démo construite (version A), les autres B
    def score(r):
        try:
            return int(r["nb_avis"] or 0) * float(str(r["note_google"]).replace(",", "."))
        except ValueError:
            return 0
    a_faire.sort(key=score, reverse=True)
    places_demo = dict(DEMOS_PAR_JOUR)
    updates = []
    for r in a_faire:
        if VERSION_UNIQUE:
            version = VERSION_UNIQUE
        elif places_demo.get(r["pays"], 0) > 0:
            version = "A"
            places_demo[r["pays"]] -= 1
        else:
            version = "B"
        objet, corps = ecrire(r, version)
        mots = len(corps.replace("<lien_démo>", "").replace("<demo_link>", "").split())
        if mots > MAX_MOTS:
            print(f"  trop long ({mots} mots), à revoir : {r['entreprise']}")
            continue
        if version == "A":
            # La démo doit exister avant l'email : on la construit (zéro token)
            res = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_demo.py"), r["id"]], capture_output=True, text=True)
            if res.returncode != 0:
                print(f"  démo impossible pour {r['entreprise']} : {res.stderr.strip()[-200:]}, passage en B")
                version = "B"
                objet, corps = ecrire(r, "B")
        nb_a, nb_b = nb_a + (version == "A"), nb_b + (version == "B")
        updates += [(r["_row"], "version_email", version), (r["_row"], "email_envoyé", f"{objet} || {corps}"),
                    (r["_row"], "prochaine_action", "relire puis APPROUVÉ (Elias)")]
        print(f"  {version} {r['pays']} {r['entreprise'][:40]:40} {mots} mots")
    update_cells(ws, updates)
    if any(u[1] == "version_email" and u[2] == "A" for u in updates):
        print("Démos A construites : contrôler les planches photos (logs/planches/), puis publish_demos.py.")


def approbation_auto():
    """Pendant la période autorisée par Elias : approuve les emails qui passent tous les contrôles, rejette les autres."""
    import datetime
    from common import notifier
    from controles import controler
    if datetime.date.today().isoformat() > AUTO_APPROBATION_JUSQUAU:
        return
    ws, rows = read_pipeline()
    updates, ok, rej, revoir = [], 0, 0, 0
    for r in rows:
        if r["statut"] != "QUALIFIÉ" or not r["email_envoyé"]:
            continue
        pb = controler(r)
        if not pb:
            updates.append((r["_row"], "statut", "APPROUVÉ")); ok += 1
            print(f"  APPROUVÉ  {r['pays']} {r['entreprise'][:40]}")
        elif any(p.startswith("SITE") for p in pb):
            updates += [(r["_row"], "statut", "REJETÉ"), (r["_row"], "situation", "SITE_OK_REJETÉ"),
                        (r["_row"], "preuve_situation", "; ".join(pb)), (r["_row"], "email_envoyé", "")]; rej += 1
            print(f"  REJETÉ    {r['pays']} {r['entreprise'][:40]} : {'; '.join(pb)}")
        elif not r["prochaine_action"].startswith("à revoir"):
            updates.append((r["_row"], "prochaine_action", "à revoir (Claude) : " + "; ".join(pb))); revoir += 1
            print(f"  À REVOIR  {r['pays']} {r['entreprise'][:40]} : {'; '.join(pb)}")
    update_cells(ws, updates)
    print(f"Approbation automatique : {ok} approuvés, {rej} rejetés, {revoir} à revoir.")
    if ok or rej or revoir:
        notifier("Lot approuvé automatiquement", f"{ok} emails ajoutés à la file, {rej} écartés (ont déjà un site), {revoir} à revoir.")


if __name__ == "__main__":
    # L'approbation se fait à part, APRÈS publish_demos (sinon les liens de démo ne sont pas encore dans la Sheet)
    if "--approuver" in sys.argv:
        approbation_auto()
    else:
        main()
