import os
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()


def create_connection(database):
    host = os.getenv("DB_HOST")
    port = os.getenv("DB_PORT")
    user = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")

    connection_string = (
        f"mysql+pymysql://{user}:{password}"
        f"@{host}:{port}/{database}"
    )

    engine = create_engine(connection_string)

    return engine


def get_oltp_connection():
    return create_connection(os.getenv("OLTP_DATABASE"))


def get_dw_connection():
    return create_connection(os.getenv("DW_DATABASE"))