-- WORKING REFERENCE EXAMPLE: Starter dbt staging model.
-- Study this CTE + Jinja source() pattern before writing stg_battles.sql.
-- Note: Once raw.raw_power_levels is loaded in Milestone 2/3, adjust column names
-- below to match your exact scraped CSV columns.

with source as (

    select * from {{ source('raw', 'raw_power_levels') }}

),

renamed_and_typed as (

    select
        -- Generate a deterministic surrogate key for uniqueness testing
        row_number() over () as reading_id,
        trim(cast(character_name as varchar)) as character_name,
        trim(cast(saga as varchar)) as saga,
        coalesce(nullif(trim(cast(form_or_state as varchar)), ''), 'Base') as form_or_state,
        -- Strip commas/markers like '~' before casting; invalid strings become NULL instead of crashing
        try_cast(
            regexp_replace(cast(power_level_raw as varchar), '[^0-9]', '', 'g')
            as bigint
        ) as power_level,
        log10(
            nullif(
                try_cast(
                    regexp_replace(cast(power_level_raw as varchar), '[^0-9]', '', 'g')
                    as double
                ),
                0
            )
        ) as log10_power_level
    from source
    where character_name is not null

)

select * from renamed_and_typed
