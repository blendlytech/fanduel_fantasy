"""Phase 1 quantitative raw bundle builder for verified CFB FanDuel slates."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from src.ingest.cfb_pipeline import get_conference_availability_windows
from src.ingest.markets_weather import evaluate_weather_impact
from src.ingest.parse_fanduel_csv import parse_fanduel_csv
from src.models import PlayerRecord, SlateLockVerified

_EASTERN = ZoneInfo("America/New_York")

# Verified Phase 1 data-hygiene overrides for stale carryover FPPG / omitted Out tags.
CARRYOVER_FPPG_TRAP_IDS: dict[str, str] = {
    "137431-202651": "Wondame Davis Jr. (WAKE WR, $4,000): 12.10 carryover UTEP FPPG; reserve.",
    "137431-191266": "Sawyer Seidl (WAKE RB, $4,000): 20.70 carryover NDSU/1-gm FPPG; reserve.",
}
OMITTED_OUT_OVERRIDES: dict[str, str] = {
    "137431-184882": "Dante Dowdell (UGA RB, $4,000): ruled out for season (summer ATV accident).",
}


def _kickoff_to_utc(kickoff_et: str, slate_date: str = "2026-12-05") -> datetime:
    hhmm = kickoff_et.replace("ET", "").strip()
    local_dt = datetime.strptime(f"{slate_date} {hhmm}", "%Y-%m-%d %H:%M").replace(tzinfo=_EASTERN)
    return local_dt.astimezone(UTC)


def build_raw_bundle(lock_path: Path | str) -> Path:
    """Build slates/<slate_id>/raw/ quantitative JSON files from verified lock + CSV."""
    lock = SlateLockVerified.model_validate_json(Path(lock_path).read_text(encoding="utf-8"))
    if not lock.csv_path:
        raise ValueError("SlateLockVerified.csv_path is required to build raw bundle.")

    parsed = parse_fanduel_csv(lock.csv_path)
    out_dir = Path("slates") / lock.slate_id / "raw"
    out_dir.mkdir(parents=True, exist_ok=True)

    hygiene_players: list[PlayerRecord] = []
    for p in parsed.players:
        if p.player_id in OMITTED_OUT_OVERRIDES:
            hygiene_players.append(
                p.model_copy(
                    update={"confirmed_out": True, "injury_status": "O", "projected_mean": 0.0}
                )
            )
        elif p.player_id in CARRYOVER_FPPG_TRAP_IDS:
            hygiene_players.append(p.model_copy(update={"projected_mean": 1.5}))
        else:
            hygiene_players.append(p)

    pool_payload = {
        "slate_id": lock.slate_id,
        "player_count": len(hygiene_players),
        "out_count": sum(1 for p in hygiene_players if p.confirmed_out),
        "carryover_fppg_traps": list(CARRYOVER_FPPG_TRAP_IDS.values()),
        "omitted_out_overrides": list(OMITTED_OUT_OVERRIDES.values()),
        "players": [p.model_dump() for p in hygiene_players],
    }
    (out_dir / "fanduel_pool_raw.json").write_text(
        json.dumps(pool_payload, indent=2), encoding="utf-8"
    )

    vegas_rows: list[dict[str, object]] = []
    availability_rows: list[dict[str, object]] = []
    for g in lock.games:
        total = float(g.total or 0.0)
        home_spread = float(g.spread or 0.0)
        away_itt = round((total + home_spread) / 2.0, 2)
        home_itt = round((total - home_spread) / 2.0, 2)

        if g.roof_type == "outdoor":
            wx = evaluate_weather_impact(
                roof_type=g.roof_type,
                wind_mph=4.5,
                temp_f=72.5,
                precip="none",
                sport=lock.sport,
            )
        else:
            wx = evaluate_weather_impact(
                roof_type=g.roof_type,
                wind_mph=0.0,
                temp_f=70.0,
                precip="none",
                sport=lock.sport,
            )

        vegas_rows.append(
            {
                "game": f"{g.away}@{g.home}",
                "kickoff_et": g.kickoff_et,
                "venue": g.venue,
                "roof_type": g.roof_type,
                "total": total,
                "home_spread": home_spread,
                "away_implied_total": away_itt,
                "home_implied_total": home_itt,
                "weather": asdict(wx),
            }
        )

        kickoff_utc = _kickoff_to_utc(g.kickoff_et)
        conf = g.conference or "FBS"
        windows = get_conference_availability_windows(conf, kickoff_utc)
        availability_rows.append(
            {
                "game": f"{g.away}@{g.home}",
                "conference": conf,
                "kickoff_et": g.kickoff_et,
                "release_windows_et": [
                    w.astimezone(_EASTERN).strftime("%Y-%m-%d %H:%M ET") for w in windows
                ],
                "questionable_high_salary": [
                    {
                        "player_id": p.player_id,
                        "name": p.name,
                        "position": p.position,
                        "team": p.team,
                        "salary": p.salary,
                    }
                    for p in hygiene_players
                    if p.game == f"{g.away}@{g.home}"
                    and p.injury_status.upper() == "Q"
                    and p.salary >= 6500
                ],
            }
        )

    vegas_rows.sort(
        key=lambda r: max(float(str(r["away_implied_total"])), float(str(r["home_implied_total"]))),
        reverse=True,
    )
    (out_dir / "vegas_and_weather.json").write_text(
        json.dumps(vegas_rows, indent=2), encoding="utf-8"
    )

    notes_payload = {
        "slate_id": lock.slate_id,
        "games": availability_rows,
        "verified_pre_lock_notes": {
            "WAKE@MIA": (
                "Malachi Toney ($11,500) & Elija Lofton ($6,400) Probable (Toney back from 4-gm "
                "ankle absence; [VERIFY] snap count); Gio Lopez ($11,200) active; Wake DB Rushaun "
                "Tongue Out; Ty Clark III / CharMar Brown / Joshua Moore / Luka Gilbert Out."
            ),
            "TEX@UGA": (
                "Nate Frazier ($7,300) Questionable (walking boot; [VERIFY] 2:30 PM ET SEC final "
                "report); Chauncey Bowens ($6,500) available; Dante Dowdell ($4,000) Out."
            ),
            "NTEX@UTSA": (
                "Tayven Jackson ($10,600) Questionable (line moved UTSA -6.5 -> -4.5 on optimism; "
                "[VERIFY] starter vs James Tyre $10,600); A'Marion Peterson ($9,400) Q ([VERIFY] "
                "split vs Will Henderson III $8,400); Corri Milliner ($7,100) Out."
            ),
            "UCLA@IND": (
                "Ty Dieffenbach ($7,400) projected UCLA starter (Nico Iamaleava Out)."
            ),
        },
    }
    (out_dir / "availability_and_notes.json").write_text(
        json.dumps(notes_payload, indent=2), encoding="utf-8"
    )
    return out_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Phase 1 CFB slate raw bundle.")
    parser.add_argument("--lock", default="state/slate_lock_verified.json")
    args = parser.parse_args()
    out_dir = build_raw_bundle(args.lock)
    print(json.dumps({"raw_dir": str(out_dir)}))


if __name__ == "__main__":
    main()
