import sqlite3

conn = sqlite3.connect("housing.db")
cursor = conn.cursor()

cursor.execute("DROP TABLE IF EXISTS listings")

cursor.execute("""
CREATE TABLE listings (
    id INTEGER PRIMARY KEY,
    address TEXT,
    property_name TEXT,
    landlord_name TEXT,
    housing_type TEXT,

    rent NUMERIC,
    parking_fee NUMERIC,
    utility_fee NUMERIC,

    num_beds INTEGER,
    num_baths NUMERIC,
    square_footage INTEGER,
    max_occupancy INTEGER,

    start_month INTEGER,
    start_year INTEGER,

    in_unit_laundry INTEGER,
    dishwasher INTEGER,
    hardwood_floors INTEGER,
    reserved_parking INTEGER,
    furnished INTEGER,

    internet INTEGER,
    water INTEGER,
    sewer INTEGER,
    trash INTEGER,
    electricity INTEGER,

    pets INTEGER,
    dist_to_uva_miles NUMERIC
)
""")

# sample data to put into table before backend data pipeline is done 
sample_data = [
    (
        0,
        "1410 Grady Avenue",
        "Grady Apartments",
        "Woodard",
        "Apartment",
        1725, 
        0, 
        160,
        2, 
        1, 
        704, 
        4,
        6, 
        2026,
        0, 
        1, 
        1, 
        0, 
        0,
        1, 
        1, 
        1, 
        1, 
        0,
        0, 
        0.8
    ),
    (
        1,
        "1904 Jefferson Park Avenue",
        "Landmark Apartments",
        "Shamrock",
        "Apartment",
        1400,
        0,
        0,
        2,
        1,
        800,
        2,
        6,
        2026,
        0,
        0,
        0,
        1,
        0,
        0,
        1,
        1,
        1,
        0,
        0,
        0.9
    ),
    (
        2,
        "513 Valley Road",
        "Lisa Johnston",
        "Royal Blue Properties",
        "Home",
        5495,
        0,
        0,
        5,
        2,
        1365,
        5,
        8,
        2026,
        1,
        1,
        1, 
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0.5
    ),
    (
        3,
        "1930 Ivy Road",
        "CBS Rentals",
        "CBS Rentals",
        "Apartment",
        1300,
        0,
        0,
        2,
        1,
        450,
        6,
        2026,
        0,
        0,
        1,
        1,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0.5
    )
]

cursor.executemany("""
INSERT INTO listings VALUES (
    ?, ?, ?, ?, ?,
    ?, ?, ?,
    ?, ?, ?, ?,
    ?, ?,
    ?, ?, ?, ?, ?,
    ?, ?, ?, ?, ?,
    ?, ?
)
""", sample_data)

conn.commit()
conn.close()

print("housing.db initialized successfully.")