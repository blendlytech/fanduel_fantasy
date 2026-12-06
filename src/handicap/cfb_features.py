"""CFB Pillar 3 micro-analytics: Five Factors, blowout risk, and NCAA sack adjustments."""

from __future__ import annotations

from dataclasses import dataclass

from src.ingest.cfb_pipeline import CFBTeamSnapshot


@dataclass(frozen=True)
class BlowoutAdjustment:
    """CFB blowout-risk volume scaling and shootout classification."""

    blowout_flagged: bool
    two_sided_shootout: bool
    volume_multiplier: float
    rationale: str


def compute_five_factors_edge(offense: CFBTeamSnapshot, defense: CFBTeamSnapshot) -> float:
    """Compute net Five Factors + SP+ composite edge for CFB offense vs defense."""
    sp_edge = (offense.sp_plus - defense.sp_plus) * 0.05
    eff_edge = (offense.success_rate - defense.success_rate) * 12.0
    explosive_edge = (offense.isoppp - defense.isoppp) * 3.0
    drive_edge = (offense.finishing_drives - defense.finishing_drives) * 1.5
    pace_factor = (offense.plays_per_game + defense.plays_per_game) / 136.0
    return round((sp_edge + eff_edge + explosive_edge + drive_edge) * pace_factor, 4)


def evaluate_blowout_risk(
    spread: float,
    total: float,
    is_favorite: bool,
    is_starter: bool,
    position: str,
) -> BlowoutAdjustment:
    """Flag spreads >= 21 points and model Q4 benching vs garbage-time backup RB leverage."""
    abs_spread = abs(spread)
    blowout = abs_spread >= 21.0
    shootout = total >= 60.0 and abs_spread <= 14.0
    pos = position.strip().upper()

    if not blowout:
        return BlowoutAdjustment(
            blowout_flagged=False,
            two_sided_shootout=shootout,
            volume_multiplier=1.0,
            rationale="Competitive spread (<21 pts).",
        )

    if is_favorite and is_starter:
        return BlowoutAdjustment(
            blowout_flagged=True,
            two_sided_shootout=shootout,
            volume_multiplier=0.86,
            rationale="Favorite starter faces Q4 benching risk on 21+ pt spread.",
        )

    if is_favorite and not is_starter and pos == "RB":
        return BlowoutAdjustment(
            blowout_flagged=True,
            two_sided_shootout=shootout,
            volume_multiplier=1.30,
            rationale="Favorite backup RB gains low-owned garbage-time Q4 rushing ceiling.",
        )

    return BlowoutAdjustment(
        blowout_flagged=True,
        two_sided_shootout=shootout,
        volume_multiplier=0.95,
        rationale="Blowout script flagged (21+ pt spread).",
    )


def adjust_cfb_qb_sack_yards(
    projected_rush_yards: float,
    expected_sacks: float,
    avg_sack_yards: float = -6.8,
) -> tuple[float, float]:
    """Subtract NCAA negative sack rushing yards from QB rushing yards and FDP.

    Returns (net_rush_yards, fdp_delta).
    """
    sack_rush_loss = expected_sacks * avg_sack_yards  # negative number
    net_yards = projected_rush_yards + sack_rush_loss
    fdp_delta = round(sack_rush_loss * 0.1, 4)
    return (round(net_yards, 2), fdp_delta)
