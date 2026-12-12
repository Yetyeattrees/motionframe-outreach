---
description: Lire les réponses des prospects, mettre la Sheet à jour et préparer les brouillons de réponse (rien n'est envoyé)
---

1. Lance d'abord `.venv/bin/python scripts/sync_replies.py` pour récupérer les dernières réponses (zéro token).
2. S'il y a des lignes RÉPONDU, utilise le sous-agent `responder` (modèle sonnet) pour les traiter.
3. Rends à Elias le tableau final du responder, plus une ligne : "X brouillons à relire dans Gmail (dossier Brouillons)".
Si aucune réponse : dis-le en une ligne.
