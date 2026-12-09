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
reassigned as (
    select
        *,
        case
            -- Fix character-page subarc mis-tags to exact chronological canon subarcs
            -- Saibamen only appear in the Vegeta Saga (manga ch. 213-216); Gemini tagged Krillin's win as Raditz Saga
            when trim(saga) = 'Raditz Saga' and trim(evidence_quote) like 'When at full strength, Krillin kills all the remaining Saibamen%' then 'Vegeta Saga'
            when trim(saga) = 'Namek Saga' and (trim(winner_form) like '%Nail%' or trim(winner_form) like '%Third Form%' or trim(winner_form) like '%Final Form%') then 'Frieza Saga'
            when trim(saga) = 'Namek Saga' and (
                trim(winner) in ('Goku', 'Guldo', 'Recoome', 'Burter', 'Jeice', 'Captain Ginyu')
                or trim(loser) in ('Goku', 'Guldo', 'Recoome', 'Burter', 'Jeice', 'Captain Ginyu')
            ) then 'Captain Ginyu Saga'
            when trim(saga) = 'Androids Saga' and trim(winner) like '%Cell%' then 'Imperfect Cell Saga'
            when trim(saga) in ('Imperfect Cell Saga', 'Perfect Cell Saga') and trim(winner) = 'Vegeta' and (trim(loser) like '%Semi-Perfect%' or trim(loser_form) like '%Semi-Perfect%') then 'Perfect Cell Saga'
            when trim(saga) in ('Imperfect Cell Saga', 'Perfect Cell Saga') and (
                trim(winner) like '%Semi-Perfect%'
                or trim(loser) like '%Semi-Perfect%'
                or trim(winner_form) like '%Semi-Perfect%'
                or trim(loser_form) like '%Semi-Perfect%'
            ) then 'Imperfect Cell Saga'
            when trim(saga) = 'Androids Saga' and trim(winner) = 'Android 16' and trim(loser) = 'Android 18' then 'Imperfect Cell Saga'
            when trim(saga) = 'Majin Buu Saga' and trim(winner) = 'Gohan' and trim(winner_form) = 'Ultimate' then 'Fusion Saga'
            when trim(saga) = 'Majin Buu Saga' and trim(winner) = 'Super Buu' then 'Fusion Saga'
            when trim(saga) = 'Babidi Saga' and trim(winner) in ('Innocent Buu', 'Majin Buu', 'Good Buu') then 'Majin Buu Saga'
            else trim(saga)
        end as canon_arc
    from source
),
cleaned as (
    select
        row_number() over () as battle_id,
        trim(saga) as saga_detail,
        canon_arc as saga,
        case
            when trim(saga) = 'Kid Buu Saga' and trim(winner) = 'Vegeta' and trim(loser) = 'Goku' and outcome_type = 'stated_superior' then 'Goku'
            when trim(saga) = 'Cell Games Saga' and trim(winner) = 'Cell (Perfect Form)' and trim(evidence_quote) like 'Only Vegeta and Future Trunks%' then 'Cell Jr.'
            -- Goku beat the masked Grandpa Gohan at Fortuneteller Baba's (Gemini reversed the winner)
            when trim(evidence_quote) like 'The last opponent is a mysterious man wearing a fox mask%' then 'Goku'
            when trim(winner) = 'Tien Shinhan' then 'Tien'
            when trim(winner) = 'Kuririn' then 'Krillin'
            when trim(winner) in ('Jackie Chun', 'Kame-Sen’nin') then 'Master Roshi'
            when trim(winner) in ('Hero', 'Hero (Kami)') then 'Kami'
            when trim(winner) = 'Mister Popo' then 'Mr. Popo'
            when trim(winner) = 'Assistant Black' then 'Staff Officer Black'
            when trim(winner) = 'Emperor Pilaf' then 'Pilaf'
            when trim(winner) in ('A Saibaman', 'Saibaiman') then 'Saibaman'
            when trim(winner) = 'Piccolo Jr.' then 'Piccolo'
            when trim(winner) = 'Android 20' then 'Dr. Gero'
            when trim(winner) = 'Mecha Frieza' then 'Frieza'
            when trim(winner) in ('Majin Buu', 'Good Buu') then 'Innocent Buu'
            when trim(winner_form) like '%Semi-Perfect%' then 'Semi-Perfect Cell'
            when trim(winner) in ('Cell (Imperfect Form)', 'Imperfect Cell', 'Future Imperfect Cell') then 'Imperfect Cell'
            when trim(winner) = 'Cell (Semi-Perfect Form)' then 'Semi-Perfect Cell'
            when trim(winner) in ('Cell (Perfect Form)', 'Cell (Super Perfect Form)', 'Super Perfect Cell') then 'Perfect Cell'
            when trim(winner) = 'Cell' then
                case trim(canon_arc)
                    when 'Imperfect Cell Saga' then 'Imperfect Cell'
                    else 'Perfect Cell'
                end
            when trim(winner) = 'Majin Vegeta' then 'Vegeta'
            else trim(winner)
        end as winner,
        case
            when trim(saga) = 'Kid Buu Saga' and trim(winner) = 'Vegeta' and trim(loser) = 'Goku' and outcome_type = 'stated_superior' then 'Vegeta'
            when trim(evidence_quote) like 'The last opponent is a mysterious man wearing a fox mask%' then 'Grandpa Gohan'
            when trim(loser) = 'Tien Shinhan' then 'Tien'
            when trim(loser) = 'Kuririn' then 'Krillin'
            when trim(loser) in ('Jackie Chun', 'Kame-Sen’nin') then 'Master Roshi'
            when trim(loser) in ('Hero', 'Hero (Kami)') then 'Kami'
            when trim(loser) = 'Mister Popo' then 'Mr. Popo'
            when trim(loser) = 'Assistant Black' then 'Staff Officer Black'
            when trim(loser) = 'Emperor Pilaf' then 'Pilaf'
            when trim(loser) in ('A Saibaman', 'Saibaiman') then 'Saibaman'
            when trim(loser) = 'Piccolo Jr.' then 'Piccolo'
            when trim(loser) = 'Android 20' then 'Dr. Gero'
            when trim(loser) = 'Mecha Frieza' then 'Frieza'
            when trim(loser) in ('Majin Buu', 'Good Buu') then 'Innocent Buu'
            when trim(loser_form) like '%Semi-Perfect%' then 'Semi-Perfect Cell'
            when trim(loser) in ('Cell (Imperfect Form)', 'Future Imperfect Cell') or trim(loser_form) = 'Imperfect Form' then 'Imperfect Cell'
            when trim(loser) = 'Cell (Semi-Perfect Form)' then 'Semi-Perfect Cell'
            when trim(loser) in ('Cell (Perfect Form)', 'Cell (Super Perfect Form)', 'Super Perfect Cell') then 'Perfect Cell'
            when trim(loser) = 'Cell' then
                case trim(canon_arc)
                    when 'Imperfect Cell Saga' then 'Imperfect Cell'
                    else 'Perfect Cell'
                end
            when trim(loser) = 'Majin Vegeta' then 'Vegeta'
            else trim(loser)
        end as loser,
        case
            -- Vegeta had not unlocked Super Saiyan yet in Trunks Saga
            when trim(canon_arc) = 'Trunks Saga' and trim(winner) = 'Vegeta' then 'Base'
            when trim(canon_arc) = 'Majin Buu Saga' and trim(winner) = 'Vegeta' and trim(loser) = 'Gohan' and outcome_type = 'stated_superior' then 'Super Saiyan 2'
            when trim(saga) = 'Cell Games Saga' and trim(winner) = 'Gohan' and trim(loser) in ('Cell Jr.', 'Perfect Cell', 'Cell (Perfect Form)', 'Cell (Super Perfect Form)') then 'Super Saiyan 2'
            when trim(saga) = 'Fusion Saga' and trim(winner) = 'Gotenks' and trim(loser) = 'Super Buu' then 'Super Saiyan 3'
            when trim(saga) = 'Fusion Saga' and trim(winner) = 'Gotenks' and trim(loser) = 'Vegeta' and trim(evidence_quote) like '%Daizenshuu 7%' then 'Super Saiyan'
            else replace(replace(trim(winner_form), 'Ōzaru', 'Great Ape'), 'Kaiō-Ken', 'Kaioken')
        end as winner_form,
        case
            when trim(loser) = 'Dabura' then 'Base'
            when trim(evidence_quote) like 'Piccolo was able to combat and gain the upper hand over Frieza in his second form%' then 'Second Form'
            when trim(canon_arc) = 'Majin Buu Saga' and trim(winner) = 'Vegeta' and trim(loser) = 'Gohan' and outcome_type = 'stated_superior' then 'Super Saiyan 2'
            else replace(replace(trim(loser_form), 'Ōzaru', 'Great Ape'), 'Kaiō-Ken', 'Kaioken')
        end as loser_form,
        case
            when trim(canon_arc) = 'Imperfect Cell Saga' and trim(winner) = 'Tien' then 'interrupted'
            when trim(saga) = 'Fusion Saga' and trim(winner) = 'Gotenks' and trim(loser) = 'Super Buu' then 'draw'
            when trim(saga) = 'Imperfect Cell Saga' and trim(winner) = 'Piccolo' and trim(loser) like '%Cell%' then 'interrupted'
            when trim(saga) = 'Cell Games Saga' and trim(winner) = 'Goku' and trim(loser) in ('Cell', 'Cell (Perfect Form)', 'Perfect Cell') then 'interrupted'
            else outcome_type
        end as outcome_type,
        case
            when trim(canon_arc) = 'King Piccolo Saga' and trim(winner) = 'Tambourine' and trim(loser) = 'Goku' then false
            -- Extraction errors found in the Dec 2026 audit: not real 1v1 results
            when trim(evidence_quote) like 'At first, the Ox-King seemed%' then false                       -- Ox-King only seemed too much; no result
            when trim(evidence_quote) like 'Roshi tried to deflect the attack%' then false                  -- Chi-Chi hit Roshi, a gag
            when trim(evidence_quote) like 'Android 16 suddenly intervenes and orders him to retreat%' then false  -- quote is about 16/Piccolo, not 17
            when trim(evidence_quote) like 'Toriyama said when speaking of the Saibaman%' then false        -- commentary, Raditz never fights Saibamen
            when trim(evidence_quote) like 'Gotenks then flies off to fight Majin Buu%' then false          -- anime-only fight, not in the manga
            when trim(canon_arc) = 'King Piccolo Saga' and trim(winner) = 'Goku' and trim(loser) = 'Yajirobe' then false
            -- Kami / Mr. Popo beat Goku in sparring BEFORE his 3 years on the Lookout; not his tournament-peak level
            when trim(canon_arc) = 'Piccolo Jr. Saga' and trim(winner) in ('Kami', 'Mr. Popo') and trim(loser) = 'Goku' then false
            when trim(winner) = 'Android 19' and trim(loser) = 'Goku' then false
            when trim(canon_arc) = 'Imperfect Cell Saga' and trim(winner) = 'Tien' then false
            when trim(canon_arc) = 'Trunks Saga' and trim(winner) in ('Future Gohan', 'King Cold') then false
            when trim(canon_arc) = 'Cell Games Saga' and trim(winner) like '%Cell%' and trim(loser) = 'Gohan' then false
            when trim(winner) like '%Super Buu%' and (trim(winner_form) like '%Absorbed%' or trim(canon_arc) = 'Kid Buu Saga') then false
            when trim(loser) like '%Super Buu%' and trim(loser_form) like '%Absorbed%' then false
            when trim(canon_arc) = 'Fusion Saga' and trim(winner) = 'Goten' and trim(loser) = 'Gohan' then false
            when trim(canon_arc) = 'Imperfect Cell Saga' and (trim(winner) in ('Vegeta', 'Future Trunks', 'Goku', 'Gohan', 'Android 18') or trim(loser) in ('Vegeta', 'Future Trunks', 'Goku', 'Gohan', 'Android 18')) then false
            when trim(canon_arc) = 'Perfect Cell Saga' and trim(winner) = 'Future Trunks' and trim(loser) like '%Semi-Perfect%' then false
            when trim(canon_arc) = 'Perfect Cell Saga' and (trim(winner) in ('Goku', 'Gohan', 'Piccolo') or trim(loser) in ('Goku', 'Gohan', 'Piccolo')) then false
            when trim(canon_arc) = 'Fusion Saga' and (trim(winner) in ('Goku', 'Vegeta') or trim(loser) in ('Goku', 'Vegeta')) then false
            when trim(saga) = 'Imperfect Cell Saga' and trim(winner) = 'Piccolo' and trim(loser) like '%Cell%' then false
            when trim(saga) = 'Cell Games Saga' and trim(winner) = 'Goku' and trim(loser) in ('Cell', 'Cell (Perfect Form)', 'Perfect Cell') then false
            when trim(saga) = 'Fusion Saga' and trim(winner) = 'Gotenks' and trim(loser) = 'Vegeta' and trim(evidence_quote) like '%think himself stronger%' then false
            else is_1v1_fair
        end as is_1v1_fair,
        is_fodder_stomp,
        trim(evidence_quote) as evidence_quote
    from reassigned
    where winner is not null
      and loser is not null
      and trim(winner) not in ('Caroni', 'Pirozhki', 'Bank Robbers', 'Idasa', 'Ikose', 'Pintar', 'Jewel', 'Killa', 'Mighty Mask', 'Van Zant', 'Smitty', 'Future Android 17', 'Future Android 18', 'Babidi', 'King Vegeta', 'Fire Mountain', 'Pterodactyl', 'Giant Fish', 'Bear Thief', 'Emperor Pilaf, Shu, and Mai', 'Upa and Puar', 'Frieza''s soldiers', '3 Namekian warriors', 'Red Ribbon Soldiers', 'Mohawked Fighter', 'Sumo Wrestler', 'Antoine the Great')
      and trim(loser) not in ('Caroni', 'Pirozhki', 'Bank Robbers', 'Idasa', 'Ikose', 'Pintar', 'Jewel', 'Killa', 'Mighty Mask', 'Van Zant', 'Smitty', 'Future Android 17', 'Future Android 18', 'Babidi', 'King Vegeta', 'Fire Mountain', 'Pterodactyl', 'Giant Fish', 'Bear Thief', 'Emperor Pilaf, Shu, and Mai', 'Upa and Puar', 'Frieza''s soldiers', '3 Namekian warriors', 'Red Ribbon Soldiers', 'Mohawked Fighter', 'Sumo Wrestler', 'Antoine the Great')
      and not (trim(canon_arc) = 'Piccolo Jr. Saga' and (trim(winner) = 'King Piccolo' or trim(loser) = 'King Piccolo'))
      and not (trim(canon_arc) = 'Imperfect Cell Saga' and (trim(winner) = 'Perfect Cell' or trim(loser) = 'Perfect Cell'))
      and not (trim(canon_arc) in ('Namek Saga', 'Captain Ginyu Saga', 'Frieza Saga', 'Trunks Saga', 'Androids Saga', 'Imperfect Cell Saga', 'Perfect Cell Saga', 'Cell Games Saga', 'Great Saiyaman Saga', 'World Tournament Saga', 'Babidi Saga', 'Majin Buu Saga', 'Fusion Saga', 'Kid Buu Saga') and (trim(winner) in ('Raditz', 'Nappa') or trim(loser) in ('Raditz', 'Nappa')))
      and not (trim(canon_arc) = 'Cell Games Saga' and (trim(winner) = 'Imperfect Cell' or trim(loser) = 'Imperfect Cell'))
      and not (trim(canon_arc) in ('Androids Saga', 'Imperfect Cell Saga', 'Perfect Cell Saga', 'Cell Games Saga', 'Great Saiyaman Saga', 'World Tournament Saga', 'Babidi Saga', 'Majin Buu Saga', 'Fusion Saga', 'Kid Buu Saga') and (trim(winner) = 'Frieza' or trim(loser) = 'Frieza'))
      and not (trim(saga) = 'Trunks Saga' and trim(winner) like '%Cell%')
      and not (trim(canon_arc) = 'Kid Buu Saga' and trim(winner) like '%Super Buu%')
      and not (trim(canon_arc) = 'Kid Buu Saga' and trim(winner) in ('Gohan', 'Gotenks', 'Piccolo', 'Krillin', 'Tien'))
      and not (trim(canon_arc) = 'Kid Buu Saga' and trim(loser) in ('Gohan', 'Gotenks', 'Piccolo', 'Krillin', 'Tien'))
      and not (trim(winner) in ('Innocent Buu', 'Good Buu', 'Majin Buu') and trim(loser) = 'Kid Buu')

),
deduped as (
    select
        row_number() over (order by battle_id) as battle_id,
        saga_detail,
        saga,
        winner,
        loser,
        winner_form,
        loser_form,
        outcome_type,
        is_1v1_fair,
        is_fodder_stomp,
        evidence_quote
    from (
        select
            *,
            row_number() over (
                partition by saga, winner, loser, winner_form, loser_form, outcome_type, is_1v1_fair
                order by battle_id
            ) as _dup_rn
        from cleaned
    )
    where _dup_rn = 1
),
enriched as (
    select *,
    case saga
        when 'Emperor Pilaf Saga' then 1
        when 'Tournament Saga' then 2
        when 'Red Ribbon Army Saga' then 3
        when 'Fortuneteller Baba Saga' then 4
        when 'Tien Shinhan Saga' then 5
        when 'King Piccolo Saga' then 6
        when 'Piccolo Jr. Saga' then 7
        when 'Raditz Saga' then 8
        when 'Vegeta Saga' then 9
        when 'Namek Saga' then 10
        when 'Captain Ginyu Saga' then 11
        when 'Frieza Saga' then 12
        when 'Trunks Saga' then 13
        when 'Androids Saga' then 14
        when 'Imperfect Cell Saga' then 15
        when 'Perfect Cell Saga' then 16
        when 'Cell Games Saga' then 17
        when 'Great Saiyaman Saga' then 18
        when 'World Tournament Saga' then 19
        when 'Babidi Saga' then 20
        when 'Majin Buu Saga' then 21
        when 'Fusion Saga' then 22
        when 'Kid Buu Saga' then 23
        else 24
    end as saga_index
    from deduped
    where not (saga = 'Piccolo Jr. Saga' and ('King Piccolo' in (winner, loser)))
      and not (saga = 'Imperfect Cell Saga' and ('Perfect Cell' in (winner, loser)))
      and not (saga = 'Perfect Cell Saga' and ('Imperfect Cell' in (winner, loser)))
      and not (saga = 'Cell Games Saga' and ('Imperfect Cell' in (winner, loser) or 'Semi-Perfect Cell' in (winner, loser)))
      -- Saibamen never appear in the Raditz Saga; this row only creates a phantom roster entry
      and not (saga = 'Raditz Saga' and 'Saibaman' in (winner, loser))
)
select * from enriched