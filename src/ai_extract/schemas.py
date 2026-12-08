"""Milestone 2a: Pydantic v2 schemas for structured LLM extraction.

Includes ONE small working reference example (``FighterPowerEntry``) to show
Pydantic field constraints, enums, and validators. Complete the remaining
battle-extraction schemas in the TODO blocks below.
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class SagaEnum(str, Enum):
    """Canonical Dragon Ball / DBZ / DBS story arcs in chronological order."""

    DRAGON_BALL = "Dragon Ball"
    SAIYAN = "Saiyan Saga"
    FRIEZA = "Frieza Saga"
    ANDROIDS = "Androids Saga"
    CELL = "Cell Saga"
    BUU = "Majin Buu Saga"
    SUPER = "Dragon Ball Super"


# ---------------------------------------------------------------------------
# WORKING REFERENCE EXAMPLE (Study this pattern for your TODO schemas below)
# ---------------------------------------------------------------------------
class FighterPowerEntry(BaseModel):
    """Reference Pydantic schema representing a single canonical power reading."""

    character_name: str = Field(
        ...,
        min_length=1,
        description="Canonical character name, e.g. 'Goku' or 'Frieza'.",
    )
    saga: SagaEnum = Field(
        ...,
        description="Chronological arc where this power level was recorded.",
    )
    form_or_state: str = Field(
        default="Base",
        description="Transformation or modifier, e.g. 'Base', 'Kaioken x3', 'Oozaru'.",
    )
    power_level: int = Field(
        ...,
        gt=0,
        description="Numeric canonical power level (must be strictly positive).",
    )
    is_canon_manga: bool = Field(
        default=True,
        description="True if sourced from manga/Daizenshuu; False if anime/movie filler.",
    )

    @field_validator("character_name", "form_or_state")
    @classmethod
    def strip_whitespace(cls, value: str) -> str:
        """Normalize leading/trailing whitespace on string identifiers."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("String field cannot be blank.")
        return cleaned


# ---------------------------------------------------------------------------
# YOUR TURN: Define schemas for unstructured battle log extraction
# ---------------------------------------------------------------------------
# TODO (Step 1): Create an OutcomeType(str, Enum) for battle results.
# Hint: Include values like "decisive_win", "draw", "interrupted", "team_assist".
class OutcomeType(str, Enum):
    DECISIVE_WIN = "decisive_win"
    DRAW = "draw"
    INTERRUPTED = "interrupted"
    TEAM_ASSIST = "team_assist"
    STATED_SUPERIOR = "stated_superior"

# TODO (Step 2): Create a BattleOutcome(BaseModel) schema.
# Hint: Useful fields for downstream DuckDB/dbt & ordinal ML validation:
#   - battle_id: Optional[str]
#   - saga: SagaEnum
#   - winner: str = Field(..., min_length=1, description="...")
#   - loser: str = Field(..., min_length=1, description="...")
#   - winner_form: str = Field(default="Base")
#   - loser_form: str = Field(default="Base")
#   - outcome_type: OutcomeType
#   - is_1v1_fair: bool (helps filter clean Winner > Loser ordinal constraints!)
#   - evidence_quote: str (short quote from the raw text for auditability)
# Bonus: Add a @model_validator(mode="after") checking winner != loser when outcome_type == "decisive_win".
class BattleOutcome(BaseModel):
    saga: str = Field(..., min_length=1, description="Exact saga name, e.g. 'Raditz Saga'.")
    winner: str = Field(..., min_length=1, description="Name of the winning fighter.")
    loser: str = Field(..., min_length=1, description="Name of the losing fighter.")
    winner_form: str = Field(default="Base", description="Name of the winning fighter's form.")
    loser_form: str = Field(default="Base", description="Name of the losing fighter's form.")
    outcome_type: OutcomeType
    is_1v1_fair: bool = Field(..., description="True only if it was a clean 1v1 fight without outside interference.")
    evidence_quote: str = Field(..., description="Short sentence from the plot proving this outcome.")
    is_fodder_stomp: bool = Field(default=False, description="True if winner effortlessly beat minor/unnamed fodder.")
# TODO (Step 3): Create a BattleLogBatch(BaseModel) wrapper schema.
# Hint: LLMs work best with a top-level object containing `battles: list[BattleOutcome]`.
class BattleLogBatch(BaseModel):
    battles : list[BattleOutcome] = Field(default_factory=list)

if __name__ == "__main__":
    # Quick self-test of the working reference schema
    sample = FighterPowerEntry(
        character_name="  Goku ",
        saga=SagaEnum.SAIYAN,
        form_or_state="Kaioken x3",
        power_level=24000,
    )
    sample_batch = BattleLogBatch(battles=[BattleOutcome(saga="Raditz Saga", winner="Piccolo", loser="Raditz", outcome_type=OutcomeType.DECISIVE_WIN, is_1v1_fair=False, evidence_quote="Piccolo fired the Special Beam Cannon.")])
    print(sample_batch.model_dump())
    print("Reference schema validated:", sample.model_dump())
