"""Right-skewed shifted lognormal marginals and slate-calibrated boom/bust thresholds."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.special import ndtr

from src.models import PlayerRecord, Position

POSITION_MAXIMA: dict[Position, float] = {
    "QB": 58.0,
    "RB": 52.0,
    "WR": 50.0,
    "TE": 42.0,
    "K": 26.0,
    "DEF": 32.0,
}

POSITION_SHIFTS: dict[Position, float] = {
    "QB": -2.0,
    "RB": -2.0,
    "WR": -2.0,
    "TE": -2.0,
    "K": -1.0,
    "DEF": -4.0,
}


@dataclass(frozen=True)
class FittedMarginal:
    """Calibrated shifted-and-capped lognormal parameters for one player."""

    player_id: str
    position: Position
    target_mean: float
    target_std: float
    shift: float
    maximum: float
    mu_log: float
    sigma_log: float
    boom_threshold: float
    bust_threshold: float


def _capped_shifted_lognormal_mean(
    mu_log: float,
    sigma_log: float,
    shift: float,
    maximum: float,
) -> float:
    """Analytic expectation E[min(shift + exp(mu_log + sigma_log * Z), maximum)]."""
    cap_span = maximum - shift
    c = (np.log(cap_span) - mu_log) / sigma_log
    uncapped_term = float(np.exp(mu_log + 0.5 * sigma_log**2) * ndtr(c - sigma_log))
    capped_term = float(cap_span * (1.0 - ndtr(c)))
    return shift + uncapped_term + capped_term


def fit_player_marginal(
    player: PlayerRecord,
    boom_threshold: float,
    bust_threshold: float,
) -> FittedMarginal:
    """Fit a right-skewed shifted lognormal distribution with exact capped mean."""
    pos = player.position
    shift = POSITION_SHIFTS[pos]
    maximum = POSITION_MAXIMA[pos]
    target_mean = float(np.clip(player.projected_mean, shift + 0.5, maximum - 1.0))

    default_std = max(2.0, 0.42 * max(target_mean, 1.0))
    raw_std = player.projected_std if player.projected_std > 0.0 else default_std
    if player.prop_ceiling is not None and player.prop_ceiling > target_mean:
        implied_std = (player.prop_ceiling - target_mean) / 1.2816
        raw_std = 0.5 * raw_std + 0.5 * implied_std
    target_std = float(np.clip(raw_std, 1.0, 0.85 * (maximum - target_mean) + 2.0))

    span_mean = target_mean - shift
    cv_sq = (target_std / max(span_mean, 0.5)) ** 2
    sigma_log = float(np.clip(np.sqrt(np.log(1.0 + cv_sq)), 0.15, 1.10))
    init_mu = float(np.log(span_mean) - 0.5 * sigma_log**2)

    # Exact bisection so E[min(shift + exp(m + sZ), maximum)] == target_mean.
    lo, hi = init_mu - 3.0, init_mu + 3.0
    for _ in range(48):
        mid = 0.5 * (lo + hi)
        if _capped_shifted_lognormal_mean(mid, sigma_log, shift, maximum) < target_mean:
            lo = mid
        else:
            hi = mid
    mu_log = 0.5 * (lo + hi)

    return FittedMarginal(
        player_id=player.player_id,
        position=pos,
        target_mean=target_mean,
        target_std=target_std,
        shift=shift,
        maximum=maximum,
        mu_log=mu_log,
        sigma_log=sigma_log,
        boom_threshold=boom_threshold,
        bust_threshold=bust_threshold,
    )


def calibrate_boom_bust_thresholds(
    players: list[PlayerRecord],
) -> dict[str, tuple[float, float]]:
    """Calibrate position-specific boom and bust thresholds from slate salary scaling."""
    by_pos: dict[Position, list[PlayerRecord]] = {}
    for p in players:
        by_pos.setdefault(p.position, []).append(p)

    pos_trends: dict[Position, tuple[float, float]] = {}
    for pos, group in by_pos.items():
        sals_k = np.array([p.salary / 1000.0 for p in group], dtype=float)
        stds = np.array(
            [
                p.projected_std if p.projected_std > 0 else max(2.0, 0.42 * p.projected_mean)
                for p in group
            ],
            dtype=float,
        )
        booms = np.array([p.projected_mean + 1.15 * s for p, s in zip(group, stds, strict=True)])
        if len(group) >= 2 and float(np.std(sals_k)) > 1e-6:
            slope, intercept = np.polyfit(sals_k, booms, 1)
            pos_trends[pos] = (float(slope), float(intercept))
        else:
            pos_trends[pos] = (2.8, 2.0)

    thresholds: dict[str, tuple[float, float]] = {}
    for p in players:
        sal_k = p.salary / 1000.0
        std = p.projected_std if p.projected_std > 0 else max(2.0, 0.42 * p.projected_mean)
        slope, intercept = pos_trends[p.position]
        trend_boom = slope * sal_k + intercept
        boom = float(min(POSITION_MAXIMA[p.position] - 0.5, max(trend_boom, 2.6 * sal_k)))
        bust = float(
            max(POSITION_SHIFTS[p.position], min(p.projected_mean - 0.85 * std, 1.25 * sal_k))
        )
        thresholds[p.player_id] = (round(boom, 3), round(bust, 3))
    return thresholds


def fit_slate_marginals(players: list[PlayerRecord]) -> list[FittedMarginal]:
    """Fit calibrated marginals for every player in the slate pool."""
    thresholds = calibrate_boom_bust_thresholds(players)
    return [
        fit_player_marginal(p, thresholds[p.player_id][0], thresholds[p.player_id][1])
        for p in players
    ]
