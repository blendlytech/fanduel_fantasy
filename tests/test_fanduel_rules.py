"""Unit tests for FanDuel rules, CSV ID integrity, handicapping, Late Swap, hook, and governance."""

from __future__ import annotations

import csv
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from src.handicap.cfb_features import adjust_cfb_qb_sack_yards, evaluate_blowout_risk
from src.handicap.nfl_features import (
    classify_pass_catcher,
    compute_wopr,
    rb_100_yard_bonus_probability,
)
from src.ingest.cfb_pipeline import (
    apply_availability_multiplier,
    get_conference_availability_windows,
)
from src.ingest.markets_weather import devig_two_way, evaluate_weather_impact, fit_prop_distribution
from src.ingest.nfl_pipeline import assert_no_deprecated_nfl_data_py
from src.ingest.parse_fanduel_csv import parse_fanduel_csv
from src.models import PlayerRecord, SlateLockVerified, validate_fanduel_player_id
from src.optimize.build_portfolio import OptimizedLineup, build_portfolio, validate_lineup_legality
from src.optimize.export_fanduel_csv import export_fanduel_csv
from src.optimize.late_swap import execute_late_swap

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_slate_lock_schema(nfl_classic_lock: SlateLockVerified) -> None:
    """Validate SlateLockVerified requires verified_by_user=True and populated games/slots."""
    assert nfl_classic_lock.verified_by_user is True
    payload = nfl_classic_lock.model_dump()
    payload["verified_by_user"] = False
    with pytest.raises(ValueError, match="verified_by_user"):
        SlateLockVerified.model_validate(payload)

    payload["verified_by_user"] = True
    payload["games"] = []
    with pytest.raises(ValueError, match="games"):
        SlateLockVerified.model_validate(payload)


def test_csv_id_preservation_and_excel_corruption_guard(tmp_path: Path) -> None:
    """Ensure Player IDs remain exact UTF-8 strings and Excel scientific notation fails closed."""
    sample_csv = REPO_ROOT / "tests" / "fixtures" / "nfl_classic_sample.csv"
    parsed = parse_fanduel_csv(sample_csv)
    assert parsed.players[0].player_id == "104521-84291"
    assert len(parsed.slated_games) == 4

    corrupted_csv = REPO_ROOT / "tests" / "fixtures" / "corrupted_excel_sample.csv"
    with pytest.raises(ValueError, match="scientific notation"):
        parse_fanduel_csv(corrupted_csv)

    with pytest.raises(ValueError, match="Float '.0'"):
        validate_fanduel_player_id("84291.0")

    # Export and re-read verifying string IDs stay verbatim.
    chosen = (
        parsed.players[0],  # BUF QB (8200)
        parsed.players[4],  # PHI RB (7800)
        parsed.players[5],  # DET RB (7200)
        parsed.players[8],  # CIN WR (7600)
        parsed.players[9],  # PHI WR (6800)
        parsed.players[11],  # BUF WR (5200) -> total 58700 <= 60000
        parsed.players[12],  # KC TE (5600)
        parsed.players[7],  # BUF RB in FLEX (6400)
        parsed.players[15],  # PHI DEF (3900)
    )
    lu = OptimizedLineup(
        slots=("QB", "RB", "RB", "WR", "WR", "WR", "TE", "FLEX", "DEF"),
        players=chosen,
        total_salary=sum(p.salary for p in chosen),
        projected_score=150.0,
        product_ownership=1e-6,
    )
    out_csv = export_fanduel_csv([lu], tmp_path / "export.csv", fmt="NFL_CLASSIC")
    with out_csv.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[1][0] == "104521-84291"


def test_nfl_classic_rules_and_features(
    nfl_classic_lock: SlateLockVerified,
    nfl_classic_pool: list[PlayerRecord],
) -> None:
    """Validate 9-slot NFL Classic build, nfl_data_py ban, WOPR/weather, and +3 bonus math."""
    assert_no_deprecated_nfl_data_py()
    portfolio = build_portfolio(nfl_classic_lock, nfl_classic_pool, entry_cap="3-Max")
    assert len(portfolio) == 3
    for lu in portfolio:
        validate_lineup_legality(
            lu, fmt="NFL_CLASSIC", salary_cap=60_000, max_per_team=4, min_teams=3
        )
        assert lu.total_salary <= 60_000

    assert compute_wopr(0.28, 0.35) == pytest.approx(0.665)
    profile = classify_pass_catcher(
        "WR", 0.28, 0.35, yprr=2.35, tprr=0.27, routes_per_game=36, route_participation=0.92
    )
    assert profile.tier == "ELITE_WR1"
    assert rb_100_yard_bonus_probability(22.0) == pytest.approx(0.5681)

    p_over, p_under = devig_two_way(-110, -110)
    assert p_over == pytest.approx(0.5)
    assert p_under == pytest.approx(0.5)
    mean, std, p90 = fit_prop_distribution([(55.5, 0.68), (75.5, 0.42), (99.5, 0.20)])
    assert p90 > mean > 50.0 and std > 5.0

    # Dome removes weather; >=20 mph with Vegas move <= -2 avoids double-counting total drop.
    dome_wx = evaluate_weather_impact("dome", wind_mph=28.0, temp_f=12.0, precip="heavy_snow")
    assert dome_wx.pts_mult == 1.0 and dome_wx.wind_tier == "dome"
    priced_wx = evaluate_weather_impact(
        "outdoor", wind_mph=24.0, temp_f=35.0, vegas_total_move=-3.0
    )
    assert priced_wx.pts_mult == 1.0 and priced_wx.pass_mult < 0.85


def test_nfl_single_game_mvp_rules(
    nfl_single_game_lock: SlateLockVerified,
    nfl_single_game_pool: list[PlayerRecord],
) -> None:
    """Validate 6-slot 1.5x salary/points MVP, K banned from MVP, max 2 K/DEF, and WR MVP stack."""
    portfolio = build_portfolio(nfl_single_game_lock, nfl_single_game_pool, entry_cap="3-Max")
    assert len(portfolio) == 3
    for lu in portfolio:
        validate_lineup_legality(
            lu, fmt="NFL_SINGLE_GAME", salary_cap=60_000, max_per_team=5, min_teams=2
        )
        assert lu.players[0].position != "K"

    # Kicker at MVP must be rejected.
    kicker = next(p for p in nfl_single_game_pool if p.position == "K")
    bad_lu = OptimizedLineup(
        slots=("MVP", "FLEX", "FLEX", "FLEX", "FLEX", "FLEX"),
        players=(
            kicker,
            nfl_single_game_pool[0],
            nfl_single_game_pool[1],
            nfl_single_game_pool[2],
            nfl_single_game_pool[4],
            nfl_single_game_pool[7],
        ),
        total_salary=55_000,
        projected_score=80.0,
        product_ownership=1e-3,
    )
    with pytest.raises(ValueError, match="MVP"):
        validate_lineup_legality(bad_lu, fmt="NFL_SINGLE_GAME")


def test_cfb_classic_and_availability_rules(
    cfb_classic_lock: SlateLockVerified,
    cfb_classic_pool: list[PlayerRecord],
) -> None:
    """Validate 7-slot S-FLEX QB2 default, max 2 WRs/team, blowout, sacks, and 2026 availability."""
    portfolio = build_portfolio(cfb_classic_lock, cfb_classic_pool, entry_cap="3-Max")
    assert len(portfolio) == 3
    for lu in portfolio:
        validate_lineup_legality(
            lu,
            fmt="CFB_CLASSIC",
            salary_cap=60_000,
            max_per_team=4,
            min_teams=3,
            n_slate_games=len(cfb_classic_lock.games),
        )
        assert lu.players[-1].position == "QB"

    blowout_starter = evaluate_blowout_risk(
        -24.5, 56.0, is_favorite=True, is_starter=True, position="RB"
    )
    blowout_backup = evaluate_blowout_risk(
        -24.5, 56.0, is_favorite=True, is_starter=False, position="RB"
    )
    assert blowout_starter.blowout_flagged and blowout_starter.volume_multiplier < 1.0
    assert blowout_backup.volume_multiplier > 1.2

    net_yds, fdp_delta = adjust_cfb_qb_sack_yards(projected_rush_yards=15.0, expected_sacks=4.0)
    assert net_yds < 0.0 and fdp_delta < -2.0

    kickoff = datetime(2026, 10, 17, 19, 30, tzinfo=UTC)
    sec_windows = get_conference_availability_windows("SEC", kickoff)
    b1g_windows = get_conference_availability_windows("BIG_TEN", kickoff)
    assert len(sec_windows) == 4
    assert (kickoff - sec_windows[-1]).total_seconds() == 90 * 60
    assert len(b1g_windows) == 4
    assert (kickoff - b1g_windows[-1]).total_seconds() == 120 * 60
    assert apply_availability_multiplier("OUT_FIRST_HALF", 20.0) == pytest.approx(10.0)


def test_late_swap_engine(
    nfl_classic_lock: SlateLockVerified,
    nfl_classic_pool: list[PlayerRecord],
) -> None:
    """Validate Late Swap locks finished games, swaps confirmed_out, and pivots by pace."""
    initial = build_portfolio(nfl_classic_lock, nfl_classic_pool, entry_cap="SE")[0]
    locked_game = initial.players[0].game
    unlocked_idx = next(i for i, p in enumerate(initial.players) if p.game != locked_game)
    target_out_id = initial.players[unlocked_idx].player_id
    updated_pool = []
    for p in nfl_classic_pool:
        if p.game == locked_game:
            updated_pool.append(
                p.model_copy(
                    update={
                        "game_locked": True,
                        "realized_points": round(p.projected_mean + 1.5, 2),
                    }
                )
            )
        elif p.player_id == target_out_id:
            updated_pool.append(p.model_copy(update={"confirmed_out": True}))
        else:
            updated_pool.append(p)

    trailing_res = execute_late_swap(
        initial, nfl_classic_lock, updated_pool, top_1pct_target_score=185.0
    )
    assert len(trailing_res.locked_player_ids) >= 1
    assert trailing_res.strategy == "ceiling"
    assert target_out_id in trailing_res.swapped_out_ids
    assert all(p.player_id != target_out_id for p in trailing_res.updated_lineup.players)
    for locked_id in trailing_res.locked_player_ids:
        assert any(p.player_id == locked_id for p in trailing_res.updated_lineup.players)

    leading_res = execute_late_swap(
        initial, nfl_classic_lock, updated_pool, top_1pct_target_score=100.0
    )
    assert leading_res.strategy == "floor"


def test_require_verified_slate_hook(tmp_path: Path, nfl_classic_lock: SlateLockVerified) -> None:
    """Verify PreToolUse hook denies gated commands without lock and allows with valid lock."""
    hook_script = REPO_ROOT / ".agents" / "hooks" / "require_verified_slate.py"

    def run_hook(payload: dict[str, object]) -> dict[str, str]:
        proc = subprocess.run(
            [sys.executable, str(hook_script)],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            check=True,
        )
        return json.loads(proc.stdout.strip())

    # 1. Missing lock denies contest_sim.py and game-handicapper subagent.
    deny_cmd = run_hook(
        {
            "workspacePaths": [str(tmp_path)],
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "uv run python src/sim/contest_sim.py --slate test"},
            },
        }
    )
    assert deny_cmd["decision"] == "deny"

    deny_sub = run_hook(
        {
            "workspacePaths": [str(tmp_path)],
            "toolCall": {
                "name": "invoke_subagent",
                "args": {
                    "TypeName": "game-handicapper",
                    "Role": "Analyst",
                    "Prompt": "Handicap KC@BUF",
                },
            },
        }
    )
    assert deny_sub["decision"] == "deny"

    # 2. Pre-flight CSV parser and pytest are allowed even without lock.
    allow_csv = run_hook(
        {
            "workspacePaths": [str(tmp_path)],
            "toolCall": {
                "name": "run_command",
                "args": {
                    "CommandLine": "uv run python src/ingest/parse_fanduel_csv.py --csv a.csv"
                },
            },
        }
    )
    assert allow_csv["decision"] == "allow"

    allow_pytest = run_hook(
        {
            "workspacePaths": [str(tmp_path)],
            "toolCall": {"name": "run_command", "args": {"CommandLine": "uv run pytest tests/"}},
        }
    )
    assert allow_pytest["decision"] == "allow"

    # 3. Valid state/slate_lock_verified.json unlocks gated actions.
    state_dir = tmp_path / "state"
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "slate_lock_verified.json").write_text(
        nfl_classic_lock.model_dump_json(), encoding="utf-8"
    )

    allow_sim = run_hook(
        {
            "workspacePaths": [str(tmp_path)],
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "uv run python src/sim/contest_sim.py --slate test"},
            },
        }
    )
    assert allow_sim["decision"] == "allow"


def test_governance_zero_drift_invariants() -> None:
    """Verify Antigravity governance layout, flat rules <24KB, no legacy workflows, no live lock."""
    agents_md = REPO_ROOT / "AGENTS.md"
    claude_md = REPO_ROOT / "CLAUDE.md"
    assert agents_md.exists() and len(agents_md.read_text(encoding="utf-8").splitlines()) < 200
    assert claude_md.read_text(encoding="utf-8").startswith("@AGENTS.md")
    assert not (REPO_ROOT / ".agents" / "workflows").exists()
    live_lock = REPO_ROOT / "state" / "slate_lock_verified.json"
    if live_lock.exists():
        validated = SlateLockVerified.model_validate_json(live_lock.read_text(encoding="utf-8"))
        assert validated.verified_by_user is True

    rules_dir = REPO_ROOT / ".agents" / "rules"
    assert rules_dir.is_dir()
    for item in rules_dir.iterdir():
        assert item.is_file(), f"Nested directory not allowed in .agents/rules/: {item}"
        raw = item.read_bytes()
        assert len(raw) < 24_000
        text = raw.decode("utf-8")
        assert text.startswith("---\n") and "\ntrigger:" in text


def test_cfb_live_csv_te_and_2max_support(
    tmp_path: Path,
    cfb_classic_lock: SlateLockVerified,
    cfb_classic_pool: list[PlayerRecord],
) -> None:
    """Validate negative FPPG, TE WR/Super FLEX eligibility, O auto-out, and 2-Max CFB build."""
    sample = tmp_path / "cfb_live_edge.csv"
    sample.write_text(
        "Id,Position,First Name,Nickname,Last Name,FPPG,Played,Salary,Game,Team,Opponent,"
        "Injury Indicator,Injury Details,Tier,,,Roster Position\n"
        "137431-183961,QB,Brandon,Brandon Tennison,Tennison,-1.52,1,5000,NTEX@UTSA,UTSA,NTEX,"
        ",,,,QB/Super FLEX\n"
        "137431-170656,TE,Max,Max Reese,Reese,9.55,10,6600,NTEX@UTSA,NTEX,UTSA,"
        ",,,,WR/Super FLEX\n"
        "137431-188296,WR,Corri,Corri Milliner,Milliner,9.7,5,7100,NTEX@UTSA,NTEX,UTSA,"
        "O,Forearm,,,,WR/Super FLEX\n",
        encoding="utf-8",
    )
    parsed = parse_fanduel_csv(sample)
    assert parsed.detected_roster_slots == ["QB", "RB", "RB", "WR", "WR", "WR", "S-FLEX"]
    assert parsed.players[0].fppg == pytest.approx(-1.52)
    assert parsed.players[0].projected_mean == 0.0
    assert parsed.players[1].position == "TE"
    assert parsed.players[2].confirmed_out is True

    # Inject a high-value TE into cfb_classic_pool and build 2-Max CFB Classic portfolio.
    te_upgrade = PlayerRecord(
        player_id="cfb-te-1",
        name="UGA TE1",
        position="TE",
        salary=4500,
        team="UGA",
        opponent="BAMA",
        game="UGA@BAMA",
        projected_mean=22.0,
        projected_std=5.0,
        projected_ownership=0.08,
    )
    lock_2max = cfb_classic_lock.model_copy(update={"entry_cap": "2-Max"})
    pool_with_te = [*cfb_classic_pool, te_upgrade]
    portfolio = build_portfolio(lock_2max, pool_with_te, entry_cap="2-Max")
    assert len(portfolio) == 2
    assert any(p.position == "TE" for lu in portfolio for p in lu.players)
    ids_0 = {p.player_id for p in portfolio[0].players}
    ids_1 = {p.player_id for p in portfolio[1].players}
    assert len(ids_0 - ids_1) >= 2
