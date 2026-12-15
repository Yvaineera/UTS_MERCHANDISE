
from pathlib import Path
import pandas as pd
from config import get_oltp_connection

BASE_DIR = Path(__file__).resolve().parent.parent

def extract_oltp():
    engine = get_oltp_connection()

    tables = [
        "FANDOM",
        "CATEGORY",
        "PRODUCT",
        "EVENT",
        "STOCK_MOVEMENT",
        "SALES_TRANSACTION",
        "TRANSACTION_DETAIL"
    ]

    data = {}

    for table in tables:
        data[table] = pd.read_sql(
            f"SELECT * FROM {table}",
            engine
        )
        print(f"Berhasil mengekstrak {table}")

    return data


def extract_survey():
    survey_path = BASE_DIR / "data" / "survey_preferensi_merchandise.csv"

    survey = pd.read_csv(survey_path)

    return survey
