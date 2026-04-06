import sqlite3

def get_db_connection():
    conn = sqlite3.connect("housing.db")
    conn.row_factory = sqlite3.Row
    return conn

def normalize(value, min_value, max_value, reverse=False):
    if max_value == min_value:
        return 1.0
    scaled = (value - min_value) / (max_value - min_value)
    return 1 - scaled if reverse else scaled

def lease_is_valid(listing, latest_month, latest_year):
    listing_year = listing["start_year"]
    listing_month = listing["start_month"]

    if listing_year < latest_year:
        return True
    if listing_year == latest_year and listing_month <= latest_month:
        return True
    return False

def matches_optional_requirement(user_prefs, field_name, listing_value):
    if not user_prefs[field_name + "_required"]:
        return True
    return bool(listing_value)

def amenity_match_score(listing, user_prefs):
    requested = [
        ("reserved_parking", user_prefs["reserved_parking_importance"]),
        ("in_unit_laundry", user_prefs["in_unit_laundry_importance"]),
        ("dishwasher", user_prefs["dishwasher_importance"]),
        ("hardwood_floors", user_prefs["hardwood_floors_importance"]),
        ("furnished", user_prefs["furnished_importance"]),
        ("pets", user_prefs["pets_importance"]),
    ]

    total_weight = sum(weight for _, weight in requested)
    if total_weight == 0:
        return 0.0

    earned = 0
    for field, weight in requested:
        if listing[field]:
            earned += weight

    return earned / total_weight

def utility_match_score(listing, user_prefs):
    utility_fields = ["internet", "water", "sewer", "trash", "electricity"]
    if user_prefs["utilities_importance"] == 0:
        return 0.0

    included_count = sum(listing[field] for field in utility_fields)
    return included_count / len(utility_fields)

def rank_listings(user_prefs):
    conn = get_db_connection()
    listings = conn.execute("SELECT * FROM listings").fetchall()
    conn.close()

    filtered = []

    for row in listings:
        listing = dict(row)

        total_cost = listing["rent"] + listing["parking_fee"] + listing["utility_fee"]

        if total_cost > user_prefs["max_budget"]:
            continue

        if listing["max_occupancy"] < user_prefs["num_people"]:
            continue

        if not lease_is_valid(listing, user_prefs["latest_start_month"], user_prefs["latest_start_year"]):
            continue

        if user_prefs["beds_required"] and listing["num_beds"] < user_prefs["desired_beds"]:
            continue

        if user_prefs["baths_required"] and listing["num_baths"] < user_prefs["desired_baths"]:
            continue

        filtered.append(listing)

    if not filtered:
        return []

    # Raw values for normalization
    costs = [x["rent"] + x["parking_fee"] + x["utility_fee"] for x in filtered]
    distances = [x["dist_to_uva_miles"] for x in filtered]
    spaces = [x["num_beds"] + x["num_baths"] + x["square_footage"] for x in filtered]

    min_cost, max_cost = min(costs), max(costs)
    min_dist, max_dist = min(distances), max(distances)
    min_space, max_space = min(spaces), max(spaces)

    ranked = []

    for listing in filtered:
        total_cost = listing["rent"] + listing["parking_fee"] + listing["utility_fee"]
        raw_space = listing["num_beds"] + listing["num_baths"] + listing["square_footage"]

        affordability_score = normalize(total_cost, min_cost, max_cost, reverse=True)
        distance_score = normalize(listing["dist_to_uva_miles"], min_dist, max_dist, reverse=True)
        space_score = normalize(raw_space, min_space, max_space, reverse=True if False else False)
        amenities_score = amenity_match_score(listing, user_prefs)
        utilities_score = utility_match_score(listing, user_prefs)

        final_score = (
            user_prefs["cost_importance"] * affordability_score +
            user_prefs["distance_importance"] * distance_score +
            user_prefs["size_importance"] * space_score +
            user_prefs["utilities_importance"] * utilities_score +
            user_prefs["reserved_parking_importance"] * int(listing["reserved_parking"]) +
            user_prefs["in_unit_laundry_importance"] * int(listing["in_unit_laundry"]) +
            user_prefs["dishwasher_importance"] * int(listing["dishwasher"]) +
            user_prefs["hardwood_floors_importance"] * int(listing["hardwood_floors"]) +
            user_prefs["furnished_importance"] * int(listing["furnished"]) +
            user_prefs["pets_importance"] * int(listing["pets"])
        )

        listing["total_cost"] = round(total_cost, 2)
        listing["affordability_score"] = round(affordability_score, 3)
        listing["distance_score"] = round(distance_score, 3)
        listing["space_score"] = round(space_score, 3)
        listing["amenities_score"] = round(amenities_score, 3)
        listing["utilities_score"] = round(utilities_score, 3)
        listing["final_score"] = round(final_score, 3)

        ranked.append(listing)

    ranked.sort(key=lambda x: x["final_score"], reverse=True)
    return ranked