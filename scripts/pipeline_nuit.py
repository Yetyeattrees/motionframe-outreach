"""Chaîne de prospection complète, lancée chaque nuit sur le Mac (zéro token).

Enchaîne : find_leads (nouveaux prospects) -> check_sites (sans site seulement) -> find_emails (email publié)
-> write_emails (modèle validé, démo pour la version A) -> publish_demos (mise en ligne).
Les emails écrits restent QUALIFIÉ : Elias (ou Claude avec son accord) contrôle les photos et approuve le lot.
Usage : .venv/bin/python scripts/pipeline_nuit.py [--recherches 30]
"""
import argparse
import subprocess
import time
import sys
from pathlib import Path

from common import notifier, read_pipeline

ICI = Path(__file__).resolve().parent


def lancer(script, *args):
    """Lance un script de la chaîne et affiche ses dernières lignes. Continue même en cas d'erreur."""
    print(f"\n=== {script} {' '.join(args)}")
    for essai in (1, 2):
        res = subprocess.run([sys.executable, str(ICI / script), *args], capture_output=True, text=True, cwd=ICI)
        sortie = (res.stdout + res.stderr).strip()
        (ICI.parent / "logs" / "dernier_plantage.log").write_text(sortie, encoding="utf-8") if res.returncode else None
        print("\n".join(sortie.splitlines()[-6:]))
        if res.returncode == 0:
            return True
        if essai == 1:
            print("  plantage, nouvelle tentative dans 60 s (log complet : logs/dernier_plantage.log)")
            time.sleep(60)
    return False


MARQUE = ICI.parent / "logs" / "chaine_reussie.txt"   # date de la dernière chaîne complète


def attendre_reseau(minutes=15):
    """Au réveil du Mac, le Wi-Fi met parfois du temps à revenir : on attend qu'internet réponde."""
    import socket
    for _ in range(minutes * 4):
        try:
            socket.create_connection(("sheets.googleapis.com", 443), timeout=5).close()
            return True
        except OSError:
            time.sleep(15)
    return False


def main():
    import datetime
    p = argparse.ArgumentParser()
    p.add_argument("--si-besoin", action="store_true", help="ne tourne que si la chaîne n'a pas réussi dans les 20 dernières heures")
    p.add_argument("--recherches", default="60", help="recherches Google Places (le gratuit couvre environ 1 000 par mois)")
    a = p.parse_args()
    if a.si_besoin and MARQUE.exists():
        derniere = datetime.datetime.fromisoformat(MARQUE.read_text().strip())
        if datetime.datetime.now() - derniere < datetime.timedelta(hours=20):
            return
    if not attendre_reseau():
        print("Pas de réseau, la chaîne sera retentée au prochain réveil.")
        return
    print(f"Chaîne lancée le {datetime.datetime.now():%d/%m %H:%M}")
    lancer("find_leads.py", "--max", a.recherches)
    ok = lancer("check_sites.py")
    lancer("check_sites.py")  # 2e passage : les sites qui n'avaient pas répondu
    ok = lancer("find_emails.py", "--max", "300") and ok
    ok = lancer("write_emails.py") and ok
    ok = lancer("publish_demos.py") and ok
    ok = lancer("write_emails.py", "--approuver") and ok   # contrôles puis approbation automatique si autorisée
    _, rows = read_pipeline()
    prets = sum(1 for r in rows if r["statut"] == "QUALIFIÉ" and r["email_envoyé"])
    file = sum(1 for r in rows if r["statut"] == "APPROUVÉ")
    print(f"\nBilan : {prets} emails prêts à approuver, {file} déjà en file d'envoi.")
    if ok:
        MARQUE.write_text(datetime.datetime.now().isoformat(timespec="seconds"))
    if prets:
        notifier("Nouveau lot prêt", f"{prets} emails à approuver ({file} en file). Dis 'approuve le lot' à Claude.")


if __name__ == "__main__":
    main()
