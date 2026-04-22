from sqlalchemy import create_engine, text
from include.load.migrate_to_db import get_engine


def create_listing_features_table(engine):
    sql = """
    DROP TABLE IF EXISTS public.listing_features;

    CREATE TABLE public.listing_features AS
    WITH amenity_agg AS (
        SELECT
            pa.property_id,
            COUNT(DISTINCT pa.amenity_name) AS amenity_count,

            MAX(CASE WHEN pa.amenity_name = 'pool' THEN 1 ELSE 0 END) AS has_pool,
            MAX(CASE WHEN pa.amenity_name = 'gym' THEN 1 ELSE 0 END) AS has_gym,
            MAX(CASE WHEN pa.amenity_name = 'laundry_in_unit' THEN 1 ELSE 0 END) AS has_laundry_in_unit,
            MAX(CASE WHEN pa.amenity_name = 'laundry_shared' THEN 1 ELSE 0 END) AS has_laundry_shared,
            MAX(CASE WHEN pa.amenity_name = 'parking' THEN 1 ELSE 0 END) AS has_parking,
            MAX(CASE WHEN pa.amenity_name = 'pet_friendly' THEN 1 ELSE 0 END) AS has_pet_friendly,
            MAX(CASE WHEN pa.amenity_name = 'balcony_patio_deck' THEN 1 ELSE 0 END) AS has_balcony_patio_deck,
            MAX(CASE WHEN pa.amenity_name = 'air_conditioning' THEN 1 ELSE 0 END) AS has_air_conditioning,
            MAX(CASE WHEN pa.amenity_name = 'heating' THEN 1 ELSE 0 END) AS has_heating,
            MAX(CASE WHEN pa.amenity_name = 'internet_wifi' THEN 1 ELSE 0 END) AS has_internet_wifi,
            MAX(CASE WHEN pa.amenity_name = 'furnished' THEN 1 ELSE 0 END) AS has_furnished,
            MAX(CASE WHEN pa.amenity_name = 'storage' THEN 1 ELSE 0 END) AS has_storage,
            MAX(CASE WHEN pa.amenity_name = 'outdoor_space' THEN 1 ELSE 0 END) AS has_outdoor_space,
            MAX(CASE WHEN pa.amenity_name = 'appliances_kitchen' THEN 1 ELSE 0 END) AS has_appliances_kitchen,
            MAX(CASE WHEN pa.amenity_name = 'flooring' THEN 1 ELSE 0 END) AS has_flooring,
            MAX(CASE WHEN pa.amenity_name = 'accessibility' THEN 1 ELSE 0 END) AS has_accessibility,
            MAX(CASE WHEN pa.amenity_name = 'security_access' THEN 1 ELSE 0 END) AS has_security_access,
            MAX(CASE WHEN pa.amenity_name = 'workspace_business' THEN 1 ELSE 0 END) AS has_workspace_business,
            MAX(CASE WHEN pa.amenity_name = 'package_mail' THEN 1 ELSE 0 END) AS has_package_mail,
            MAX(CASE WHEN pa.amenity_name = 'transportation' THEN 1 ELSE 0 END) AS has_transportation,
            MAX(CASE WHEN pa.amenity_name = 'sports_recreation' THEN 1 ELSE 0 END) AS has_sports_recreation,
            MAX(CASE WHEN pa.amenity_name = 'utilities_included' THEN 1 ELSE 0 END) AS has_utilities_included,
            MAX(CASE WHEN pa.amenity_name = 'management_services' THEN 1 ELSE 0 END) AS has_management_services
        FROM public.property_amenity pa
        GROUP BY pa.property_id
    ),
    policy_agg AS (
        SELECT
            p.property_id,

            SUM(
                CASE
                    WHEN LOWER(COALESCE(p.frequency, '')) = 'monthly'
                         AND p.amount IS NOT NULL
                    THEN p.amount
                    ELSE 0
                END
            ) AS total_known_monthly_fees,

            SUM(
                CASE
                    WHEN LOWER(COALESCE(p.frequency, '')) IN  ('one_time', 'occurrence', 'lease')
                         AND p.amount IS NOT NULL
                    THEN p.amount
                    ELSE 0
                END
            ) AS total_known_one_time_fees,

            MAX(
                CASE
                    WHEN LOWER(COALESCE(p.label, '')) LIKE '%deposit%'
                         AND p.amount IS NOT NULL
                    THEN p.amount
                    ELSE NULL
                END
            ) AS deposit_amount,

            MAX(
                CASE
                    WHEN LOWER(COALESCE(p.label, '')) LIKE '%application%'
                         AND LOWER(COALESCE(p.label, '')) LIKE '%fee%'
                         AND p.amount IS NOT NULL
                    THEN p.amount
                    ELSE NULL
                END
            ) AS application_fee,

            MAX(
                CASE
                    WHEN LOWER(COALESCE(p.label, '')) LIKE '%pet%'
                         AND LOWER(COALESCE(p.label, '')) LIKE '%fee%'
                         AND p.amount IS NOT NULL
                    THEN p.amount
                    ELSE NULL
                END
            ) AS pet_fee_amount,

            MAX(
                CASE
                    WHEN LOWER(COALESCE(p.label, '')) LIKE '%pet%'
                         AND LOWER(COALESCE(p.label, '')) LIKE '%rent%'
                         AND p.amount IS NOT NULL
                    THEN p.amount
                    ELSE NULL
                END
            ) AS pet_rent_amount,

            SUM(CASE WHEN COALESCE(p.is_included, FALSE) THEN 1 ELSE 0 END) AS included_policy_count,
            MAX(CASE WHEN COALESCE(p.is_varies, FALSE) THEN 1 ELSE 0 END) AS has_variable_fees,
            MAX(CASE WHEN COALESCE(p.is_usage_based, FALSE) THEN 1 ELSE 0 END) AS has_usage_based_fees
        FROM public.policy p
        GROUP BY p.property_id
    )
    SELECT
        l.listing_id,
        l.property_id,

        pr.property_name,
        pr.housing_type,
        pr.distance,
        pr.link,
        l.address,
        l.bedrooms,
        l.bathrooms,
        l.price,
        l.sqft,
        l.availability,
        l.max_occupants,

        CASE
            WHEN l.price IS NOT NULL AND l.sqft IS NOT NULL AND l.sqft > 0
            THEN l.price / l.sqft
            ELSE NULL
        END AS price_per_sqft,

        CASE
            WHEN l.bedrooms IS NOT NULL AND l.bedrooms > 0 AND l.bathrooms IS NOT NULL
            THEN l.bathrooms / l.bedrooms
            ELSE NULL
        END AS bath_bed_ratio,

        CASE
            WHEN l.sqft IS NOT NULL AND l.max_occupants IS NOT NULL AND l.max_occupants > 0
            THEN l.sqft / l.max_occupants
            ELSE NULL
        END AS sqft_per_occupant,

        CASE
            WHEN l.bedrooms IS NOT NULL AND l.max_occupants IS NOT NULL AND l.max_occupants > 0
            THEN l.bedrooms / l.max_occupants
            ELSE NULL
        END AS bedrooms_per_occupant,

        CASE
          WHEN l.availability IS NULL THEN NULL
          WHEN NULLIF(l.availability, '')::date <= CURRENT_DATE THEN TRUE
          ELSE FALSE
        END AS is_available_now,
        
        CASE
          WHEN l.availability IS NULL THEN NULL
          ELSE (NULLIF(l.availability, '')::date - CURRENT_DATE)
        END AS days_until_available,

        LENGTH(COALESCE(pr.description, '')) AS description_length,

        COALESCE(a.amenity_count, 0) AS amenity_count,
        COALESCE(a.has_pool, 0) AS has_pool,
        COALESCE(a.has_gym, 0) AS has_gym,
        COALESCE(a.has_laundry_in_unit, 0) AS has_laundry_in_unit,
        COALESCE(a.has_laundry_shared, 0) AS has_laundry_shared,
        COALESCE(a.has_parking, 0) AS has_parking,
        COALESCE(a.has_pet_friendly, 0) AS has_pet_friendly,
        COALESCE(a.has_balcony_patio_deck, 0) AS has_balcony_patio_deck,
        COALESCE(a.has_air_conditioning, 0) AS has_air_conditioning,
        COALESCE(a.has_heating, 0) AS has_heating,
        COALESCE(a.has_internet_wifi, 0) AS has_internet_wifi,
        COALESCE(a.has_furnished, 0) AS has_furnished,
        COALESCE(a.has_storage, 0) AS has_storage,
        COALESCE(a.has_outdoor_space, 0) AS has_outdoor_space,
        COALESCE(a.has_appliances_kitchen, 0) AS has_appliances_kitchen,
        COALESCE(a.has_flooring, 0) AS has_flooring,
        COALESCE(a.has_accessibility, 0) AS has_accessibility,
        COALESCE(a.has_security_access, 0) AS has_security_access,
        COALESCE(a.has_workspace_business, 0) AS has_workspace_business,
        COALESCE(a.has_package_mail, 0) AS has_package_mail,
        COALESCE(a.has_transportation, 0) AS has_transportation,
        COALESCE(a.has_sports_recreation, 0) AS has_sports_recreation,
        COALESCE(a.has_utilities_included, 0) AS has_utilities_included,
        COALESCE(a.has_management_services, 0) AS has_management_services,

        COALESCE(pol.total_known_monthly_fees, 0) AS total_known_monthly_fees,
        COALESCE(pol.total_known_one_time_fees, 0) AS total_known_one_time_fees,
        pol.deposit_amount,
        pol.application_fee,
        pol.pet_fee_amount,
        pol.pet_rent_amount,
        COALESCE(pol.included_policy_count, 0) AS included_policy_count,
        COALESCE(pol.has_variable_fees, 0) AS has_variable_fees,
        COALESCE(pol.has_usage_based_fees, 0) AS has_usage_based_fees,

        (l.price IS NULL) AS missing_price,
        (l.sqft IS NULL) AS missing_sqft,
        (l.bedrooms IS NULL) AS missing_bedrooms,
        (l.bathrooms IS NULL) AS missing_bathrooms,
        (l.availability IS NULL) AS missing_availability,

        CURRENT_TIMESTAMP AS feature_generated_at

    FROM public.listing l
    JOIN public.property pr
      ON l.property_id = pr.property_id
    LEFT JOIN amenity_agg a
      ON l.property_id = a.property_id
    LEFT JOIN policy_agg pol
      ON l.property_id = pol.property_id;
    """

    with engine.begin() as conn:
        conn.execute(text(sql))
        conn.execute(text("""
            ALTER TABLE public.listing_features
            ADD PRIMARY KEY (listing_id);
        """))
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_listing_features_property_id
            ON public.listing_features(property_id);
        """))


def main():
    engine = get_engine()
    create_listing_features_table(engine)
    print("listing_features created successfully")

if __name__ == "__main__":
    main()
    print("listing_features created successfully")