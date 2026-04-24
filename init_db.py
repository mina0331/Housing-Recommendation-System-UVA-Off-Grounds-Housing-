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

CREATE TABLE IF NOT EXISTS public.listing_features (
    listing_id INTEGER PRIMARY KEY REFERENCES listing(listing_id) ON DELETE CASCADE,
    property_id INTEGER NOT NULL REFERENCES property(property_id) ON DELETE CASCADE,

    -- raw/core numeric features
    distance NUMERIC(5,2),
    bedrooms NUMERIC(3,1),
    bathrooms NUMERIC(3,1),
    price NUMERIC(10,2),
    sqft NUMERIC(10,2),
    max_occupants INTEGER,

    -- engineered ratio features
    price_per_sqft NUMERIC(10,4),
    bath_bed_ratio NUMERIC(10,4),
    occupant_bed_ratio NUMERIC(10,4),
    sqft_per_occupant NUMERIC(10,4),

    -- availability features
    is_available_now BOOLEAN,
    availability_score NUMERIC(6,3),
    availability_text TEXT,

    -- amenity summary features
    amenity_count INTEGER DEFAULT 0,
    essential_amenity_count INTEGER DEFAULT 0,
    luxury_amenity_count INTEGER DEFAULT 0,

    has_air_conditioning BOOLEAN DEFAULT FALSE,
    has_heating BOOLEAN DEFAULT FALSE,
    has_laundry BOOLEAN DEFAULT FALSE,
    has_washer_dryer BOOLEAN DEFAULT FALSE,
    has_dishwasher BOOLEAN DEFAULT FALSE,
    has_parking BOOLEAN DEFAULT FALSE,
    has_garage BOOLEAN DEFAULT FALSE,
    has_wifi BOOLEAN DEFAULT FALSE,
    has_internet BOOLEAN DEFAULT FALSE,
    has_gym BOOLEAN DEFAULT FALSE,
    has_pool BOOLEAN DEFAULT FALSE,
    has_furnished BOOLEAN DEFAULT FALSE,
    has_pet_friendly BOOLEAN DEFAULT FALSE,
    has_cats_allowed BOOLEAN DEFAULT FALSE,
    has_dogs_allowed BOOLEAN DEFAULT FALSE,
    has_smoke_free BOOLEAN DEFAULT FALSE,
    has_balcony BOOLEAN DEFAULT FALSE,
    has_hardwood_floors BOOLEAN DEFAULT FALSE,

    -- policy / fee summary features
    total_known_monthly_fees NUMERIC(10,2),
    total_known_one_time_fees NUMERIC(10,2),
    has_deposit BOOLEAN DEFAULT FALSE,
    deposit_amount NUMERIC(10,2),
    has_application_fee BOOLEAN DEFAULT FALSE,
    application_fee NUMERIC(10,2),
    has_pet_fee BOOLEAN DEFAULT FALSE,
    pet_fee_amount NUMERIC(10,2),
    has_pet_rent BOOLEAN DEFAULT FALSE,
    pet_rent_amount NUMERIC(10,2),
    utilities_included_count INTEGER DEFAULT 0,
    has_usage_based_fees BOOLEAN DEFAULT FALSE,
    has_variable_fees BOOLEAN DEFAULT FALSE,

    -- text-derived features
    description_length INTEGER,
    has_renovated_keyword BOOLEAN DEFAULT FALSE,
    has_walk_keyword BOOLEAN DEFAULT FALSE,
    has_spacious_keyword BOOLEAN DEFAULT FALSE,
    has_student_keyword BOOLEAN DEFAULT FALSE,
    has_quiet_keyword BOOLEAN DEFAULT FALSE,

    -- missingness indicators
    missing_sqft BOOLEAN DEFAULT FALSE,
    missing_price BOOLEAN DEFAULT FALSE,
    missing_bedrooms BOOLEAN DEFAULT FALSE,
    missing_bathrooms BOOLEAN DEFAULT FALSE,
    missing_availability BOOLEAN DEFAULT FALSE,

    -- optional overall scores
    affordability_score NUMERIC(6,3),
    space_score NUMERIC(6,3),
    convenience_score NUMERIC(6,3),
    overall_feature_score NUMERIC(6,3),

    -- bookkeeping
    feature_generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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

def get_engine():
    user = os.getenv("POSTGRES_USER")
    password = os.getenv("POSTGRES_PASSWORD")
    db = os.getenv("POSTGRES_DB")
    port = os.getenv("POSTGRES_PORT", "5432")
    host = os.getenv("POSTGRES_HOST", get_db_host())

    return create_engine(
        f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}",
        pool_pre_ping=True,
    )

if __name__ == "__main__":
    init_db()
    print("PostgreSQL connection OK and schema initialized.")
