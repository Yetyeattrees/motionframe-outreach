"""Outils de l'agent "réponses" : lister les réponses à traiter, et créer un brouillon de réponse dans Gmail.

Le brouillon apparaît dans le fil du prospect, dans Gmail (dossier Brouillons). Rien n'est envoyé : Elias relit et envoie.
Usage : .venv/bin/python scripts/replies.py --a-traiter
        .venv/bin/python scripts/replies.py --brouillon <place_id> <fichier_texte>
"""
import argparse
import base64
import re
from email.message import EmailMessage
from pathlib import Path

from googleapiclient.discovery import build

from common import GMAIL_SCOPES, google_credentials, read_pipeline
from config import EXPEDITEUR
from sync_replies import entete, texte

# Jeton séparé (droit de créer des brouillons) pour ne pas toucher à celui de l'envoi automatique
SCOPES_BROUILLONS = GMAIL_SCOPES + ["https://www.googleapis.com/auth/gmail.compose"]


def gmail():
    return build("gmail", "v1", credentials=google_credentials(SCOPES_BROUILLONS, "token_gmail_brouillons.json"))


def fil_id(r):
    m = re.search(r"gmail_fil=(\S+)", r["notes"])
    return m.group(1) if m else ""


def a_traiter():
    """Affiche chaque réponse à traiter avec tout le contexte utile."""
    _, rows = read_pipeline()
    g = gmail()
    lot = [r for r in rows if r["statut"] == "RÉPONDU" and fil_id(r)]
    if not lot:
        print("Aucune réponse à traiter.")
        return
    for r in lot:
        fil = g.users().threads().get(userId="me", id=fil_id(r), format="full").execute()
        print("=" * 70)
        print(f"id={r['id']} | {r['entreprise']} | {r['métier']} | {r['ville']} ({r['pays']}) | version {r['version_email']}")
        print(f"démo : {r['lien_démo'] or 'aucune'} | téléphone : {r['téléphone']} | {r['nb_avis']} avis {r['note_google']}/5")
        for msg in fil["messages"]:
            print(f"--- {entete(msg, 'from')} ({entete(msg, 'date')})")
            print(texte(msg)[:1500])
    print("=" * 70)


def brouillon(place_id, fichier):
    """Crée un brouillon de réponse dans le fil du prospect (jamais envoyé automatiquement)."""
    _, rows = read_pipeline()
    r = next(r for r in rows if r["id"] == place_id)
    g = gmail()
    fil = g.users().threads().get(userId="me", id=fil_id(r), format="metadata",
                                  metadataHeaders=["Message-ID", "Subject", "From"]).execute()
    dernier = fil["messages"][-1]
    m = EmailMessage()
    m["From"], m["To"] = EXPEDITEUR, r["email"]
    sujet = entete(dernier, "subject")
    m["Subject"] = sujet if sujet.lower().startswith("re:") else "Re: " + sujet
    m["In-Reply-To"] = m["References"] = entete(dernier, "message-id")
    m.set_content(Path(fichier).read_text(encoding="utf-8").strip() + "\n")
    raw = base64.urlsafe_b64encode(m.as_bytes()).decode()
    g.users().drafts().create(userId="me", body={"message": {"raw": raw, "threadId": fil["id"]}}).execute()
    print(f"Brouillon créé pour {r['entreprise']} (Gmail, dossier Brouillons).")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--a-traiter", action="store_true")
    p.add_argument("--brouillon", nargs=2, metavar=("PLACE_ID", "FICHIER"))
    a = p.parse_args()
    if a.brouillon:
        brouillon(*a.brouillon)
    else:
        a_traiter()
