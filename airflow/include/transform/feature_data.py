from sqlalchemy import text

from include.load.migrate_to_db import get_engine


def create_listing_features_table(engine):
    sql = """
    DROP TABLE IF EXISTS public.listing_features;

    CREATE TABLE public.listing_features AS
    WITH listing_base AS (
        SELECT
            l.listing_id,
            l.property_id,
            l.address,
            CASE WHEN l.bedrooms::text = 'NaN' THEN NULL ELSE l.bedrooms END AS bedrooms,
            CASE WHEN l.bathrooms::text = 'NaN' THEN NULL ELSE l.bathrooms END AS bathrooms,
            CASE WHEN l.price::text = 'NaN' THEN NULL ELSE l.price END AS price,
            CASE WHEN l.sqft::text = 'NaN' THEN NULL ELSE l.sqft END AS sqft,
            l.availability,
            CASE WHEN l.max_occupants::text = 'NaN' THEN NULL ELSE l.max_occupants END AS max_occupants,
            NULLIF(BTRIM(l.availability), '') AS availability_text_raw,
            LOWER(COALESCE(BTRIM(l.availability), '')) AS availability_text,
            CASE
                WHEN l.availability IS NULL OR BTRIM(l.availability) = '' THEN NULL
                WHEN LOWER(BTRIM(l.availability)) IN (
                    'available now',
                    'available immediately',
                    'immediately',
                    'now'
                ) THEN CURRENT_DATE
                WHEN BTRIM(l.availability) ~ '^\\d{4}-\\d{2}-\\d{2}' THEN LEFT(BTRIM(l.availability), 10)::date
                WHEN BTRIM(l.availability) ~ '^\\d{1,2}/\\d{1,2}/\\d{4}$' THEN TO_DATE(BTRIM(l.availability), 'MM/DD/YYYY')
                WHEN BTRIM(l.availability) ~ '^\\d{1,2}/\\d{1,2}/\\d{2}$' THEN TO_DATE(BTRIM(l.availability), 'MM/DD/YY')
                ELSE NULL
            END AS availability_date
        FROM public.listing l
    ),
    amenity_agg AS (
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
    policy_base AS (
        SELECT
            p.property_id,
            LOWER(COALESCE(p.label, '')) AS label_text,
            LOWER(COALESCE(p.category, '')) AS category_text,
            LOWER(COALESCE(p.frequency, '')) AS frequency_text,
            CASE WHEN p.amount::text = 'NaN' THEN NULL ELSE p.amount END AS amount,
            COALESCE(p.is_included, FALSE) AS is_included,
            COALESCE(p.is_varies, FALSE) AS is_varies,
            COALESCE(p.is_usage_based, FALSE) AS is_usage_based
        FROM public.policy p
    ),
    policy_agg AS (
        SELECT
            p.property_id,
            SUM(
                CASE
                    WHEN p.frequency_text = 'monthly'
                         AND p.amount IS NOT NULL
                         AND NOT (
                             p.category_text = 'parking'
                             OR p.category_text LIKE '%parking%'
                             OR p.category_text = 'pet_fees'
                             OR p.label_text LIKE '%pet%'
                             OR p.category_text IN ('personalized_addons', 'storage', 'other_storage_fees', 'situational')
                         )
                    THEN p.amount
                    ELSE 0
                END
            ) AS mandatory_monthly_fees,
            SUM(
                CASE
                    WHEN (
                             p.frequency_text IN ('one_time', 'occurrence', 'lease')
                             OR p.category_text = 'one_time_basics'
                         )
                         AND p.amount IS NOT NULL
                         AND NOT (
                             p.label_text LIKE '%deposit%'
                             OR (
                                 p.label_text LIKE '%application%'
                                 AND p.label_text LIKE '%fee%'
                             )
                             OR p.category_text = 'pet_fees'
                             OR p.label_text LIKE '%pet%'
                             OR p.category_text = 'situational'
                         )
                    THEN p.amount
                    ELSE 0
                END
            ) AS mandatory_one_time_fees,
            SUM(
                CASE
                    WHEN p.frequency_text = 'monthly'
                         AND p.amount IS NOT NULL
                         AND p.category_text = 'utilities'
                    THEN p.amount
                    ELSE 0
                END
            ) AS utility_fee_monthly,
            SUM(
                CASE
                    WHEN p.frequency_text = 'monthly'
                         AND p.amount IS NOT NULL
                         AND p.category_text IN ('personalized_addons', 'storage', 'other_storage_fees')
                    THEN p.amount
                    ELSE 0
                END
            ) AS optional_addon_monthly,
            MAX(
                CASE
                    WHEN p.label_text LIKE '%deposit%'
                         AND p.amount IS NOT NULL
                    THEN p.amount
                    ELSE NULL
                END
            ) AS security_deposit,
            MAX(
                CASE
                    WHEN p.label_text LIKE '%application%'
                         AND p.label_text LIKE '%fee%'
                         AND p.amount IS NOT NULL
                    THEN p.amount
                    ELSE NULL
                END
            ) AS application_fee,
            MAX(
                CASE
                    WHEN (
                        p.category_text = 'pet_fees'
                        OR p.label_text LIKE '%pet%'
                    )
                    AND p.label_text LIKE '%fee%'
                    AND p.amount IS NOT NULL
                    THEN p.amount
                    ELSE NULL
                END
            ) AS pet_fee_one_time,
            MAX(
                CASE
                    WHEN (
                        p.category_text = 'pet_fees'
                        OR p.label_text LIKE '%pet%'
                    )
                    AND p.label_text LIKE '%rent%'
                    AND p.amount IS NOT NULL
                    THEN p.amount
                    ELSE NULL
                END
            ) AS pet_rent_monthly,
            MAX(
                CASE
                    WHEN p.frequency_text = 'monthly'
                         AND p.amount IS NOT NULL
                         AND (
                             p.category_text = 'parking'
                             OR p.category_text LIKE 'parking%'
                             OR p.label_text LIKE '%parking%'
                         )
                    THEN p.amount
                    ELSE NULL
                END
            ) AS parking_fee_monthly,
            MAX(
                CASE
                    WHEN (
                        p.category_text = 'parking'
                        OR p.category_text LIKE 'parking%'
                        OR p.label_text LIKE '%parking%'
                    )
                    THEN 1
                    ELSE 0
                END
            ) AS has_parking_policy,
            MAX(
                CASE
                    WHEN (
                        p.category_text = 'parking'
                        OR p.category_text LIKE 'parking%'
                        OR p.label_text LIKE '%parking%'
                    )
                    AND (
                        p.label_text LIKE '%no fees%'
                        OR p.is_included
                        OR COALESCE(p.amount, -1) = 0
                    )
                    THEN 1
                    ELSE 0
                END
            ) AS has_free_parking,
            MAX(
                CASE
                    WHEN p.category_text = 'parking_garage'
                         OR p.label_text LIKE '%garage%'
                    THEN 1
                    ELSE 0
                END
            ) AS has_garage_parking,
            MAX(
                CASE
                    WHEN p.category_text = 'parking_street'
                         OR p.label_text LIKE '%street%'
                    THEN 1
                    ELSE 0
                END
            ) AS has_street_parking,
            MAX(
                CASE
                    WHEN p.category_text = 'parking_reserved'
                         OR p.label_text LIKE '%reserved%'
                         OR p.label_text LIKE '%assigned%'
                    THEN 1
                    ELSE 0
                END
            ) AS has_reserved_parking,
            MAX(
                CASE
                    WHEN p.category_text = 'parking_covered'
                         OR p.label_text LIKE '%covered%'
                         OR p.label_text LIKE '%carport%'
                    THEN 1
                    ELSE 0
                END
            ) AS has_covered_parking,
            MAX(
                CASE
                    WHEN p.category_text = 'parking_surface_lot'
                         OR p.label_text LIKE '%surface lot%'
                    THEN 1
                    ELSE 0
                END
            ) AS has_surface_lot_parking,
            MAX(
                CASE
                    WHEN p.category_text IN ('dogs', 'cats', 'other_pets')
                         OR p.label_text LIKE '%pets allowed%'
                    THEN 1
                    ELSE 0
                END
            ) AS pets_allowed,
            MAX(
                CASE
                    WHEN p.category_text = 'cats'
                         OR p.label_text LIKE '%cats allowed%'
                    THEN 1
                    ELSE 0
                END
            ) AS cats_allowed,
            MAX(
                CASE
                    WHEN p.category_text = 'dogs'
                         OR p.label_text LIKE '%dogs allowed%'
                    THEN 1
                    ELSE 0
                END
            ) AS dogs_allowed,
            MAX(
                CASE
                    WHEN p.category_text = 'utilities'
                         AND (
                             p.label_text LIKE '%internet%'
                             OR p.label_text LIKE '%wifi%'
                         )
                         AND p.is_included
                    THEN 1
                    ELSE 0
                END
            ) AS internet_included,
            MAX(
                CASE
                    WHEN p.category_text = 'utilities'
                         AND p.label_text LIKE '%trash%'
                         AND p.is_included
                    THEN 1
                    ELSE 0
                END
            ) AS trash_included,
            MAX(
                CASE
                    WHEN p.category_text = 'utilities'
                         AND p.label_text LIKE '%water%'
                         AND p.is_included
                    THEN 1
                    ELSE 0
                END
            ) AS water_included,
            MAX(
                CASE
                    WHEN p.category_text = 'utilities'
                         AND p.label_text LIKE '%electric%'
                         AND p.is_usage_based
                    THEN 1
                    ELSE 0
                END
            ) AS electric_usage_based,
            SUM(CASE WHEN p.is_included THEN 1 ELSE 0 END) AS included_policy_count,
            MAX(CASE WHEN p.is_varies THEN 1 ELSE 0 END) AS has_variable_fees,
            MAX(CASE WHEN p.is_usage_based THEN 1 ELSE 0 END) AS has_usage_based_fees
        FROM policy_base p
        GROUP BY p.property_id
    )
    SELECT
        lb.listing_id,
        lb.property_id,
        pr.property_name,
        pr.housing_type,
        pr.distance,
        pr.link,
        lb.address,
        lb.bedrooms,
        lb.bathrooms,
        lb.price,
        lb.sqft,
        lb.availability,
        lb.max_occupants,
        lb.availability_date,
        CASE
            WHEN lb.price IS NOT NULL AND lb.sqft IS NOT NULL AND lb.sqft > 0
            THEN lb.price / lb.sqft
            ELSE NULL
        END AS price_per_sqft,
        CASE
            WHEN lb.price IS NOT NULL AND lb.bedrooms IS NOT NULL AND lb.bedrooms > 0
            THEN lb.price / lb.bedrooms
            ELSE NULL
        END AS price_per_bedroom,
        CASE
            WHEN lb.bedrooms IS NOT NULL AND lb.bedrooms > 0 AND lb.bathrooms IS NOT NULL
            THEN lb.bathrooms / lb.bedrooms
            ELSE NULL
        END AS bath_bed_ratio,
        CASE
            WHEN lb.sqft IS NOT NULL AND lb.max_occupants IS NOT NULL AND lb.max_occupants > 0
            THEN lb.sqft / lb.max_occupants
            ELSE NULL
        END AS sqft_per_occupant,
        CASE
            WHEN lb.bedrooms IS NOT NULL AND lb.max_occupants IS NOT NULL AND lb.max_occupants > 0
            THEN lb.bedrooms / lb.max_occupants
            ELSE NULL
        END AS bedrooms_per_occupant,
        CASE
            WHEN lb.availability_text IN (
                'available now',
                'available immediately',
                'immediately',
                'now'
            ) THEN TRUE
            WHEN lb.availability_date IS NULL THEN NULL
            WHEN lb.availability_date <= CURRENT_DATE THEN TRUE
            ELSE FALSE
        END AS is_available_now,
        CASE
            WHEN lb.availability_text IN (
                'available now',
                'available immediately',
                'immediately',
                'now'
            ) THEN 0
            WHEN lb.availability_date IS NULL THEN NULL
            ELSE (lb.availability_date - CURRENT_DATE)
        END AS days_until_available,
        CASE
            WHEN lb.availability_date IS NOT NULL THEN TRUE
            ELSE FALSE
        END AS has_availability_date,
        CASE
            WHEN lb.availability_text IN (
                'contact property',
                'call for availability',
                'contact for availability'
            ) THEN TRUE
            ELSE FALSE
        END AS availability_requires_contact,
        CASE
            WHEN lb.availability_text IN ('not available', 'unavailable') THEN TRUE
            ELSE FALSE
        END AS availability_not_available,
        COALESCE(a.amenity_count, 0) AS amenity_count,
        (COALESCE(a.has_pool, 0) = 1) AS has_pool,
        (COALESCE(a.has_gym, 0) = 1) AS has_gym,
        (COALESCE(a.has_laundry_in_unit, 0) = 1) AS has_laundry_in_unit,
        (COALESCE(a.has_laundry_shared, 0) = 1) AS has_laundry_shared,
        CASE
            WHEN COALESCE(a.has_parking, 0) = 1
                 OR COALESCE(pol.has_parking_policy, 0) = 1
                 OR COALESCE(pol.has_garage_parking, 0) = 1
                 OR COALESCE(pol.has_street_parking, 0) = 1
                 OR COALESCE(pol.has_reserved_parking, 0) = 1
                 OR COALESCE(pol.has_covered_parking, 0) = 1
                 OR COALESCE(pol.has_surface_lot_parking, 0) = 1
                 OR LOWER(COALESCE(pr.description, '')) LIKE '% parking%'
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%parking %'
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%off-street%'
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%on-street%'
            THEN TRUE
            ELSE FALSE
        END AS has_parking,
        CASE
            WHEN COALESCE(pol.has_free_parking, 0) = 1
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%parking is free%'
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%free parking%'
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%included parking%'
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%parking included%'
            THEN TRUE
            ELSE FALSE
        END AS has_free_parking,
        CASE
            WHEN COALESCE(pol.has_garage_parking, 0) = 1
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%garage%'
            THEN TRUE
            ELSE FALSE
        END AS has_garage_parking,
        CASE
            WHEN COALESCE(pol.has_street_parking, 0) = 1
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%street parking%'
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%on-street%'
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%on street%'
            THEN TRUE
            ELSE FALSE
        END AS has_street_parking,
        CASE
            WHEN COALESCE(pol.has_reserved_parking, 0) = 1
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%reserved parking%'
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%reserved spaces%'
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%assigned spaces%'
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%assigned spots%'
            THEN TRUE
            ELSE FALSE
        END AS has_reserved_parking,
        CASE
            WHEN COALESCE(pol.has_covered_parking, 0) = 1
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%covered parking%'
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%carport%'
            THEN TRUE
            ELSE FALSE
        END AS has_covered_parking,
        CASE
            WHEN COALESCE(pol.has_surface_lot_parking, 0) = 1
                 OR LOWER(COALESCE(pr.description, '')) LIKE '%surface lot%'
            THEN TRUE
            ELSE FALSE
        END AS has_surface_lot_parking,
        (COALESCE(a.has_pet_friendly, 0) = 1) AS has_pet_friendly,
        (COALESCE(a.has_balcony_patio_deck, 0) = 1) AS has_balcony_patio_deck,
        (COALESCE(a.has_air_conditioning, 0) = 1) AS has_air_conditioning,
        (COALESCE(a.has_heating, 0) = 1) AS has_heating,
        (COALESCE(a.has_internet_wifi, 0) = 1) AS has_internet_wifi,
        (COALESCE(a.has_furnished, 0) = 1) AS has_furnished,
        (COALESCE(a.has_storage, 0) = 1) AS has_storage,
        (COALESCE(a.has_outdoor_space, 0) = 1) AS has_outdoor_space,
        (COALESCE(a.has_appliances_kitchen, 0) = 1) AS has_appliances_kitchen,
        (COALESCE(a.has_flooring, 0) = 1) AS has_flooring,
        (COALESCE(a.has_accessibility, 0) = 1) AS has_accessibility,
        (COALESCE(a.has_security_access, 0) = 1) AS has_security_access,
        (COALESCE(a.has_workspace_business, 0) = 1) AS has_workspace_business,
        (COALESCE(a.has_package_mail, 0) = 1) AS has_package_mail,
        (COALESCE(a.has_transportation, 0) = 1) AS has_transportation,
        (COALESCE(a.has_sports_recreation, 0) = 1) AS has_sports_recreation,
        (COALESCE(a.has_utilities_included, 0) = 1) AS has_utilities_included,
        (COALESCE(a.has_management_services, 0) = 1) AS has_management_services,
        CASE
            WHEN COALESCE(a.has_laundry_in_unit, 0) = 1
                 OR COALESCE(a.has_laundry_shared, 0) = 1
            THEN TRUE
            ELSE FALSE
        END AS has_any_laundry,
        COALESCE(pol.mandatory_monthly_fees, 0) AS mandatory_monthly_fees,
        COALESCE(pol.utility_fee_monthly, 0) AS utility_fee_monthly,
        COALESCE(pol.parking_fee_monthly, 0) AS parking_fee_monthly,
        COALESCE(pol.pet_rent_monthly, 0) AS pet_rent_monthly,
        COALESCE(pol.optional_addon_monthly, 0) AS optional_addon_monthly,
        COALESCE(pol.mandatory_one_time_fees, 0) AS mandatory_one_time_fees,
        pol.security_deposit,
        pol.application_fee,
        pol.pet_fee_one_time,
        (COALESCE(pol.pets_allowed, 0) = 1) AS pets_allowed,
        (COALESCE(pol.cats_allowed, 0) = 1) AS cats_allowed,
        (COALESCE(pol.dogs_allowed, 0) = 1) AS dogs_allowed,
        (COALESCE(pol.internet_included, 0) = 1) AS internet_included,
        (COALESCE(pol.trash_included, 0) = 1) AS trash_included,
        (COALESCE(pol.water_included, 0) = 1) AS water_included,
        (COALESCE(pol.electric_usage_based, 0) = 1) AS electric_usage_based,
        COALESCE(pol.included_policy_count, 0) AS included_policy_count,
        (COALESCE(pol.has_variable_fees, 0) = 1) AS has_variable_fees,
        (COALESCE(pol.has_usage_based_fees, 0) = 1) AS has_usage_based_fees,
        CASE
            WHEN lb.price IS NOT NULL
            THEN lb.price + COALESCE(pol.mandatory_monthly_fees, 0)
            ELSE NULL
        END AS total_monthly_cost,
        COALESCE(pol.security_deposit, 0)
        + COALESCE(pol.application_fee, 0)
        + COALESCE(pol.mandatory_one_time_fees, 0) AS move_in_cost,
        COALESCE(a.has_pet_friendly, 0)
        + COALESCE(pol.pets_allowed, 0)
        + COALESCE(pol.cats_allowed, 0)
        + COALESCE(pol.dogs_allowed, 0) AS pet_friendliness_score,
        COALESCE(pol.internet_included, 0)
        + COALESCE(pol.trash_included, 0)
        + COALESCE(pol.water_included, 0)
        - COALESCE(pol.electric_usage_based, 0) AS utility_convenience_score,
        (lb.price IS NULL) AS missing_price,
        (lb.sqft IS NULL) AS missing_sqft,
        (lb.bedrooms IS NULL) AS missing_bedrooms,
        (lb.bathrooms IS NULL) AS missing_bathrooms,
        (lb.availability IS NULL) AS missing_availability,
        CURRENT_TIMESTAMP AS feature_generated_at
    FROM listing_base lb
    JOIN public.property pr
      ON lb.property_id = pr.property_id
    LEFT JOIN amenity_agg a
      ON lb.property_id = a.property_id
    LEFT JOIN policy_agg pol
      ON lb.property_id = pol.property_id;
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
