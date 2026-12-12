"""Envoie UN email par lancement (premier contact ou relance J+4), en respectant toutes les règles d'envoi.

Lancé toutes les 20 minutes par un cron. Il n'envoie que les lignes APPROUVÉ (validées par Elias), vérifie les
Exclusions juste avant, respecte la chauffe, les jours et heures de bureau du prospect, et s'arrête seul si
les rebonds dépassent 3 % sur 7 jours. Tant que GO_ENVOI=oui n'est pas dans ~/.motionframe/.env, rien ne part.

Usage : .venv/bin/python scripts/send.py              (simulation si GO_ENVOI absent)
        .venv/bin/python scripts/send.py --test <adresse>   (un exemple envoyé à Elias uniquement)
"""
import argparse
import base64
import datetime as dt
import re
import sys
from email.message import EmailMessage
from zoneinfo import ZoneInfo

from googleapiclient.discovery import build

from common import GMAIL_SCOPES, env, google_credentials, notifier, open_sheet, read_exclusions, read_pipeline, update_cells
from config import (ADRESSE_POSTALE, CHAUFFE_DEBUT, CHAUFFE_DEPART, CHAUFFE_MAX, CHAUFFE_PAS, JOURS_PAR_PALIER, CRENEAU_PAR_PAYS, PART_SITE_VIEUX, RATTRAPAGE, JOURS_EXCEPTIONNELS, EXPEDITEUR, FUSEAU_PAR_PAYS, FUSEAUX,
                    HEURES_ENVOI, JOURS_AVANT_RELANCE, JOURS_ENVOI, MINUTES_ENTRE_ENVOIS, PAYS_EMAIL, SEUIL_REBONDS)


ADRESSE_STOP = "elias@studio.motionframeagency.com"

# Signature légale, jamais réécrite par Claude (voir playbook, Signatures)
SIGNATURES = {
    "fr": "Elias Dellai\nMotionFrame\n{adresse}\nJ'ai trouvé votre adresse sur {source}. Pour ne plus recevoir de message, répondez STOP.",
    "en": "Elias Dellai\nMotionFrame\n{adresse}\nThis is a commercial message. I found your email on {source}. Reply STOP and I will not contact you again.",
}
# Relances (playbook, Relance) : 2 lignes, même fil
RELANCES = {
    ("fr", "A"): "Je me doute que vous êtes sur les chantiers, je remets le lien au cas où : {lien}. Un oui ou un non me va très bien.",
    ("fr", "B"): "Je me doute que vous êtes sur les chantiers. Je peux toujours vous préparer la démo, ça vous dit ?",
    ("en", "A"): "Figured you're busy on jobs, here's the link again: {lien}. A yes or no is totally fine.",
    ("en", "B"): "Figured you're busy on jobs. Happy to still put that demo together, want me to?",
}


def maintenant():
    return dt.datetime.now(dt.timezone.utc)


def lire_date(texte):
    """Lit une date ISO de la Sheet (ou None)."""
    try:
        d = dt.datetime.fromisoformat(texte)
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def langue(row):
    return "fr" if row["pays"] == "FR" else "en"


def heure_ok(row):
    """Vrai si on est un jour d'envoi, en heures de bureau, chez le prospect."""
    tz = ZoneInfo(FUSEAUX.get(row["ville"], FUSEAU_PAR_PAYS.get(row["pays"], "Europe/Paris")))
    local = maintenant().astimezone(tz)
    jour_ok = local.weekday() in JOURS_ENVOI or \
        CRENEAU_PAR_PAYS.get(row["pays"], "jour") in JOURS_EXCEPTIONNELS.get(local.date().isoformat(), [])
    return jour_ok and HEURES_ENVOI[0] <= local.hour < HEURES_ENVOI[1]


def plafond_du_jour(rows):
    """Chauffe : 5 par jour avant CHAUFFE_DEPART, puis 10, +5 tous les JOURS_PAR_PALIER jours d'envoi, 30 maximum."""
    aujourdhui = maintenant().date()
    depart = dt.date.fromisoformat(CHAUFFE_DEPART)
    if aujourdhui < depart:
        return 30
    # Jours d'envoi (lundi à jeudi) écoulés depuis le départ, aujourd'hui non compris
    jours = sum(1 for i in range((aujourdhui - depart).days)
                if (depart + dt.timedelta(days=i)).weekday() in JOURS_ENVOI)
    bonus = RATTRAPAGE.get(aujourdhui.isoformat(), (0, 0))[0]
    return min(CHAUFFE_DEBUT + (jours // JOURS_PAR_PALIER) * CHAUFFE_PAS, CHAUFFE_MAX) + bonus


def envois_aujourdhui(rows):
    """Nombre d'emails (premiers contacts et relances) partis depuis minuit UTC."""
    debut = maintenant().replace(hour=0, minute=0, second=0, microsecond=0)
    n = 0
    for r in rows:
        for col in ("date_envoi", "date_relance"):
            d = lire_date(r[col])
            if d and d >= debut:
                n += 1
    return n


def fuseau(row):
    return ZoneInfo(FUSEAUX.get(row["ville"], FUSEAU_PAR_PAYS.get(row["pays"], "Europe/Paris")))


def creneau(row):
    return CRENEAU_PAR_PAYS.get(row["pays"], "jour")


def envois_du_creneau(rows, nom):
    """Envois (premiers contacts et relances) du créneau partis aujourd'hui, jour local de chaque prospect."""
    n = 0
    for r in rows:
        if creneau(r) != nom:
            continue
        tz = fuseau(r)
        for col in ("date_envoi", "date_relance"):
            d = lire_date(r[col])
            if d and d.astimezone(tz).date() == maintenant().astimezone(tz).date():
                n += 1
    return n


def quota_du_creneau(rows, nom, plafond):
    """Moitié du plafond par créneau. Si l'autre créneau n'a plus rien en file, ses places restantes reviennent à celui-ci."""
    autre = "nuit" if nom == "jour" else "jour"
    part = plafond - plafond // 2 if nom == "jour" else plafond // 2
    stock_autre = any(r["statut"] == "APPROUVÉ" and creneau(r) == autre for r in rows)
    if not stock_autre:
        part = plafond - envois_du_creneau(rows, autre)
    return part


def dernier_envoi(rows):
    dates = [lire_date(r[c]) for r in rows for c in ("date_envoi", "date_relance") if r[c]]
    dates = [d for d in dates if d]
    return max(dates) if dates else None


def trop_de_rebonds(rows):
    """Arrêt de sécurité : plus de 3 % de rebonds sur les envois des 7 derniers jours (dès 2 rebonds)."""
    limite = maintenant() - dt.timedelta(days=7)
    recents = [r for r in rows if (lire_date(r["date_envoi"]) or limite - dt.timedelta(1)) >= limite]
    rebonds = sum(1 for r in recents if r["statut"] == "REBOND")
    return rebonds >= 2 and rebonds / max(len(recents), 1) > SEUIL_REBONDS, rebonds, len(recents)


def exclu(row, exclusions):
    """Vrai si l'email, son domaine ou le téléphone est dans la feuille Exclusions."""
    email = row["email"].strip().lower()
    tel = re.sub(r"\D", "", row["téléphone"])
    return (email in exclusions or email.split("@")[-1] in exclusions
            or any(tel and re.sub(r"\D", "", e) == tel for e in exclusions if re.sub(r"\D", "", e)))


def source_email(row):
    """Domaine de la page où l'email a été trouvé (pour la ligne légale)."""
    m = re.search(r"email trouvé sur (\S+)", row["notes"])
    if not m:
        return None
    return re.sub(r"^https?://(www\.)?", "", m.group(1)).split("/")[0]


def composer(row):
    """Objet et corps du premier email, à partir de email_envoyé (format "objet || corps") et du lien de démo."""
    objet, _, corps = row["email_envoyé"].partition("||")
    objet, corps = objet.strip(), corps.strip()
    if not objet or not corps:
        return None, "email_envoyé vide ou mal formé (attendu : objet || corps)"
    if row["version_email"] == "A":
        if not row["lien_démo"]:
            return None, "version A sans lien_démo"
        corps = corps.replace("<lien_démo>", row["lien_démo"]).replace("<demo_link>", row["lien_démo"])
    if "<" in corps and ">" in corps:
        return None, "un repère <...> n'a pas été remplacé"
    source = source_email(row)
    if not source:
        return None, "source de l'email inconnue (notes : 'email trouvé sur <url>')"
    sig = SIGNATURES[langue(row)].format(adresse=ADRESSE_POSTALE[langue(row)], source=source)
    return (objet, f"{corps}\n\n--\n{sig}\n"), ""


def message(destinataire, objet, corps, fil=None):
    """Construit l'email texte brut, avec l'en-tête de désinscription en un clic."""
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = EXPEDITEUR, destinataire, objet
    m["List-Unsubscribe"] = f"<mailto:{ADRESSE_STOP}?subject=STOP>"
    if fil:
        m["In-Reply-To"] = m["References"] = fil["message_id"]
    m.set_content(corps)
    corps_api = {"raw": base64.urlsafe_b64encode(m.as_bytes()).decode()}
    if fil:
        corps_api["threadId"] = fil["thread_id"]
    return corps_api


def gmail():
    return build("gmail", "v1", credentials=google_credentials(GMAIL_SCOPES, "token_gmail.json"))


def fil_de(row):
    """Retrouve l'identifiant du fil Gmail noté dans notes lors du premier envoi."""
    t = re.search(r"gmail_fil=(\S+)", row["notes"])
    m = re.search(r"gmail_msg=(\S+)", row["notes"])
    return {"thread_id": t.group(1), "message_id": m.group(1)} if t and m else None


def lien_en_ligne(url):
    """Vrai si la démo répond (on n'envoie jamais un lien cassé)."""
    import requests
    try:
        return requests.get(url, timeout=15).status_code == 200
    except requests.RequestException:
        return False


def deja_envoye(email, fil=None):
    """Vérifie dans Gmail (boîte d'envoi) ce qui est déjà parti, pour ne jamais envoyer deux fois.

    Avec fil : nombre de nos messages dans ce fil. Sans fil : nombre de messages déjà envoyés à cette adresse.
    Sert quand le réseau coupe entre l'envoi Gmail et l'écriture dans la Sheet.
    """
    g = gmail()
    if fil:
        t = g.users().threads().get(userId="me", id=fil["thread_id"], format="metadata", metadataHeaders=["From"]).execute()
        return sum(1 for m in t["messages"] if "SENT" in m.get("labelIds", []))
    res = g.users().messages().list(userId="me", q=f"in:sent to:{email}", maxResults=5).execute()
    return len(res.get("messages", []))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", metavar="ADRESSE", help="envoie un exemple à cette adresse (Elias uniquement)")
    args = parser.parse_args()

    sh = open_sheet()
    ws, rows = read_pipeline(sh)

    if args.test:
        exemple = next((r for r in rows if r["email_envoyé"]), None)
        objet, corps = ("Test MotionFrame", "Ceci est un test d'envoi depuis studio.motionframeagency.com.")
        if exemple:
            compose, _ = composer(exemple)
            if compose:
                objet, corps = compose
        envoi = gmail().users().messages().send(userId="me", body=message(args.test, "[TEST] " + objet, corps)).execute()
        print(f"Test envoyé à {args.test} (id {envoi['id']}).")
        return

    reel = env("GO_ENVOI").lower() == "oui"
    if not reel:
        print("SIMULATION : GO_ENVOI=oui absent de ~/.motionframe/.env, rien ne part.")

    stop, rebonds, recents = trop_de_rebonds(rows)
    if stop:
        notifier("Envois arrêtés", f"{rebonds} rebonds sur {recents} envois en 7 jours. Ouvre Claude Code pour vérifier.", urgent=True)
        sys.exit(f"ARRÊT : {rebonds} rebonds sur {recents} envois en 7 jours (plus de 3 %). Vérifier la liste.")
    plafond = plafond_du_jour(rows)
    quotas = {c: quota_du_creneau(rows, c, plafond) for c in ("jour", "nuit")}
    deja = {c: envois_du_creneau(rows, c) for c in ("jour", "nuit")}
    ouverts = {c for c in quotas if deja[c] < quotas[c]}
    if not ouverts:
        print(f"Plafond du jour atteint (jour {deja['jour']}/{quotas['jour']}, nuit {deja['nuit']}/{quotas['nuit']}).")
        return
    dernier = dernier_envoi(rows)
    import random
    # Écart tiré au hasard, mais toujours le même pour un envoi donné (tous les passages sont d'accord)
    ecart = random.Random(dernier.isoformat() if dernier else "").uniform(*MINUTES_ENTRE_ENVOIS)
    if dernier and maintenant() - dernier < dt.timedelta(minutes=ecart):
        print(f"Moins de {ecart:.0f} minutes depuis le dernier envoi : on attend.")
        return

    exclusions = read_exclusions(sh)

    # 1. Relances dues en priorité (une seule, à J+4, si pas de réponse)
    for r in rows:
        d = lire_date(r["date_envoi"])
        if r["statut"] == "ENVOYÉ" and d and maintenant() - d >= dt.timedelta(days=JOURS_AVANT_RELANCE) \
                and not r["date_relance"] and creneau(r) in ouverts and heure_ok(r) and not exclu(r, exclusions):
            fil = fil_de(r)
            if not fil:
                continue
            if deja_envoye(r["email"], fil) >= 2:
                # La relance est déjà partie (Sheet pas mise à jour à cause d'une coupure) : on corrige la Sheet seulement
                print(f"Relance déjà dans Gmail, Sheet corrigée : {r['entreprise']}")
                update_cells(ws, [(r["_row"], "statut", "RELANCÉ"), (r["_row"], "date_relance", maintenant().isoformat(timespec="seconds"))])
                continue
            texte = RELANCES[(langue(r), r["version_email"] or "B")].format(lien=r["lien_démo"])
            objet = "Re: " + r["email_envoyé"].partition("||")[0].strip()
            print(f"Relance : {r['entreprise']} ({r['email']})")
            if reel:
                gmail().users().messages().send(userId="me", body=message(r["email"], objet, texte, fil)).execute()
                update_cells(ws, [(r["_row"], "statut", "RELANCÉ"), (r["_row"], "date_relance", maintenant().isoformat(timespec="seconds"))])
            return

    # 2. Premier contact : les meilleurs prospects d'abord (le plus d'avis = entreprise active qui peut payer)
    def vieux_du_jour(c):
        return sum(1 for x in rows if creneau(x) == c and x["situation"] == "SITE_OBSOLÈTE" and x["date_envoi"]
                   and lire_date(x["date_envoi"]).astimezone(fuseau(x)).date() == maintenant().astimezone(fuseau(x)).date())

    def stock_sans_site(c):
        return any(x["statut"] == "APPROUVÉ" and creneau(x) == c and x["situation"] != "SITE_OBSOLÈTE" for x in rows)

    for r in sorted(rows, key=lambda x: -int(x["nb_avis"] or 0)):
        if r["statut"] == "APPROUVÉ" and r["situation"] == "SITE_OBSOLÈTE" and stock_sans_site(creneau(r)) \
                and vieux_du_jour(creneau(r)) >= round(quotas[creneau(r)] * PART_SITE_VIEUX):
            continue  # part des "site vieux" atteinte pour aujourd'hui dans ce créneau
        if r["statut"] != "APPROUVÉ" or r["canal"] != "email" or not r["email"]:
            continue
        if r["pays"] not in PAYS_EMAIL:
            print(f"  ignoré, pays non autorisé : {r['entreprise']} ({r['pays']})")
            continue
        if r["pays"] == "UK" and not re.search(r"\b(ltd|limited)\b", r["entreprise"], re.I):
            print(f"  ignoré, UK hors limited company : {r['entreprise']}")
            continue
        if exclu(r, exclusions):
            print(f"  EXCLU, passé en STOP : {r['entreprise']}")
            update_cells(ws, [(r["_row"], "statut", "STOP")])
            continue
        if creneau(r) not in ouverts or not heure_ok(r):
            continue
        compose, erreur = composer(r)
        if not compose:
            print(f"  à corriger : {r['entreprise']} : {erreur}")
            continue
        objet, corps = compose
        if r["lien_démo"] and not lien_en_ligne(r["lien_démo"]):
            print(f"  démo hors ligne, envoi reporté : {r['entreprise']}")
            continue
        if reel and deja_envoye(r["email"]):
            print(f"  déjà écrit à {r['email']} (vu dans Gmail), passé en ENVOYÉ sans renvoyer : {r['entreprise']}")
            update_cells(ws, [(r["_row"], "statut", "ENVOYÉ"), (r["_row"], "date_envoi", maintenant().isoformat(timespec="seconds"))])
            continue
        print(f"Envoi : {r['entreprise']} ({r['email']}), version {r['version_email']}, {deja[creneau(r)] + 1}/{quotas[creneau(r)]} pour le créneau {creneau(r)}")
        if reel:
            envoi = gmail().users().messages().send(userId="me", body=message(r["email"], objet, corps)).execute()
            entete = gmail().users().messages().get(userId="me", id=envoi["id"], format="metadata",
                                                    metadataHeaders=["Message-ID"]).execute()
            msg_id = next((h["value"] for h in entete["payload"]["headers"] if h["name"].lower() == "message-id"), "")
            notes = f"{r['notes']} || gmail_fil={envoi['threadId']} gmail_msg={msg_id}".strip(" |")
            update_cells(ws, [(r["_row"], "statut", "ENVOYÉ"), (r["_row"], "date_envoi", maintenant().isoformat(timespec="seconds")),
                              (r["_row"], "notes", notes)])
        return
    print("Rien à envoyer maintenant (aucune ligne APPROUVÉ prête, ou hors heures de bureau des prospects).")


if __name__ == "__main__":
    main()
