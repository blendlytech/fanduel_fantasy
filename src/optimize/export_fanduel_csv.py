"""Upload-ready FanDuel CSV exporter preserving exact UTF-8 string Player IDs."""

from __future__ import annotations

import csv
from pathlib import Path

from src.models import ContestFormat, validate_fanduel_player_id
from src.optimize.build_portfolio import OptimizedLineup, validate_lineup_legality


def export_fanduel_csv(
    lineups: list[OptimizedLineup],
    output_path: Path | str,
    fmt: ContestFormat,
    salary_cap: int | None = None,
    max_per_team: int | None = None,
    min_teams: int | None = None,
    n_slate_games: int = 4,
) -> Path:
    """Validate every lineup and write upload-ready UTF-8 CSV with raw string Player IDs."""
    if not lineups:
        raise ValueError("Cannot export empty lineup portfolio.")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    headers = list(lineups[0].slots)

    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        for lu in lineups:
            validate_lineup_legality(
                lu,
                fmt=fmt,
                salary_cap=salary_cap,
                max_per_team=max_per_team,
                min_teams=min_teams,
                n_slate_games=n_slate_games,
            )
            row = [validate_fanduel_player_id(p.player_id) for p in lu.players]
            writer.writerow(row)

    return out
