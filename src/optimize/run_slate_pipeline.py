"""End-to-end 10,000-trial Monte Carlo sim, invariant gate, and 6-lineup portfolio exporter."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from src.models import PlayerRecord, SlateLockVerified
from src.optimize.build_portfolio import (
    OptimizedLineup,
    build_portfolio,
    validate_lineup_legality,
)
from src.optimize.export_fanduel_csv import export_fanduel_csv
from src.sim.contest_sim import (
    ContestSimResult,
    _interp_prefix,
    build_top_heavy_payout_ladder,
    run_contest_simulation,
    validate_sim_invariants,
)


def _evaluate_candidate_lineups(
    candidates: list[OptimizedLineup],
    sim_res: ContestSimResult,
    slate_lock: SlateLockVerified,
) -> list[dict[str, object]]:
    """Evaluate candidate lineups directly against the 10,000 simulated contest trials."""
    id_to_idx = {p.player_id: i for i, p in enumerate(sim_res.players)}
    ladder = build_top_heavy_payout_ladder(
        field_size=slate_lock.field_size,
        entry_fee=slate_lock.entry_fee,
        rake=slate_lock.rake,
    )
    prefix = np.concatenate(([0.0], np.cumsum(ladder)))
    paid_cutoff = float(np.count_nonzero(ladder > 0.0))
    top_1pct_cutoff = max(1.0, 0.01 * float(slate_lock.field_size))

    field_idx_mat = np.array([lu.player_indices for lu in sim_res.field_lineups], dtype=int)
    field_scores = sim_res.sim_scores[:, field_idx_mat].sum(axis=2)
    mults = np.array([lu.multiplicity for lu in sim_res.field_lineups], dtype=float)

    evaluated: list[dict[str, object]] = []
    for lu in candidates:
        c_idxs = [id_to_idx[p.player_id] for p in lu.players]
        c_scores = sim_res.sim_scores[:, c_idxs].sum(axis=1)

        payout_sum = 0.0
        wins = 0
        top1s = 0
        cashes = 0
        for s in range(sim_res.n_sims):
            sc = float(c_scores[s])
            better_mass = float(mults[field_scores[s] > sc].sum())
            tied_mass = float(mults[field_scores[s] == sc].sum()) + 1.0
            r_start = better_mass
            r_end = min(float(slate_lock.field_size), r_start + tied_mass)
            payout = float(
                (_interp_prefix(prefix, np.array([r_end]))[0]
                 - _interp_prefix(prefix, np.array([r_start]))[0])
                / max(r_end - r_start, 1e-9)
            )
            payout_sum += payout
            if r_start < 1.0:
                wins += 1
            if r_start < top_1pct_cutoff:
                top1s += 1
            if r_start < paid_cutoff:
                cashes += 1

        mean_payout = payout_sum / float(sim_res.n_sims)
        sim_roi = (mean_payout - slate_lock.entry_fee) / slate_lock.entry_fee
        sum_own = sum(p.projected_ownership for p in lu.players)
        evaluated.append(
            {
                "lineup": lu,
                "mean_sim_score": round(float(c_scores.mean()), 2),
                "p95_ceiling": round(float(np.percentile(c_scores, 95)), 2),
                "sim_roi": round(sim_roi, 4),
                "win_rate": round(wins / float(sim_res.n_sims), 4),
                "top_1pct_rate": round(top1s / float(sim_res.n_sims), 4),
                "cash_rate": round(cashes / float(sim_res.n_sims), 4),
                "sum_ownership": round(sum_own, 4),
            }
        )

    evaluated.sort(key=lambda item: float(str(item["sim_roi"])), reverse=True)
    return evaluated


def run_pipeline(slate_id: str = "cfb_2026-12-05_137431") -> Path:
    """Run 10,000-trial sim, check all 5 invariants, select 6 lineups, and export CSVs."""
    lock = SlateLockVerified.model_validate_json(
        Path("state/slate_lock_verified.json").read_text(encoding="utf-8")
    )
    pool_raw = json.loads(
        Path(f"slates/{slate_id}/player_pool_calibrated.json").read_text(encoding="utf-8")
    )
    players = [PlayerRecord.model_validate(item) for item in pool_raw]

    sim_res = run_contest_simulation(
        slate_lock=lock,
        players=players,
        n_sims=10000,
        seed=42,
        distinct_field_target=190,
    )
    invariants = validate_sim_invariants(sim_res)
    sim_recheck_a = run_contest_simulation(
        slate_lock=lock,
        players=players,
        n_sims=500,
        seed=42,
        distinct_field_target=190,
    )
    sim_recheck_b = run_contest_simulation(
        slate_lock=lock,
        players=players,
        n_sims=500,
        seed=42,
        distinct_field_target=190,
    )
    invariants["seed_reproducibility"] = bool(
        np.array_equal(sim_recheck_a.sim_scores, sim_recheck_b.sim_scores)
        and np.array_equal(sim_recheck_a.lineup_simulated_rois, sim_recheck_b.lineup_simulated_rois)
    )
    if not all(invariants.values()):
        raise RuntimeError(f"Simulation invariants failed: {invariants}")

    # Build leverage-adjusted player pools to generate diverse high-ROI candidates.
    lev_by_id = {
        p.player_id: float(lev)
        for p, lev in zip(sim_res.players, sim_res.player_leverages, strict=True)
    }
    candidates_by_key: dict[tuple[str, ...], OptimizedLineup] = {}
    for own_pen in (0.35, 1.25, 2.25, 3.25):
        adjusted_pool = [
            p.model_copy(
                update={
                    "projected_mean": max(
                        1.0, round(p.projected_mean + 2.0 * lev_by_id[p.player_id], 3)
                    )
                }
            )
            for p in players
        ]
        batch = build_portfolio(
            slate_lock=lock,
            players=adjusted_pool,
            entry_cap="20-Max",
            max_exposure=0.55,
            min_uniques=2,
            ownership_penalty=own_pen,
            num_lineups=8,
        )
        raw_by_id = {p.player_id: p for p in players}
        for lu in batch:
            restored_players = tuple(raw_by_id[p.player_id] for p in lu.players)
            restored = OptimizedLineup(
                slots=lu.slots,
                players=restored_players,
                total_salary=lu.total_salary,
                projected_score=round(sum(p.projected_mean for p in restored_players), 2),
                product_ownership=lu.product_ownership,
            )
            validate_lineup_legality(
                restored,
                fmt=lock.format,
                salary_cap=lock.salary_cap,
                max_per_team=lock.max_per_team,
                min_teams=lock.min_teams,
                n_slate_games=len(lock.games),
            )
            key = tuple(sorted(p.player_id for p in restored.players))
            candidates_by_key[key] = restored

    evaluated = _evaluate_candidate_lineups(list(candidates_by_key.values()), sim_res, lock)

    # Select top 6 lineups enforcing >= 2 unique players between all pairs (>= 3 between #1 & #2).
    selected: list[dict[str, object]] = []
    for cand in evaluated:
        lu = cand["lineup"]
        assert isinstance(lu, OptimizedLineup)
        ids = {p.player_id for p in lu.players}
        if len(selected) == 1:
            first_lu = selected[0]["lineup"]
            assert isinstance(first_lu, OptimizedLineup)
            if len(ids - {p.player_id for p in first_lu.players}) < 3:
                continue
        if any(
            len(ids - {p.player_id for p in prev["lineup"].players}) < 2  # type: ignore[union-attr]
            for prev in selected
        ):
            continue
        selected.append(cand)
        if len(selected) == 6:
            break

    if len(selected) < 6:
        raise RuntimeError(f"Only found {len(selected)} distinct legal lineups; expected 6.")

    selected_lineups = [item["lineup"] for item in selected if isinstance(item["lineup"], OptimizedLineup)]
    export_dir = Path(f"slates/{slate_id}/exports")
    top2_csv = export_fanduel_csv(
        selected_lineups[:2],
        export_dir / "fanduel_upload_top2_flea_flicker.csv",
        fmt=lock.format,
        salary_cap=lock.salary_cap,
        max_per_team=lock.max_per_team,
        min_teams=lock.min_teams,
        n_slate_games=len(lock.games),
    )
    all6_csv = export_fanduel_csv(
        selected_lineups,
        export_dir / f"fanduel_upload_all6_{slate_id}.csv",
        fmt=lock.format,
        salary_cap=lock.salary_cap,
        max_per_team=lock.max_per_team,
        min_teams=lock.min_teams,
        n_slate_games=len(lock.games),
    )

    report = {
        "slate_id": slate_id,
        "n_sims": sim_res.n_sims,
        "seed": sim_res.seed,
        "invariants": invariants,
        "top2_csv": str(top2_csv),
        "all6_csv": str(all6_csv),
        "lineups": [
            {
                "rank": idx + 1,
                "tier": "PRIMARY_2MAX_FLEA_FLICKER" if idx < 2 else "ADDITIONAL_TOURNAMENT",
                "total_salary": item["lineup"].total_salary,  # type: ignore[union-attr]
                "projected_score": item["lineup"].projected_score,  # type: ignore[union-attr]
                "mean_sim_score": item["mean_sim_score"],
                "p95_ceiling": item["p95_ceiling"],
                "sim_roi": item["sim_roi"],
                "win_rate": item["win_rate"],
                "top_1pct_rate": item["top_1pct_rate"],
                "cash_rate": item["cash_rate"],
                "sum_ownership": item["sum_ownership"],
                "players": [
                    {
                        "slot": slot,
                        "player_id": p.player_id,
                        "name": p.name,
                        "position": p.position,
                        "team": p.team,
                        "game": p.game,
                        "salary": p.salary,
                        "projected_mean": p.projected_mean,
                        "projected_ownership": p.projected_ownership,
                    }
                    for slot, p in zip(
                        item["lineup"].slots,  # type: ignore[union-attr]
                        item["lineup"].players,  # type: ignore[union-attr]
                        strict=True,
                    )
                ],
            }
            for idx, item in enumerate(selected)
        ],
    }
    report_path = Path(f"slates/{slate_id}/sim_and_portfolio_report.json")
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report_path


if __name__ == "__main__":
    out = run_pipeline()
    print(json.dumps({"report": str(out)}))
