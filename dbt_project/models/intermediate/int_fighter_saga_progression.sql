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

select 1 as placeholder_todo
