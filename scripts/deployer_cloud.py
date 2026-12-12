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


def envoyer_code():
    """Dépôt public : on publie l'état actuel des fichiers par-dessus la version en ligne, sans l'historique local
    (qui contient d'anciennes notes de prospects). Le dossier etat/ (mémoire écrite par le cloud) est conservé."""
    import shutil
    import tempfile
    jeton = base64.b64encode(f"x-access-token:{env('GITHUB_TOKEN_OUTREACH')}".encode()).decode()
    auth = ["-c", f"http.extraHeader=Authorization: Basic {jeton}"]
    url = f"https://github.com/{DEPOT}.git"
    with tempfile.TemporaryDirectory() as tmp:
        dep = Path(tmp) / "depot"
        subprocess.run(["git", *auth, "clone", "-q", url, str(dep)], check=True)
        for f in dep.iterdir():  # on vide tout sauf .git et etat/
            if f.name not in (".git", "etat"):
                shutil.rmtree(f) if f.is_dir() else f.unlink()
        fichiers = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True, check=True).stdout.split("\n")
        for nom in filter(None, fichiers):
            if nom.startswith("etat/") and (dep / nom).exists():
                continue  # la mémoire écrite par le cloud prime sur celle du Mac
            cible = dep / nom
            cible.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / nom, cible)
        subprocess.run(["git", "-C", str(dep), "add", "-A"], check=True)
        if subprocess.run(["git", "-C", str(dep), "diff", "--cached", "--quiet"]).returncode:
            subprocess.run(["git", "-C", str(dep), "-c", "user.name=MotionFrame", "-c", "user.email=bot@motionframe.invalid",
                            "commit", "-qm", "Mise à jour des scripts"], check=True)
            subprocess.run(["git", "-C", str(dep), *auth, "push", "-q", url, "HEAD:main"], check=True)


def main():
    if not env("GITHUB_TOKEN_OUTREACH"):
        raise SystemExit("GITHUB_TOKEN_OUTREACH manque : le ranger avec set_secret.py.")
    api("GET", "")  # le dépôt existe et la clé y a accès
    envoyer_code()
    print("Code envoyé sur GitHub.")

    cle = api("GET", "/actions/secrets/public-key")
    boite = public.SealedBox(public.PublicKey(cle["key"].encode(), encoding.Base64Encoder()))
    chiffre = base64.b64encode(boite.encrypt(archive_secrets().encode())).decode()
    api("PUT", "/actions/secrets/MOTIONFRAME_SECRETS", json={"encrypted_value": chiffre, "key_id": cle["key_id"]})
    print("Secrets rangés (chiffrés) dans GitHub.")


if __name__ == "__main__":
    main()
