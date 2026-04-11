CREATE TABLE IF NOT EXISTS properties (
    id SERIAL PRIMARY KEY,
    property_name TEXT NOT NULL,
    address TEXT,
    distance_from_campus NUMERIC(5,2),
    promotion TEXT,
    property_type TEXT,
    landlord_info TEXT
);

CREATE TABLE IF NOT EXISTS units (
    id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    unit_name TEXT,
    rent NUMERIC(10,2),
    available_date DATE,
    availability_text TEXT,
    space_sqft INTEGER,
    num_bedrooms INTEGER,
    num_bathrooms NUMERIC(3,1),
    max_occupancy INTEGER
);

CREATE TABLE IF NOT EXISTS amenities (
    id SERIAL PRIMARY KEY,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS property_amenities (
    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    amenity_id INTEGER NOT NULL REFERENCES amenities(id) ON DELETE CASCADE,
    raw_label TEXT,
    PRIMARY KEY (property_id, amenity_id)
);