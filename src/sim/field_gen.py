"""Un-normalized scarce-first opponent field generator with duplication multiplicity."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.models import FORMAT_RULES, ContestFormat, PlayerRecord


@dataclass(frozen=True)
class FieldLineup:
    """Single distinct field lineup with entry multiplicity m >= 1.0."""

    player_indices: tuple[int, ...]
    multiplicity: float
    projected_score: float
    sum_ownership: float
    product_ownership: float
    salary_used: int


def ownership_tolerance(projected_ownership: float) -> float:
    """Hard exposure tolerance band: min(2 pp, 15% relative)."""
    return min(0.02, 0.15 * projected_ownership)


def _slot_fill_order(roster_slots: tuple[str, ...]) -> list[tuple[int, str]]:
    """Order roster slots so scarce high-variance positions fill first."""
    priority = {
        "MVP": 0,
        "DEF": 1,
        "TE": 2,
        "QB": 3,
        "S-FLEX": 4,
        "SUPER FLEX": 4,
        "RB": 5,
        "WR": 6,
        "FLEX": 7,
        "UTIL": 7,
    }
    indexed = list(enumerate(roster_slots))
    indexed.sort(key=lambda item: (priority.get(item[1].upper(), 8), item[0]))
    return indexed


def calibrate_slot_ownerships(players: list[PlayerRecord], n_slots: int) -> np.ndarray:
    """Ensure raw ownerships match un-normalized slot demand without distorting <1% players."""
    raw = np.array([p.projected_ownership for p in players], dtype=float)
    total = float(raw.sum())
    if abs(total - float(n_slots)) <= 0.15:
        return raw

    sub1_mask = raw < 0.01
    sub1_sum = float(raw[sub1_mask].sum())
    target_rest = max(0.1, float(n_slots) - sub1_sum)
    rest_sum = float(raw[~sub1_mask].sum())
    scaled = raw.copy()
    if rest_sum > 0.0:
        scaled[~sub1_mask] = np.clip(raw[~sub1_mask] * (target_rest / rest_sum), 0.01, 0.90)
    return scaled


def _build_one_lineup(
    players: list[PlayerRecord],
    ownerships: np.ndarray,
    entry_counts: np.ndarray,
    target_entries: np.ndarray,
    upper_entries: np.ndarray,
    fmt: ContestFormat,
    salary_cap: int,
    max_per_team: int,
    min_teams: int,
    fill_order: list[tuple[int, str]],
    mode: str,
    rng: np.random.Generator,
) -> tuple[int, ...] | None:
    """Construct one legal lineup respecting salary, team caps, and ownership upper bounds."""
    spec = FORMAT_RULES[fmt]
    n_slots = len(spec.roster_slots)
    min_salaries = sorted(p.salary for p in players)

    for _attempt in range(40):
        chosen: dict[int, int] = {}
        used_players: set[int] = set()
        team_counts: dict[str, int] = {}
        salary_used = 0
        failed = False

        for step_idx, (slot_idx, slot_name) in enumerate(fill_order):
            allowed_pos = spec.slot_eligibility[slot_name.upper()]
            is_mvp = slot_name.upper() == "MVP"
            sal_mult = spec.mvp_salary_multiplier if is_mvp else 1.0
            slots_left_after = n_slots - step_idx - 1
            min_reserve = sum(min_salaries[:slots_left_after])

            candidates: list[int] = []
            weights: list[float] = []

            for idx, p in enumerate(players):
                if idx in used_players or p.confirmed_out:
                    continue
                if p.position not in allowed_pos:
                    continue
                if entry_counts[idx] + 1.0 > upper_entries[idx]:
                    continue

                p_sal = int(round(p.salary * sal_mult))
                if salary_used + p_sal + min_reserve > salary_cap:
                    continue

                cur_team_cnt = team_counts.get(p.team, 0)
                if cur_team_cnt + 1 > max_per_team:
                    continue

                new_distinct = len(team_counts) + (0 if cur_team_cnt > 0 else 1)
                if new_distinct + slots_left_after < min_teams:
                    continue

                deficit = max(float(target_entries[idx] - entry_counts[idx]), 0.01)
                own = max(float(ownerships[idx]), 1e-4)
                if mode == "chalk":
                    w = (deficit**1.3) * (own**0.9)
                elif mode == "contrarian":
                    w = (deficit**1.3) * ((1.0 / (own + 0.03)) ** 0.8)
                else:
                    w = deficit**1.3
                candidates.append(idx)
                weights.append(max(w, 1e-6))

            if not candidates:
                failed = True
                break

            w_arr = np.array(weights, dtype=float)
            probs = w_arr / w_arr.sum()
            picked = int(rng.choice(candidates, p=probs))
            chosen[slot_idx] = picked
            used_players.add(picked)
            p_pick = players[picked]
            team_counts[p_pick.team] = team_counts.get(p_pick.team, 0) + 1
            salary_used += int(round(p_pick.salary * sal_mult))

        if not failed and len(chosen) == n_slots and len(team_counts) >= min_teams:
            return tuple(chosen[s] for s in range(n_slots))

    return None


def _make_field_lineup(
    indices: tuple[int, ...],
    multiplicity: float,
    players: list[PlayerRecord],
    ownerships: np.ndarray,
    fmt: ContestFormat,
) -> FieldLineup:
    spec = FORMAT_RULES[fmt]
    proj_sc = sum(
        players[idx].projected_mean
        * (spec.mvp_points_multiplier if s_i == 0 and spec.mvp_points_multiplier > 1.0 else 1.0)
        for s_i, idx in enumerate(indices)
    )
    sal = sum(
        int(
            round(
                players[idx].salary
                * (
                    spec.mvp_salary_multiplier
                    if s_i == 0 and spec.mvp_salary_multiplier > 1.0
                    else 1.0
                )
            )
        )
        for s_i, idx in enumerate(indices)
    )
    sum_own = float(sum(ownerships[idx] for idx in indices))
    prod_own = float(np.prod([max(ownerships[idx], 1e-4) for idx in indices]))
    return FieldLineup(
        player_indices=indices,
        multiplicity=multiplicity,
        projected_score=proj_sc,
        sum_ownership=sum_own,
        product_ownership=prod_own,
        salary_used=sal,
    )


def _rebalance_exposures(
    lineups: list[FieldLineup],
    players: list[PlayerRecord],
    ownerships: np.ndarray,
    field_size: int,
    fmt: ContestFormat,
    salary_cap: int,
    max_per_team: int,
    min_teams: int,
    rng: np.random.Generator,
) -> list[FieldLineup]:
    """Adjust slots & multiplicities so every player sits strictly inside ownership tolerance."""
    spec = FORMAT_RULES[fmt]
    n_players = len(players)
    targets = ownerships * float(field_size)
    lower = np.array(
        [
            0.0
            if ownerships[i] < 0.01
            else max(0.0, (ownerships[i] - ownership_tolerance(ownerships[i])) * field_size)
            for i in range(n_players)
        ],
        dtype=float,
    )
    upper = np.array(
        [
            min(0.009 * field_size, 0.999)
            if ownerships[i] < 0.01
            else (ownerships[i] + ownership_tolerance(ownerships[i])) * field_size
            for i in range(n_players)
        ],
        dtype=float,
    )

    counts = np.zeros(n_players, dtype=float)
    for lu in lineups:
        for idx in lu.player_indices:
            counts[idx] += lu.multiplicity

    mutable = list(lineups)
    for _ in range(3000):
        over = sorted(
            [i for i in range(n_players) if counts[i] > upper[i] - 1e-6],
            key=lambda i: counts[i] - targets[i],
            reverse=True,
        )
        under = sorted(
            [i for i in range(n_players) if counts[i] < lower[i] + 1e-6],
            key=lambda i: targets[i] - counts[i],
            reverse=True,
        )
        if not over and not under:
            break

        changed = False
        # Donors: players over upper, or any player with room above lower when someone is under.
        donors = over if over else sorted(
            [i for i in range(n_players) if counts[i] > targets[i]],
            key=lambda i: counts[i] - targets[i],
            reverse=True,
        )
        receivers = under if under else sorted(
            [i for i in range(n_players) if counts[i] < targets[i]],
            key=lambda i: targets[i] - counts[i],
            reverse=True,
        )

        for bad_i in donors:
            cand_lineup_idxs = [
                li for li, lu in enumerate(mutable) if bad_i in lu.player_indices
            ]
            cand_lineup_idxs.sort(key=lambda li: mutable[li].multiplicity)
            for li in cand_lineup_idxs[:25]:
                lu = mutable[li]
                if counts[bad_i] - lu.multiplicity < lower[bad_i] + 1e-4:
                    continue
                slot_pos = lu.player_indices.index(bad_i)
                slot_name = spec.roster_slots[slot_pos]
                allowed_pos = spec.slot_eligibility[slot_name.upper()]
                sal_mult = spec.mvp_salary_multiplier if slot_name.upper() == "MVP" else 1.0
                old_sal = int(round(players[bad_i].salary * sal_mult))

                for good_j in receivers:
                    if good_j == bad_i or good_j in lu.player_indices:
                        continue
                    pj = players[good_j]
                    if pj.confirmed_out or pj.position not in allowed_pos:
                        continue
                    if counts[good_j] + lu.multiplicity > upper[good_j] - 1e-4:
                        continue
                    new_sal = lu.salary_used - old_sal + int(round(pj.salary * sal_mult))
                    if new_sal > salary_cap:
                        continue

                    new_indices = list(lu.player_indices)
                    new_indices[slot_pos] = good_j
                    t_cnt: dict[str, int] = {}
                    for idx in new_indices:
                        t_cnt[players[idx].team] = t_cnt.get(players[idx].team, 0) + 1
                    if max(t_cnt.values()) > max_per_team or len(t_cnt) < min_teams:
                        continue

                    counts[bad_i] -= lu.multiplicity
                    counts[good_j] += lu.multiplicity
                    mutable[li] = _make_field_lineup(
                        tuple(new_indices), lu.multiplicity, players, ownerships, fmt
                    )
                    changed = True
                    break
                if changed:
                    break
            if changed:
                break

        if not changed:
            # Transfer small multiplicity mass from an over-exposed lineup to an under-exposed one.
            for bad_i in donors[:5]:
                high_m = [
                    li
                    for li, lu in enumerate(mutable)
                    if bad_i in lu.player_indices and lu.multiplicity > 1.25
                ]
                low_m = [
                    li
                    for li, lu in enumerate(mutable)
                    if any(g in lu.player_indices for g in receivers[:5])
                    and bad_i not in lu.player_indices
                ]
                if not high_m or not low_m:
                    continue
                li_from = int(rng.choice(high_m))
                li_to = int(rng.choice(low_m))
                lu_from = mutable[li_from]
                lu_to = mutable[li_to]
                room_to = min(float(upper[k] - counts[k]) for k in lu_to.player_indices)
                delta = min(lu_from.multiplicity - 1.0, room_to, 0.5)
                if delta > 0.05:
                    mutable[li_from] = _make_field_lineup(
                        lu_from.player_indices,
                        lu_from.multiplicity - delta,
                        players,
                        ownerships,
                        fmt,
                    )
                    mutable[li_to] = _make_field_lineup(
                        lu_to.player_indices,
                        lu_to.multiplicity + delta,
                        players,
                        ownerships,
                        fmt,
                    )
                    for k in lu_from.player_indices:
                        counts[k] -= delta
                    for k in lu_to.player_indices:
                        counts[k] += delta
                    changed = True
                    break
            if not changed:
                break

    return mutable


def generate_opponent_field(
    players: list[PlayerRecord],
    fmt: ContestFormat,
    field_size: int,
    salary_cap: int,
    max_per_team: int,
    min_teams: int,
    rng: np.random.Generator,
    distinct_target: int = 360,
) -> tuple[list[FieldLineup], np.ndarray]:
    """Generate an un-normalized GPP opponent field with duplication multiplicity m >= 1.0."""
    spec = FORMAT_RULES[fmt]
    n_slots = len(spec.roster_slots)
    ownerships = calibrate_slot_ownerships(players, n_slots)
    n_players = len(players)

    target_entries = ownerships * float(field_size)
    upper_entries = np.array(
        [
            min(0.009 * field_size, 0.999)
            if ownerships[i] < 0.01
            else (ownerships[i] + ownership_tolerance(ownerships[i])) * field_size
            for i in range(n_players)
        ],
        dtype=float,
    )

    fill_order = _slot_fill_order(spec.roster_slots)
    entry_counts = np.zeros(n_players, dtype=float)
    lineup_map: dict[tuple[int, ...], float] = {}
    remaining = float(field_size)

    med_own = (
        float(np.median(ownerships[ownerships >= 0.01])) if np.any(ownerships >= 0.01) else 0.12
    )
    modes = ("chalk", "balanced", "contrarian")

    steps = 0
    while remaining > 1e-6 and steps < distinct_target * 3:
        steps += 1
        mode = modes[steps % 3]
        indices = _build_one_lineup(
            players=players,
            ownerships=ownerships,
            entry_counts=entry_counts,
            target_entries=target_entries,
            upper_entries=upper_entries,
            fmt=fmt,
            salary_cap=salary_cap,
            max_per_team=max_per_team,
            min_teams=min_teams,
            fill_order=fill_order,
            mode=mode,
            rng=rng,
        )
        if indices is None:
            indices = _build_one_lineup(
                players=players,
                ownerships=ownerships,
                entry_counts=entry_counts,
                target_entries=target_entries,
                upper_entries=upper_entries,
                fmt=fmt,
                salary_cap=salary_cap,
                max_per_team=max_per_team,
                min_teams=min_teams,
                fill_order=fill_order,
                mode="balanced",
                rng=rng,
            )
            if indices is None:
                break

        # Duplication multiplicity m >= 1.0 scales with joint ownership and field size.
        joint_ratio = float(
            np.prod([max(ownerships[i] / max(med_own, 0.05), 0.35) for i in indices])
        )
        sum_own = float(sum(ownerships[i] for i in indices))
        own_excess = max(0.0, sum_own - 1.10)
        field_scale = min(1.0, float(field_size) / 1000.0)
        raw_mult = 1.0 + field_scale * min(6.5, 0.45 * joint_ratio + 3.5 * own_excess)
        headroom = min(float(upper_entries[i] - entry_counts[i]) for i in indices)

        if remaining <= 1.5:
            mult = remaining
        else:
            mult = min(raw_mult, remaining, max(1.0, headroom))
            if mult < 1.0:
                mult = min(1.0, remaining)

        if mult < 1.0 and lineup_map:
            for key in list(lineup_map.keys()):
                can_add = min(float(upper_entries[i] - entry_counts[i]) for i in key)
                if can_add >= remaining - 1e-6:
                    lineup_map[key] += remaining
                    for i in key:
                        entry_counts[i] += remaining
                    remaining = 0.0
                    break
            break

        canonical = indices if spec.mvp_points_multiplier > 1.0 else tuple(sorted(indices))
        lineup_map[canonical] = lineup_map.get(canonical, 0.0) + mult
        for i in indices:
            entry_counts[i] += mult
        remaining -= mult

    if remaining > 1e-6 and lineup_map:
        first_key = next(iter(lineup_map))
        lineup_map[first_key] += remaining

    built = [
        _make_field_lineup(key, mult, players, ownerships, fmt) for key, mult in lineup_map.items()
    ]
    polished = _rebalance_exposures(
        lineups=built,
        players=players,
        ownerships=ownerships,
        field_size=field_size,
        fmt=fmt,
        salary_cap=salary_cap,
        max_per_team=max_per_team,
        min_teams=min_teams,
        rng=rng,
    )
    return polished, ownerships
