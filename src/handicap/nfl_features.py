"""NFL Pillar 2 micro-analytics: WOPR, YPRR/TPRR tiers, coverage shells, and +3 bonus math."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PassCatcherProfile:
    """Classified NFL pass-catcher opportunity and breakout metrics."""

    wopr: float
    tier: str
    low_owned_breakout_candidate: bool


def compute_wopr(target_share: float, air_yards_share: float) -> float:
    """Compute Josh Hermsmeyer's Weighted Opportunity Rating (WOPR)."""
    return round(1.5 * target_share + 0.7 * air_yards_share, 4)


def classify_pass_catcher(
    position: str,
    target_share: float,
    air_yards_share: float,
    yprr: float,
    tprr: float,
    routes_per_game: float,
    route_participation: float,
) -> PassCatcherProfile:
    """Classify WR/TE efficiency against empirical FanDuel DFS thresholds."""
    wopr = compute_wopr(target_share, air_yards_share)
    pos = position.strip().upper()
    breakout = tprr >= 0.23 and yprr >= 1.90 and route_participation < 0.65

    if pos == "WR":
        if target_share >= 0.25 and yprr >= 2.00 and tprr >= 0.24:
            tier = "ELITE_WR1"
        elif yprr >= 1.75 and tprr >= 0.20:
            tier = "STRONG_WR"
        elif yprr < 1.50:
            tier = "LIMITED_EFFICIENCY"
        else:
            tier = "ROTATIONAL_WR"
        return PassCatcherProfile(wopr=wopr, tier=tier, low_owned_breakout_candidate=breakout)

    if pos == "TE":
        if routes_per_game >= 33.0 and yprr >= 2.07 and tprr >= 0.24:
            tier = "TOP3_TE"
        elif routes_per_game >= 30.0 and yprr >= 1.68 and tprr >= 0.21:
            tier = "TOP10_TE"
        else:
            tier = "STREAM_TE"
        return PassCatcherProfile(wopr=wopr, tier=tier, low_owned_breakout_candidate=breakout)

    return PassCatcherProfile(wopr=wopr, tier="OTHER", low_owned_breakout_candidate=False)


def coverage_shell_multiplier(
    def_man_rate: float,
    def_single_high_rate: float,
    player_yprr_vs_man: float,
    player_yprr_vs_zone: float,
    player_yprr_vs_single_high: float,
    player_yprr_vs_two_high: float,
    baseline_yprr: float,
) -> float:
    """Compute scheme matchup multiplier from Man/Zone and Single-High/Two-High splits."""
    if baseline_yprr <= 0.0:
        return 1.0
    man_w = max(0.0, min(1.0, def_man_rate))
    sh_w = max(0.0, min(1.0, def_single_high_rate))
    expected_mz = man_w * player_yprr_vs_man + (1.0 - man_w) * player_yprr_vs_zone
    expected_shell = sh_w * player_yprr_vs_single_high + (1.0 - sh_w) * player_yprr_vs_two_high
    blended = 0.5 * (expected_mz + expected_shell)
    return round(max(0.75, min(1.30, blended / baseline_yprr)), 4)


def rb_100_yard_bonus_probability(projected_carries: float) -> float:
    """Empirical FanDuel probability of hitting the +3 100-yard rushing bonus."""
    if projected_carries >= 21.0:
        return 0.5681
    if projected_carries >= 16.0:
        return 0.1923
    if projected_carries >= 11.0:
        return 0.0561
    return 0.0150
