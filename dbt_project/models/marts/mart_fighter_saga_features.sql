-- TODO (Milestone 3): Build the gold ML feature store & analytics mart.
--
-- Hints:
--   1. Reference ref('int_fighter_saga_progression') using double-curly Jinja syntax.
--   2. Join or derive domain flags:
--        - is_saiyan, transformation_multiplier_est, zenkai_or_training_jump
--        - dominance_index (e.g., fighter log10_power minus median saga log10_power,
--          or battle win-rate weighted by opponent strength)
--        - split_partition: 'train' for pre-Android sagas vs 'extrapolate' for post-Frieza sagas
--   3. Because dbt_project.yml sets marts to materialized='table', running `dbt run`
--      will persist this model as a physical DuckDB table ready for src/modeling/features.py!

select
    *,
    case when saga_index <= 12 then 'train' else 'extrapolate' end as split_partition
    ,
    (prior_total_wins - prior_total_losses) as prior_win_differential,
    (prior_major_wins - prior_major_losses) as prior_major_win_differential,
    case when character_name in ('Goku',
    'Vegeta', 
    'Gohan', 
    'Future Trunks',
    'Trunks',
    'Goten',
    'Gotenks', 
    'Vegito', 
    'Raditz', 
    'Nappa'
    ) then true else false end as is_saiyan_lineage,
    max(peak_log10_power_level) over (partition by character_name order by 
    saga_index rows between unbounded preceding and 1 preceding) as 
    last_known_log10_power,
    max(base_log10_power_level) over (partition by character_name order by 
    saga_index rows between unbounded preceding and 1 preceding) as 
    last_known_base_log10_power,
    coalesce(prior_major_wins * 1.0 / nullif(prior_major_wins + prior_major_losses, 0), 0.5) as prior_major_win_rate,
    peak_log10_power_level - avg(peak_log10_power_level) over (partition by saga_index) as saga_power_dominance
from {{ ref('int_fighter_saga_progression') }}

