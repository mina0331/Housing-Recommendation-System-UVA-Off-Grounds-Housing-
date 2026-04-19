from sqlalchemy import text
from sqlalchemy import create_engine
import os
from dotenv import load_dotenv

load_dotenv()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS public.property (
    property_id SERIAL PRIMARY KEY,
    property_name TEXT NOT NULL,
    housing_type TEXT,
    distance NUMERIC(5,2),
    link TEXT NOT NULL UNIQUE,
    description TEXT
);

CREATE TABLE IF NOT EXISTS public.listing (
    listing_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL
        REFERENCES public.property(property_id)
        ON DELETE CASCADE,
    address TEXT,
    bedrooms NUMERIC(3,1),
    bathrooms NUMERIC(3,1),
    price NUMERIC(10,2),
    sqft NUMERIC(10,2),
    availability TEXT,
    max_occupants INTEGER
);

CREATE TABLE IF NOT EXISTS public.policy (
    policy_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL
        REFERENCES public.property(property_id)
        ON DELETE CASCADE,
    label TEXT,
    category TEXT,
    amount NUMERIC(10,2),
    frequency TEXT,
    value_type TEXT,
    is_varies BOOLEAN,
    is_included BOOLEAN,
    is_usage_based BOOLEAN,
    is_free BOOLEAN,
    raw_value TEXT,
    CONSTRAINT policy_unique UNIQUE (
        property_id, label, category, amount, frequency
    )
);

CREATE TABLE IF NOT EXISTS public.property_amenity (
    amenity_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL
        REFERENCES public.property(property_id)
        ON DELETE CASCADE,
    amenity_name TEXT NOT NULL,
    raw_value TEXT,
    CONSTRAINT amenity_property_unique UNIQUE (
        property_id, amenity_name, raw_value
    )
);
"""


def get_db_host():
    run_env = os.getenv("RUN_ENV", "local")
    if run_env == "docker":
        return "postgres"
    return "localhost"

def init_db() -> None:
    user = os.getenv("POSTGRES_USER")
    password = os.getenv("POSTGRES_PASSWORD")
    db = os.getenv("POSTGRES_DB")
    port = os.getenv("POSTGRES_PORT", "5432")
    host = os.getenv("POSTGRES_HOST", get_db_host())
    engine = create_engine(
        f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}"
    )
    with engine.begin() as connection:
        for statement in SCHEMA_SQL.strip().split(";"):
            if statement.strip():
                connection.execute(text(statement))

if __name__ == "__main__":
    init_db()
    print("PostgreSQL connection OK and schema initialized.")
