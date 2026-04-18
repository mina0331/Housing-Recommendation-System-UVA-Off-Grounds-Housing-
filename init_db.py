from sqlalchemy import text

from model import get_engine


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS property (
    property_id SERIAL PRIMARY KEY,
    property_name TEXT NOT NULL,
    housing_type TEXT,
    distance NUMERIC(5,2),
    link TEXT NOT NULL UNIQUE,
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS listing (
    listing_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES property(property_id) ON DELETE CASCADE,
    address TEXT,
    bedrooms NUMERIC(3,1),
    bathrooms NUMERIC(3,1),
    price NUMERIC(10,2),
    sqft NUMERIC(10,2),
    availability TEXT,
    max_occupants INTEGER

);

CREATE TABLE IF NOT EXISTS policy (
    policy_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES property(property_id) ON DELETE CASCADE,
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
        property_id, label, category
    )
);

CREATE TABLE IF NOT EXISTS property_amenity (
    property_id INTEGER NOT NULL REFERENCES property(property_id) ON DELETE CASCADE,
    amenity_name TEXT NOT NULL,
    raw_value TEXT,
    PRIMARY KEY (property_id, amenity_name)
);
"""


def init_db() -> None:
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(text(SCHEMA_SQL))


if __name__ == "__main__":
    init_db()
    print("PostgreSQL connection OK and schema initialized.")
