"""FanDuel CSV Edit template parser with strict UTF-8 string Player ID preservation."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from src.models import PlayerRecord, Position, validate_fanduel_player_id

KNOWN_ROSTER_SLOTS = frozenset(
    {"QB", "RB", "WR", "TE", "FLEX", "S-FLEX", "SUPER FLEX", "DEF", "D", "K", "MVP", "UTIL"}
)
STANDARD_PLAYER_HEADERS = frozenset({"Id", "Position", "Salary", "Game", "Team", "Opponent"})
VALID_POSITIONS = frozenset({"QB", "RB", "WR", "TE", "K", "DEF"})


@dataclass(frozen=True)
class ParsedFanDuelCSV:
    """Parsed contents of a FanDuel player export or CSV Edit template."""

    players: list[PlayerRecord]
    slated_games: list[str]
    detected_roster_slots: list[str]
    entry_columns: list[str]
    raw_headers: list[str]


def _normalize_position(raw_pos: str) -> Position:
    pos = raw_pos.strip().upper()
    if pos == "D":
        return "DEF"
    if pos not in VALID_POSITIONS:
        raise ValueError(f"Unsupported FanDuel position: {raw_pos!r}")
    return cast(Position, pos)


def _extract_entry_slots(headers: list[str]) -> tuple[list[str], list[str]]:
    """Detect entry-grid columns and roster slot headers if present before the player table."""
    entry_cols: list[str] = []
    roster_slots: list[str] = []
    id_idx = headers.index("Id") if "Id" in headers else len(headers)
    for col in headers[:id_idx]:
        cleaned = col.strip()
        if not cleaned:
            continue
        entry_cols.append(cleaned)
        upper = cleaned.upper()
        if upper in KNOWN_ROSTER_SLOTS:
            roster_slots.append("DEF" if upper == "D" else upper)
    return entry_cols, roster_slots


def parse_fanduel_csv(csv_path: Path | str) -> ParsedFanDuelCSV:
    """Parse a FanDuel CSV strictly in UTF-8, preserving Player IDs as raw strings."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"FanDuel CSV not found: {path}")

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))

    if not rows:
        raise ValueError(f"FanDuel CSV is empty: {path}")

    headers = [cell.strip() for cell in rows[0]]
    missing = STANDARD_PLAYER_HEADERS - set(headers)
    if missing:
        raise ValueError(f"FanDuel CSV missing required player columns: {sorted(missing)}")

    entry_cols, detected_slots = _extract_entry_slots(headers)
    col_idx = {name: headers.index(name) for name in headers if name}

    players: list[PlayerRecord] = []
    games_seen: list[str] = []
    games_set: set[str] = set()

    for row in rows[1:]:
        if len(row) <= col_idx["Id"]:
            continue
        raw_id = row[col_idx["Id"]].strip()
        if not raw_id:
            continue

        player_id = validate_fanduel_player_id(raw_id)
        pos = _normalize_position(row[col_idx["Position"]])

        nickname = row[col_idx["Nickname"]].strip() if "Nickname" in col_idx else ""
        first = row[col_idx["First Name"]].strip() if "First Name" in col_idx else ""
        last = row[col_idx["Last Name"]].strip() if "Last Name" in col_idx else ""
        name = nickname or f"{first} {last}".strip() or player_id

        salary_raw = row[col_idx["Salary"]].strip().replace("$", "").replace(",", "")
        salary = int(salary_raw)

        game = row[col_idx["Game"]].strip()
        team = row[col_idx["Team"]].strip().upper()
        opponent = row[col_idx["Opponent"]].strip().upper()
        injury = (
            row[col_idx["Injury Indicator"]].strip()
            if "Injury Indicator" in col_idx and len(row) > col_idx["Injury Indicator"]
            else ""
        )
        fppg_raw = (
            row[col_idx["FPPG"]].strip() if "FPPG" in col_idx and len(row) > col_idx["FPPG"] else ""
        )
        raw_fppg = float(fppg_raw) if fppg_raw else 0.0
        confirmed_out = injury.strip().upper() in {"O", "OUT", "IR"}

        players.append(
            PlayerRecord(
                player_id=player_id,
                name=name,
                position=pos,
                salary=salary,
                team=team,
                opponent=opponent,
                game=game,
                injury_status=injury,
                fppg=raw_fppg,
                projected_mean=max(0.0, raw_fppg),
                confirmed_out=confirmed_out,
            )
        )
        if game and game not in games_set:
            games_set.add(game)
            games_seen.append(game)

    if not detected_slots and "Roster Position" in col_idx:
        rp_idx = col_idx["Roster Position"]
        if any(
            len(row) > rp_idx and "SUPER FLEX" in row[rp_idx].upper()
            for row in rows[1:]
        ):
            detected_slots = ["QB", "RB", "RB", "WR", "WR", "WR", "S-FLEX"]

    if not players:
        raise ValueError(f"No valid player records found in {path}")

    return ParsedFanDuelCSV(
        players=players,
        slated_games=games_seen,
        detected_roster_slots=detected_slots,
        entry_columns=entry_cols,
        raw_headers=headers,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse FanDuel CSV preserving string Player IDs.")
    parser.add_argument("--csv", required=True, help="Path to FanDuel CSV Edit template.")
    args = parser.parse_args()

    parsed = parse_fanduel_csv(args.csv)
    out_count = sum(1 for p in parsed.players if p.confirmed_out)
    questionable_players = [
        {
            "player_id": p.player_id,
            "name": p.name,
            "position": p.position,
            "team": p.team,
            "salary": p.salary,
            "game": p.game,
        }
        for p in parsed.players
        if p.injury_status.upper() == "Q" and p.salary >= 6500
    ]
    summary = {
        "player_count": len(parsed.players),
        "slated_games": parsed.slated_games,
        "detected_roster_slots": parsed.detected_roster_slots,
        "out_count": out_count,
        "questionable_players": questionable_players,
        "sample_player_ids": [p.player_id for p in parsed.players[:5]],
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
