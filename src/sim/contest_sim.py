"""Monte Carlo GPP contest simulator with duplication multiplicity and 5 invariants."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from src.models import FORMAT_RULES, ContestFormat, PlayerRecord, SlateLockVerified
from src.sim.copula import build_copula_cholesky, sample_correlated_scores
from src.sim.field_gen import FieldLineup, generate_opponent_field, ownership_tolerance
from src.sim.marginals import FittedMarginal, fit_slate_marginals


@dataclass(frozen=True)
class ContestSimResult:
    """Complete deterministic output of a Monte Carlo GPP simulation run."""

    slate_id: str
    seed: int
    n_sims: int
    field_size: int
    entry_fee: float
    rake: float
    players: list[PlayerRecord]
    ownerships: np.ndarray
    marginals: list[FittedMarginal]
    sim_scores: np.ndarray
    field_lineups: list[FieldLineup]
    lineup_mean_payouts: np.ndarray
    lineup_simulated_rois: np.ndarray
    lineup_win_rates: np.ndarray
    lineup_top_1pct_rates: np.ndarray
    lineup_cash_rates: np.ndarray
    player_exposures: np.ndarray
    player_optimal_pcts: np.ndarray
    player_leverages: np.ndarray


def build_top_heavy_payout_ladder(
    field_size: int,
    entry_fee: float,
    rake: float,
) -> np.ndarray:
    """Build a top-heavy GPP payout ladder whose total equals (1 - rake) * gross pool."""
    prize_pool = (1.0 - rake) * float(field_size) * float(entry_fee)
    paid_spots = max(1, int(round(0.22 * field_size)))
    ladder = np.zeros(field_size, dtype=float)

    if paid_spots == 1:
        ladder[0] = prize_pool
        return ladder

    min_cash = 1.8 * entry_fee
    # Power-law decay above min_cash so 1st place captures ~18-22% of prize pool.
    ranks = np.arange(1, paid_spots + 1, dtype=float)
    raw_weights = 1.0 / (ranks**1.15)
    excess_pool = max(0.0, prize_pool - min_cash * paid_spots)
    ladder[:paid_spots] = min_cash + excess_pool * (raw_weights / raw_weights.sum())
    # Exact scaling so sum(ladder) == prize_pool to float64 precision.
    ladder *= prize_pool / float(ladder.sum())
    return ladder


def _interp_prefix(prefix: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Linearly interpolate cumulative payout prefix array at fractional ranks."""
    n = len(prefix) - 1
    clipped = np.clip(x, 0.0, float(n))
    lo = np.floor(clipped).astype(int)
    hi = np.minimum(lo + 1, n)
    frac = clipped - lo
    return prefix[lo] + frac * (prefix[hi] - prefix[lo])


def _score_field_lineups(
    sim_scores: np.ndarray,
    field_lineups: list[FieldLineup],
    fmt: ContestFormat,
) -> np.ndarray:
    """Compute (n_sims, n_lineups) matrix of fantasy scores across all simulations."""
    spec = FORMAT_RULES[fmt]
    idx_mat = np.array([lu.player_indices for lu in field_lineups], dtype=int)
    # sim_scores[:, idx_mat] has shape (n_sims, n_lineups, n_slots).
    slot_scores = sim_scores[:, idx_mat]
    if spec.mvp_points_multiplier > 1.0:
        weights = np.ones(idx_mat.shape[1], dtype=float)
        weights[0] = spec.mvp_points_multiplier
        return np.tensordot(slot_scores, weights, axes=([2], [0]))
    return slot_scores.sum(axis=2)


def run_contest_simulation(
    slate_lock: SlateLockVerified,
    players: list[PlayerRecord],
    n_sims: int = 5000,
    seed: int = 42,
    distinct_field_target: int = 480,
) -> ContestSimResult:
    """Execute full Monte Carlo GPP simulation with duplication accounting."""
    rng = np.random.default_rng(seed)
    marginals = fit_slate_marginals(players)
    _, chol_l = build_copula_cholesky(players)
    sim_scores = sample_correlated_scores(marginals, chol_l, players, n_sims=n_sims, rng=rng)

    field_lineups, ownerships = generate_opponent_field(
        players=players,
        fmt=slate_lock.format,
        field_size=slate_lock.field_size,
        salary_cap=slate_lock.salary_cap,
        max_per_team=slate_lock.max_per_team,
        min_teams=slate_lock.min_teams,
        rng=rng,
        distinct_target=distinct_field_target,
    )

    ladder = build_top_heavy_payout_ladder(
        field_size=slate_lock.field_size,
        entry_fee=slate_lock.entry_fee,
        rake=slate_lock.rake,
    )
    prefix = np.concatenate(([0.0], np.cumsum(ladder)))
    paid_cutoff = float(np.count_nonzero(ladder > 0.0))
    top_1pct_cutoff = max(1.0, 0.01 * float(slate_lock.field_size))

    lineup_scores = _score_field_lineups(sim_scores, field_lineups, slate_lock.format)
    mults = np.array([lu.multiplicity for lu in field_lineups], dtype=float)
    n_lineups = len(field_lineups)

    payout_accum = np.zeros(n_lineups, dtype=float)
    win_accum = np.zeros(n_lineups, dtype=float)
    top1_accum = np.zeros(n_lineups, dtype=float)
    cash_accum = np.zeros(n_lineups, dtype=float)
    optimal_counts = np.zeros(len(players), dtype=float)

    for s in range(n_sims):
        row_scores = lineup_scores[s]
        order = np.argsort(-row_scores, kind="mergesort")
        sorted_scores = row_scores[order]
        sorted_mults = mults[order]

        cum_m = np.cumsum(sorted_mults)
        diffs = np.diff(sorted_scores)
        if np.all(diffs != 0.0):
            # Fast vectorized path when all distinct lineups have distinct scores.
            r_starts = np.empty(n_lineups, dtype=float)
            r_starts[0] = 0.0
            r_starts[1:] = cum_m[:-1]
            sorted_payouts = (
                _interp_prefix(prefix, cum_m) - _interp_prefix(prefix, r_starts)
            ) / sorted_mults
            win_accum[order[r_starts < 1.0]] += 1.0
            top1_accum[order[r_starts < top_1pct_cutoff]] += 1.0
            cash_accum[order[r_starts < paid_cutoff]] += 1.0
        else:
            # Group exact score ties so tied entries split their combined rank band equally.
            tie_breaks = np.flatnonzero(diffs != 0.0)
            group_ends = np.append(tie_breaks, n_lineups - 1)
            group_starts = np.concatenate(([0], group_ends[:-1] + 1))

            r_starts = np.where(group_starts == 0, 0.0, cum_m[group_starts - 1])
            r_ends = cum_m[group_ends]
            group_mass = r_ends - r_starts
            group_payouts = (
                _interp_prefix(prefix, r_ends) - _interp_prefix(prefix, r_starts)
            ) / group_mass

            sorted_payouts = np.empty(n_lineups, dtype=float)
            for gs, ge, gp, rs in zip(
                group_starts, group_ends, group_payouts, r_starts, strict=True
            ):
                sorted_payouts[gs : ge + 1] = gp
                if rs < 1.0:
                    win_accum[order[gs : ge + 1]] += 1.0
                if rs < top_1pct_cutoff:
                    top1_accum[order[gs : ge + 1]] += 1.0
                if rs < paid_cutoff:
                    cash_accum[order[gs : ge + 1]] += 1.0

        payout_accum[order] += sorted_payouts

        # Track top lineup players for optimal % metric.
        best_lu = field_lineups[int(order[0])]
        for p_idx in best_lu.player_indices:
            optimal_counts[p_idx] += 1.0

    mean_payouts = payout_accum / float(n_sims)
    sim_rois = (mean_payouts - slate_lock.entry_fee) / slate_lock.entry_fee
    win_rates = win_accum / float(n_sims)
    top1_rates = top1_accum / float(n_sims)
    cash_rates = cash_accum / float(n_sims)

    entry_counts = np.zeros(len(players), dtype=float)
    for lu in field_lineups:
        for p_idx in lu.player_indices:
            entry_counts[p_idx] += lu.multiplicity
    exposures = entry_counts / float(mults.sum())
    optimal_pcts = optimal_counts / float(n_sims)
    leverages = optimal_pcts - ownerships

    return ContestSimResult(
        slate_id=slate_lock.slate_id,
        seed=seed,
        n_sims=n_sims,
        field_size=slate_lock.field_size,
        entry_fee=slate_lock.entry_fee,
        rake=slate_lock.rake,
        players=players,
        ownerships=ownerships,
        marginals=marginals,
        sim_scores=sim_scores,
        field_lineups=field_lineups,
        lineup_mean_payouts=mean_payouts,
        lineup_simulated_rois=sim_rois,
        lineup_win_rates=win_rates,
        lineup_top_1pct_rates=top1_rates,
        lineup_cash_rates=cash_rates,
        player_exposures=exposures,
        player_optimal_pcts=optimal_pcts,
        player_leverages=leverages,
    )


def validate_sim_invariants(result: ContestSimResult) -> dict[str, bool]:
    """Check Conservation, Leverage, Ownership Fidelity, and Marginal Integrity."""
    mults = np.array([lu.multiplicity for lu in result.field_lineups], dtype=float)
    weighted_mean_roi = float(np.sum(mults * result.lineup_simulated_rois) / np.sum(mults))
    conservation_ok = abs(weighted_mean_roi - (-result.rake)) < 1e-9

    # Ownership fidelity
    fidelity_ok = True
    for p_own, exp in zip(result.ownerships, result.player_exposures, strict=True):
        if p_own < 0.01:
            if exp >= 0.01:
                fidelity_ok = False
                break
        elif abs(float(exp) - float(p_own)) > ownership_tolerance(float(p_own)) + 1e-6:
            fidelity_ok = False
            break

    # Marginal integrity
    sim_means = result.sim_scores.mean(axis=0)
    target_means = np.array([m.target_mean for m in result.marginals], dtype=float)
    maxima = np.array([m.maximum for m in result.marginals], dtype=float)
    marginal_ok = bool(
        np.all(np.abs(sim_means - target_means) <= 0.60)
        and np.all(result.sim_scores.max(axis=0) <= maxima + 1e-9)
    )

    # Decile leverage
    proj_scores = np.array([lu.projected_score for lu in result.field_lineups], dtype=float)
    sum_owns = np.array([lu.sum_ownership for lu in result.field_lineups], dtype=float)
    order = np.argsort(proj_scores, kind="mergesort")
    deciles = np.array_split(order, 10)
    neg_deciles = 0
    for dec in deciles:
        if (
            len(dec) >= 3
            and np.std(sum_owns[dec]) > 1e-9
            and np.std(result.lineup_simulated_rois[dec]) > 1e-9
        ):
            corr = float(np.corrcoef(sum_owns[dec], result.lineup_simulated_rois[dec])[0, 1])
            if corr < 0.0:
                neg_deciles += 1
    leverage_ok = neg_deciles == 10

    return {
        "conservation": conservation_ok,
        "leverage": leverage_ok,
        "ownership_fidelity": fidelity_ok,
        "marginal_integrity": marginal_ok,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Monte Carlo FanDuel GPP contest simulation.")
    parser.add_argument("--slate", required=True, help="Verified slate_id under slates/.")
    parser.add_argument("--sims", type=int, default=10000, help="Number of Monte Carlo trials.")
    parser.add_argument("--seed", type=int, default=42, help="Pinned RNG seed.")
    args = parser.parse_args()

    lock_path = Path("state/slate_lock_verified.json")
    pool_path = Path(f"slates/{args.slate}/player_pool_calibrated.json")
    slate_lock = SlateLockVerified.model_validate_json(lock_path.read_text(encoding="utf-8"))
    raw_pool = json.loads(pool_path.read_text(encoding="utf-8"))
    players = [PlayerRecord.model_validate(item) for item in raw_pool]

    res = run_contest_simulation(slate_lock, players, n_sims=args.sims, seed=args.seed)
    report = validate_sim_invariants(res)
    print(json.dumps({"slate_id": args.slate, "sims": args.sims, "invariants": report}, indent=2))
    if not all(report.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
