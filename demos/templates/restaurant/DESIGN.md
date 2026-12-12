# Modèle "restaurant" : DESIGN.md

Pour : restaurant indépendant.
Visiteur : quelqu'un qui hésite entre plusieurs adresses, souvent sur son téléphone, parfois déjà en route.
Rôle du site : donner envie (photos), rassurer (avis), puis réserver par téléphone ou venir (itinéraire, horaires du jour).

## Idée directrice : la vitrine
Pour un restaurant, ce sont les photos qui vendent, pas le numéro. Le héros est une grande photo plein cadre (la meilleure de la fiche Google),
le nom du restaurant posé dessus en grand, comme sur une vitrine. Juste en dessous, un bandeau "Aujourd'hui : 12:00-14:30" répond à la première question.

## Couleurs
| Nom | Hex | Rôle |
|---|---|---|
| Lie-de-vin | #6B1F2E | Marque, titres, bouton "Réserver" |
| Encre | #1E1416 | Texte |
| Blanc | #FFFFFF | Fond (blanc nappe, pas crème) |
| Nappe | #F1ECEA | Bandeau du jour, filets |
| Étoile | #E3A21A | Étoiles |

## Typographie
- Young Serif : nom et titres, une serif ronde et chaleureuse, comme une enseigne peinte.
- Instrument Sans : texte et boutons, net et lisible.
- Les avis clients sont mis en valeur en serif, comme des citations sur une ardoise.

## Mise en page (mobile d'abord)
```
+------------------------------+
| [ grande photo plein cadre ] |
|  Restaurant à Lyon           |
|  Nom du restaurant           |  serif, lettres qui montent
|  ★★★★★ 4,6 sur 800 avis      |
|  [ Réserver ] [ Itinéraire ] |
+------------------------------+
| Aujourd'hui : 12:00-14:30    |  bandeau du jour
+------------------------------+
| Présentation courte          |
| Galerie (glisser, agrandir)  |
| Avis en citations            |
| Horaires (jour en gras)      |
| Nous trouver + réserver      |
+------------------------------+
[ Réserver 04 78 .. .. .. ]      barre collée (mobile)
```

## Mouvement
commun/animations.js : le nom s'écrit lettre par lettre, la photo recule doucement (zoom arrière lent), compteur d'avis, barre de réservation, boutons aimantés, visionneuse.
