"""Modifie des colonnes d'un prospect dans la Sheet, à partir de son id (place_id).

Utilisé par le vérificateur Claude pour écrire ses conclusions sans recopier la Sheet.
Usage : .venv/bin/python scripts/update_lead.py <id> "email=x@y.fr" "canal=email" "notes=..."
        .venv/bin/python scripts/update_lead.py --show 10   (liste les 10 prospects à vérifier en priorité)
"""
import sys

from common import PIPELINE_COLUMNS, read_exclusions, read_pipeline, update_cells, open_sheet


def show(n):
    """Affiche les prospects en attente du vérificateur, les plus d'avis d'abord."""
    _, rows = read_pipeline()
    todo = [r for r in rows if r["statut"] == "QUALIFIÉ" and r["prochaine_action"].startswith("vérifier")]
    todo.sort(key=lambda r: -int(r["nb_avis"] or 0))
    for r in todo[:n]:
        print(" | ".join([r["id"], r["pays"], r["ville"], r["entreprise"], r["métier"], r["téléphone"],
                          r["situation"], r["site_actuel"] or "-", f"{r['nb_avis']} avis {r['note_google']}/5",
                          r["prochaine_action"]]))


def main():
    if sys.argv[1] == "--show":
        show(int(sys.argv[2]) if len(sys.argv) > 2 else 10)
        return
    lead_id, pairs = sys.argv[1], sys.argv[2:]
    sh = open_sheet()
    ws, rows = read_pipeline(sh)
    row = next((r for r in rows if r["id"] == lead_id), None)
    if not row:
        sys.exit(f"Prospect introuvable : {lead_id}")
    updates = []
    for pair in pairs:
        col, _, val = pair.partition("=")
        if col not in PIPELINE_COLUMNS:
            sys.exit(f"Colonne inconnue : {col}")
        if col == "email" and val:
            # Sécurité : jamais un email ou un domaine de la feuille Exclusions
            excl = read_exclusions(sh)
            if val.lower() in excl or val.lower().split("@")[-1] in excl:
                sys.exit(f"{val} est dans les Exclusions : refusé.")
        updates.append((row["_row"], col, val))
    update_cells(ws, updates)
    # STOP : l'email part aussi dans la feuille Exclusions, il ne sera plus jamais contacté
    if ("statut", "STOP") in [(c, v) for _, c, v in updates] and row["email"]:
        import datetime
        from common import EXCLUSIONS_TAB
        if row["email"].lower() not in read_exclusions(sh):
            sh.worksheet(EXCLUSIONS_TAB).append_row([row["email"].lower(), "email", "STOP", datetime.date.today().isoformat(), "responder"])
            print(f"{row['email']} ajouté aux Exclusions.")
    print(f"{row['entreprise']} : {len(updates)} colonne(s) mises à jour.")


if __name__ == "__main__":
    main()
