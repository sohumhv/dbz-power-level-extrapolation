-- TODO (Milestone 3): Build the staging model for AI-extracted battles.
--
-- Hints:
--   1. Start with: with source as (select * from source('raw', 'raw_battles')) wrapped in double-curly Jinja braces.
--   2. Standardize fighter names (trim, case-normalization) so they join cleanly
--      against stg_power_levels.character_name.
--   3. Map saga names to chronological saga_index (1..7) using a CASE WHEN expression.
--   4. Filter or flag clean 1v1 decisive battles (is_1v1_fair = true) for ordinal ML validation.
--   5. Add tests in a companion stg_battles.yml file (unique battle_id, not_null winner/loser,
--      accepted_values for outcome_type).
with source as (

    select * from {{ source('raw', 'raw_battles') }}

),
cleaned as (
    select
        row_number() over () as battle_id,
        trim(saga) as saga_detail, 
        case
            when trim(saga) in ('Emperor Pilaf Saga', 'Tournament Saga', 'Red Ribbon Army Saga', 'Fortuneteller Baba Saga', 'Tien Shinhan Saga', 'King Piccolo Saga', 'Piccolo Jr. Saga') then 'Dragon Ball'
            when trim(saga) in ('Raditz Saga', 'Vegeta Saga') then 'Saiyan Saga'
            when trim(saga) in ('Namek Saga', 'Captain Ginyu Saga', 'Frieza Saga') then 'Frieza Saga'
            when trim(saga) in ('Trunks Saga', 'Androids Saga') then 'Androids Saga'
            when trim(saga) in ('Imperfect Cell Saga', 'Perfect Cell Saga', 'Cell Games Saga') then 'Cell Saga'
            else 'Majin Buu Saga' end as saga,
        case trim(winner)
            when 'Tien Shinhan' then 'Tien'
            when 'Piccolo Jr.' then 'Piccolo'
            when 'Android 20' then 'Dr. Gero'
            when 'Cell (Perfect Form)' then 'Cell'
            when 'Cell (Super Perfect Form)' then 'Cell'
            when 'Majin Vegeta' then 'Vegeta'
            else trim(winner)
        end as winner,
        case trim(loser)
            when 'Tien Shinhan' then 'Tien'
            when 'Piccolo Jr.' then 'Piccolo'
            when 'Android 20' then 'Dr. Gero'
            when 'Cell (Perfect Form)' then 'Cell'
            when 'Cell (Super Perfect Form)' then 'Cell'
            when 'Majin Vegeta' then 'Vegeta'
            else trim(loser)
        end as loser,            
        trim(winner_form) as winner_form,
        trim(loser_form) as loser_form,
        outcome_type,
        is_1v1_fair,
        is_fodder_stomp
    from source
    where winner is not null
      and loser is not null

),
enriched as (
    select *,
    case saga when 'Dragon Ball' then 1
                when 'Saiyan Saga' then 2
                when 'Frieza Saga' then 3
                when 'Androids Saga' then 4
                when 'Cell Saga' then 5
                when 'Majin Buu Saga' then 6
                else 7 end as saga_index
                from cleaned
)
select * from enriched