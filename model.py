import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


load_dotenv()
load_dotenv("airflow/.env")


def _build_database_url() -> str:
    database_url = os.getenv("DATABASE_URL") or os.getenv("SQLALCHEMY_DATABASE_URI")
    if database_url:
        return database_url

    user = os.getenv("POSTGRES_USER", "airflow_housing")
    password = os.getenv("POSTGRES_PASSWORD") or os.getenv("POSTGRE_PASSWORD", "")
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5433")
    db = os.getenv("POSTGRES_DB", "housing_rec")
    return f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}"


DATABASE_URL = _build_database_url()


def get_engine() -> Engine:
    return create_engine(DATABASE_URL, future=True, pool_pre_ping=True)


def check_database_connection() -> None:
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))
