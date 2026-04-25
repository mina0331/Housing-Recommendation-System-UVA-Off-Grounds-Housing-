
import pandas as pd
import numpy as np
from ast import literal_eval
import re

COUNT_PATTERN = r"(\d+(?:\.\d+)?)"

AMENITY_PATTERNS = {
    "pool": r"\b(pool|swimming pool|resort[-\s]?style pool|salt water pool|luxe resort[-\s]?style pool|kiddie pool|private pool|3 tier pool|pool house|pool with cabanas|sundeck)\b",

    "gym": r"\b(gym|fitness center|fitness room|fitness & yoga studio|fitness and yoga studio|yoga studio|yoga room|cardio room|cardio theater|free weights|crossfit)\b",

    "laundry_in_unit": r"\b(in[-\s]?unit laundry|washer\/dryer in unit|washer dryer in unit|washer\/dryer in[-\s]?unit|full size washer|full[-\s]?size washer|full size w\/d|full size washer ?& ?dryer|full[-\s]?size washer\/dryer|stack washer ?& ?dryer|w\/d stackable|app w\/d|washer\/dryer|washer & dryer)\b",

    "laundry_shared": r"\b(shared laundry|shared washer\/dryer|laundry room in community|community laundry|laundry center|laundry access|onsite laundry|on[-\s]?site laundry|on[-\s]?site laundry facility)\b",

    "parking": r"\b(parking|off[-\s]?street parking|on[-\s]?site parking|garage parking|parking garage|parking deck|secured covered parking|covered parking|detached garages|garage with charging stations|direct access garage|driveway|garage)\b",

    "pet_friendly": r"\b(pet friendly|pet friendly community|pets allowed|dog park|bark park|community bark park|doggy den|outdoor doggie den|fenced[-\s]?in dog walk|pet park|pet spa|pet stations|furry friend pet stations)\b",

    "balcony_patio_deck": r"\b(balcony|balconies|patio|deck|porch|double balcony|double patio|private patio\/balcony|large patio\/balcony|deck\/patio|no deck\/patio)\b",

    "air_conditioning": r"\b(air conditioning|air conditioner|svc air conditioning|ac)\b",

    "heating": r"\b(heat|heat - central|heat - floor\/wall|heating|central heat)\b",

    "internet_wifi": r"\b(wifi|wi[-\s]?fi|internet|high[-\s]?speed internet|community wifi|free wi[-\s]?fi|wifi ready|includes internet)\b",

    "furnished": r"\b(furnished|fully furnished|furnished or unfurnished|short term furnished)\b",

    "storage": r"\b(storage|extra storage|storage included|storage space included|storage spaces|bike storage|community bike storage|secure bike storage|bike racks|bike storage solutions)\b",

    "outdoor_space": r"\b(courtyard|outdoor rec space|outdoor social spaces|outdoor seating|outdoor lounge|outdoor dining|outdoor cooking|grilling area|grilling station|outdoor grills|bbq|bbq area|bbq grill|bbq\/picnic area|picnic area|fire pit|firepit|outdoor firepit|outdoor fire pit|courtyard fireplace|covered outdoor lounge)\b",

    "appliances_kitchen": r"\b(kitchen|fully[-\s]?equipped kitchens|fully equipped kitchen|refrigerator|stove|range\/stove|gas stove|electric stovetop|smooth top stove|dishwasher|microwave|table[-\s]?top microwave|countertop microwave|garbage disposal|glass top range|stainless steel appliances|stainless[-\s]?steel appliances|black appliances|efficient appliances)\b",

    "flooring": r"\b(hardwood floors|wood floors|plank flooring|vinyl plank flooring|lvp flooring|wood style flooring|vinly wood planking|laminate floors|carpet)\b",

    "accessibility": r"\b(ada accessible|ada handicap access|accessible unit|disability accessible|wheelchair accessible)\b",

    "security_access": r"\b(controlled access|electronic key entry|keyless entry|key pad|gated community|secured covered parking)\b",

    "workspace_business": r"\b(business center|conference room|conference center|coworking lounge|co[-\s]?working space|co[-\s]?working spaces|co[-\s]?work space|study lounge|study lounges|study|cyber cafe|internet click cafe|coffee bar|clubroom|resident lounge|clubhouse|community lounge)\b",

    "package_mail": r"\b(amazon hub|luxer package room|luxerone package room|package receiving|package receiving area|central mail center)\b",

    "transportation": r"\b(near bus stop|close to public transportation|walk to campus|walk to uva|near shuttle to campus|building shuttle to campus|near uva hospital)\b",

    "sports_recreation": r"\b(pickleball court|tennis court|volleyball court|sand volleyball court|basketball court|soccer field|sport court|multi[-\s]?purpose court|golf simulator|pitch and putt green|walking trails|jogging trail|rivanna trail|greenbelt)\b",

    "utilities_included": r"\b(cable|electricity|internet|lawn maintenance|lawn mowing|trash|trash collection|trash removal|water|water\/sewer|utilities are included within rent)\b",

    "management_services": r"\b(manager on site|property manager on[-\s]?site|concierge|front desk|on[-\s]?site maintenance|on[-\s]?site management|maintenance available|24\/7 maintenance|24-hour maintenance|24-hour on-call emergency maintenance|online rent payment|online rent payments|online maintenance portal|online services|valet trash|trash pick up)\b"
}


def load_housing_info(df):
    """
    Loads housing information into a House object.
    
    Args:
        housing_info (dict): A dictionary containing housing information.
        
    Returns:

        House: An instance of the House class populated with the provided information.
    """
    # housing info is expected to be a dictionary with the web-scraped data
    # have to parse some data stored in the dict

    if df.empty or "link" not in df.columns:
        return empty_housing_frames()

    #first off breaking down the floor plans
    df["link"] = df["link"].apply(normalize_link)
    df = flatten_df(df, "floor_plans")

    # breaking down property summary once, then branch before any explode creates cross-products
    df["property_summary"] = df["property_summary"].apply(lambda x: literal_eval(x) if isinstance(x, str) else x)
    data = pd.json_normalize(df["property_summary"])
    df = df.drop(columns=["property_summary"]).join(data)

    listing_source = clean_df(df.copy())
    listing_source = clean_listing(listing_source)
    listing_source = extract_housing_type(listing_source)

    df_listing = listing_source[
        ["link", "address", "bedrooms", "bathrooms", "price", "sqft", "availability", "max_occupants"]
    ].copy()
    df_listing = df_listing.drop_duplicates().reset_index(drop=True)

    df_property = listing_source.drop_duplicates(subset="link", keep="first").reset_index(drop=True)
    df_property = df_property[["property_name", "housing_type", "distance", "link"]].copy()

    amenities_source = df[["link", "amenities"]].copy()
    amenities_source["amenities"] = amenities_source["amenities"].apply(
        lambda x: literal_eval(x) if isinstance(x, str) else x
    )
    amenities_source = amenities_source.explode("amenities").reset_index(drop=True)
    df_amenities = amenities_source.rename(columns={"amenities": "raw_value"})
    df_amenities = df_amenities.dropna(subset=["raw_value"]).reset_index(drop=True)
    df_amenities["amenity_name"] = df_amenities["raw_value"].apply(map_amenity)
    df_amenities = df_amenities.explode("amenity_name").reset_index(drop=True)
    df_amenities = df_amenities[df_amenities["amenity_name"].notna()]
    df_amenities = df_amenities.drop_duplicates(subset=["link", "amenity_name", "raw_value"], keep="first").reset_index(drop=True)

    policy_source = df.copy()
    policy_source["parking_pet_info"] = policy_source["parking_pet_info"].apply(
        lambda x: literal_eval(x) if isinstance(x, str) else x
    )
    parking_pet = pd.json_normalize(policy_source["parking_pet_info"])
    policy_source = policy_source.drop(columns=["parking_pet_info"]).join(parking_pet)
    policy_source = flatten_df(policy_source, "charges")
    policy_source = clean_df(policy_source)

    #normalizing all policies/ services
    policy_source = extract_policies(policy_source)
    descriptions = (
        policy_source[["link", "summary.comments_clean"]]
        .dropna(subset=["link"])
        .groupby("link", as_index=False)["summary.comments_clean"]
        .agg(first_non_empty)
        .rename(columns={"summary.comments_clean": "description"})
    )
    df_property = df_property.merge(descriptions, on="link", how="left")

    df_policies = policy_source[[
        "link", "label", "category", "amount", "frequency",
        "value_type", "is_varies", "is_included", "is_usage_based", "is_free"
    ]].copy()

    return {
        "listing": df_listing,
        "property": df_property,
        "policies": df_policies,
        "amenities": df_amenities
    }


def empty_housing_frames():
    return {
        "listing": pd.DataFrame(
            columns=[
                "link",
                "address",
                "bedrooms",
                "bathrooms",
                "price",
                "sqft",
                "availability",
                "max_occupants",
            ]
        ),
        "property": pd.DataFrame(
            columns=["property_name", "housing_type", "distance", "link", "description"]
        ),
        "policies": pd.DataFrame(
            columns=[
                "link",
                "label",
                "category",
                "amount",
                "frequency",
                "value_type",
                "is_varies",
                "is_included",
                "is_usage_based",
                "is_free",
            ]
        ),
        "amenities": pd.DataFrame(columns=["link", "amenity_name", "raw_value"]),
    }


def first_non_empty(values):
    for value in values:
        if pd.notna(value) and str(value).strip():
            return value
    return None


def extract_count(series: pd.Series, *, allow_studio: bool = False) -> pd.Series:
    values = series.astype("string")
    counts = pd.to_numeric(
        values.str.extract(COUNT_PATTERN, expand=False),
        errors="coerce",
    )
    if allow_studio:
        is_studio = values.str.contains(r"\bstudio\b", case=False, na=False)
        counts = counts.mask(is_studio, 0.0)
    return counts


def normalize_bool_series(series: pd.Series, truthy=None, falsy=None) -> pd.Series:
    truthy = {"true", "yes", "y", "1"} if truthy is None else set(truthy)
    falsy = {"false", "no", "n", "0"} if falsy is None else set(falsy)
    normalized = series.astype("string").str.strip().str.lower()
    mapped = normalized.map({value: True for value in truthy} | {value: False for value in falsy})
    return mapped.astype("boolean")


def clean_df(df):
    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
    )

    # 2. strip whitespace from string/object columns
    for col in df.select_dtypes(include="object"):
        df[col] = df[col].apply(lambda x: x.strip() if isinstance(x, str) else x)

        # turn empty-like strings into NaN
        df[col] = df[col].replace({
            "none": np.nan,
            "null": np.nan,
            "nan": np.nan,
            "n/a": np.nan,
            "na": np.nan
        })

    # 3. normalize boolean-like columns
    bool_map = {
        "true": True,
        "false": False,
        "yes": True,
        "no": False,
        "y": True,
        "n": False,
        "1": True,
        "0": False
    }

    for col in df.select_dtypes(include="object"):
        lowered = df[col].dropna().astype(str).str.lower()

        if len(lowered) > 0 and lowered.isin(bool_map.keys()).all():
            df[col] = df[col].astype(str).str.lower().map(bool_map)
            df.loc[df[col].isna(), col] = np.nan

    # 4. optional: convert obvious numeric columns

    #clean bedrooms and bathrooms
    if "bedrooms" in df.columns:
        df["bedrooms"] = extract_count(df["bedrooms"], allow_studio=True)
    if "bathrooms" in df.columns:
        df["bathrooms"] = extract_count(df["bathrooms"])
    if "price" in df.columns:
        df["price"] = (
            df["price"]
            .astype("string")
            .str.extract(r"\$([\d,]+)", expand=False)
            .str.replace(",", "", regex=False)
            .astype(float)
        )


    # 5. remove duplicate rows using only hashable columns.
    # Raw scraped frames can still contain nested dict/list objects at this stage,
    # which makes a blanket drop_duplicates() fail inside pandas hashing.
    dedupe_subset = []
    for col in df.columns:
        series = df[col].dropna()
        if series.empty:
            dedupe_subset.append(col)
            continue
        sample = series.iloc[0]
        if isinstance(sample, (dict, list, set)):
            continue
        dedupe_subset.append(col)

    if dedupe_subset:
        df = df.drop_duplicates(subset=dedupe_subset)
    return df


def flatten_df(df, column_name):
    df[column_name] = df[column_name].apply(lambda x: literal_eval(x) if isinstance(x, str) else x)
    df = df.explode(column_name).reset_index(drop=True)
    df = df[df[column_name].notna()].reset_index(drop=True)
    if df.empty:
        return df.drop(columns=[column_name])
    data = pd.json_normalize(df[column_name])
    df = df.drop(columns=[column_name]).join(data)
    return df


def extract_housing_type(df):
    housing_types = [
        "townhomes",
        "townhome",
        "townhouse",
        "apartment",
        "apt",
        "condo",
        "duplex",
        "triplex",
        "fourplex",
        "studio",
        "house",
        "home",
        "apartments",
        "condos",
        "apts"
    ]

    pattern = r"\b(" + "|".join(housing_types) + r")\b"

    df["housing_type"] = (
        df["property_name"]
        .str.lower()
        .str.extract(pattern, expand=False)
    )

    # normalize categories
    mapping = {
        "townhome": "townhouse",
        "townhomes": "townhouse",
        "apt": "apartment",
        "home": "house",
        "apartments": "apartment",
        "condos": "condo",
        "apts": "apartment"
    }

    df["housing_type"] = df["housing_type"].replace(mapping)

    return df

def extract_policies(df):
    #normalize text columns
    df["category"] = df["category"].astype("string").str.lower()
    df["heading"] = df["heading"].astype("string").str.lower()
    df["frequency"] = df["frequency"].astype("string").str.lower()
    df["category"] = [
        normalize_policy_category(category, heading, label)
        for category, heading, label in zip(
            df["category"],
            df["heading"],
            df["label"],
            strict=False,
        )
    ]

    df["summary.comments_clean"] = (
        df["summary.comments"]
        .astype("string")
        .str.replace(r"\s+", " ", regex=True)
        .str.replace(r"\.$", "", regex=True)
    )
    # numeric amount
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")

    df["is_varies"] = normalize_bool_series(df["is_varies"])
    df["is_included"] = normalize_bool_series(df["is_included"], truthy={"true", "yes", "y", "1", "included"})
    df["is_usage_based"] = normalize_bool_series(df["is_usage_based"])
    df["is_free"] = normalize_bool_series(df["is_free"], truthy={"true", "yes", "y", "1", "free"})

    raw_value = df["raw_value"].astype("string").str.lower()
    label = df["label"].astype("string").str.lower()
    explicit_free = (
        raw_value.str.contains(r"\bfree\b", na=False)
        | raw_value.str.contains(r"\bincluded\b", na=False)
        | label.str.contains(r"\bno fees\b", na=False)
    )
    df["is_free"] = df["is_free"].fillna(False) | explicit_free | df["is_included"].fillna(False)
    df.loc[df["amount"].fillna(0).gt(0), "is_free"] = False

    # helpful fee status
    df["value_type"] = np.select(
        [
            df["is_included"].fillna(False),
            df["is_varies"].fillna(False),
            df["amount"].notna()
        ],
        [
            "included",
            "varies",
            "priced"
        ],
        default="other"
    )
    df = df.drop_duplicates(
        subset=[
            "link", "address", "category", "heading", "label",
            "raw_value", "amount", "frequency"
        ]
    ).reset_index(drop=True)

    return df


def map_amenity(text: str):
    IGNORE_PATTERN = r"\b(none|none\.|nan|limited time special|one month free|loss leader \d+|positive amenity|tier \d+|upgrade \d+|view discount|model home to view)\b"
    text = clean_text(text)

    if re.search(IGNORE_PATTERN, text, flags=re.I):
        return []

    matches = []
    for category, pattern in AMENITY_PATTERNS.items():
        if re.search(pattern, text, flags=re.I):
            matches.append(category)
            #sometimes some amenities include two or more

    return matches

def clean_text(x):
    if pd.isna(x):
        return ""
    x = str(x).lower().strip()
    x = re.sub(r"[^\w\s/-]", "", x)   # remove any special character
    x = re.sub(r"\s+", " ", x) # removes any extra space
    return x

def normalize_link(link: str) -> str:
    if link is None:
        return None
    link = link.strip().lower()
    link = link.replace("http://", "https://")
    return link.rstrip("/")


def normalize_policy_category(category, heading=None, label=None):
    category_text = clean_text(category)
    heading_text = clean_text(heading)
    label_text = clean_text(label)
    combined_text = " ".join(part for part in [heading_text, label_text] if part)

    if category_text in {"parking", "additional_parking_options", "other_parking_fees", "garage_attached", "garage_detached"}:
        if "reserved" in combined_text or "assigned" in combined_text:
            return "parking_reserved"
        if "garage" in combined_text or category_text in {"garage_attached", "garage_detached"}:
            return "parking_garage"
        if "street" in combined_text or "on-street" in combined_text or "on street" in combined_text:
            return "parking_street"
        if "covered" in combined_text or "carport" in combined_text:
            return "parking_covered"
        if "surface lot" in combined_text:
            return "parking_surface_lot"
        return "parking"

    return category_text


def normalize_availability(value):
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")

    text = str(value).strip()
    if not text or text.lower() in {"none", "nan", "nat"}:
        return None

    match = re.search(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b", text)
    if match:
        return match.group(0)

    return text


def clean_listing(df):
    df["max_occupants"] = (
        df["max_occupants"]
        .astype(str)
        .str.extract(r"(\d+)", expand=False)
    )
    df["max_occupants"] = pd.to_numeric(df["max_occupants"], errors="coerce")
    df["max_occupants"] = df["max_occupants"].astype("Int64")
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["availability"] = df["availability"].apply(normalize_availability)
    return df

def main(housing_info):
    return load_housing_info(housing_info)













        
    
