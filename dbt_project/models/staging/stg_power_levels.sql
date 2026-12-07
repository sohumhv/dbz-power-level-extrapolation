-- WORKING REFERENCE EXAMPLE: Starter dbt staging model.
-- Study this CTE + Jinja source() pattern before writing stg_battles.sql.
-- Note: Once raw.raw_power_levels is loaded in Milestone 2/3, adjust column names
-- below to match your exact scraped CSV columns.

with source as (

    select * from {{ source('raw', 'raw_power_levels') }}

),

parsed as (
    select
        trim(cast(section as varchar)) as section,
        trim(cast(character_raw as varchar)) as character_raw,
        trim(regexp_replace(cast(character_raw as varchar), '\s*\(.*\)$', '')) as character_base,
        coalesce(nullif(trim(cast(form_raw as varchar)), ''), 'Base') as form_or_state,
        -- Grab ONLY the first number (preserves decimals like 0.001, avoids 1,020-1,030 -> 10201030)
        try_cast(
            nullif(
                replace(regexp_extract(cast(power_level_raw as varchar), '([0-9][0-9,]*(?:\.[0-9]+)?)', 1), ',', ''),
                ''
            ) as double
        ) as power_level,
        trim(cast(source_note as varchar)) as source_note
    from source
    where character_raw is not null
      and section != 'Majin Boo’s Revival'
),
renamed_and_typed as (

    select
        row_number() over () as reading_id,
        case character_base
            when 'Freeza' then 'Frieza'
            when 'Kuririn' then 'Krillin'
            when 'Tenshinhan' then 'Tien'
            when 'Kame-Sen’nin' then 'Master Roshi'
            else character_base
        end as character_name,
        section,
        case
            when section in (
                'First Search for the Dragon Balls', 'The 21st Tenka’ichi Budōkai',
                'The Red Ribbon Army', 'The 22nd Tenka’ichi Budōkai',
                'The Battle with Piccolo Daimaō', 'The 23rd Tenka’ichi Budōkai'
            ) then 'Dragon Ball'
            when section in (
                'The Battle with Raditz', 'After the Battle with Raditz',
                'The Battle with Vegeta and Nappa'
            ) then 'Saiyan Saga'
            when section in (
                'The Battle on Planet Namek', 'The Battle with Freeza',
                'Mecha Freeza Arrives on Earth'
            ) then 'Frieza Saga'
            else 'Non-Canon'
        end as saga,
        form_or_state,
        power_level,
        log10(nullif(power_level, 0)) as log10_power_level,
        case
            when character_raw ilike '%suppressed%' and form_or_state = 'Base' then 'suppressed'
            when character_raw ilike '%heavy clothing%' and form_or_state = 'Base' then 'weighted'
            when form_or_state ilike '%Kamehameha%'
              or character_raw ilike '%Kamehameha%'
              or form_or_state ilike '%Makank%'
              or form_or_state ilike '%Masenk%' then 'technique_spike'
            else 'combat_reading'
        end as reading_category,
        case
            when section like 'DragonBall Z%' then false
            else true
        end as is_canon_saga,
        source_note
    from parsed
    where power_level is not null

)

select * from renamed_and_typed
