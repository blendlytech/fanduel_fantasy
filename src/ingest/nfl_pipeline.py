"""NFL quantitative ingestion built on nflreadpy (Polars) with offline fixture fallback."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import polars as pl


def assert_no_deprecated_nfl_data_py() -> None:
    """Fail closed if deprecated nfl_data_py is imported anywhere in the runtime."""
    if "nfl_data_py" in sys.modules:
        raise RuntimeError(
            "Deprecated package 'nfl_data_py' is banned. Standardize strictly on 'nflreadpy'."
        )


@dataclass(frozen=True)
class NFLDatasetBundle:
    """Polars DataFrames required by Pillar 2 NFL handicapping."""

    pbp: pl.DataFrame
    player_stats: pl.DataFrame
    snap_counts: pl.DataFrame
    nextgen_stats: pl.DataFrame
    ftn_charting: pl.DataFrame
    ff_opportunity: pl.DataFrame
    schedules: pl.DataFrame
    depth_charts: pl.DataFrame
    injuries_require_primary_confirmation: bool = True


def _load_fixture_table(fixtures_dir: Path, name: str) -> pl.DataFrame:
    parquet_path = fixtures_dir / f"{name}.parquet"
    if parquet_path.exists():
        return pl.read_parquet(parquet_path)
    csv_path = fixtures_dir / f"{name}.csv"
    if csv_path.exists():
        return pl.read_csv(csv_path)
    return pl.DataFrame()


def load_nfl_bundle(
    seasons: list[int],
    fixtures_dir: Path | str | None = None,
) -> NFLDatasetBundle:
    """Load NFL analytical datasets from offline fixtures or nflreadpy."""
    assert_no_deprecated_nfl_data_py()

    if fixtures_dir is not None:
        base = Path(fixtures_dir)
        return NFLDatasetBundle(
            pbp=_load_fixture_table(base, "pbp"),
            player_stats=_load_fixture_table(base, "player_stats"),
            snap_counts=_load_fixture_table(base, "snap_counts"),
            nextgen_stats=_load_fixture_table(base, "nextgen_stats"),
            ftn_charting=_load_fixture_table(base, "ftn_charting"),
            ff_opportunity=_load_fixture_table(base, "ff_opportunity"),
            schedules=_load_fixture_table(base, "schedules"),
            depth_charts=_load_fixture_table(base, "depth_charts"),
            injuries_require_primary_confirmation=True,
        )

    import nflreadpy

    def _as_polars(obj: Any) -> pl.DataFrame:
        if isinstance(obj, pl.DataFrame):
            return obj
        return pl.from_pandas(obj)

    return NFLDatasetBundle(
        pbp=_as_polars(nflreadpy.load_pbp(seasons)),
        player_stats=_as_polars(nflreadpy.load_player_stats(seasons)),
        snap_counts=_as_polars(nflreadpy.load_snap_counts(seasons)),
        nextgen_stats=_as_polars(nflreadpy.load_nextgen_stats(seasons)),
        ftn_charting=_as_polars(nflreadpy.load_ftn_charting(seasons)),
        ff_opportunity=_as_polars(nflreadpy.load_ff_opportunity(seasons)),
        schedules=_as_polars(nflreadpy.load_schedules(seasons)),
        depth_charts=_as_polars(nflreadpy.load_depth_charts(seasons)),
        injuries_require_primary_confirmation=True,
    )
