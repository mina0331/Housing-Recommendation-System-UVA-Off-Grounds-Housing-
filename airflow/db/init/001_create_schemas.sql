CREATE TABLE public.property (
    property_id SERIAL PRIMARY KEY,
    property_name TEXT NOT NULL,
    housing_type TEXT,
    distance NUMERIC(5,2),
    link TEXT NOT NULL UNIQUE,
    description TEXT
);

CREATE TABLE public.listing (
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

CREATE TABLE public.policy (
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
        property_id, label, category, amount, frequency
    )
);

CREATE TABLE public.property_amenity (
    amenity_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES property(property_id) ON DELETE CASCADE,
    amenity_name TEXT NOT NULL,
    raw_value TEXT,
    CONSTRAINT amenity_property_unique UNIQUE (property_id, amenity_name, raw_value)
);