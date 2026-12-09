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
        coalesce(
            nullif(
                replace(
                    replace(
                        replace(
                            replace(
                                replace(trim(cast(form_raw as varchar)), 'Ōzaru', 'Great Ape'),
                                'Kaiō-Ken', 'Kaioken'
                            ),
                            'Kaiō-ken', 'Kaioken'
                        ),
                        'Makankōsappō', 'Special Beam Cannon'
                    ),
                    'Masenkō', 'Masenko'
                ),
                ''
            ),
            'Base'
        ) as form_or_state,
        case
            when trim(lower(cast(power_level_raw as varchar))) like 'between %' then
                try_cast(
                    nullif(
                        replace(regexp_extract(cast(power_level_raw as varchar), 'and\s+([0-9][0-9,]*(?:\.[0-9]+)?)', 1), ',', ''),
                        ''
                    ) as double
                )
            else
                try_cast(
                    nullif(
                        replace(regexp_extract(cast(power_level_raw as varchar), '([0-9][0-9,]*(?:\.[0-9]+)?)', 1), ',', ''),
                        ''
                    ) as double
                )
        end as power_level,
        trim(cast(power_level_raw as varchar)) as power_level_raw,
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
            when 'Enma- daiō' then 'King Yemma'
            when 'Enma-daiō' then 'King Yemma'
            when 'Kaiō' then 'King Kai'
            when 'Saibaiman' then 'Saibaman'
            when 'Piccolo Daimaō' then 'King Piccolo'
            when 'Kewi' then 'Cui'
            when 'Karin' then 'Korin'
            when 'Tsuru-Sen’nin' then 'Master Shen'
            when 'God' then 'Kami'
            when 'Mūri' then 'Moori'
            when 'Pu’er' then 'Puar'
            when 'Lunch' then 'Launch'
            when 'Namu' then 'Nam'
            when 'Lan-Fan' then 'Ranfan'
            when 'Shuu' then 'Shu'
            when 'Cyborg Tao Pai-pai' then 'Mercenary Tao'
            when 'Emperor Pilaf' then 'Pilaf'
            when 'Hero' then 'Kami'
            when 'Hero (Kami)' then 'Kami'
            when 'Mister Popo' then 'Mr. Popo'
            when 'Assistant Black' then 'Staff Officer Black'
            when 'Trunks' then 'Future Trunks'
            else character_base
        end as character_name,
        section,
        case
            when section = 'First Search for the Dragon Balls' then 'Emperor Pilaf Saga'
            when section = 'The 21st Tenka’ichi Budōkai' then 'Tournament Saga'
            when section = 'The Red Ribbon Army' then 'Red Ribbon Army Saga'
            when section = 'The 22nd Tenka’ichi Budōkai' then 'Tien Shinhan Saga'
            when section = 'The Battle with Piccolo Daimaō' then 'King Piccolo Saga'
            when section = 'The 23rd Tenka’ichi Budōkai' then 'Piccolo Jr. Saga'
            when section in ('The Battle with Raditz', 'After the Battle with Raditz') then 'Raditz Saga'
            when section = 'The Battle with Vegeta and Nappa' then 'Vegeta Saga'
            when section = 'The Battle on Planet Namek' then
                case
                    when character_base in ('Captain Ginyu', 'Nail', 'Freeza', 'Mūri')
                      or character_base = 'Goku'
                      or character_raw ilike '%Recoom%'
                      or form_or_state ilike '%Recoom%' then 'Captain Ginyu Saga'
                    else 'Namek Saga'
                end
            when section = 'The Battle with Freeza' then 'Frieza Saga'
            when section = 'Mecha Freeza Arrives on Earth' then 'Trunks Saga'
            else 'Non-Canon'
        end as saga,
        form_or_state,
        -- Kaioken x3: the manga gives "17,000 to 21,000+" (ch. 230), not the calculated 24,000
        case when character_base = 'Goku' and form_or_state = 'Kaioken x3' then 21000.0 else power_level end as power_level,
        log10(nullif(case when character_base = 'Goku' and form_or_state = 'Kaioken x3' then 21000.0 else power_level end, 0)) as log10_power_level,
        case
            when character_raw ilike '%suppressed%' and form_or_state = 'Base' then 'suppressed'
            when character_raw ilike '%heavy clothing%' and form_or_state = 'Base' then 'weighted'
            when form_or_state ilike '%Kamehameha%'
              or character_raw ilike '%Kamehameha%'
              or form_or_state ilike '%Makank%'
              or form_or_state ilike '%Special Beam Cannon%'   -- names are normalised before this check
              or form_or_state ilike '%Masenk%' then 'technique_spike'
            when form_or_state = 'after attacking Raditz'
              or character_base ilike '% and %'
              or character_base ilike 'Three Warrior%'
              or character_base ilike '%Team%'
              or character_base = 'Illusion Saiyans'
              or power_level < 5 then 'excluded_noise'
            else 'combat_reading'
        end as reading_category,
        case
            when form_or_state ilike '%Ōzaru%'
              or form_or_state ilike '%Great Ape%'
              or form_or_state ilike '%Kaiō%'
              or form_or_state ilike '%Kaioken%'
              or form_or_state ilike '%Super Saiyan%'
              or form_or_state ilike '%second form%'
              or form_or_state ilike '%final form%' then true
            else false
        end as is_transformed,
        case
            when lower(power_level_raw) like '%between%'
              or lower(power_level_raw) like '%about%'
              or lower(power_level_raw) like '%approx%'
              or lower(power_level_raw) like '%over %'
              or lower(power_level_raw) like '%less than%'
              or lower(power_level_raw) like '%estim%'
              or lower(source_note) like '%calculated%'
              or lower(source_note) like '%estim%'
              or lower(form_or_state) like '%estim%'
              or (character_base = 'Goku' and power_level in (60000, 85000))
              or (character_base = 'Freeza' and power_level = 1300000) then true
            when character_base = 'Goku' and form_or_state = 'Kaioken x3' then false
            else false
        end as is_estimate,
        case
            when section like 'DragonBall Z%' or source_note ilike '%Movie%' then false
            -- Anime-only scouter readings (no manga or guidebook source); Gohan 981 is also in manga ch. 214
            when source_note ilike 'Dragon Ball Z Episode%' and form_or_state not ilike '%Special Beam Cannon%'
              and not (character_base = 'Gohan' and power_level = 981) then false
            else true
        end as is_canon_saga,
        case when character_base = 'Goku' and form_or_state = 'Kaioken x3' then 'Dragon Ball Chapter 230 (17,000 to 21,000+)' else source_note end as source_note
    from parsed
    where power_level is not null

),
expanded as (
    select * from renamed_and_typed
    union all
    select
        10000 + row_number() over () as reading_id,
        'Frieza' as character_name,
        section,
        'Namek Saga' as saga,
        form_or_state,
        power_level,
        log10_power_level,
        reading_category,
        is_transformed,
        is_estimate,
        is_canon_saga,
        source_note
    from renamed_and_typed
    where character_name = 'Frieza' and saga = 'Captain Ginyu Saga'
    union all
    select
        20000 + row_number() over () * 10 + g.ord as reading_id,
        g.member_name as character_name,
        r.section,
        'Captain Ginyu Saga' as saga,
        r.form_or_state,
        r.power_level,
        r.log10_power_level,
        'combat_reading' as reading_category,
        false as is_transformed,
        r.is_estimate,
        r.is_canon_saga,
        r.source_note
    from renamed_and_typed r
    cross join (values (1, 'Recoome'), (2, 'Jeice'), (3, 'Burter')) as g(ord, member_name)
    where r.character_name = 'Recoom, Jheese, and Butta'
)

select * from expanded
