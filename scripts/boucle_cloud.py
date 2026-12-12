"""Boucle d'envoi pour GitHub Actions : tourne près de 6 heures, lance send.py chaque minute et sync_replies tous les 15 min.

GitHub ne déclenche les tâches programmées que quelques fois par jour : une longue boucle garantit que les envois
partent à l'heure. send.py applique lui-même toutes les règles (plafond, heures de bureau, écart au hasard, anti-doublon).
Le dépôt étant public, le journal n'affiche aucun nom ni email de prospect : seulement des compteurs.
Usage : python scripts/boucle_cloud.py [--minutes 340]
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent


def lancer(script):
    res = subprocess.run([sys.executable, str(ICI / script)], capture_output=True, text=True, cwd=ICI)
    sortie = res.stdout + res.stderr
    lignes = sortie.splitlines()
    envois = sum(1 for l in lignes if l.startswith("Envoi :"))
    relances = sum(1 for l in lignes if l.startswith("Relance :"))
    bilan = next((l for l in lignes if l.startswith("Bilan :")), "")
    arret = next((l for l in lignes if l.startswith(("ARRÊT", "Jeton Google"))), "")
    erreur = next((l.split(":")[0] for l in reversed(lignes) if "Error" in l or "Exception" in l), "")
    return envois, relances, bilan, arret, erreur, res.returncode


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--minutes", type=int, default=340)
    fin = time.time() + p.parse_args().minutes * 60
    prochaine_lecture = 0
    total_envois = total_relances = 0
    while time.time() < fin:
        if time.time() >= prochaine_lecture:
            _, _, bilan, _, erreur, _ = lancer("sync_replies.py")
            print(f"{time.strftime('%H:%M')} réponses : {bilan.replace('Bilan : ', '') or erreur or 'ok'}", flush=True)
            prochaine_lecture = time.time() + 15 * 60
        envois, relances, _, arret, erreur, code = lancer("send.py")
        total_envois += envois
        total_relances += relances
        if envois or relances:
            print(f"{time.strftime('%H:%M')} {envois} envoi(s), {relances} relance(s)", flush=True)
        if arret:
            print(f"{time.strftime('%H:%M')} {arret[:120]}", flush=True)
            break
        if code and erreur:
            print(f"{time.strftime('%H:%M')} erreur passagère ({erreur}), on continue", flush=True)
        time.sleep(60)
    print(f"Fin de la boucle : {total_envois} envois, {total_relances} relances.")


if __name__ == "__main__":
    main()
