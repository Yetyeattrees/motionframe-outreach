"""Met le projet sur GitHub (dépôt privé) et range les secrets pour GitHub Actions. À lancer après chaque changement de clé.

Prérequis : dépôt privé Yetyeattrees/motionframe-outreach créé par Elias, et sa clé GitHub dédiée rangée avec
set_secret.py sous le nom GITHUB_TOKEN_OUTREACH. Les secrets sont chiffrés sur le Mac avant l'envoi : GitHub ne les
affiche jamais, même à Elias. Le jeton passe par un en-tête, jamais écrit sur le disque.
Usage : .venv/bin/python scripts/deployer_cloud.py
"""
import base64
import io
import subprocess
import tarfile
from pathlib import Path

import requests
from nacl import encoding, public

from common import SECRETS_DIR, env

DEPOT = "Yetyeattrees/motionframe-outreach"
ROOT = Path(__file__).resolve().parents[1]


def api(methode, chemin, **kw):
    h = {"Authorization": f"Bearer {env('GITHUB_TOKEN_OUTREACH')}", "Accept": "application/vnd.github+json"}
    r = requests.request(methode, f"https://api.github.com/repos/{DEPOT}{chemin}", headers=h, timeout=30, **kw)
    if r.status_code >= 400:
        raise SystemExit(f"GitHub refuse ({r.status_code}) sur {chemin} : {r.json().get('message')}")
    return r.json() if r.text else {}


def archive_secrets():
    """~/.motionframe en tar.gz encodé en base64 (sans la graine d'exclusions, déjà dans la Sheet)."""
    tampon = io.BytesIO()
    with tarfile.open(fileobj=tampon, mode="w:gz") as tar:
        for f in sorted(SECRETS_DIR.iterdir()):
            if f.is_file() and f.name != "exclusions_seed.txt":
                tar.add(f, arcname=f.name)
    return base64.b64encode(tampon.getvalue()).decode()


def main():
    if not env("GITHUB_TOKEN_OUTREACH"):
        raise SystemExit("GITHUB_TOKEN_OUTREACH manque : le ranger avec set_secret.py.")
    api("GET", "")  # le dépôt existe et la clé y a accès
    jeton = base64.b64encode(f"x-access-token:{env('GITHUB_TOKEN_OUTREACH')}".encode()).decode()
    subprocess.run(["git", "-C", str(ROOT), "-c", f"http.extraHeader=Authorization: Basic {jeton}", "push", "-q",
                    f"https://github.com/{DEPOT}.git", "HEAD:main"], check=True)
    print("Code envoyé sur GitHub.")

    cle = api("GET", "/actions/secrets/public-key")
    boite = public.SealedBox(public.PublicKey(cle["key"].encode(), encoding.Base64Encoder()))
    chiffre = base64.b64encode(boite.encrypt(archive_secrets().encode())).decode()
    api("PUT", "/actions/secrets/MOTIONFRAME_SECRETS", json={"encrypted_value": chiffre, "key_id": cle["key_id"]})
    print("Secrets rangés (chiffrés) dans GitHub.")


if __name__ == "__main__":
    main()
