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

select 1 as placeholder_todo
