import os
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import bindparam, create_engine, delete, MetaData, Table, text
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
    df = df.drop_duplicates(subset=conflict_cols).reset_index(drop=True)

    metadata = MetaData()
    table = Table(table_name, metadata, autoload_with=engine, schema=schema)

    rows = df.to_dict(orient="records")
    stmt = insert(table).values(rows)

    update_cols = {
        c.name: stmt.excluded[c.name]
        for c in table.columns
        if c.name not in conflict_cols and not c.primary_key
    }
    if update_cols:
        stmt = stmt.on_conflict_do_update(
            index_elements=conflict_cols,
            set_=update_cols
        )
    else:
        stmt = stmt.on_conflict_do_nothing(
            index_elements=conflict_cols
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
    if update_cols:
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


def sync_listing_table(df_listing, engine, property_ids, schema="public"):
    metadata = MetaData()
    table = Table("listing", metadata, autoload_with=engine, schema=schema)

    property_ids = [
        int(property_id)
        for property_id in pd.Series(property_ids).dropna().unique().tolist()
    ]

    if not property_ids:
        print("listing: no property ids available, skipping sync")
        return

    df_listing = df_listing.where(pd.notnull(df_listing), None)
    rows = df_listing.to_dict(orient="records")

    delete_stmt = delete(table).where(
        table.c.property_id.in_(bindparam("property_ids", expanding=True))
    )

    with engine.begin() as conn:
        conn.execute(delete_stmt, {"property_ids": property_ids})
        if rows:
            conn.execute(table.insert(), rows)

    print(
        f"listing: replaced {len(rows)} rows across {len(property_ids)} properties"
    )


def sync_policy_table(df_policy, engine, property_ids, schema="public"):
    metadata = MetaData()
    table = Table("policy", metadata, autoload_with=engine, schema=schema)

    property_ids = [
        int(property_id)
        for property_id in pd.Series(property_ids).dropna().unique().tolist()
    ]

    if not property_ids:
        print("policy: no property ids available, skipping sync")
        return

    df_policy = df_policy.where(pd.notnull(df_policy), None)
    conflict_cols = ["property_id", "label", "category", "amount", "frequency"]
    df_policy = df_policy.drop_duplicates(subset=conflict_cols).reset_index(drop=True)
    rows = df_policy.to_dict(orient="records")

    delete_stmt = delete(table).where(
        table.c.property_id.in_(bindparam("property_ids", expanding=True))
    )

    with engine.begin() as conn:
        conn.execute(delete_stmt, {"property_ids": property_ids})
        if rows:
            conn.execute(table.insert(), rows)

    print(
        f"policy: replaced {len(rows)} rows across {len(property_ids)} properties"
    )


def sync_property_amenity_table(df_amenity, engine, property_ids, schema="public"):
    metadata = MetaData()
    table = Table("property_amenity", metadata, autoload_with=engine, schema=schema)

    property_ids = [
        int(property_id)
        for property_id in pd.Series(property_ids).dropna().unique().tolist()
    ]

    if not property_ids:
        print("property_amenity: no property ids available, skipping sync")
        return

    df_amenity = df_amenity.where(pd.notnull(df_amenity), None)
    conflict_cols = ["property_id", "amenity_name", "raw_value"]
    df_amenity = df_amenity.drop_duplicates(subset=conflict_cols).reset_index(drop=True)
    rows = df_amenity.to_dict(orient="records")

    delete_stmt = delete(table).where(
        table.c.property_id.in_(bindparam("property_ids", expanding=True))
    )

    with engine.begin() as conn:
        conn.execute(delete_stmt, {"property_ids": property_ids})
        if rows:
            conn.execute(table.insert(), rows)

    print(
        f"property_amenity: replaced {len(rows)} rows across {len(property_ids)} properties"
    )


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
    current_property_ids = property_lookup[
        property_lookup["link"].isin(df_property["link"])
    ]["property_id"]

    # -------------------------
    # 3. LISTING
    # -------------------------
    df_listing = df_housing["listing"].copy()
    df_listing = df_listing.replace({pd.NaT: None})
    df_listing = df_listing.where(pd.notnull(df_listing), None)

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

    sync_listing_table(
        df_listing=df_listing,
        engine=engine,
        property_ids=current_property_ids,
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
    df_policy = df_policy.where(pd.notnull(df_policy), None)

    sync_policy_table(
        df_policy=df_policy,
        engine=engine,
        property_ids=current_property_ids,
    )

    # -------------------------
    # 5. AMENITY
    # -------------------------
    df_amenity = df_housing["amenities"].copy()
    df_amenity = df_amenity.where(pd.notnull(df_amenity), None)

    df_amenity = df_amenity.merge(
        property_lookup,
        on="link",
        how="left"
    )

    df_amenity = df_amenity.drop(columns=["link"], errors="ignore")

    sync_property_amenity_table(
        df_amenity=df_amenity,
        engine=engine,
        property_ids=current_property_ids,
    )
