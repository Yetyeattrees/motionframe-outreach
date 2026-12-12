"""Choisit les meilleures photos Google d'un prospect et les prépare pour le web (WebP léger).

Chaque photo reçoit une note : netteté, résolution, exposition, et un bonus si l'artisan l'a publiée lui-même.
Les flyers, logos et captures d'écran (peu de couleurs, beaucoup d'aplats) sont écartés. Zéro token.
"""
import io

import requests
from PIL import Image, ImageFilter, ImageOps, ImageStat

from common import env

MIN_COTE = 700          # en dessous, la photo est floue sur un écran d'ordinateur
MIN_NETTETE = 60        # variance des contours : en dessous, photo floue ou bougée
LARGEUR_HEROS = 1400    # haut de page
LARGEUR_GALERIE = 900   # galerie
MAX_CANDIDATES = 7      # photos analysées par démo (chaque téléchargement compte dans le quota Google)


def telecharger(nom_photo):
    """Télécharge une photo Google en grande taille. Renvoie une image Pillow ou None."""
    r = requests.get(f"https://places.googleapis.com/v1/{nom_photo}/media", timeout=30,
                     params={"maxWidthPx": 1600, "key": env("GOOGLE_PLACES_API_KEY")})
    if not r.ok:
        return None
    img = Image.open(io.BytesIO(r.content))
    return ImageOps.exif_transpose(img).convert("RGB")


def analyser(img):
    """Renvoie (note sur 100, raison du rejet ou ""). Plus la note est haute, meilleure est la photo."""
    w, h = img.size
    if min(w, h) < MIN_COTE:
        return 0, f"trop petite ({w}x{h})"
    petit = img.copy()
    petit.thumbnail((512, 512))
    gris = petit.convert("L")

    # Netteté : les contours d'une photo nette varient beaucoup
    nettete = ImageStat.Stat(gris.filter(ImageFilter.FIND_EDGES)).var[0]
    if nettete < MIN_NETTETE:
        return 0, f"floue (netteté {nettete:.0f})"

    # Exposition : ni trop sombre ni brûlée
    lum = ImageStat.Stat(gris).mean[0]
    if lum < 45 or lum > 215:
        return 0, f"mal exposée (luminosité {lum:.0f})"

    # Flyer, logo, capture d'écran : très peu de couleurs différentes
    couleurs = len(petit.quantize(64).getcolors(64) or [])
    aplats = petit.convert("P", palette=Image.ADAPTIVE, colors=256).getcolors(256 * 256) or []
    part_dominante = max(c for c, _ in aplats) / (petit.size[0] * petit.size[1]) if aplats else 0
    if part_dominante > 0.35:
        return 0, "graphique ou aplat (flyer, logo, capture)"

    note = min(nettete / 8, 40)                       # netteté : jusqu'à 40 points
    note += min(min(w, h) / 1200, 1) * 25             # résolution : jusqu'à 25 points
    note += 20 - abs(lum - 130) / 6                   # exposition proche du milieu : jusqu'à 20 points
    note += 5 if w >= h else 0                        # paysage : plus facile à mettre en page
    note += min(couleurs / 64, 1) * 10                # richesse des couleurs : jusqu'à 10 points
    return round(note), ""


def preparer(img, largeur, chemin):
    """Redimensionne et enregistre en WebP (léger, rapide en 4G). Renvoie (largeur, hauteur)."""
    img = img.copy()
    if img.width > largeur:
        img = img.resize((largeur, round(img.height * largeur / img.width)), Image.LANCZOS)
    img.save(chemin, "WEBP", quality=78, method=6)
    return img.size


def planche(images, chemin):
    """Planche contact numérotée des photos candidates, pour un contrôle à l'oeil (Claude ou Elias)."""
    from PIL import ImageDraw
    feuille = Image.new("RGB", (len(images) * 300, 330), "white")
    for i, img in enumerate(images):
        vignette = img.copy()
        vignette.thumbnail((290, 290))
        feuille.paste(vignette, (i * 300 + 5, 35))
        ImageDraw.Draw(feuille).text((i * 300 + 10, 8), str(i + 1), fill="black")
    feuille.save(chemin, quality=70)


def choisir_photos(fiche, entreprise, dossier, nb=5, ordre=None, chemin_planche=None):
    """Analyse toutes les photos de la fiche, garde les nb meilleures, prépare les fichiers.

    ordre : liste facultative de numéros de la planche (ex. [3, 4, 1, 5]) choisie après contrôle à l'oeil.
    Renvoie une liste de dicts (fichier, largeur, hauteur, auteur), la 1re étant la photo du haut de page.
    """
    candidates = []
    for p in fiche.get("photos", [])[:MAX_CANDIDATES]:
        img = telecharger(p["name"])
        if img is None:
            continue
        note, rejet = analyser(img)
        auteurs = [a.get("displayName", "") for a in p.get("authorAttributions", [])]
        par_artisan = any(entreprise.lower()[:8] in a.lower() for a in auteurs)
        if rejet:
            print(f"    photo écartée : {rejet}")
            continue
        note += 15 if par_artisan else 0  # l'artisan montre son propre travail
        candidates.append((note, img, ", ".join(auteurs)))
    candidates.sort(key=lambda c: -c[0])
    if chemin_planche and candidates:
        planche([c[1] for c in candidates], chemin_planche)
    if ordre:
        candidates = [candidates[i - 1] for i in ordre if 0 < i <= len(candidates)]

    photos = []
    for i, (note, img, auteur) in enumerate(candidates[:nb]):
        nom = f"photo-{i + 1}.webp"
        largeur = LARGEUR_HEROS if i == 0 else LARGEUR_GALERIE
        w, h = preparer(img, largeur, dossier / nom)
        photos.append({"fichier": nom, "largeur": w, "hauteur": h, "auteur": auteur, "note": note})
        print(f"    {nom} : note {note}")
    return photos
