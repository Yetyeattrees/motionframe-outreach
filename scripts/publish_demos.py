"""Met en ligne les démos : pousse demos/build vers le dépôt GitHub privé des démos, Cloudflare (Workers) publie tout seul.

Ensuite, écrit le lien de chaque nouvelle démo dans la colonne lien_démo de la Sheet.
Usage : .venv/bin/python scripts/publish_demos.py
Clés lues dans ~/.motionframe/.env : GITHUB_TOKEN, DEMOS_REPO (ex. https://github.com/<compte>/motionframe-demos.git),
DEMOS_URL (ex. https://motionframe-demos.pages.dev).
"""
import base64
import subprocess
from pathlib import Path

from common import env, read_pipeline, update_cells

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "demos" / "build"
A_PUBLIER = ROOT / "logs" / "demos_a_publier.txt"  # écrit par build_demo.py : place_id;slug

# Fichiers de base du site des démos : invisibles pour Google, page d'accueil vide
ROBOTS = "User-agent: *\nDisallow: /\n"
HEADERS = "/*\n  X-Robots-Tag: noindex, nofollow\n"
ACCUEIL = "<!DOCTYPE html><meta charset=utf-8><meta name=robots content=noindex><title>MotionFrame</title>"
# Configuration Cloudflare Workers : publier le dossier tel quel, sans code serveur
WRANGLER = """{
  "name": "motionframe-demos",
  "compatibility_date": "2025-11-01",
  "assets": { "directory": "./" }
}
"""
# Fichiers à ne pas mettre en ligne
ASSETSIGNORE = ".git\nwrangler.jsonc\n.assetsignore\n_donnees.json\n"


def git(*args):
    """Lance une commande git dans demos/build. Le jeton passe par un en-tête, jamais écrit sur le disque."""
    jeton = base64.b64encode(f"x-access-token:{env('GITHUB_TOKEN')}".encode()).decode()
    cmd = ["git", "-C", str(BUILD), "-c", f"http.extraHeader=Authorization: Basic {jeton}", *args]
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def main():
    for nom in ("GITHUB_TOKEN", "DEMOS_REPO", "DEMOS_URL"):
        if not env(nom):
            raise SystemExit(f"{nom} manque dans ~/.motionframe/.env (voir la Phase 4, mise en ligne).")

    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / "robots.txt").write_text(ROBOTS)
    (BUILD / "_headers").write_text(HEADERS)
    (BUILD / "index.html").write_text(ACCUEIL)
    (BUILD / "wrangler.jsonc").write_text(WRANGLER)
    (BUILD / ".assetsignore").write_text(ASSETSIGNORE)

    if not (BUILD / ".git").exists():
        git("init", "-b", "main")
        git("remote", "add", "origin", env("DEMOS_REPO"))
    git("add", "-A")
    if git("status", "--porcelain").strip():
        git("-c", "user.name=MotionFrame", "-c", "user.email=demos@motionframe.invalid", "commit", "-m", "Nouvelles démos")
    git("push", "-u", "origin", "main")
    print("Démos envoyées. Cloudflare les met en ligne en une minute environ.")

    # Écrit lien_démo dans la Sheet pour les démos construites depuis la dernière publication
    if A_PUBLIER.exists():
        ws, rows = read_pipeline()
        par_id = {r["id"]: r for r in rows}
        updates = []
        for ligne in A_PUBLIER.read_text(encoding="utf-8").splitlines():
            place_id, _, slug = ligne.partition(";")
            if place_id in par_id:
                lien = f"{env('DEMOS_URL').rstrip('/')}/{slug}/"
                updates.append((par_id[place_id]["_row"], "lien_démo", lien))
                print(f"  {par_id[place_id]['entreprise']} : {lien}")
        update_cells(ws, updates)
        A_PUBLIER.unlink()


if __name__ == "__main__":
    main()
