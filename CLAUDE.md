# MotionFrame Outreach : règles pour Claude

Système de prospection de MotionFrame (motionframeagency.com), agence de sites vitrines pour petites entreprises locales. Propriétaire : Elias, étudiant ingénieur, débutant en code.

## Règles absolues
- Ne jamais envoyer un email sans l'accord explicite d'Elias. Aucun envoi avant qu'il écrive "go envoi".
- Jamais de tiret cadratin ni demi-cadratin (U+2014, U+2013), nulle part : code, emails, documents. Vérifier avec `grep -rnP '[\x{2013}\x{2014}]' .` avant de livrer.
- Travail par phases. S'arrêter à la fin de chaque phase pour validation.
- Français avec Elias. Langue du pays pour les prospects.
- Ne jamais demander de coller une clé dans le chat. Secrets dans ~/.motionframe/.env, lus par chemin absolu.
- Le chemin du projet contient des espaces : toujours mettre les chemins entre guillemets.
- Ne pas modifier ../motionframe-prospector.

## Budget (Claude Pro, 20 € par mois)
- Tout ce qui est répétitif et déterministe est un script Python (zéro token).
- Claude sert uniquement à juger les cas ambigus et à écrire.
- Sous-agents en modèle sonnet. Pas d'agents en parallèle.
- Maximum 10 prospects traités par Claude par jour.

## Code
- Python simple et commenté. Expliquer chaque nouveau fichier en 2 phrases.
- Environnement : `.venv` dans le projet.

## Ciblage
- Tous les métiers locaux, restaurants compris. Jamais de franchises ni de chaînes.
- Pays autorisés au cold email : voir playbook.md, section "Règles par pays".
- Interdits : Danemark, Pologne, Allemagne, Autriche, Pays-Bas, Espagne, Italie (consentement préalable exigé).
- États US du partenaire polonais exclus : TX, FL, GA, NC, OH, TN, AZ, CO.
- Toute réponse STOP ou équivalente : statut STOP et feuille Exclusions, plus jamais contacté.
- En cas de doute juridique : le signaler à Elias, ne pas supposer.

## Références
- Offre, principes de vente, modèles et règles par pays : playbook.md
- Données : Google Sheet "MotionFrame Pipeline" (feuilles Pipeline et Exclusions)
