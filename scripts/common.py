"""Outils partagés par tous les scripts : lecture des secrets, connexion Google, ouverture de la Sheet.

Les secrets restent dans ~/.motionframe (hors du dépôt). Ce fichier ne contient aucune clé.
"""
import os
from pathlib import Path

from dotenv import dotenv_values
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

# Dossier des secrets, par chemin absolu
SECRETS_DIR = Path.home() / ".motionframe"
ENV_FILE = SECRETS_DIR / ".env"
# Réglages qui ne sont pas des secrets (GO_ENVOI, DEMOS_URL, NTFY_TOPIC...) : fichier séparé, jamais ouvert dans TextEdit
REGLAGES_FILE = SECRETS_DIR / "reglages.env"
REGLAGES = {"GO_ENVOI", "DEMOS_URL", "NTFY_TOPIC", "DEMOS_REPO", "SHEET_ID"}

# Autorisations demandées pour la Sheet : seulement les fichiers créés par nos scripts
SHEETS_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.file",
]

# Autorisations Gmail pour send.py et sync_replies.py : envoyer, et lire les réponses (jamais supprimer)
GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.readonly",
]

# Nom de la Sheet et de ses feuilles
SHEET_TITLE = "MotionFrame Pipeline"
PIPELINE_TAB = "Pipeline"
EXCLUSIONS_TAB = "Exclusions"

# Colonnes de la feuille Pipeline, dans l'ordre
PIPELINE_COLUMNS = [
    "id", "date_ajout", "pays", "ville", "entreprise", "métier", "téléphone", "email",
    "site_actuel", "situation", "preuve_situation", "note_google", "nb_avis", "signal_budget",
    "lien_maps", "canal", "version_email", "email_envoyé", "date_envoi", "date_relance",
    "lien_démo", "statut", "dernière_réponse", "prochaine_action", "notes",
]

# Valeurs autorisées (validation de données dans la Sheet)
STATUTS = [
    "À_VÉRIFIER", "QUALIFIÉ", "REJETÉ", "APPROUVÉ", "ENVOYÉ", "RELANCÉ", "RÉPONDU",
    "INTÉRESSÉ", "REFUS", "STOP", "REBOND", "CLIENT",
]
SITUATIONS = ["AUCUN_SITE", "RÉSEAU_SOCIAL_SEUL", "SITE_OBSOLÈTE", "SITE_OK_REJETÉ"]
CANAUX = ["email", "téléphone", "whatsapp"]

# Colonnes de la feuille Exclusions
EXCLUSIONS_COLUMNS = ["valeur", "type", "raison", "date", "source"]


def env(name, default=""):
    """Lit une valeur : d'abord les variables d'environnement (GitHub Actions), sinon ~/.motionframe/.env."""
    if os.environ.get(name):
        return os.environ[name]
    valeur = dotenv_values(REGLAGES_FILE).get(name) if REGLAGES_FILE.exists() else None
    return (valeur or dotenv_values(ENV_FILE).get(name) or default).strip()


def set_env(name, value):
    """Écrit ou remplace une ligne NOM=valeur dans ~/.motionframe/.env."""
    fichier = REGLAGES_FILE if name in REGLAGES else ENV_FILE
    lines = fichier.read_text(encoding="utf-8").splitlines() if fichier.exists() else []
    lines = [l for l in lines if not l.startswith(name + "=")]
    lines.append(f"{name}={value}")
    fichier.write_text("\n".join(lines) + "\n", encoding="utf-8")
    fichier.chmod(0o600)


def google_credentials(scopes, token_name):
    """Renvoie des identifiants Google valides.

    La première fois, ouvre le navigateur pour cliquer sur "Autoriser", puis garde
    le jeton dans ~/.motionframe/<token_name>. Les fois suivantes, réutilise ce jeton.
    """
    token_file = SECRETS_DIR / token_name
    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), scopes)
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())  # renouvelle le jeton sans rien demander
    else:
        if os.environ.get("CI"):
            # Sur GitHub Actions, personne ne peut cliquer "Autoriser" : on s'arrête et on prévient Elias
            notifier("Connexion Google expirée", f"Le jeton {token_name} doit être renouvelé sur le Mac (ouvre Claude Code).", urgent=True)
            raise SystemExit(f"Jeton Google {token_name} invalide : à renouveler sur le Mac.")
        flow = InstalledAppFlow.from_client_secrets_file(str(SECRETS_DIR / "client_secret.json"), scopes)
        creds = flow.run_local_server(port=0)  # ouvre le navigateur
    token_file.write_text(creds.to_json(), encoding="utf-8")
    token_file.chmod(0o600)  # lisible par toi seul
    return creds


def open_sheet():
    """Ouvre la Sheet MotionFrame Pipeline (son identifiant est SHEET_ID dans le .env)."""
    import gspread
    gc = gspread.authorize(google_credentials(SHEETS_SCOPES, "token_sheets.json"))
    return gc.open_by_key(env("SHEET_ID"))


def digits(phone):
    """Garde seulement les chiffres d'un numéro (pour comparer deux numéros)."""
    return "".join(c for c in str(phone or "") if c.isdigit())


def read_pipeline(sh=None):
    """Lit la feuille Pipeline. Renvoie (feuille, liste de dicts). Chaque dict a aussi "_row" (numéro de ligne)."""
    sh = sh or open_sheet()
    ws = sh.worksheet(PIPELINE_TAB)
    values = ws.get_all_values()
    rows = []
    for i, line in enumerate(values[1:], start=2):
        line = line + [""] * (len(PIPELINE_COLUMNS) - len(line))
        row = dict(zip(PIPELINE_COLUMNS, line))
        row["_row"] = i
        rows.append(row)
    return ws, rows


def read_exclusions(sh=None):
    """Toutes les valeurs de la feuille Exclusions (emails, domaines, numéros), en minuscules."""
    sh = sh or open_sheet()
    return {v.strip().lower() for v in sh.worksheet(EXCLUSIONS_TAB).col_values(1)[1:] if v.strip()}


def update_cells(ws, updates):
    """Écrit plusieurs cellules en un seul appel. updates = liste de (numéro de ligne, nom de colonne, valeur)."""
    import gspread.utils
    data = [{"range": gspread.utils.rowcol_to_a1(r, PIPELINE_COLUMNS.index(c) + 1), "values": [[v]]}
            for r, c, v in updates]
    if data:
        ws.batch_update(data, value_input_option="RAW")


def notifier(titre, message, urgent=False):
    """Notification sur le téléphone d'Elias via l'app gratuite ntfy (canal secret NTFY_TOPIC).

    On n'envoie que le strict nécessaire (nom de l'entreprise, type d'événement), jamais le contenu des emails.
    """
    import requests
    if not env("NTFY_TOPIC"):
        return
    try:
        requests.post(f"https://ntfy.sh/{env('NTFY_TOPIC')}", data=message.encode("utf-8"), timeout=10,
                      headers={"Title": titre.encode("utf-8"), "Priority": "high" if urgent else "default",
                               "Tags": "fire" if urgent else "envelope"})
    except requests.RequestException:
        pass  # une notification ratée ne doit jamais bloquer l'envoi ou la lecture
