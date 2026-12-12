"""Range une clé copiée dans le presse-papiers dans ~/.motionframe/.env, sans l'afficher ni passer par le chat.

Usage : copier la clé (⌘C), puis  .venv/bin/python scripts/set_secret.py SERPER_API_KEY
"""
import subprocess
import sys

from common import set_env

nom = sys.argv[1]
cle = subprocess.run(["pbpaste"], capture_output=True, text=True).stdout.strip()
if not cle or " " in cle or "\n" in cle:
    sys.exit("Le presse-papiers ne contient pas une clé valable : copie d'abord la clé (⌘C).")
set_env(nom, cle)
print(f"{nom} enregistrée ({len(cle)} caractères, se termine par ...{cle[-4:]}).")
