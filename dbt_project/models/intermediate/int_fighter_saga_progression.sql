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
        case saga when 'Dragon Ball' then 1
                when 'Saiyan Saga' then 2
                when 'Frieza Saga' then 3
                when 'Androids Saga' then 4
                when 'Cell Saga' then 5
                when 'Majin Buu Saga' then 6
                else 7 end as saga_index,
            max(power_level) as peak_power_level,
            max(log10_power_level) as peak_log10_power_level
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
joined as (
    select
        coalesce(p.character_name, b.character_name) as character_name,
        coalesce(p.saga, b.saga) as saga,
        coalesce(p.saga_index, b.saga_index) as saga_index,
        p.peak_power_level,
        p.peak_log10_power_level,
        coalesce(b.saga_wins, 0) as saga_wins,
        coalesce(b.saga_losses, 0) as saga_losses,
        coalesce(b.saga_major_wins, 0) as saga_major_wins,
        coalesce(b.saga_major_losses, 0) as saga_major_losses
    from power_by_saga p
    full outer join battles_by_saga b
    on p.character_name = b.character_name and p.saga_index = b.saga_index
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
