"""FanDuel Late Swap engine: zero-variance locking and scoreboard-pace pivoting."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from src.models import FORMAT_RULES, PlayerRecord, SlateLockVerified
from src.optimize.build_portfolio import OptimizedLineup, validate_lineup_legality

SwapStrategy = Literal["ceiling", "balanced", "floor"]


@dataclass(frozen=True)
class LateSwapResult:
    """Result of evaluating and executing Late Swap for one lineup."""

    strategy: SwapStrategy
    pace_delta: float
    locked_player_ids: tuple[str, ...]
    swapped_out_ids: tuple[str, ...]
    updated_lineup: OptimizedLineup


def execute_late_swap(
    current_lineup: OptimizedLineup,
    slate_lock: SlateLockVerified,
    updated_pool: list[PlayerRecord],
    top_1pct_target_score: float,
) -> LateSwapResult:
    """Lock finished games (0 variance), purge confirmed_out, and pivot unlocked slots."""
    if not slate_lock.late_swap:
        raise ValueError("Late Swap is disabled on this locked tournament.")

    spec = FORMAT_RULES[slate_lock.format]
    pool_by_id = {p.player_id: p for p in updated_pool}

    locked_slots: dict[int, PlayerRecord] = {}
    locked_realized = 0.0
    swapped_out: list[str] = []

    for slot_idx, old_p in enumerate(current_lineup.players):
        fresh = pool_by_id.get(old_p.player_id, old_p)
        if fresh.game_locked:
            # Zero out variance on finished games by pinning realized points.
            locked_p = fresh.model_copy(
                update={
                    "projected_std": 0.0,
                    "projected_mean": (
                        fresh.realized_points
                        if fresh.realized_points is not None
                        else fresh.projected_mean
                    ),
                }
            )
            locked_slots[slot_idx] = locked_p
            mult = (
                spec.mvp_points_multiplier
                if slot_idx == 0 and spec.mvp_points_multiplier > 1.0
                else 1.0
            )
            locked_realized += locked_p.projected_mean * mult
        elif fresh.confirmed_out:
            swapped_out.append(fresh.player_id)

    expected_current = 0.0
    for idx, p in enumerate(current_lineup.players):
        fresh_p = pool_by_id.get(p.player_id, p)
        pts = (
            fresh_p.realized_points
            if fresh_p.game_locked and fresh_p.realized_points is not None
            else fresh_p.projected_mean
        )
        mult = spec.mvp_points_multiplier if idx == 0 and spec.mvp_points_multiplier > 1.0 else 1.0
        expected_current += pts * mult
    pace_delta = round(expected_current - top_1pct_target_score, 4)

    if pace_delta < -3.0:
        strategy: SwapStrategy = "ceiling"
    elif pace_delta > 3.0:
        strategy = "floor"
    else:
        strategy = "balanced"

    # Build slot-assignment MILP: x[s, i] == 1 if player i fills slot s.
    n_slots = len(spec.roster_slots)
    n_players = len(updated_pool)
    n_vars = n_slots * n_players
    integrality = np.ones(n_vars, dtype=int)
    lb = np.zeros(n_vars, dtype=float)
    ub = np.ones(n_vars, dtype=float)
    c = np.zeros(n_vars, dtype=float)

    for s_idx, slot_name in enumerate(spec.roster_slots):
        allowed = spec.slot_eligibility[slot_name.upper()]
        pt_mult = (
            spec.mvp_points_multiplier if s_idx == 0 and spec.mvp_points_multiplier > 1.0 else 1.0
        )
        for p_idx, p in enumerate(updated_pool):
            var_i = s_idx * n_players + p_idx
            if s_idx in locked_slots:
                if p.player_id == locked_slots[s_idx].player_id:
                    lb[var_i] = 1.0
                    ub[var_i] = 1.0
                else:
                    ub[var_i] = 0.0
                continue

            # Unlocked slot cannot use a locked-game or confirmed-out player.
            if p.game_locked or p.confirmed_out or p.position not in allowed:
                ub[var_i] = 0.0
                continue
            if s_idx == 0 and spec.mvp_salary_multiplier > 1.0 and p.position == "K":
                ub[var_i] = 0.0
                continue

            std = p.projected_std if p.projected_std > 0.0 else 0.4 * p.projected_mean
            if strategy == "ceiling":
                # Chase high ceiling & low ownership leverage when trailing top-1% pace.
                score_val = p.projected_mean + 0.85 * std - 4.0 * p.projected_ownership
            elif strategy == "floor":
                # Protect median floor when leading pace.
                score_val = p.projected_mean - 0.35 * std
            else:
                score_val = p.projected_mean
            c[var_i] = -(pt_mult * score_val)

    rows: list[np.ndarray] = []
    lbs: list[float] = []
    ubs: list[float] = []

    def add_row(vec: np.ndarray, lo: float, hi: float) -> None:
        rows.append(vec)
        lbs.append(lo)
        ubs.append(hi)

    # Exactly 1 player per slot.
    for s_idx in range(n_slots):
        v = np.zeros(n_vars)
        v[s_idx * n_players : (s_idx + 1) * n_players] = 1.0
        add_row(v, 1.0, 1.0)

    # Each player at most once.
    for p_idx in range(n_players):
        v = np.zeros(n_vars)
        for s_idx in range(n_slots):
            v[s_idx * n_players + p_idx] = 1.0
        add_row(v, 0.0, 1.0)

    # Salary cap.
    v_sal = np.zeros(n_vars)
    for s_idx in range(n_slots):
        sal_mult = (
            spec.mvp_salary_multiplier if s_idx == 0 and spec.mvp_salary_multiplier > 1.0 else 1.0
        )
        for p_idx, p in enumerate(updated_pool):
            v_sal[s_idx * n_players + p_idx] = float(round(p.salary * sal_mult))
    add_row(v_sal, 0.0, float(slate_lock.salary_cap))

    # Max per team.
    teams = sorted({p.team for p in updated_pool})
    for t in teams:
        v_t = np.zeros(n_vars)
        for s_idx in range(n_slots):
            for p_idx, p in enumerate(updated_pool):
                if p.team == t:
                    v_t[s_idx * n_players + p_idx] = 1.0
        add_row(v_t, 0.0, float(slate_lock.max_per_team))

    # CFB Classic max 2 WRs per team & S-FLEX QB2 on >3-game slates.
    if slate_lock.format == "CFB_CLASSIC":
        for t in teams:
            v_wr = np.zeros(n_vars)
            for s_idx in range(n_slots):
                for p_idx, p in enumerate(updated_pool):
                    if p.team == t and p.position == "WR":
                        v_wr[s_idx * n_players + p_idx] = 1.0
            add_row(v_wr, 0.0, 2.0)

    res = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(np.vstack(rows), lbs, ubs),
    )
    if not res.success:
        raise RuntimeError("Late Swap MILP could not find a legal replacement lineup.")

    x = np.round(res.x).astype(int).reshape((n_slots, n_players))
    new_players_list: list[PlayerRecord] = []
    for s_idx in range(n_slots):
        p_idx = int(np.flatnonzero(x[s_idx] == 1)[0])
        if s_idx in locked_slots:
            new_players_list.append(locked_slots[s_idx])
        else:
            new_players_list.append(updated_pool[p_idx])

    new_players = tuple(new_players_list)
    total_sal = sum(
        int(
            round(
                p.salary
                * (
                    spec.mvp_salary_multiplier
                    if s_idx == 0 and spec.mvp_salary_multiplier > 1.0
                    else 1.0
                )
            )
        )
        for s_idx, p in enumerate(new_players)
    )
    proj = sum(
        p.projected_mean
        * (spec.mvp_points_multiplier if s_idx == 0 and spec.mvp_points_multiplier > 1.0 else 1.0)
        for s_idx, p in enumerate(new_players)
    )
    prod_own = float(np.prod([max(p.projected_ownership, 1e-4) for p in new_players]))

    updated = OptimizedLineup(
        slots=current_lineup.slots,
        players=new_players,
        total_salary=total_sal,
        projected_score=round(proj, 4),
        product_ownership=prod_own,
    )
    validate_lineup_legality(
        updated,
        fmt=slate_lock.format,
        salary_cap=slate_lock.salary_cap,
        max_per_team=slate_lock.max_per_team,
        min_teams=slate_lock.min_teams,
        n_slate_games=len(slate_lock.games),
    )

    return LateSwapResult(
        strategy=strategy,
        pace_delta=pace_delta,
        locked_player_ids=tuple(p.player_id for p in locked_slots.values()),
        swapped_out_ids=tuple(swapped_out),
        updated_lineup=updated,
    )
