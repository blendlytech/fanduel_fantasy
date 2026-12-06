"""Contest-scaled FanDuel MILP portfolio builder across all 4 tournament formats."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from src.models import FORMAT_RULES, ContestFormat, EntryCapType, PlayerRecord, SlateLockVerified


@dataclass(frozen=True)
class OptimizedLineup:
    """Validated FanDuel lineup produced by the MILP optimizer."""

    slots: tuple[str, ...]
    players: tuple[PlayerRecord, ...]
    total_salary: int
    projected_score: float
    product_ownership: float


def validate_lineup_legality(
    lineup: OptimizedLineup,
    fmt: ContestFormat,
    salary_cap: int | None = None,
    max_per_team: int | None = None,
    min_teams: int | None = None,
    n_slate_games: int = 4,
) -> None:
    """Enforce exact FanDuel roster, salary, stack, and team-limit legality."""
    spec = FORMAT_RULES[fmt]
    cap = salary_cap if salary_cap is not None else spec.salary_cap
    max_team = max_per_team if max_per_team is not None else spec.max_per_team
    req_teams = min_teams if min_teams is not None else spec.min_teams

    if len(lineup.players) != len(spec.roster_slots):
        raise ValueError(
            f"{fmt} requires {len(spec.roster_slots)} slots, got {len(lineup.players)}."
        )
    if len({p.player_id for p in lineup.players}) != len(lineup.players):
        raise ValueError("Duplicate player detected in lineup.")

    computed_sal = 0
    team_counts: dict[str, int] = {}
    for idx, (slot_name, player) in enumerate(zip(lineup.slots, lineup.players, strict=True)):
        allowed = spec.slot_eligibility[slot_name.upper()]
        if player.position not in allowed:
            raise ValueError(
                f"Player {player.name} ({player.position}) illegal in slot {slot_name}."
            )
        mult = spec.mvp_salary_multiplier if idx == 0 and spec.mvp_salary_multiplier > 1.0 else 1.0
        computed_sal += int(round(player.salary * mult))
        team_counts[player.team] = team_counts.get(player.team, 0) + 1

    if computed_sal > cap:
        raise ValueError(f"Salary {computed_sal} exceeds cap {cap}.")
    if max(team_counts.values()) > max_team:
        raise ValueError(f"Team cap exceeded: {team_counts} > {max_team}.")
    if len(team_counts) < req_teams:
        raise ValueError(f"Represented teams {len(team_counts)} < minimum {req_teams}.")

    if fmt in {"NFL_SINGLE_GAME", "CFB_SINGLE_GAME"}:
        if lineup.players[0].position == "K":
            raise ValueError("Kickers are excluded from MVP.")
        k_def_cnt = sum(1 for p in lineup.players if p.position in {"K", "DEF"})
        if k_def_cnt > 2:
            raise ValueError(f"Single-Game max 2 combined K/DEF violated ({k_def_cnt}).")
        if lineup.players[0].position == "WR":
            mvp_team = lineup.players[0].team
            same_team_qbs = [p for p in lineup.players if p.team == mvp_team and p.position == "QB"]
            extra_receivers = [
                p for p in lineup.players[1:] if p.team == mvp_team and p.position in {"WR", "TE"}
            ]
            if not same_team_qbs:
                raise ValueError("MVP WR must be paired with his same-team QB.")
            if len(extra_receivers) > 1:
                raise ValueError("MVP WR + QB allows at most 1 additional same-team WR/TE.")
        for def_p in [p for p in lineup.players if p.position == "DEF"]:
            opp_off = [
                p for p in lineup.players if p.team == def_p.opponent and p.position != "DEF"
            ]
            if len(opp_off) > 3:
                raise ValueError("Single-Game DEF allows at most 3 opposing players.")

    if fmt == "CFB_CLASSIC":
        wr_by_team: dict[str, int] = {}
        for p in lineup.players:
            if p.position in {"WR", "TE"}:
                t_eff = p.effective_team
                wr_by_team[t_eff] = wr_by_team.get(t_eff, 0) + 1
        if wr_by_team and max(wr_by_team.values()) > 2:
            raise ValueError("CFB Classic enforces max 2 WRs per team.")
        if n_slate_games > 3 and lineup.players[-1].position != "QB":
            raise ValueError("CFB Classic on >3-game slates defaults S-FLEX to QB2.")
        for qb in [p for p in lineup.players if p.position == "QB" and p.is_pocket_passer]:
            if wr_by_team.get(qb.effective_team, 0) < 1:
                raise ValueError(f"Pocket-passer CFB QB {qb.name} must be stacked with >=1 WR.")


def _solve_single_game_milp(
    players: list[PlayerRecord],
    fmt: ContestFormat,
    salary_cap: int,
    max_per_team: int,
    min_teams: int,
    prior_selections: list[set[int]],
    min_uniques: int,
    exposure_caps: dict[int, int],
    prior_counts: dict[int, int],
    ownership_penalty: float,
) -> OptimizedLineup | None:
    """Solve 6-slot 1.5x MVP Single-Game lineup via scipy.optimize.milp."""
    spec = FORMAT_RULES[fmt]
    n = len(players)
    # Variables: 0..n-1 are MVP (x_mvp), n..2n-1 are UTIL/FLEX (x_util).
    n_vars = 2 * n
    integrality = np.ones(n_vars, dtype=int)
    ub = np.ones(n_vars, dtype=float)
    lb = np.zeros(n_vars, dtype=float)

    for i, p in enumerate(players):
        if p.confirmed_out:
            ub[i] = 0.0
            ub[n + i] = 0.0
        if p.position == "K":
            ub[i] = 0.0  # Kickers excluded from MVP
        if prior_counts.get(i, 0) >= exposure_caps.get(i, 10_000):
            ub[i] = 0.0
            ub[n + i] = 0.0

    # Objective: maximize projected points (1.5x MVP) - ownership_penalty * log(own).
    c = np.zeros(n_vars, dtype=float)
    for i, p in enumerate(players):
        log_own = float(np.log(max(p.projected_ownership, 1e-3)))
        c[i] = -(spec.mvp_points_multiplier * p.projected_mean + ownership_penalty * (-log_own))
        c[n + i] = -(p.projected_mean + ownership_penalty * (-log_own))

    rows: list[np.ndarray] = []
    lbs: list[float] = []
    ubs: list[float] = []

    def add_row(vec: np.ndarray, lo: float, hi: float) -> None:
        rows.append(vec)
        lbs.append(lo)
        ubs.append(hi)

    # Exactly 1 MVP and 5 UTIL/FLEX.
    v = np.zeros(n_vars)
    v[:n] = 1.0
    add_row(v, 1.0, 1.0)

    v = np.zeros(n_vars)
    v[n:] = 1.0
    add_row(v, 5.0, 5.0)

    # Each player at most once.
    for i in range(n):
        v = np.zeros(n_vars)
        v[i] = 1.0
        v[n + i] = 1.0
        add_row(v, 0.0, 1.0)

    # Salary cap with 1.5x MVP salary multiplier.
    v = np.zeros(n_vars)
    for i, p in enumerate(players):
        v[i] = float(round(p.salary * spec.mvp_salary_multiplier))
        v[n + i] = float(p.salary)
    add_row(v, 0.0, float(salary_cap))

    # Team limits (1..max_per_team on each team when min_teams == 2).
    teams = sorted({p.team for p in players})
    for t in teams:
        v = np.zeros(n_vars)
        for i, p in enumerate(players):
            if p.team == t:
                v[i] = 1.0
                v[n + i] = 1.0
        add_row(v, 1.0 if len(teams) == 2 and min_teams >= 2 else 0.0, float(max_per_team))

    # Max 2 combined K + DEF.
    v = np.zeros(n_vars)
    for i, p in enumerate(players):
        if p.position in {"K", "DEF"}:
            v[i] = 1.0
            v[n + i] = 1.0
    add_row(v, 0.0, 2.0)

    # MVP WR rules: paired with QB and at most 1 extra same-team WR/TE.
    for i, p in enumerate(players):
        if p.position == "WR":
            v_qb = np.zeros(n_vars)
            v_qb[i] = -1.0
            for j, q in enumerate(players):
                if q.team == p.team and q.position == "QB":
                    v_qb[j] = 1.0
                    v_qb[n + j] = 1.0
            add_row(v_qb, 0.0, 10.0)

            v_extra = np.zeros(n_vars)
            v_extra[i] = 6.0  # active only when i is MVP
            for j, r in enumerate(players):
                if j != i and r.team == p.team and r.position in {"WR", "TE"}:
                    v_extra[n + j] = 1.0
            add_row(v_extra, 0.0, 7.0)  # <= 1 extra when x_mvp[i] == 1

    # Max 3 opposing players vs rostered DEF.
    for i, p in enumerate(players):
        if p.position == "DEF":
            v_opp = np.zeros(n_vars)
            v_opp[i] = 6.0
            v_opp[n + i] = 6.0
            for j, o in enumerate(players):
                if o.team == p.opponent and o.position != "DEF":
                    v_opp[j] += 1.0
                    v_opp[n + j] += 1.0
            add_row(v_opp, 0.0, 9.0)

    # Exclusion cuts for min_uniques.
    for prev in prior_selections:
        v_cut = np.zeros(n_vars)
        for i in prev:
            v_cut[i] = 1.0
            v_cut[n + i] = 1.0
        add_row(v_cut, 0.0, float(6 - min_uniques))

    res = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(np.vstack(rows), lbs, ubs),
    )
    if not res.success:
        return None

    x = np.round(res.x).astype(int)
    mvp_idx = int(np.flatnonzero(x[:n] == 1)[0])
    util_idxs = [int(i) for i in np.flatnonzero(x[n:] == 1)]
    chosen = [mvp_idx, *util_idxs]

    total_sal = int(round(players[mvp_idx].salary * spec.mvp_salary_multiplier)) + sum(
        players[i].salary for i in util_idxs
    )
    proj = spec.mvp_points_multiplier * players[mvp_idx].projected_mean + sum(
        players[i].projected_mean for i in util_idxs
    )
    prod_own = float(np.prod([max(players[i].projected_ownership, 1e-4) for i in chosen]))

    return OptimizedLineup(
        slots=spec.roster_slots,
        players=tuple(players[i] for i in chosen),
        total_salary=total_sal,
        projected_score=round(proj, 4),
        product_ownership=prod_own,
    )


def _solve_classic_milp(
    players: list[PlayerRecord],
    fmt: ContestFormat,
    salary_cap: int,
    max_per_team: int,
    min_teams: int,
    n_slate_games: int,
    prior_selections: list[set[int]],
    min_uniques: int,
    exposure_caps: dict[int, int],
    prior_counts: dict[int, int],
    ownership_penalty: float,
    require_cfb_diversity: bool = True,
) -> OptimizedLineup | None:
    """Solve NFL_CLASSIC (9 slots) or CFB_CLASSIC (7 slots) via scipy.optimize.milp."""
    spec = FORMAT_RULES[fmt]
    n = len(players)
    teams = sorted({p.team for p in players})
    n_teams = len(teams)
    # Binary variables: 0..n-1 player selected x_i; n..n+n_teams-1 team used y_t.
    n_vars = n + n_teams
    integrality = np.ones(n_vars, dtype=int)
    lb = np.zeros(n_vars, dtype=float)
    ub = np.ones(n_vars, dtype=float)

    for i, p in enumerate(players):
        if p.confirmed_out or prior_counts.get(i, 0) >= exposure_caps.get(i, 10_000):
            ub[i] = 0.0

    c = np.zeros(n_vars, dtype=float)
    for i, p in enumerate(players):
        log_own = float(np.log(max(p.projected_ownership, 1e-3)))
        c[i] = -(p.projected_mean + ownership_penalty * (-log_own))

    rows: list[np.ndarray] = []
    lbs: list[float] = []
    ubs: list[float] = []

    def add_row(vec: np.ndarray, lo: float, hi: float) -> None:
        rows.append(vec)
        lbs.append(lo)
        ubs.append(hi)

    n_slots = len(spec.roster_slots)
    v = np.zeros(n_vars)
    v[:n] = 1.0
    add_row(v, float(n_slots), float(n_slots))

    # Salary cap.
    v = np.zeros(n_vars)
    for i, p in enumerate(players):
        v[i] = float(p.salary)
    add_row(v, 0.0, float(salary_cap))

    # Position slot bounds.
    def pos_vec(pos_set: set[str]) -> np.ndarray:
        pv = np.zeros(n_vars)
        for i, p in enumerate(players):
            if p.position in pos_set:
                pv[i] = 1.0
        return pv

    if fmt == "NFL_CLASSIC":
        add_row(pos_vec({"QB"}), 1.0, 1.0)
        add_row(pos_vec({"DEF"}), 1.0, 1.0)
        add_row(pos_vec({"RB"}), 2.0, 3.0)
        add_row(pos_vec({"WR"}), 3.0, 4.0)
        add_row(pos_vec({"TE"}), 1.0, 2.0)
        add_row(pos_vec({"RB", "WR", "TE"}), 7.0, 7.0)
    else:  # CFB_CLASSIC
        qb_hi = 2.0
        qb_lo = 2.0 if n_slate_games > 3 else 1.0
        add_row(pos_vec({"QB"}), qb_lo, qb_hi)
        add_row(pos_vec({"RB"}), 2.0, 3.0)
        add_row(pos_vec({"WR", "TE"}), 3.0, 4.0)
        add_row(pos_vec({"K", "DEF"}), 0.0, 0.0)
        # Max 2 WRs/TEs per effective football team.
        eff_teams = sorted({p.effective_team for p in players})
        for t in eff_teams:
            vw = np.zeros(n_vars)
            for i, p in enumerate(players):
                if p.effective_team == t and p.position in {"WR", "TE"}:
                    vw[i] = 1.0
            add_row(vw, 0.0, 2.0)
        # Pocket-passer QB must have >= 1 same-effective-team WR/TE.
        for i, p in enumerate(players):
            if p.position == "QB" and p.is_pocket_passer:
                vs = np.zeros(n_vars)
                vs[i] = -1.0
                for j, w in enumerate(players):
                    if w.effective_team == p.effective_team and w.position in {"WR", "TE"}:
                        vs[j] = 1.0
                add_row(vs, 0.0, 5.0)
        if require_cfb_diversity:
            v_u20 = np.zeros(n_vars)
            v_u10 = np.zeros(n_vars)
            for i, p in enumerate(players):
                if p.projected_ownership < 0.20:
                    v_u20[i] = 1.0
                if p.projected_ownership < 0.10:
                    v_u10[i] = 1.0
            if v_u20.sum() >= 2:
                add_row(v_u20, 2.0, float(n_slots))
            if v_u10.sum() >= 1:
                add_row(v_u10, 1.0, float(n_slots))

    # Per-team cap & min distinct teams linkage: sum x_i <= max_per_team * y_t; y_t <= sum x_i.
    for t_idx, t in enumerate(teams):
        vt = np.zeros(n_vars)
        vt_link = np.zeros(n_vars)
        for i, p in enumerate(players):
            if p.team == t:
                vt[i] = 1.0
                vt_link[i] = 1.0
        vt[n + t_idx] = -float(max_per_team)
        add_row(vt, -10.0, 0.0)
        vt_link[n + t_idx] = -1.0
        add_row(vt_link, 0.0, 10.0)

    v_min_t = np.zeros(n_vars)
    v_min_t[n:] = 1.0
    add_row(v_min_t, float(min_teams), float(n_teams))

    for prev in prior_selections:
        v_cut = np.zeros(n_vars)
        for i in prev:
            v_cut[i] = 1.0
        add_row(v_cut, 0.0, float(n_slots - min_uniques))

    res = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(np.vstack(rows), lbs, ubs),
    )
    if not res.success:
        return None

    x = np.round(res.x[:n]).astype(int)
    chosen = [int(i) for i in np.flatnonzero(x == 1)]
    ordered = _assign_classic_slots(players, chosen, fmt)
    total_sal = sum(p.salary for p in ordered)
    proj = sum(p.projected_mean for p in ordered)
    prod_own = float(np.prod([max(p.projected_ownership, 1e-4) for p in ordered]))

    return OptimizedLineup(
        slots=spec.roster_slots,
        players=ordered,
        total_salary=total_sal,
        projected_score=round(proj, 4),
        product_ownership=prod_own,
    )


def _assign_classic_slots(
    players: list[PlayerRecord],
    chosen: list[int],
    fmt: ContestFormat,
) -> tuple[PlayerRecord, ...]:
    """Map selected player indices onto exact FanDuel Classic slot sequence."""
    pool = [players[i] for i in chosen]
    qbs = [p for p in pool if p.position == "QB"]
    rbs = [p for p in pool if p.position == "RB"]
    wrs = [p for p in pool if p.position == "WR"]
    tes = [p for p in pool if p.position == "TE"]
    defs = [p for p in pool if p.position == "DEF"]

    if fmt == "NFL_CLASSIC":
        flex = rbs[2] if len(rbs) > 2 else (wrs[3] if len(wrs) > 3 else tes[1])
        return (qbs[0], rbs[0], rbs[1], wrs[0], wrs[1], wrs[2], tes[0], flex, defs[0])

    # CFB_CLASSIC: QB, RB, RB, WR, WR, WR, S-FLEX (TE eligible at WR/S-FLEX)
    cfb_wrs = [p for p in pool if p.position in {"WR", "TE"}]
    sflex = qbs[1] if len(qbs) > 1 else (rbs[2] if len(rbs) > 2 else cfb_wrs[3])
    return (qbs[0], rbs[0], rbs[1], cfb_wrs[0], cfb_wrs[1], cfb_wrs[2], sflex)


def build_portfolio(
    slate_lock: SlateLockVerified,
    players: list[PlayerRecord],
    entry_cap: EntryCapType | None = None,
    max_exposure: float = 0.45,
    min_uniques: int = 2,
    ownership_penalty: float = 0.35,
    num_lineups: int | None = None,
) -> list[OptimizedLineup]:
    """Build contest-scaled FanDuel GPP lineup portfolio."""
    cap_type = entry_cap if entry_cap is not None else slate_lock.entry_cap
    default_counts = {"SE": 1, "2-Max": 2, "3-Max": 3, "20-Max": 20, "150-Max": 150}
    target_count = (
        num_lineups
        if num_lineups is not None
        else (slate_lock.target_lineups or default_counts[cap_type])
    )
    eff_uniques = 2 if target_count <= 6 else min_uniques
    if cap_type == "2-Max" and target_count == 2 and max_exposure < 1.0:
        eff_max_exp = 1.0
    elif target_count <= 6 and max_exposure < 0.67:
        eff_max_exp = 0.67
    else:
        eff_max_exp = max_exposure
    n_games = len(slate_lock.games)

    exposure_caps = {
        i: (1 if target_count == 1 else max(1, int(np.floor(eff_max_exp * target_count))))
        for i in range(len(players))
    }
    id_to_idx = {p.player_id: i for i, p in enumerate(players)}
    prior_selections: list[set[int]] = []
    prior_counts: dict[int, int] = {}
    portfolio: list[OptimizedLineup] = []

    for _ in range(target_count):
        if slate_lock.format in {"NFL_SINGLE_GAME", "CFB_SINGLE_GAME"}:
            lu = _solve_single_game_milp(
                players=players,
                fmt=slate_lock.format,
                salary_cap=slate_lock.salary_cap,
                max_per_team=slate_lock.max_per_team,
                min_teams=slate_lock.min_teams,
                prior_selections=prior_selections,
                min_uniques=eff_uniques,
                exposure_caps=exposure_caps,
                prior_counts=prior_counts,
                ownership_penalty=ownership_penalty,
            )
        else:
            lu = _solve_classic_milp(
                players=players,
                fmt=slate_lock.format,
                salary_cap=slate_lock.salary_cap,
                max_per_team=slate_lock.max_per_team,
                min_teams=slate_lock.min_teams,
                n_slate_games=n_games,
                prior_selections=prior_selections,
                min_uniques=eff_uniques,
                exposure_caps=exposure_caps,
                prior_counts=prior_counts,
                ownership_penalty=ownership_penalty,
            )
        if lu is None:
            break

        validate_lineup_legality(
            lu,
            fmt=slate_lock.format,
            salary_cap=slate_lock.salary_cap,
            max_per_team=slate_lock.max_per_team,
            min_teams=slate_lock.min_teams,
            n_slate_games=n_games,
        )
        portfolio.append(lu)
        sel = {id_to_idx[p.player_id] for p in lu.players}
        prior_selections.append(sel)
        for idx in sel:
            prior_counts[idx] = prior_counts.get(idx, 0) + 1

    return portfolio


def main() -> None:
    parser = argparse.ArgumentParser(description="Build contest-scaled FanDuel GPP portfolio.")
    parser.add_argument("--slate", required=True, help="Verified slate_id under slates/.")
    args = parser.parse_args()

    lock_path = Path("state/slate_lock_verified.json")
    pool_path = Path(f"slates/{args.slate}/player_pool_calibrated.json")
    slate_lock = SlateLockVerified.model_validate_json(lock_path.read_text(encoding="utf-8"))
    raw_pool = json.loads(pool_path.read_text(encoding="utf-8"))
    players = [PlayerRecord.model_validate(item) for item in raw_pool]

    portfolio = build_portfolio(slate_lock, players)
    out_path = Path(f"slates/{args.slate}/portfolio.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = [
        {
            "slots": list(lu.slots),
            "player_ids": [p.player_id for p in lu.players],
            "total_salary": lu.total_salary,
            "projected_score": lu.projected_score,
            "product_ownership": lu.product_ownership,
        }
        for lu in portfolio
    ]
    out_path.write_text(json.dumps(serialized, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
