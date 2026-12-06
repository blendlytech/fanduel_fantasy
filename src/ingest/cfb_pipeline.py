"""CFB quantitative ingestion (cfbd) and 2026 conference availability report cadence."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

_EASTERN = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class CFBTeamSnapshot:
    """Offline/API normalized CFB team strength & tempo snapshot."""

    team: str
    conference: str
    sp_plus: float
    fei_rating: float
    success_rate: float
    isoppp: float
    finishing_drives: float
    turnover_margin_per_game: float
    plays_per_game: float


def get_conference_availability_windows(
    conference: str,
    kickoff_utc: datetime,
) -> list[datetime]:
    """Return mandatory 2026 conference player availability release timestamps (UTC)."""
    conf = conference.strip().upper().replace("-", "_").replace(" ", "_")
    kickoff_et = kickoff_utc.astimezone(_EASTERN)

    if conf in {"SEC", "CFP"}:
        # Initial 3 days out, daily updates at 8:00 PM ET, final 90 min before kickoff.
        windows = [
            (kickoff_et - timedelta(days=d)).replace(hour=20, minute=0, second=0, microsecond=0)
            for d in (3, 2, 1)
        ]
        windows.append(kickoff_et - timedelta(minutes=90))
        return [w.astimezone(kickoff_utc.tzinfo) for w in windows]

    if conf in {"BIG_TEN", "B1G"}:
        # 2026 4x/week rule: Wednesday, Thursday, Friday at 8:00 PM ET + 2 hours pre-kick.
        days_since_wed = (kickoff_et.weekday() - 2) % 7
        wed_et = (kickoff_et - timedelta(days=days_since_wed)).replace(
            hour=20, minute=0, second=0, microsecond=0
        )
        windows = [wed_et, wed_et + timedelta(days=1), wed_et + timedelta(days=2)]
        windows.append(kickoff_et - timedelta(hours=2))
        return [w.astimezone(kickoff_utc.tzinfo) for w in windows]

    if conf == "ACC":
        windows = [
            (kickoff_et - timedelta(days=d)).replace(hour=20, minute=0, second=0, microsecond=0)
            for d in (2, 1)
        ]
        windows.append(kickoff_et - timedelta(hours=2))
        return [w.astimezone(kickoff_utc.tzinfo) for w in windows]

    # Big 12, American, and fallback FBS conferences: midweek + game-day final window.
    windows = [
        (kickoff_et - timedelta(days=2)).replace(hour=20, minute=0, second=0, microsecond=0),
        kickoff_et - timedelta(minutes=90),
    ]
    return [w.astimezone(kickoff_utc.tzinfo) for w in windows]


def apply_availability_multiplier(status: str, base_projection: float) -> float:
    """Adjust projection for official conference availability report tags."""
    normalized = status.strip().upper().replace(" ", "_")
    multipliers = {
        "AVAILABLE": 1.0,
        "PROBABLE": 0.90,
        "QUESTIONABLE": 0.65,
        "GAME_TIME_DECISION": 0.60,
        "GTD": 0.60,
        "OUT_FIRST_HALF": 0.50,
        "DOUBTFUL": 0.20,
        "OUT": 0.0,
    }
    factor = multipliers.get(normalized, 1.0)
    return round(base_projection * factor, 4)


def load_cfb_team_snapshots(
    season: int,
    fixtures_dir: Path | str | None = None,
) -> list[CFBTeamSnapshot]:
    """Load CFB team strength data from offline fixtures or cfbd API."""
    if fixtures_dir is not None:
        fixture_file = Path(fixtures_dir) / "cfb_teams.json"
        if not fixture_file.exists():
            return []
        raw = json.loads(fixture_file.read_text(encoding="utf-8"))
        return [CFBTeamSnapshot(**item) for item in raw]

    api_key = os.getenv("CFBD_API_KEY", "").strip()
    if not api_key:
        # Graceful offline degradation without crashing when no API key is set.
        return []

    import cfbd

    configuration = cfbd.Configuration(access_token=api_key)
    with cfbd.ApiClient(configuration) as api_client:
        ratings_api = cfbd.RatingsApi(api_client)
        sp_rows: list[Any] = ratings_api.get_sp(year=season)
        return [
            CFBTeamSnapshot(
                team=str(getattr(r, "team", "")),
                conference=str(getattr(r, "conference", "") or ""),
                sp_plus=float(getattr(r, "rating", 0.0) or 0.0),
                fei_rating=0.0,
                success_rate=float(getattr(getattr(r, "offense", None), "success", 0.42) or 0.42),
                isoppp=float(getattr(getattr(r, "offense", None), "explosiveness", 1.2) or 1.2),
                finishing_drives=4.0,
                turnover_margin_per_game=0.0,
                plays_per_game=68.0,
            )
            for r in sp_rows
        ]
