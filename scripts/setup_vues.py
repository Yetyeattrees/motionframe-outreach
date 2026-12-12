"""Crée des onglets de lecture dans la Sheet, triés par étape, qui se mettent à jour tout seuls.

Pipeline reste la feuille de travail des scripts (avec les rejetés, pour ne jamais les reprendre).
Les onglets ci-dessous sont des vues (formules QUERY) : on les lit, on n'y écrit pas.
Usage : .venv/bin/python scripts/setup_vues.py   (à relancer sans risque, il remplace les formules)
"""
from common import open_sheet

# Nom de l'onglet -> (colonnes affichées, condition sur la colonne statut V, tri)
# Colonnes : E entreprise, C pays, D ville, F métier, M avis, H email, Q version, S date_envoi, T date_relance,
#            U lien_démo, V statut, W dernière_réponse, X prochaine_action, K preuve_situation, R email
VUES = {
    "1. À approuver": ("E, C, D, F, M, H, Q, U, R", "V = 'QUALIFIÉ' and R is not null", "E"),
    "2. En file d'envoi": ("E, C, D, F, H, Q, U", "V = 'APPROUVÉ'", "E"),
    "3. Envoyés": ("E, C, D, F, H, Q, S, T, U, V", "V = 'ENVOYÉ' or V = 'RELANCÉ'", "S desc"),
    "4. Réponses": ("E, C, D, F, H, V, W, X, U", "V = 'RÉPONDU' or V = 'INTÉRESSÉ' or V = 'REFUS' or V = 'CLIENT'", "V"),
    "5. Rejetés et exclus": ("E, C, D, F, V, K, H", "V = 'REJETÉ' or V = 'STOP' or V = 'REBOND'", "V"),
}


def main():
    sh = open_sheet()
    existants = {w.title: w for w in sh.worksheets()}
    for nom, (colonnes, condition, tri) in VUES.items():
        ws = existants.get(nom) or sh.add_worksheet(nom, rows=2000, cols=12)
        ws.clear()
        # Locale française de la Sheet : séparateur ";" dans les formules
        formule = f"=QUERY(Pipeline!A:Y; \"select {colonnes} where {condition} order by {tri}\"; 1)"
        ws.update([[formule]], "A1", value_input_option="USER_ENTERED")
        ws.freeze(rows=1)
        ws.format("1:1", {"textFormat": {"bold": True}})
        print(f"  {nom} : prêt")
    # Ordre des onglets : les vues d'abord, Pipeline et Exclusions à la fin
    ordre = [sh.worksheet(n) for n in VUES] + [sh.worksheet("Pipeline"), sh.worksheet("Exclusions")]
    sh.reorder_worksheets(ordre)
    print("Onglets triés : vues d'abord, puis Pipeline (travail des scripts) et Exclusions.")


if __name__ == "__main__":
    main()
