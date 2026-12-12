"""Lit Gmail et met à jour la Sheet : réponses, demandes de STOP et rebonds. Lancé toutes les heures.

Automatique : RÉPONDU (quelqu'un a répondu), STOP (demande de ne plus être contacté, ajouté aux Exclusions),
REBOND (adresse invalide, ajoutée aux Exclusions). INTÉRESSÉ ou REFUS : décidé par Elias (ou par Claude une fois par jour).
Ne lit que les fils des emails envoyés par send.py. Zéro token.
Usage : .venv/bin/python scripts/sync_replies.py
"""
import base64
import datetime as dt
import re

from googleapiclient.discovery import build

from common import EXCLUSIONS_TAB, GMAIL_SCOPES, google_credentials, notifier, open_sheet, read_pipeline, update_cells

# Mots qui veulent dire "ne me contactez plus" (français et anglais)
STOP_RE = re.compile(r"\b(stop|unsubscribe|d[ée]sinscri|d[ée]sabonn|remove me|take me off|do not contact|don'?t contact|"
                     r"ne plus (me )?(contacter|écrire|envoyer)|plus de (mail|message))\b", re.I)


def texte(msg):
    """Texte brut d'un message Gmail, sans la partie citée (lignes commençant par >)."""
    morceaux, pile = [], [msg["payload"]]
    while pile:
        p = pile.pop()
        pile.extend(p.get("parts", []))
        if p.get("mimeType") == "text/plain" and p.get("body", {}).get("data"):
            morceaux.append(base64.urlsafe_b64decode(p["body"]["data"]).decode("utf-8", "ignore"))
    brut = "\n".join(morceaux) or msg.get("snippet", "")
    propre = []
    for ligne in brut.splitlines():
        if ligne.startswith(">") or re.match(r"^(Le .* a écrit|On .* wrote)", ligne):
            break
        propre.append(ligne)
    return "\n".join(propre).strip()


def entete(msg, nom):
    return next((h["value"] for h in msg["payload"].get("headers", []) if h["name"].lower() == nom), "")


def main():
    sh = open_sheet()
    ws, rows = read_pipeline(sh)
    gmail = build("gmail", "v1", credentials=google_credentials(GMAIL_SCOPES, "token_gmail.json"))
    moi = gmail.users().getProfile(userId="me").execute()["emailAddress"].lower()
    excl_ws = sh.worksheet(EXCLUSIONS_TAB)
    deja_exclus = {v.lower() for v in excl_ws.col_values(1)[1:]}
    aujourdhui = dt.date.today().isoformat()
    updates, nouvelles_exclusions, bilan = [], [], {"RÉPONDU": 0, "STOP": 0, "REBOND": 0}

    suivis = [r for r in rows if r["statut"] in ("ENVOYÉ", "RELANCÉ") and "gmail_fil=" in r["notes"]]
    for r in suivis:
        fil_id = re.search(r"gmail_fil=(\S+)", r["notes"]).group(1)
        fil = gmail.users().threads().get(userId="me", id=fil_id, format="full").execute()
        for msg in fil["messages"][1:]:  # le 1er message est le nôtre
            expediteur = entete(msg, "from").lower()
            if "studio.motionframeagency.com" in expediteur or moi in expediteur:
                continue  # notre relance
            corps = texte(msg)
            rebond = "mailer-daemon" in expediteur or "postmaster" in expediteur
            if rebond:
                statut = "REBOND"
            elif STOP_RE.search(corps[:500]):
                statut = "STOP"
            else:
                statut = "RÉPONDU"
            updates += [(r["_row"], "statut", statut), (r["_row"], "dernière_réponse", corps[:300].replace("\n", " ")),
                        (r["_row"], "prochaine_action", "lire et répondre (Elias)" if statut == "RÉPONDU" else "")]
            if statut in ("STOP", "REBOND") and r["email"].lower() not in deja_exclus:
                nouvelles_exclusions.append([r["email"].lower(), "email", statut, aujourdhui, "sync_replies"])
                deja_exclus.add(r["email"].lower())
            bilan[statut] += 1
            print(f"  {statut:8} {r['entreprise']} ({r['pays']})")
            if statut == "RÉPONDU":
                notifier(f"Réponse de {r['entreprise']} ({r['pays']})", "Tape /reponses dans Claude Code pour préparer la réponse.", urgent=True)
            elif statut == "STOP":
                notifier(f"STOP : {r['entreprise']}", "Ajouté aux Exclusions, plus jamais contacté.")
            break

    # Rebonds arrivés hors du fil (certains serveurs répondent à part)
    envoyes = {r["email"].lower(): r for r in suivis}
    res = gmail.users().messages().list(userId="me", q="from:(mailer-daemon OR postmaster) newer_than:3d").execute()
    for m in res.get("messages", []):
        msg = gmail.users().messages().get(userId="me", id=m["id"], format="full").execute()
        cible = entete(msg, "x-failed-recipients").lower() or next((e for e in envoyes if e in texte(msg).lower()), "")
        r = envoyes.get(cible.strip())
        if r and r["statut"] != "REBOND":
            updates.append((r["_row"], "statut", "REBOND"))
            if cible not in deja_exclus:
                nouvelles_exclusions.append([cible, "email", "REBOND", aujourdhui, "sync_replies"])
                deja_exclus.add(cible)
            bilan["REBOND"] += 1

    update_cells(ws, updates)
    if nouvelles_exclusions:
        excl_ws.append_rows(nouvelles_exclusions, value_input_option="RAW")
    print("Bilan :", ", ".join(f"{k} {v}" for k, v in bilan.items()), f"(sur {len(suivis)} fils suivis)")


if __name__ == "__main__":
    main()
