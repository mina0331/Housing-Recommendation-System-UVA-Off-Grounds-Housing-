import os
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, MetaData, Table, text
from sqlalchemy.dialects.postgresql import insert

load_dotenv()


def get_db_host():
    run_env = os.getenv("RUN_ENV", "local")
    if run_env == "docker":
        return "postgres"
    return "localhost"


def get_engine():
    user = os.getenv("POSTGRES_USER")
    password = os.getenv("POSTGRES_PASSWORD")
    db = os.getenv("POSTGRES_DB")
    port = os.getenv("POSTGRES_PORT", "5432")
    host = os.getenv("POSTGRES_HOST", get_db_host())

    return create_engine(
        f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{db}"
    )


def upsert_dataframe(df, table_name, engine, conflict_cols, schema="public"):
    if df.empty:
        print(f"{table_name}: empty dataframe, skipping")
        return

    df = df.where(pd.notnull(df), None)

    metadata = MetaData()
    table = Table(table_name, metadata, autoload_with=engine, schema=schema)

    rows = df.to_dict(orient="records")
    stmt = insert(table).values(rows)

    update_cols = {
        c.name: stmt.excluded[c.name]
        for c in table.columns
        if c.name not in conflict_cols and not c.primary_key
    }

    stmt = stmt.on_conflict_do_update(
        index_elements=conflict_cols,
        set_=update_cols
    )

    with engine.begin() as conn:
        conn.execute(stmt)

    print(f"{table_name}: upserted {len(df)} rows")


def sync_property_table(df_property, engine, schema="public"):
    if df_property.empty:
        print("property: scraped dataframe is empty, skipping sync")
        return

    df_property = df_property.where(pd.notnull(df_property), None)

    metadata = MetaData()
    table = Table("property", metadata, autoload_with=engine, schema=schema)

    rows = df_property.to_dict(orient="records")
    stmt = insert(table).values(rows)

    update_cols = {
        c.name: stmt.excluded[c.name]
        for c in table.columns
        if c.name != "link" and not c.primary_key
    }

    stmt = stmt.on_conflict_do_update(
        index_elements=["link"],
        set_=update_cols
    )

    current_urls = set(df_property["link"].dropna())

    with engine.begin() as conn:
        # upsert current properties
        conn.execute(stmt)

        # get existing URLs from DB
        result = conn.execute(text(f"SELECT link FROM {schema}.property"))
        db_urls = {row[0] for row in result if row[0] is not None}

        # find inactive ones
        inactive_urls = list(db_urls - current_urls)

        if inactive_urls:
            conn.execute(
                text(f"""
                    DELETE FROM {schema}.property
                    WHERE link = ANY(:inactive_urls)
                """),
                {"inactive_urls": inactive_urls}
            )

    print(f"property: current={len(current_urls)}, deleted_inactive={len(inactive_urls) if 'inactive_urls' in locals() else 0}")


def main(df_housing):
    engine = get_engine()

    with engine.connect() as conn:
        print(conn.execute(text("SELECT 1")).scalar())

    # -------------------------
    # 1. PROPERTY
    # -------------------------
    df_property = df_housing["property"].copy()

    # property_id should NOT be passed in
    df_property = df_property.drop(columns=["property_id"], errors="ignore")

    sync_property_table(
        df_property,
        engine=engine
    )

    # -------------------------
    # 2. FETCH property_id lookup
    # -------------------------
    property_lookup = pd.read_sql(
        text("SELECT property_id, link FROM public.property"),
        engine
    )

    # -------------------------
    # 3. LISTING
    # -------------------------
    df_listing = df_housing["listing"].copy()

    df_listing = df_listing.merge(
        property_lookup,
        on="link",
        how="left"
    )
    if df_listing["property_id"].isna().any():
        print("WARNING: Some listings did not match a property_id")

    # listing table should not receive link if schema doesn't have it
    df_listing = df_listing.drop(columns=["link"], errors="ignore")
    df_listing = df_listing.drop(columns=["listing_id"], errors="ignore")

    upsert_dataframe(
        df=df_listing,
        table_name="listing",
        engine=engine,
        conflict_cols=["property_id", "address", "bedrooms", "bathrooms", "price", "sqft", "availability", "max_occupants"]
    )

    # -------------------------
    # 4. POLICY
    # -------------------------
    df_policy = df_housing["policies"].copy()

    df_policy = df_policy.merge(
        property_lookup,
        on="link",
        how="left"
    )

    df_policy = df_policy.drop(columns=["link"], errors="ignore")
    df_policy = df_policy.drop(columns=["policy_id"], errors="ignore")

    upsert_dataframe(
        df=df_policy,
        table_name="policy",
        engine=engine,
        conflict_cols=["property_id", "label", "category"]
    )

    # -------------------------
    # 5. AMENITY
    # -------------------------
    df_amenity = df_housing["amenities"].copy()

    df_amenity = df_amenity.merge(
        property_lookup,
        on="link",
        how="left"
    )

    df_amenity = df_amenity.drop(columns=["link"], errors="ignore")

    upsert_dataframe(
        df=df_amenity,
        table_name="property_amenity",
        engine=engine,
        conflict_cols=["property_id", "amenity_name"]
    )