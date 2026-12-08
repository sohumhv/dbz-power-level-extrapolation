-- TODO (Milestone 3): Build the intermediate fighter-saga progression model.
--
-- Hints:
--   1. Reference upstream staging models using Jinja ref():
--        ref('stg_power_levels')
--        ref('stg_battles')
--   2. Aggregate peak power level & base power level per (character_name, saga).
--   3. Compute battle record metrics per (character_name, saga):
--        wins, losses, win_differential = wins - losses.
--   4. Use SQL window functions (SUM(...) OVER (PARTITION BY character_name ORDER BY saga_index
--      ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)) to compute cumulative PRIOR battle
--      wins/losses without leaking future saga outcomes!
--   5. Compute LAG(log10_power_level) OVER (...) to capture saga-over-saga power jumps.

with power_by_saga as (
select
    character_name,
    saga,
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
        end as saga_index,
            max(power_level) as peak_power_level,
            max(log10_power_level) as peak_log10_power_level,
            max(case when not is_transformed then power_level end) as base_power_level,
            max(case when not is_transformed then log10_power_level end) as base_log10_power_level,
            min(case when not is_estimate then 0 else 1 end) as has_estimate_only,
            avg(case when is_estimate then 0.25 else 1.0 end) as reading_weight
from {{ ref('stg_power_levels') }}
where is_canon_saga = true and reading_category = 'combat_reading'
group by character_name, saga, saga_index
),
battle_events as (
select 
    winner as character_name,
    saga,
    saga_index,
    1 as win,
    0 as loss,
    case when not is_fodder_stomp then 1 else 0 end as major_win, 0 as major_loss
from {{ ref('stg_battles') }}
union all
select
    loser as character_name,
    saga,
    saga_index,
    0 as win,
    1 as loss,
    0 as major_win, case when not is_fodder_stomp then 1 else 0 end as major_loss
from {{ ref('stg_battles') }}
),
battles_by_saga as (
    select
        character_name,
        saga,
        saga_index,
        sum(win) as saga_wins,
        sum(loss) as saga_losses,
        sum(major_win) as saga_major_wins,
        sum(major_loss) as saga_major_losses
    from battle_events
    group by character_name, saga, saga_index
),
subarc_roster as (
    select * from (values
        ('Goku', 'Fortuneteller Baba Saga', 4), ('Krillin', 'Fortuneteller Baba Saga', 4), ('Yamcha', 'Fortuneteller Baba Saga', 4),
        ('Tien', 'King Piccolo Saga', 6), ('Krillin', 'King Piccolo Saga', 6),
        ('Krillin', 'Piccolo Jr. Saga', 7), ('Piccolo', 'Piccolo Jr. Saga', 7), ('Tien', 'Piccolo Jr. Saga', 7), ('Yamcha', 'Piccolo Jr. Saga', 7), ('Goku', 'Piccolo Jr. Saga', 7),
        ('Frieza', 'Namek Saga', 10), ('Vegeta', 'Namek Saga', 10), ('Zarbon', 'Namek Saga', 10), ('Dodoria', 'Namek Saga', 10), ('Cui', 'Namek Saga', 10), ('Gohan', 'Namek Saga', 10), ('Krillin', 'Namek Saga', 10),
        ('Frieza', 'Captain Ginyu Saga', 11), ('Vegeta', 'Captain Ginyu Saga', 11), ('Goku', 'Captain Ginyu Saga', 11), ('Captain Ginyu', 'Captain Ginyu Saga', 11), ('Recoome', 'Captain Ginyu Saga', 11), ('Burter', 'Captain Ginyu Saga', 11), ('Jeice', 'Captain Ginyu Saga', 11), ('Guldo', 'Captain Ginyu Saga', 11), ('Nail', 'Captain Ginyu Saga', 11), ('Gohan', 'Captain Ginyu Saga', 11), ('Krillin', 'Captain Ginyu Saga', 11),
        ('Frieza', 'Trunks Saga', 13), ('King Cold', 'Trunks Saga', 13), ('Future Trunks', 'Trunks Saga', 13), ('Goku', 'Trunks Saga', 13), ('Vegeta', 'Trunks Saga', 13), ('Gohan', 'Trunks Saga', 13), ('Piccolo', 'Trunks Saga', 13), ('Krillin', 'Trunks Saga', 13), ('Tien', 'Trunks Saga', 13), ('Yamcha', 'Trunks Saga', 13),
        ('Goku', 'Androids Saga', 14), ('Vegeta', 'Androids Saga', 14), ('Future Trunks', 'Androids Saga', 14), ('Gohan', 'Androids Saga', 14), ('Piccolo', 'Androids Saga', 14), ('Krillin', 'Androids Saga', 14), ('Tien', 'Androids Saga', 14), ('Yamcha', 'Androids Saga', 14), ('Android 17', 'Androids Saga', 14), ('Android 18', 'Androids Saga', 14), ('Android 19', 'Androids Saga', 14), ('Dr. Gero', 'Androids Saga', 14),
        ('Semi-Perfect Cell', 'Imperfect Cell Saga', 15), ('Imperfect Cell', 'Imperfect Cell Saga', 15), ('Piccolo', 'Imperfect Cell Saga', 15), ('Android 17', 'Imperfect Cell Saga', 15), ('Android 18', 'Imperfect Cell Saga', 15), ('Android 16', 'Imperfect Cell Saga', 15), ('Vegeta', 'Imperfect Cell Saga', 15), ('Future Trunks', 'Imperfect Cell Saga', 15), ('Goku', 'Imperfect Cell Saga', 15), ('Gohan', 'Imperfect Cell Saga', 15), ('Krillin', 'Imperfect Cell Saga', 15), ('Tien', 'Imperfect Cell Saga', 15),
        ('Perfect Cell', 'Perfect Cell Saga', 16), ('Vegeta', 'Perfect Cell Saga', 16), ('Future Trunks', 'Perfect Cell Saga', 16), ('Piccolo', 'Perfect Cell Saga', 16), ('Android 16', 'Perfect Cell Saga', 16), ('Android 18', 'Perfect Cell Saga', 16), ('Goku', 'Perfect Cell Saga', 16), ('Gohan', 'Perfect Cell Saga', 16), ('Krillin', 'Perfect Cell Saga', 16), ('Tien', 'Perfect Cell Saga', 16),
        ('Gohan', 'Cell Games Saga', 17), ('Perfect Cell', 'Cell Games Saga', 17), ('Cell Jr.', 'Cell Games Saga', 17), ('Goku', 'Cell Games Saga', 17), ('Vegeta', 'Cell Games Saga', 17), ('Future Trunks', 'Cell Games Saga', 17), ('Piccolo', 'Cell Games Saga', 17), ('Android 16', 'Cell Games Saga', 17), ('Android 17', 'Cell Games Saga', 17), ('Android 18', 'Cell Games Saga', 17), ('Krillin', 'Cell Games Saga', 17), ('Tien', 'Cell Games Saga', 17), ('Yamcha', 'Cell Games Saga', 17),
        ('Goku', 'Great Saiyaman Saga', 18), ('Vegeta', 'Great Saiyaman Saga', 18), ('Gohan', 'Great Saiyaman Saga', 18), ('Piccolo', 'Great Saiyaman Saga', 18), ('Trunks', 'Great Saiyaman Saga', 18), ('Goten', 'Great Saiyaman Saga', 18), ('Android 18', 'Great Saiyaman Saga', 18), ('Krillin', 'Great Saiyaman Saga', 18), ('Tien', 'Great Saiyaman Saga', 18), ('Videl', 'Great Saiyaman Saga', 18),
        ('Goku', 'World Tournament Saga', 19), ('Vegeta', 'World Tournament Saga', 19), ('Gohan', 'World Tournament Saga', 19), ('Piccolo', 'World Tournament Saga', 19), ('Trunks', 'World Tournament Saga', 19), ('Goten', 'World Tournament Saga', 19), ('Android 18', 'World Tournament Saga', 19), ('Krillin', 'World Tournament Saga', 19), ('Tien', 'World Tournament Saga', 19), ('Shin', 'World Tournament Saga', 19), ('Videl', 'World Tournament Saga', 19),
        ('Goku', 'Babidi Saga', 20), ('Vegeta', 'Babidi Saga', 20), ('Gohan', 'Babidi Saga', 20), ('Piccolo', 'Babidi Saga', 20), ('Shin', 'Babidi Saga', 20), ('Krillin', 'Babidi Saga', 20), ('Tien', 'Babidi Saga', 20), ('Dabura', 'Babidi Saga', 20), ('Pui Pui', 'Babidi Saga', 20), ('Yakon', 'Babidi Saga', 20),
        ('Goku', 'Majin Buu Saga', 21), ('Vegeta', 'Majin Buu Saga', 21), ('Gohan', 'Majin Buu Saga', 21), ('Piccolo', 'Majin Buu Saga', 21), ('Shin', 'Majin Buu Saga', 21), ('Krillin', 'Majin Buu Saga', 21), ('Tien', 'Majin Buu Saga', 21), ('Innocent Buu', 'Majin Buu Saga', 21), ('Dabura', 'Majin Buu Saga', 21), ('Gotenks', 'Majin Buu Saga', 21), ('Trunks', 'Majin Buu Saga', 21), ('Goten', 'Majin Buu Saga', 21),
        ('Vegito', 'Fusion Saga', 22), ('Super Buu', 'Fusion Saga', 22), ('Gotenks', 'Fusion Saga', 22), ('Evil Buu', 'Fusion Saga', 22), ('Innocent Buu', 'Fusion Saga', 22), ('Goku', 'Fusion Saga', 22), ('Vegeta', 'Fusion Saga', 22), ('Gohan', 'Fusion Saga', 22), ('Piccolo', 'Fusion Saga', 22), ('Krillin', 'Fusion Saga', 22), ('Tien', 'Fusion Saga', 22),
        ('Kid Buu', 'Kid Buu Saga', 23), ('Goku', 'Kid Buu Saga', 23), ('Vegeta', 'Kid Buu Saga', 23), ('Innocent Buu', 'Kid Buu Saga', 23), ('Mr. Satan', 'Kid Buu Saga', 23)
    ) as t(character_name, saga, saga_index)
),
battle_and_roster as (
    select
        coalesce(b.character_name, r.character_name) as character_name,
        coalesce(b.saga, r.saga) as saga,
        coalesce(b.saga_index, r.saga_index) as saga_index,
        coalesce(b.saga_wins, 0) as saga_wins,
        coalesce(b.saga_losses, 0) as saga_losses,
        coalesce(b.saga_major_wins, 0) as saga_major_wins,
        coalesce(b.saga_major_losses, 0) as saga_major_losses
    from battles_by_saga b
    full outer join subarc_roster r
    on b.character_name = r.character_name and b.saga_index = r.saga_index
),
joined as (
    select
        coalesce(p.character_name, b.character_name) as character_name,
        coalesce(p.saga, b.saga) as saga,
        coalesce(p.saga_index, b.saga_index) as saga_index,
        p.peak_power_level,
        p.peak_log10_power_level,
        p.base_power_level,
        p.base_log10_power_level,
        coalesce(p.has_estimate_only, 0) as has_estimate_only,
        coalesce(p.reading_weight, 1.0) as reading_weight,
        coalesce(b.saga_wins, 0) as saga_wins,
        coalesce(b.saga_losses, 0) as saga_losses,
        coalesce(b.saga_major_wins, 0) as saga_major_wins,
        coalesce(b.saga_major_losses, 0) as saga_major_losses
    from power_by_saga p
    full outer join battle_and_roster b
    on p.character_name = b.character_name and p.saga_index = b.saga_index
    where not (coalesce(p.saga, b.saga) = 'Perfect Cell Saga' and coalesce(p.character_name, b.character_name) = 'Semi-Perfect Cell')
)
select
    *,
    coalesce(
        sum(saga_wins) over (
            partition by character_name 
            order by saga_index
            rows between unbounded preceding and 1 preceding
        ),
        0
    ) as prior_total_wins,
        coalesce(
        sum(saga_losses) over (
            partition by character_name 
            order by saga_index
            rows between unbounded preceding and 1 preceding
        ),
        0
    ) as prior_total_losses,
        coalesce(
        sum(saga_major_wins) over (
            partition by character_name 
            order by saga_index
            rows between unbounded preceding and 1 preceding
        ),
        0
    ) as prior_major_wins,
        coalesce(
        sum(saga_major_losses) over (
            partition by character_name 
            order by saga_index
            rows between unbounded preceding and 1 preceding
        ),
        0
    ) as prior_major_losses,
    lag(peak_log10_power_level) over (
        partition by character_name
        order by saga_index
    ) as prev_saga_log10_power
from joined
