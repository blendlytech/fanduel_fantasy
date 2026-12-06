"""Betting market prop de-vigging and roof-gated Open-Meteo weather evaluation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtri

from src.models import RoofType, Sport

PrecipType = Literal["none", "rain", "light_snow", "heavy_snow"]


@dataclass(frozen=True)
class WeatherAdjustment:
    """Quantified non-double-counted weather adjustment factors."""

    wind_tier: str
    pts_mult: float
    pass_mult: float
    qb_ypa_mult: float
    rush_mult: float
    fg_mult: float
    def_bonus: float
    cfb_completion_penalty: float
    cfb_int_risk_delta: float
    contrarian_passing_leverage: bool


def american_to_implied_prob(odds: int | float) -> float:
    """Convert American odds (e.g., -115, +140) to raw implied probability."""
    if odds == 0:
        raise ValueError("American odds cannot be 0.")
    if odds < 0:
        return float((-odds) / (-odds + 100.0))
    return float(100.0 / (odds + 100.0))


def devig_two_way(over_odds: float, under_odds: float) -> tuple[float, float]:
    """De-vig a two-way over/under market via multiplicative normalization."""
    p_over_raw = american_to_implied_prob(over_odds)
    p_under_raw = american_to_implied_prob(under_odds)
    total = p_over_raw + p_under_raw
    return (p_over_raw / total, p_under_raw / total)


def fit_prop_distribution(alt_lines: list[tuple[float, float]]) -> tuple[float, float, float]:
    """Fit a positive lognormal distribution to de-vigged (line, prob_over) pairs.

    Returns (mean, std, p90_ceiling).
    """
    if len(alt_lines) < 2:
        raise ValueError("At least two alternate prop lines are required to fit distribution.")

    lines = np.array([max(float(x[0]), 0.5) for x in sorted(alt_lines)], dtype=float)
    probs_over = np.array([np.clip(float(x[1]), 1e-4, 1.0 - 1e-4) for x in sorted(alt_lines)])
    z_targets = ndtri(1.0 - probs_over)
    log_lines = np.log(lines)

    def residuals(params: np.ndarray) -> np.ndarray:
        mu_log, sigma_log = float(params[0]), float(params[1])
        return (log_lines - mu_log) / sigma_log - z_targets

    init_mu = float(np.median(log_lines))
    res = least_squares(
        residuals,
        x0=np.array([init_mu, 0.35]),
        bounds=([-5.0, 0.05], [10.0, 2.0]),
    )
    mu_log, sigma_log = float(res.x[0]), float(res.x[1])
    mean = float(np.exp(mu_log + 0.5 * sigma_log**2))
    variance = float((np.exp(sigma_log**2) - 1.0) * np.exp(2.0 * mu_log + sigma_log**2))
    p90 = float(np.exp(mu_log + sigma_log * float(ndtri(0.90))))
    return (mean, float(np.sqrt(max(variance, 1e-6))), p90)


def evaluate_weather_impact(
    roof_type: RoofType,
    wind_mph: float,
    temp_f: float,
    precip: PrecipType = "none",
    vegas_total_move: float = 0.0,
    sport: Sport = "NFL",
) -> WeatherAdjustment:
    """Compute stadium roof-gated weather impact without double-counting Vegas moves."""
    if roof_type in {"dome", "retractable_closed"}:
        return WeatherAdjustment(
            wind_tier="dome",
            pts_mult=1.0,
            pass_mult=1.0,
            qb_ypa_mult=1.0,
            rush_mult=1.0,
            fg_mult=1.0,
            def_bonus=0.0,
            cfb_completion_penalty=0.0,
            cfb_int_risk_delta=0.0,
            contrarian_passing_leverage=False,
        )

    cfb_comp_pen = 0.0
    cfb_int_delta = 0.0

    if wind_mph < 10.0:
        tier = "<10mph"
        pts_mult, pass_mult, ypa_mult, rush_mult, fg_mult, def_bonus = (
            1.0,
            1.0,
            1.0,
            1.0,
            1.0,
            0.0,
        )
    elif wind_mph < 15.0:
        tier = "10-15mph"
        pts_mult, pass_mult, ypa_mult, rush_mult, fg_mult, def_bonus = (
            0.95,
            0.97,
            0.97,
            1.01,
            0.96,
            0.3,
        )
        if sport == "CFB":
            cfb_comp_pen = 0.03
    elif wind_mph < 20.0:
        tier = "15-20mph"
        pts_mult, pass_mult, ypa_mult, rush_mult, fg_mult, def_bonus = (
            0.91,
            0.90,
            0.90,
            1.03,
            0.90,
            0.8,
        )
        if sport == "CFB":
            cfb_comp_pen = 0.06
            cfb_int_delta = 0.04
    else:
        tier = "20+mph"
        pts_mult, pass_mult, ypa_mult, rush_mult, fg_mult, def_bonus = (
            0.85,
            0.81,
            0.821,
            1.05,
            0.86,
            1.5,
        )
        if sport == "CFB":
            cfb_comp_pen = 0.10
            cfb_int_delta = 0.08

    # Cold alone above 25F has virtually 0% scoring drop; apply 8% dip below 25F or above 85F.
    if temp_f < 25.0 or temp_f > 85.0:
        pts_mult *= 0.92

    if precip == "heavy_snow":
        pts_mult *= 0.90
        pass_mult *= 0.90
        rush_mult *= 1.06

    # Anti-double-counting guard: if Vegas total already moved down >= 2 pts, preserve
    # pass/rush/DEF tilt without cutting total scoring expectation a second time.
    if vegas_total_move <= -2.0:
        pts_mult = 1.0

    contrarian_spot = precip in {"rain", "light_snow"} and wind_mph < 12.0

    return WeatherAdjustment(
        wind_tier=tier,
        pts_mult=round(pts_mult, 4),
        pass_mult=round(pass_mult, 4),
        qb_ypa_mult=round(ypa_mult, 4),
        rush_mult=round(rush_mult, 4),
        fg_mult=round(fg_mult, 4),
        def_bonus=def_bonus,
        cfb_completion_penalty=cfb_comp_pen,
        cfb_int_risk_delta=cfb_int_delta,
        contrarian_passing_leverage=contrarian_spot,
    )
