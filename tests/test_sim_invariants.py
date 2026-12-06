"""Fail-closed pytest suite enforcing all 5 Monte Carlo GPP simulation invariants."""
from __future__ import annotations

import numpy as np
import pytest

from src.models import PlayerRecord, SlateLockVerified
from src.sim.contest_sim import ContestSimResult, run_contest_simulation
from src.sim.field_gen import ownership_tolerance
from src.sim.marginals import POSITION_MAXIMA


@pytest.fixture(scope="module")
def sim_run_seed42() -> tuple[SlateLockVerified, list[PlayerRecord], ContestSimResult]:
    """Run deterministic 5000-trial simulation once for invariant checks 1-4."""
    from tests.conftest import nfl_classic_lock, nfl_classic_pool

    lock = nfl_classic_lock.__wrapped__()
    pool = nfl_classic_pool.__wrapped__()
    res = run_contest_simulation(
        slate_lock=lock,
        players=pool,
        n_sims=5000,
        seed=42,
        distinct_field_target=360,
    )
    return lock, pool, res


def test_invariant_1_conservation(
    sim_run_seed42: tuple[SlateLockVerified, list[PlayerRecord], ContestSimResult],
) -> None:
    """(1) Conservation: entry-weighted mean simulated ROI across field == -contest_rake."""
    lock, _, res = sim_run_seed42
    mults = np.array([lu.multiplicity for lu in res.field_lineups], dtype=float)
    weighted_mean_roi = float(np.sum(mults * res.lineup_simulated_rois) / np.sum(mults))
    assert weighted_mean_roi == pytest.approx(-lock.rake, abs=1e-9)


def test_invariant_2_leverage_by_score_decile(
    sim_run_seed42: tuple[SlateLockVerified, list[PlayerRecord], ContestSimResult],
) -> None:
    """(2) Leverage: ownership correlates negatively with simulated ROI in every score decile."""
    _, _, res = sim_run_seed42
    proj_scores = np.array([lu.projected_score for lu in res.field_lineups], dtype=float)
    sum_owns = np.array([lu.sum_ownership for lu in res.field_lineups], dtype=float)
    order = np.argsort(proj_scores, kind="mergesort")
    deciles = np.array_split(order, 10)

    for dec_idx, dec in enumerate(deciles):
        assert len(dec) >= 3, f"Decile {dec_idx} too small"
        corr = float(np.corrcoef(sum_owns[dec], res.lineup_simulated_rois[dec])[0, 1])
        assert corr < 0.0, f"Decile {dec_idx} failed negative ownership-ROI correlation: {corr:.4f}"


def test_invariant_3_ownership_fidelity(
    sim_run_seed42: tuple[SlateLockVerified, list[PlayerRecord], ContestSimResult],
) -> None:
    """(3) Ownership Fidelity: exposures inside min(2pp, 15% rel) & <1% stays <1%."""
    _, _, res = sim_run_seed42
    for p_own, exp in zip(res.ownerships, res.player_exposures, strict=True):
        if p_own < 0.01:
            assert exp < 0.01, f"Sub-1% player exceeded 1%: {exp:.4f}"
        else:
            tol = ownership_tolerance(float(p_own))
            assert abs(float(exp) - float(p_own)) <= tol + 1e-6, (
                f"Exposure {exp:.4f} outside {p_own:.4f} +/- {tol:.4f}"
            )


def test_invariant_4_marginal_integrity(
    sim_run_seed42: tuple[SlateLockVerified, list[PlayerRecord], ContestSimResult],
) -> None:
    """(4) Marginal Integrity: simulated means match targets, right-skewed, capped at maxima."""
    _, pool, res = sim_run_seed42
    unlocked_idxs = [i for i, p in enumerate(pool) if not p.game_locked]
    sim_means = res.sim_scores.mean(axis=0)

    for idx in unlocked_idxs:
        target = res.marginals[idx].target_mean
        assert abs(float(sim_means[idx]) - target) <= 0.45

        centered = res.sim_scores[:, idx] - float(sim_means[idx])
        std = float(np.std(centered))
        skew = float(np.mean((centered / std) ** 3))
        assert skew > 0.0, f"Expected right-skewed marginal for idx={idx}, got skew={skew:.4f}"

    for idx, p in enumerate(pool):
        assert float(res.sim_scores[:, idx].max()) <= POSITION_MAXIMA[p.position] + 1e-9


def test_invariant_5_seed_reproducibility(
    nfl_classic_lock: SlateLockVerified,
    nfl_classic_pool: list[PlayerRecord],
) -> None:
    """(5) Reproducibility: pinned seed produces bit-identical output across runs."""
    run_a = run_contest_simulation(nfl_classic_lock, nfl_classic_pool, n_sims=1000, seed=42)
    run_b = run_contest_simulation(nfl_classic_lock, nfl_classic_pool, n_sims=1000, seed=42)
    run_diff = run_contest_simulation(nfl_classic_lock, nfl_classic_pool, n_sims=1000, seed=99)

    assert np.array_equal(run_a.sim_scores, run_b.sim_scores)
    assert np.array_equal(run_a.lineup_simulated_rois, run_b.lineup_simulated_rois)
    assert np.array_equal(run_a.player_exposures, run_b.player_exposures)
    assert np.array_equal(run_a.player_optimal_pcts, run_b.player_optimal_pcts)
    assert not np.array_equal(run_a.lineup_simulated_rois, run_diff.lineup_simulated_rois)
