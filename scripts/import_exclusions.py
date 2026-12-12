"""Remplit la feuille Exclusions : suppression.txt de l'ancien projet, liste de départ, rebonds Gmail.

Usage : .venv/bin/python scripts/import_exclusions.py
Le script ne lit Gmail qu'en lecture seule et n'ajoute jamais deux fois la même valeur.
"""
import datetime
from pathlib import Path

from googleapiclient.discovery import build

from common import EXCLUSIONS_TAB, SECRETS_DIR, google_credentials, open_sheet

OLD_SUPPRESSION = Path(__file__).resolve().parents[2] / "motionframe-prospector" / "suppression.txt"
SEED_FILE = SECRETS_DIR / "exclusions_seed.txt"  # liste de départ, hors du dépôt
GMAIL_READONLY = ["https://www.googleapis.com/auth/gmail.readonly"]
BOUNCE_QUERY = "from:(mailer-daemon OR postmaster)"


def read_lines(path):
    """Lignes utiles d'un fichier texte (sans commentaires ni lignes vides)."""
    if not path.exists():
        return []
    return [l.strip() for l in path.read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.strip().startswith("#")]


def gmail_bounces():
    """Adresses en échec trouvées dans les avis de non-distribution de la boîte Gmail."""
    gmail = build("gmail", "v1", credentials=google_credentials(GMAIL_READONLY, "token_gmail_elias.json"))
    found = set()
    page = None
    while True:
        res = gmail.users().messages().list(userId="me", q=BOUNCE_QUERY, pageToken=page).execute()
        for m in res.get("messages", []):
            msg = gmail.users().messages().get(userId="me", id=m["id"], format="metadata",
                                               metadataHeaders=["X-Failed-Recipients"]).execute()
            for h in msg["payload"].get("headers", []):
                if h["name"].lower() == "x-failed-recipients":
                    found.update(a.strip().lower() for a in h["value"].split(","))
            if not any(h["name"].lower() == "x-failed-recipients" for h in msg["payload"].get("headers", [])):
                # Certains serveurs (ex. optonline) n'ont pas cet en-tête : on cherche dans le texte
                full = gmail.users().messages().get(userId="me", id=m["id"], format="full").execute()
                found.update(addresses_in_body(full))
        page = res.get("nextPageToken")
        if not page:
            return found


def addresses_in_body(msg):
    """Cherche les adresses email dans le texte d'un avis de rebond (hors nos propres adresses)."""
    import base64
    import re
    text = ""
    stack = [msg["payload"]]
    while stack:
        part = stack.pop()
        stack.extend(part.get("parts", []))
        data = part.get("body", {}).get("data")
        if data and part.get("mimeType", "").startswith("text/"):
            text += base64.urlsafe_b64decode(data).decode("utf-8", "ignore")
    emails = {e.lower() for e in re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)}
    ignore = ("motionframeagency.com", "googlemail.com", "google.com", "optonline.net")
    return {e for e in emails if not e.endswith(ignore) and not e.startswith(("postmaster", "mailer-daemon"))}


def main():
    today = datetime.date.today().isoformat()
    rows = []
    for line in read_lines(OLD_SUPPRESSION):
        rows.append([line.lower(), "email" if "@" in line else "domaine", "suppression.txt", today, "ancien projet"])
    for line in read_lines(SEED_FILE):
        value, _, reason = line.partition(";")
        rows.append([value.strip().lower(), "email", reason.strip(), today, "vault"])
    for email in sorted(gmail_bounces()):
        rows.append([email, "email", "REBOND", today, "Gmail octobre 2026"])

    sheet = open_sheet().worksheet(EXCLUSIONS_TAB)
    existing = {v.lower() for v in sheet.col_values(1)[1:]}
    new_rows, seen = [], set(existing)
    for r in rows:
        if r[0] not in seen:
            new_rows.append(r)
            seen.add(r[0])
    if new_rows:
        sheet.append_rows(new_rows, value_input_option="RAW")
    print(f"{len(new_rows)} exclusions ajoutées, {len(seen)} au total.")
    for source in ("ancien projet", "vault", "Gmail octobre 2026"):
        print(f"  {source} : {sum(1 for r in new_rows if r[4] == source)}")


if __name__ == "__main__":
    main()
