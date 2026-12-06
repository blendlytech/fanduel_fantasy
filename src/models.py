"""Canonical Pydantic v2 domain models and FanDuel format rule constants."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Sport = Literal["NFL", "CFB"]
ContestFormat = Literal["NFL_CLASSIC", "NFL_SINGLE_GAME", "CFB_CLASSIC", "CFB_SINGLE_GAME"]
EntryCapType = Literal["SE", "2-Max", "3-Max", "20-Max", "150-Max"]
RoofType = Literal["dome", "retractable_closed", "retractable_open", "outdoor"]
Position = Literal["QB", "RB", "WR", "TE", "K", "DEF"]

_SCI_NOTATION_RE = re.compile(r"^\d+(\.\d+)?[eE][+-]?\d+$")
_FLOAT_DOT_ZERO_RE = re.compile(r"^\d+\.0+$")


@dataclass(frozen=True)
class FormatRuleSpec:
    """Immutable FanDuel format specification."""

    format_name: ContestFormat
    sport: Sport
    roster_slots: tuple[str, ...]
    slot_eligibility: dict[str, frozenset[Position]]
    salary_cap: int
    max_per_team: int
    min_teams: int
    mvp_salary_multiplier: float
    mvp_points_multiplier: float
    yardage_bonuses_default: bool


FORMAT_RULES: dict[ContestFormat, FormatRuleSpec] = {
    "NFL_CLASSIC": FormatRuleSpec(
        format_name="NFL_CLASSIC",
        sport="NFL",
        roster_slots=("QB", "RB", "RB", "WR", "WR", "WR", "TE", "FLEX", "DEF"),
        slot_eligibility={
            "QB": frozenset({"QB"}),
            "RB": frozenset({"RB"}),
            "WR": frozenset({"WR"}),
            "TE": frozenset({"TE"}),
            "FLEX": frozenset({"RB", "WR", "TE"}),
            "DEF": frozenset({"DEF"}),
        },
        salary_cap=60_000,
        max_per_team=4,
        min_teams=3,
        mvp_salary_multiplier=1.0,
        mvp_points_multiplier=1.0,
        yardage_bonuses_default=True,
    ),
    "NFL_SINGLE_GAME": FormatRuleSpec(
        format_name="NFL_SINGLE_GAME",
        sport="NFL",
        roster_slots=("MVP", "FLEX", "FLEX", "FLEX", "FLEX", "FLEX"),
        slot_eligibility={
            "MVP": frozenset({"QB", "RB", "WR", "TE", "DEF"}),
            "FLEX": frozenset({"QB", "RB", "WR", "TE", "K", "DEF"}),
            "UTIL": frozenset({"QB", "RB", "WR", "TE", "K", "DEF"}),
        },
        salary_cap=60_000,
        max_per_team=5,
        min_teams=2,
        mvp_salary_multiplier=1.5,
        mvp_points_multiplier=1.5,
        yardage_bonuses_default=True,
    ),
    "CFB_CLASSIC": FormatRuleSpec(
        format_name="CFB_CLASSIC",
        sport="CFB",
        roster_slots=("QB", "RB", "RB", "WR", "WR", "WR", "S-FLEX"),
        slot_eligibility={
            "QB": frozenset({"QB"}),
            "RB": frozenset({"RB"}),
            "WR": frozenset({"WR", "TE"}),
            "S-FLEX": frozenset({"QB", "RB", "WR", "TE"}),
            "SUPER FLEX": frozenset({"QB", "RB", "WR", "TE"}),
        },
        salary_cap=60_000,
        max_per_team=4,
        min_teams=3,
        mvp_salary_multiplier=1.0,
        mvp_points_multiplier=1.0,
        yardage_bonuses_default=False,
    ),
    "CFB_SINGLE_GAME": FormatRuleSpec(
        format_name="CFB_SINGLE_GAME",
        sport="CFB",
        roster_slots=("MVP", "UTIL", "UTIL", "UTIL", "UTIL", "UTIL"),
        slot_eligibility={
            "MVP": frozenset({"QB", "RB", "WR", "TE", "DEF"}),
            "UTIL": frozenset({"QB", "RB", "WR", "TE", "K", "DEF"}),
            "FLEX": frozenset({"QB", "RB", "WR", "TE", "K", "DEF"}),
        },
        salary_cap=60_000,
        max_per_team=5,
        min_teams=2,
        mvp_salary_multiplier=1.5,
        mvp_points_multiplier=1.5,
        yardage_bonuses_default=False,
    ),
}


def validate_fanduel_player_id(raw_id: str) -> str:
    """Ensure a FanDuel Player ID is a clean UTF-8 string without Excel corruption."""
    cleaned = raw_id.strip()
    if not cleaned:
        raise ValueError("FanDuel Player ID cannot be empty.")
    if _SCI_NOTATION_RE.match(cleaned):
        raise ValueError(
            f"Excel scientific notation corruption detected in Player ID: {cleaned!r}. "
            "Re-download CSV and never open/save in Microsoft Excel."
        )
    if _FLOAT_DOT_ZERO_RE.match(cleaned):
        raise ValueError(
            f"Float '.0' suffix detected in Player ID: {cleaned!r}. "
            "Preserve Player IDs strictly as strings."
        )
    return cleaned


class SlatedGame(BaseModel):
    """Verified game entry inside a locked FanDuel slate."""

    away: str
    home: str
    kickoff_et: str
    venue: str
    roof_type: RoofType
    spread: float | None = None
    total: float | None = None
    conference: str | None = None


class SlateLockVerified(BaseModel):
    """Canonical schema for state/slate_lock_verified.json."""

    slate_id: str = Field(min_length=1)
    sport: Sport
    format: ContestFormat
    tournament_name: str = Field(min_length=1)
    contest_id: str | None = None
    entry_id: str | None = None
    entry_cap: EntryCapType
    target_lineups: int | None = Field(default=None, ge=1)
    field_size: int = Field(gt=0)
    entry_fee: float = Field(default=10.0, gt=0.0)
    rake: float = Field(default=0.15, ge=0.0, lt=0.5)
    late_swap: bool = True
    salary_cap: int = Field(default=60_000, gt=0)
    roster_slots: list[str]
    max_per_team: int = Field(ge=1)
    min_teams: int = Field(ge=1)
    yardage_bonuses_active: bool = True
    mvp_salary_multiplier: float = Field(default=1.5, ge=1.0)
    games: list[SlatedGame]
    csv_path: str | None = None
    verified_at_utc: str = Field(min_length=1)
    verified_by_user: bool

    @model_validator(mode="after")
    def _validate_locked_slate(self) -> SlateLockVerified:
        if self.verified_by_user is not True:
            raise ValueError("verified_by_user must be True for a valid slate lock.")
        if not self.games:
            raise ValueError("games must contain at least one slated matchup.")
        if not self.roster_slots:
            raise ValueError("roster_slots cannot be empty.")
        spec = FORMAT_RULES[self.format]
        if self.sport != spec.sport:
            raise ValueError(f"Format {self.format} requires sport={spec.sport}, got {self.sport}.")
        if len(self.roster_slots) != len(spec.roster_slots):
            raise ValueError(
                f"Format {self.format} requires {len(spec.roster_slots)} roster slots, "
                f"got {len(self.roster_slots)}."
            )
        return self


class PlayerRecord(BaseModel):
    """Single player pool record calibrated for simulation and optimization."""

    player_id: str
    name: str = Field(min_length=1)
    position: Position
    salary: int = Field(gt=0)
    team: str = Field(min_length=1)
    football_team: str | None = None
    opponent: str = Field(min_length=1)
    game: str = Field(min_length=1)
    injury_status: str = ""
    fppg: float = 0.0
    projected_mean: float = Field(default=0.0, ge=0.0)
    projected_std: float = Field(default=0.0, ge=0.0)
    prop_ceiling: float | None = Field(default=None, ge=0.0)
    projected_ownership: float = Field(default=0.01, ge=0.0, le=1.0)
    is_pocket_passer: bool = False
    is_wr1: bool = False
    is_te1: bool = False
    is_rb1: bool = False
    game_locked: bool = False
    realized_points: float | None = None
    confirmed_out: bool = False

    @field_validator("player_id")
    @classmethod
    def _check_player_id(cls, value: str) -> str:
        return validate_fanduel_player_id(value)

    @property
    def effective_team(self) -> str:
        """Actual on-field college/NFL team for correlations (falls back to CSV team)."""
        return self.football_team or self.team


class PerplexityClaim(BaseModel):
    """Single structured claim parsed from an exported Perplexity Markdown drop."""

    player_or_team: str
    category: str
    summary: str
    source_url: str | None = None
    needs_verify: bool = False


class PerplexityParsedBrief(BaseModel):
    """Structured output of Sonnet 5.5 parsing a standalone Perplexity drop."""

    slate_id: str
    source_file: str
    claims: list[PerplexityClaim]


class GameDossier(BaseModel):
    """Compact per-game dossier written by isolated /swarm workers."""

    slate_id: str
    away: str
    home: str
    sport: Sport
    vegas_total: float | None = None
    spread: float | None = None
    weather_summary: str = ""
    core_plays: list[str] = Field(default_factory=list)
    stack_theses: list[str] = Field(default_factory=list)
    fragile_chalk: list[str] = Field(default_factory=list)
    contrarian_pivots: list[str] = Field(default_factory=list)
    verify_flags: list[str] = Field(default_factory=list)
