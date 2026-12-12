"""Crée la Google Sheet "MotionFrame Pipeline" avec ses deux feuilles, à lancer une seule fois.

Usage : .venv/bin/python scripts/setup_sheet.py
"""
import gspread

from common import (CANAUX, EXCLUSIONS_COLUMNS, EXCLUSIONS_TAB, PIPELINE_COLUMNS, PIPELINE_TAB,
                    SHEET_TITLE, SHEETS_SCOPES, SITUATIONS, STATUTS, env, google_credentials, set_env)


def validation_rule(sheet_id, col_index, values):
    """Règle "liste déroulante" sur une colonne entière (sauf l'en-tête)."""
    return {"setDataValidation": {
        "range": {"sheetId": sheet_id, "startRowIndex": 1, "startColumnIndex": col_index,
                  "endColumnIndex": col_index + 1},
        "rule": {"condition": {"type": "ONE_OF_LIST",
                               "values": [{"userEnteredValue": v} for v in values]},
                 "strict": True, "showCustomUi": True},
    }}


def header_style(sheet_id):
    """En-tête en gras et figé en haut de la feuille."""
    return [
        {"repeatCell": {"range": {"sheetId": sheet_id, "startRowIndex": 0, "endRowIndex": 1},
                        "cell": {"userEnteredFormat": {"textFormat": {"bold": True}}},
                        "fields": "userEnteredFormat.textFormat.bold"}},
        {"updateSheetProperties": {"properties": {"sheetId": sheet_id,
                                                  "gridProperties": {"frozenRowCount": 1}},
                                   "fields": "gridProperties.frozenRowCount"}},
    ]


def main():
    if env("SHEET_ID"):
        print("La Sheet existe déjà (SHEET_ID est dans ~/.motionframe/.env). Rien à faire.")
        return

    gc = gspread.authorize(google_credentials(SHEETS_SCOPES, "token_sheets.json"))
    sh = gc.create(SHEET_TITLE)

    # Feuille Pipeline : on renomme la première feuille et on écrit les colonnes
    pipeline = sh.sheet1
    pipeline.update_title(PIPELINE_TAB)
    pipeline.resize(rows=1000, cols=len(PIPELINE_COLUMNS))
    pipeline.update([PIPELINE_COLUMNS], "A1")

    # Feuille Exclusions
    exclusions = sh.add_worksheet(EXCLUSIONS_TAB, rows=1000, cols=len(EXCLUSIONS_COLUMNS))
    exclusions.update([EXCLUSIONS_COLUMNS], "A1")

    # Listes déroulantes sur statut, situation et canal, plus mise en forme des en-têtes
    col = PIPELINE_COLUMNS.index
    requests = [
        validation_rule(pipeline.id, col("statut"), STATUTS),
        validation_rule(pipeline.id, col("situation"), SITUATIONS),
        validation_rule(pipeline.id, col("canal"), CANAUX),
        validation_rule(pipeline.id, col("version_email"), ["A", "B"]),
        *header_style(pipeline.id),
        *header_style(exclusions.id),
    ]
    sh.batch_update({"requests": requests})

    set_env("SHEET_ID", sh.id)
    print("Sheet créée :", sh.url)


if __name__ == "__main__":
    main()
