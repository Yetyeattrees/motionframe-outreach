# Modèle "artisan" : DESIGN.md

Pour : plombier, électricien, couvreur, chauffagiste, menuisier, peintre, maçon, carreleur.
Visiteur : un particulier sur son téléphone, souvent pressé (fuite, panne). Son seul but : appeler quelqu'un de fiable.
Rôle du site : déclencher l'appel. Tout le reste sert à rassurer avant l'appel.

## Idée directrice : le flocage du camion
Sur le camion d'un artisan, le numéro de téléphone est l'élément le plus gros. Le site reprend ce code :
le numéro, en très grand, en caractères étroits façon lettrage adhésif, est le héros de la page et se touche pour appeler.
C'est le seul élément "fort" de la page. Tout le reste est calme, net et utile.

## Couleurs
| Nom | Hex | Rôle |
|---|---|---|
| Bleu de travail | #1E3F7A | Couleur de marque (le bleu des tenues d'artisan), titres, numéro |
| Encre | #172033 | Texte principal |
| Papier | #F7F8F6 | Fond (blanc froid, pas crème) |
| Béton | #E3E5E1 | Fonds de sections, filets |
| Vert appel | #1F8A4C | Uniquement les boutons d'appel (le vert du bouton "appeler" des téléphones) |
| Étoile | #E8A317 | Uniquement les étoiles des avis |

Choix revu : la première idée était un jaune chantier pour les boutons. Navy + jaune est le cliché des modèles "BTP". Le vert reprend un code que tout le monde connaît (décrocher) et dit exactement ce que fait le bouton.

## Typographie
Une seule famille, deux largeurs : Barlow (Google Fonts), dessinée d'après la signalétique routière.
- Barlow Condensed 700 : nom, numéro de téléphone, titres. Comme un lettrage de camion.
- Barlow 400 / 600 : texte courant, 17 px sur mobile, interligne 1,55, lignes de 65 caractères maximum.
- Pas de majuscules partout, pas de sur-titres, pas de mot mis en couleur dans les titres.

## Mise en page (mobile d'abord, aligné à gauche)
```
+------------------------------+
| Aperçu préparé par MotionFrame|  bandeau fin, honnête
+------------------------------+
| BC PLOMBERIE                 |  nom (condensed)
| Plombier à Lyon 7e           |
|                              |
| 06 58 18 14 76               |  numéro géant, touche = appel
| ★★★★★ 4,9 sur 200 avis Google|  compteur animé une seule fois
|                              |
| [ Appeler maintenant ]       |  vert
| [ Demander un devis ]        |  lien discret
+------------------------------+
| Ce que disent les clients    |  3 avis Google, texte réel, prénom
+------------------------------+
| Interventions                |  liste simple (pas de cartes)
+------------------------------+
| Zone d'intervention          |  communes / arrondissements
| Horaires                     |  tableau
+------------------------------+
| Devis gratuit : formulaire   |  nom, téléphone, message (Netlify Forms)
+------------------------------+
| Adresse, carte, mentions     |
+------------------------------+
[ 📞 Appeler 06 58 18 14 76 ]     barre collée en bas, toujours visible
```
Sur ordinateur : héros sur deux colonnes (identité + numéro à gauche, avis à droite), le reste en une colonne de 720 px.

## Mouvement (GSAP, un seul moment)
- Au chargement : le compteur d'avis monte de 0 au vrai nombre et les étoiles se remplissent (moins d'une seconde).
- Après 6 secondes sans appel : la barre d'appel du bas fait un seul léger rebond.
- Rien d'autre. Pas d'apparition au défilement section par section.
- prefers-reduced-motion : aucune animation. Sans JavaScript : tout est visible, les chiffres sont déjà les bons.
- GSAP chargé en defer depuis un CDN, après le contenu.

## Règles de contenu
- Uniquement des faits vrais : nom, métier, ville, téléphone, note, avis Google réels, horaires Google.
- Jamais d'année de création, de diplôme, de label ou de prix inventés.
- Textes générés (titre, présentation, 4 interventions) : génériques au métier, sobres.
- Page en noindex (c'est une démo) et bandeau "Aperçu préparé pour <entreprise> par MotionFrame".

## Performance
Un seul fichier HTML avec le CSS dedans, aucune image obligatoire, polices en display=swap.
Objectif : Lighthouse mobile performance supérieure ou égale à 90.

## Version 2 (1er décembre 2026) : remplace la mise en page et le mouvement ci-dessus
Retour d'Elias : la v1 était trop simple. On garde l'idée du lettrage de camion, mais avec une vraie mise en scène GSAP.

Sections, dans l'ordre :
1. Héros plein cadre : meilleure photo de chantier, voile sombre, nom, métier, numéro géant en blanc, note, boutons (le bouton d'appel "sonne" avec un anneau qui pulse).
2. Bandeau qui défile en continu avec les interventions et la ville.
3. Chiffres : note, nombre d'avis, jours d'ouverture (compteurs animés), plus la présentation.
4. Avis sur fond de marque, en cartes (glisser au doigt sur mobile, 3 colonnes sur ordinateur).
5. "Comment ça se passe" : 3 étapes reliées par une ligne qui se dessine au défilement (vraie suite, donc numérotée).
6. Réalisations : galerie horizontale, épinglée et qui défile en descendant sur ordinateur ; glisser sur mobile ; visionneuse.
7. Interventions en grandes lignes qui glissent au survol.
8. Zone, adresse, horaires (jour du jour en gras).
9. Devis : appel ou formulaire (démo).
10. Pied de page avec le nom en très grand.

Mouvement (commun/animations.js) : photo qui recule, numéro lettre par lettre, titres mot par mot, compteurs, cascades, ligne des étapes, galerie épinglée, barre d'appel, boutons aimantés. Tout est désactivé avec prefers-reduced-motion et le contenu reste visible sans JavaScript.

Photos : contrôle visuel obligatoire de la planche (logs/planches/) avant publication. On retire tout ce qui n'est pas un beau travail fini (outil, appareil, chantier sale, flyer). Moins de photos vaut mieux qu'une photo moche.
