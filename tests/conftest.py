"""Shared deterministic offline fixtures for FanDuel rules and Monte Carlo invariants."""

from __future__ import annotations

import pytest

from src.models import PlayerRecord, SlatedGame, SlateLockVerified


@pytest.fixture
def nfl_classic_lock() -> SlateLockVerified:
    """Verified 4-game NFL Classic tournament lock fixture."""
    return SlateLockVerified(
        slate_id="nfl-2026-w14-main",
        sport="NFL",
        format="NFL_CLASSIC",
        tournament_name="NFL Sunday Million GPP",
        entry_cap="150-Max",
        field_size=1000,
        entry_fee=15.0,
        rake=0.15,
        late_swap=True,
        salary_cap=60_000,
        roster_slots=["QB", "RB", "RB", "WR", "WR", "WR", "TE", "FLEX", "DEF"],
        max_per_team=4,
        min_teams=3,
        yardage_bonuses_active=True,
        mvp_salary_multiplier=1.0,
        games=[
            SlatedGame(
                away="KC",
                home="BUF",
                kickoff_et="13:00 ET",
                venue="Highmark Stadium",
                roof_type="outdoor",
            ),
            SlatedGame(
                away="DAL",
                home="PHI",
                kickoff_et="16:25 ET",
                venue="Lincoln Financial Field",
                roof_type="outdoor",
            ),
            SlatedGame(
                away="SF", home="DET", kickoff_et="16:25 ET", venue="Ford Field", roof_type="dome"
            ),
            SlatedGame(
                away="CIN",
                home="BAL",
                kickoff_et="13:00 ET",
                venue="M&T Bank Stadium",
                roof_type="outdoor",
            ),
        ],
        csv_path="tests/fixtures/nfl_classic_sample.csv",
        verified_at_utc="2026-12-05T15:00:00Z",
        verified_by_user=True,
    )


@pytest.fixture
def nfl_classic_pool() -> list[PlayerRecord]:
    """64-player NFL Classic pool whose un-normalized ownerships sum cleanly to 9.0 slots."""
    matchups = [
        ("KC", "BUF", "KC@BUF", False),
        ("BUF", "KC", "KC@BUF", False),
        ("DAL", "PHI", "DAL@PHI", False),
        ("PHI", "DAL", "DAL@PHI", False),
        ("SF", "DET", "SF@DET", False),
        ("DET", "SF", "SF@DET", False),
        ("CIN", "BAL", "CIN@BAL", False),
        ("BAL", "CIN", "CIN@BAL", False),
    ]
    qb_owns = [0.18, 0.20, 0.10, 0.16, 0.08, 0.14, 0.135, 0.005]  # sum = 1.000
    def_owns = [0.06, 0.18, 0.08, 0.22, 0.12, 0.16, 0.175, 0.005]  # sum = 1.000
    te_owns = [0.22, 0.14, 0.12, 0.18, 0.20, 0.13, 0.125, 0.005]  # sum = 1.120
    rb1_owns = [0.15, 0.20, 0.12, 0.28, 0.18, 0.24, 0.14, 0.23]  # sum = 1.540
    rb2_owns = [0.10, 0.14, 0.09, 0.16, 0.13, 0.18, 0.175, 0.005]  # sum = 0.980 (RB total = 2.520)
    wr1_owns = [0.16, 0.22, 0.24, 0.23, 0.18, 0.25, 0.26, 0.14]  # sum = 1.680
    wr2_owns = [0.12, 0.14, 0.11, 0.13, 0.13, 0.14, 0.13, 0.12]  # sum = 1.020
    wr3_owns = [0.08, 0.09, 0.08, 0.09, 0.08, 0.12, 0.115, 0.005]  # sum = 0.660 (WR total = 3.360)

    # Mix mean projections across teams so ownership != monotonic projection.
    team_mean_offsets = [0.0, -0.4, 0.3, -0.9, 0.5, -0.6, -1.1, 0.6]

    players: list[PlayerRecord] = []
    pid = 1001
    for i, (team, opp, game, locked) in enumerate(matchups):
        m_off = team_mean_offsets[i]
        # QB
        players.append(
            PlayerRecord(
                player_id=f"9900-{pid}",
                name=f"{team} QB1",
                position="QB",
                salary=8600 - i * 220,
                team=team,
                opponent=opp,
                game=game,
                projected_mean=21.8 + m_off,
                projected_std=7.4,
                projected_ownership=qb_owns[i],
                game_locked=locked,
                realized_points=24.0 if locked else None,
            )
        )
        pid += 1
        # RB1 & RB2
        for rank, (own_arr, sal_base, mean_base, is_rb1) in enumerate(
            [(rb1_owns, 8400, 18.2, True), (rb2_owns, 5600, 11.4, False)], start=1
        ):
            players.append(
                PlayerRecord(
                    player_id=f"9900-{pid}",
                    name=f"{team} RB{rank}",
                    position="RB",
                    salary=sal_base - i * 160,
                    team=team,
                    opponent=opp,
                    game=game,
                    projected_mean=mean_base + 0.6 * m_off,
                    projected_std=6.8 if is_rb1 else 5.2,
                    projected_ownership=own_arr[i],
                    is_rb1=is_rb1,
                    game_locked=locked,
                    realized_points=18.5 if (locked and is_rb1) else (10.0 if locked else None),
                )
            )
            pid += 1
        # WR1, WR2, WR3
        for rank, (own_arr, sal_base, mean_base, is_wr1) in enumerate(
            [
                (wr1_owns, 8200, 17.2, True),
                (wr2_owns, 6400, 13.0, False),
                (wr3_owns, 5000, 9.6, False),
            ],
            start=1,
        ):
            players.append(
                PlayerRecord(
                    player_id=f"9900-{pid}",
                    name=f"{team} WR{rank}",
                    position="WR",
                    salary=sal_base - i * 140,
                    team=team,
                    opponent=opp,
                    game=game,
                    projected_mean=mean_base + 0.5 * m_off,
                    projected_std=7.1 if is_wr1 else 5.4,
                    projected_ownership=own_arr[i],
                    is_wr1=is_wr1,
                    game_locked=locked,
                    realized_points=17.0 if (locked and is_wr1) else (11.0 if locked else None),
                )
            )
            pid += 1
        # TE1
        players.append(
            PlayerRecord(
                player_id=f"9900-{pid}",
                name=f"{team} TE1",
                position="TE",
                salary=6200 - i * 180,
                team=team,
                opponent=opp,
                game=game,
                projected_mean=11.8 + 0.4 * m_off,
                projected_std=5.5,
                projected_ownership=te_owns[i],
                is_te1=True,
                game_locked=locked,
                realized_points=12.5 if locked else None,
            )
        )
        pid += 1
        # DEF
        players.append(
            PlayerRecord(
                player_id=f"9900-{pid}",
                name=f"{team} DEF",
                position="DEF",
                salary=4200 - i * 100,
                team=team,
                opponent=opp,
                game=game,
                projected_mean=8.2 + 0.2 * m_off,
                projected_std=4.5,
                projected_ownership=def_owns[i],
                game_locked=locked,
                realized_points=9.0 if locked else None,
            )
        )
        pid += 1

    return players


@pytest.fixture
def nfl_single_game_lock() -> SlateLockVerified:
    """Verified 1-game NFL Single-Game MVP lock fixture."""
    return SlateLockVerified(
        slate_id="nfl-2026-snf-kc-buf",
        sport="NFL",
        format="NFL_SINGLE_GAME",
        tournament_name="NFL Sunday Night MVP",
        entry_cap="20-Max",
        field_size=500,
        entry_fee=10.0,
        rake=0.15,
        late_swap=False,
        salary_cap=60_000,
        roster_slots=["MVP", "FLEX", "FLEX", "FLEX", "FLEX", "FLEX"],
        max_per_team=5,
        min_teams=2,
        yardage_bonuses_active=True,
        mvp_salary_multiplier=1.5,
        games=[
            SlatedGame(
                away="KC",
                home="BUF",
                kickoff_et="20:20 ET",
                venue="Highmark Stadium",
                roof_type="outdoor",
            ),
        ],
        verified_at_utc="2026-12-05T15:00:00Z",
        verified_by_user=True,
    )


@pytest.fixture
def nfl_single_game_pool() -> list[PlayerRecord]:
    """20-player KC@BUF Single-Game pool including QB, RB, WR, TE, K, DEF."""
    return [
        PlayerRecord(
            player_id="sg-1",
            name="Josh Allen",
            position="QB",
            salary=16500,
            team="BUF",
            opponent="KC",
            game="KC@BUF",
            projected_mean=23.8,
            projected_std=6.9,
            projected_ownership=0.58,
        ),
        PlayerRecord(
            player_id="sg-2",
            name="Patrick Mahomes",
            position="QB",
            salary=15500,
            team="KC",
            opponent="BUF",
            game="KC@BUF",
            projected_mean=21.9,
            projected_std=6.4,
            projected_ownership=0.52,
        ),
        PlayerRecord(
            player_id="sg-3",
            name="James Cook",
            position="RB",
            salary=12500,
            team="BUF",
            opponent="KC",
            game="KC@BUF",
            projected_mean=15.4,
            projected_std=5.6,
            projected_ownership=0.40,
            is_rb1=True,
        ),
        PlayerRecord(
            player_id="sg-4",
            name="Isiah Pacheco",
            position="RB",
            salary=11500,
            team="KC",
            opponent="BUF",
            game="KC@BUF",
            projected_mean=14.1,
            projected_std=5.3,
            projected_ownership=0.36,
            is_rb1=True,
        ),
        PlayerRecord(
            player_id="sg-5",
            name="Khalil Shakir",
            position="WR",
            salary=11000,
            team="BUF",
            opponent="KC",
            game="KC@BUF",
            projected_mean=13.9,
            projected_std=5.5,
            projected_ownership=0.38,
            is_wr1=True,
        ),
        PlayerRecord(
            player_id="sg-6",
            name="Keon Coleman",
            position="WR",
            salary=8800,
            team="BUF",
            opponent="KC",
            game="KC@BUF",
            projected_mean=10.6,
            projected_std=5.1,
            projected_ownership=0.22,
        ),
        PlayerRecord(
            player_id="sg-7",
            name="Curtis Samuel",
            position="WR",
            salary=6500,
            team="BUF",
            opponent="KC",
            game="KC@BUF",
            projected_mean=7.4,
            projected_std=4.0,
            projected_ownership=0.14,
        ),
        PlayerRecord(
            player_id="sg-8",
            name="Rashee Rice",
            position="WR",
            salary=13000,
            team="KC",
            opponent="BUF",
            game="KC@BUF",
            projected_mean=16.5,
            projected_std=5.9,
            projected_ownership=0.44,
            is_wr1=True,
        ),
        PlayerRecord(
            player_id="sg-9",
            name="Xavier Worthy",
            position="WR",
            salary=9200,
            team="KC",
            opponent="BUF",
            game="KC@BUF",
            projected_mean=11.1,
            projected_std=5.4,
            projected_ownership=0.25,
        ),
        PlayerRecord(
            player_id="sg-10",
            name="Hollywood Brown",
            position="WR",
            salary=7200,
            team="KC",
            opponent="BUF",
            game="KC@BUF",
            projected_mean=8.2,
            projected_std=4.3,
            projected_ownership=0.16,
        ),
        PlayerRecord(
            player_id="sg-11",
            name="Dalton Kincaid",
            position="TE",
            salary=9500,
            team="BUF",
            opponent="KC",
            game="KC@BUF",
            projected_mean=11.2,
            projected_std=4.8,
            projected_ownership=0.27,
            is_te1=True,
        ),
        PlayerRecord(
            player_id="sg-12",
            name="Travis Kelce",
            position="TE",
            salary=10500,
            team="KC",
            opponent="BUF",
            game="KC@BUF",
            projected_mean=12.6,
            projected_std=5.0,
            projected_ownership=0.34,
            is_te1=True,
        ),
        PlayerRecord(
            player_id="sg-13",
            name="Tyler Bass",
            position="K",
            salary=7500,
            team="BUF",
            opponent="KC",
            game="KC@BUF",
            projected_mean=9.4,
            projected_std=3.4,
            projected_ownership=0.20,
        ),
        PlayerRecord(
            player_id="sg-14",
            name="Harrison Butker",
            position="K",
            salary=7800,
            team="KC",
            opponent="BUF",
            game="KC@BUF",
            projected_mean=9.8,
            projected_std=3.5,
            projected_ownership=0.22,
        ),
        PlayerRecord(
            player_id="sg-15",
            name="Bills DEF",
            position="DEF",
            salary=7000,
            team="BUF",
            opponent="KC",
            game="KC@BUF",
            projected_mean=7.6,
            projected_std=3.9,
            projected_ownership=0.15,
        ),
        PlayerRecord(
            player_id="sg-16",
            name="Chiefs DEF",
            position="DEF",
            salary=6800,
            team="KC",
            opponent="BUF",
            game="KC@BUF",
            projected_mean=7.2,
            projected_std=3.8,
            projected_ownership=0.14,
        ),
    ]


@pytest.fixture
def cfb_classic_lock() -> SlateLockVerified:
    """Verified 4-game CFB Classic 7-slot Superflex lock fixture."""
    return SlateLockVerified(
        slate_id="cfb-2026-sat-main",
        sport="CFB",
        format="CFB_CLASSIC",
        tournament_name="CFB Saturday Flagship GPP",
        entry_cap="3-Max",
        field_size=500,
        entry_fee=10.0,
        rake=0.15,
        late_swap=True,
        salary_cap=60_000,
        roster_slots=["QB", "RB", "RB", "WR", "WR", "WR", "S-FLEX"],
        max_per_team=4,
        min_teams=3,
        yardage_bonuses_active=False,
        mvp_salary_multiplier=1.0,
        games=[
            SlatedGame(
                away="UGA",
                home="BAMA",
                kickoff_et="15:30 ET",
                venue="Bryant-Denny",
                roof_type="outdoor",
                conference="SEC",
            ),
            SlatedGame(
                away="OSU",
                home="MICH",
                kickoff_et="12:00 ET",
                venue="Michigan Stadium",
                roof_type="outdoor",
                conference="BIG_TEN",
            ),
            SlatedGame(
                away="TEX",
                home="OU",
                kickoff_et="15:30 ET",
                venue="Cotton Bowl",
                roof_type="outdoor",
                conference="SEC",
            ),
            SlatedGame(
                away="ORE",
                home="PSU",
                kickoff_et="19:30 ET",
                venue="Beaver Stadium",
                roof_type="outdoor",
                conference="BIG_TEN",
            ),
        ],
        verified_at_utc="2026-12-05T15:00:00Z",
        verified_by_user=True,
    )


@pytest.fixture
def cfb_classic_pool() -> list[PlayerRecord]:
    """40-player CFB Classic pool across 4 games / 8 teams."""
    teams = [
        ("UGA", "BAMA", "UGA@BAMA", True),
        ("BAMA", "UGA", "UGA@BAMA", False),
        ("OSU", "MICH", "OSU@MICH", True),
        ("MICH", "OSU", "OSU@MICH", False),
        ("TEX", "OU", "TEX@OU", True),
        ("OU", "TEX", "TEX@OU", False),
        ("ORE", "PSU", "ORE@PSU", False),
        ("PSU", "ORE", "ORE@PSU", True),
    ]
    players: list[PlayerRecord] = []
    idx = 1
    for t_i, (team, opp, game, pocket) in enumerate(teams):
        players.append(
            PlayerRecord(
                player_id=f"cfb-{idx}",
                name=f"{team} QB",
                position="QB",
                salary=10200 - t_i * 250,
                team=team,
                opponent=opp,
                game=game,
                projected_mean=25.0 - t_i * 0.7,
                projected_std=7.5,
                projected_ownership=0.25 if t_i < 2 else (0.14 if t_i < 6 else 0.07),
                is_pocket_passer=pocket,
            )
        )
        idx += 1
        players.append(
            PlayerRecord(
                player_id=f"cfb-{idx}",
                name=f"{team} RB1",
                position="RB",
                salary=9400 - t_i * 200,
                team=team,
                opponent=opp,
                game=game,
                projected_mean=19.2 - t_i * 0.5,
                projected_std=6.2,
                projected_ownership=0.24 if t_i < 4 else 0.08,
                is_rb1=True,
            )
        )
        idx += 1
        players.append(
            PlayerRecord(
                player_id=f"cfb-{idx}",
                name=f"{team} RB2",
                position="RB",
                salary=6200 - t_i * 150,
                team=team,
                opponent=opp,
                game=game,
                projected_mean=12.1 - t_i * 0.3,
                projected_std=4.9,
                projected_ownership=0.06 if t_i % 2 == 0 else 0.14,
            )
        )
        idx += 1
        for wr_r, sal, mean, own in [
            (1, 8600, 17.5, 0.22),
            (2, 6900, 13.8, 0.12),
            (3, 5300, 9.8, 0.04),
        ]:
            players.append(
                PlayerRecord(
                    player_id=f"cfb-{idx}",
                    name=f"{team} WR{wr_r}",
                    position="WR",
                    salary=sal - t_i * 120,
                    team=team,
                    opponent=opp,
                    game=game,
                    projected_mean=mean - t_i * 0.25,
                    projected_std=5.6,
                    projected_ownership=own if t_i < 6 else 0.04,
                    is_wr1=(wr_r == 1),
                )
            )
            idx += 1
    return players
