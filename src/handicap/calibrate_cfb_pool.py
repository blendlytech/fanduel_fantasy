"""Phase 4 calibrated player pool builder for slate cfb_2026-12-05_137431."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from src.models import PlayerRecord


@dataclass(frozen=True)
class CalibratedSpec:
    """Calibrated projections, role flags, and CSV mis-tag football_team overrides."""

    mean: float
    std: float
    own: float
    pocket_passer: bool
    is_wr1: bool
    is_te1: bool
    is_rb1: bool
    football_team: str | None = None


# Positional ownership sums: QB=1.66, RB=2.22, WR+TE=3.12 -> Total=7.0000 (7 CFB slots).
CALIBRATION_SPEC: dict[str, CalibratedSpec] = {
    # WAKE @ MIA (Total 57.5, MIA 30.25 vs WAKE 27.25)
    "137431-184472": CalibratedSpec(26.4, 7.6, 0.31, False, False, False, False),  # Gio Lopez QB
    "137431-187001": CalibratedSpec(23.8, 6.8, 0.26, True, False, False, False),   # Darian Mensah QB
    "137431-225726": CalibratedSpec(20.8, 8.9, 0.31, False, True, False, False),   # Malachi Toney WR1
    "137431-184190": CalibratedSpec(18.4, 6.4, 0.26, False, True, False, False),   # Carlos Hernandez
    "137431-230196": CalibratedSpec(15.8, 5.8, 0.17, False, False, False, False),  # Cooper Barkate
    "137431-192670": CalibratedSpec(15.6, 5.6, 0.14, False, False, False, True),   # Mark Fletcher Jr.
    "137431-243288": CalibratedSpec(14.4, 5.4, 0.11, False, False, False, False),  # Javian Mallory
    "137431-225774": CalibratedSpec(12.8, 5.2, 0.10, False, False, False, False),  # Jack Foley
    "137431-243448": CalibratedSpec(13.6, 5.0, 0.09, False, False, False, True),   # Deuce Lawrence
    "137431-183730": CalibratedSpec(10.4, 4.9, 0.07, False, False, False, False),  # Vandrevius Jacobs
    "137431-225714": CalibratedSpec(9.8, 4.8, 0.05, False, False, False, False),   # Daylyn Upshaw
    "137431-200270": CalibratedSpec(8.6, 4.4, 0.04, False, False, False, False),   # Antonio Meeks
    "137431-200301": CalibratedSpec(9.6, 4.6, 0.06, False, False, True, False, "MIA"),  # Lofton MIA
    "137431-229150": CalibratedSpec(9.4, 4.4, 0.04, False, False, False, False),   # Jamar Searcy
    "137431-243413": CalibratedSpec(9.2, 4.5, 0.05, False, False, True, False),    # Dominick Barry
    # TOL @ BUF (Total 49.5, TOL 28.50 vs BUF 21.00)
    "137431-167974": CalibratedSpec(17.6, 6.0, 0.13, True, False, False, False),   # Richter QB
    "137431-229287": CalibratedSpec(16.4, 6.2, 0.07, False, False, False, False),  # Jason Wright QB
    "137431-189091": CalibratedSpec(18.4, 6.4, 0.20, False, False, False, True),   # Messiah Burch RB1
    "137431-184053": CalibratedSpec(16.6, 5.6, 0.12, False, False, False, True, "TOL"),  # Walendzak
    "137431-246223": CalibratedSpec(15.8, 5.8, 0.18, False, True, False, False),   # Adjatay Dabbs
    "137431-246261": CalibratedSpec(13.8, 5.2, 0.12, False, False, False, False),  # CJ Miller RB
    "137431-170818": CalibratedSpec(12.8, 5.3, 0.11, False, True, False, False),   # Chance Morrow WR1
    "137431-192725": CalibratedSpec(9.6, 4.7, 0.07, False, False, False, False),   # Bryson Hammer WR2
    "137431-250309": CalibratedSpec(8.4, 4.2, 0.05, False, False, True, False),    # Clint Walker TE
    # TEX @ UGA (Total 44.5, UGA 27.00 vs TEX 17.50)
    "137431-167966": CalibratedSpec(21.6, 6.6, 0.21, False, False, False, False),  # Gunner Stockton
    "137431-183495": CalibratedSpec(14.4, 6.2, 0.12, True, False, False, False),   # Arch Manning
    "137431-204455": CalibratedSpec(9.8, 6.4, 0.11, False, False, False, False),   # Nate Frazier Q
    "137431-199575": CalibratedSpec(11.4, 4.8, 0.09, False, False, False, False),  # Chauncey Bowens
    "137431-204457": CalibratedSpec(11.8, 5.0, 0.07, False, False, False, True),   # Dwight Phillips
    "137431-223161": CalibratedSpec(9.4, 4.4, 0.04, False, False, False, False),   # Bo Walker RB
    "137431-175062": CalibratedSpec(10.6, 4.6, 0.08, False, False, False, True),   # Raleek Brown RB1
    "137431-223176": CalibratedSpec(11.8, 5.2, 0.11, False, True, False, False),   # Talyn Taylor WR1
    "137431-199628": CalibratedSpec(11.2, 5.1, 0.10, False, True, False, False),   # Cam Coleman WR1
    "137431-199814": CalibratedSpec(10.4, 4.9, 0.08, False, False, False, False),  # Ryan Wingo WR2
    "137431-242106": CalibratedSpec(9.8, 4.7, 0.06, False, False, False, False),   # Craig Dandridge
    "137431-200431": (CalibratedSpec(8.8, 4.4, 0.04, False, False, False, False)), # Emmett Mosley V
    # NTEX @ UTSA (Total 56.0, UTSA 30.25 vs NTEX 25.75)
    "137431-172686": CalibratedSpec(17.6, 6.8, 0.09, True, False, False, False),   # Owen McCown QB
    "137431-168084": CalibratedSpec(17.2, 9.2, 0.22, False, False, False, False),  # Tayven Jackson Q
    "137431-246106": CalibratedSpec(15.4, 7.6, 0.05, False, False, False, False),  # James Tyre QB
    "137431-183464": CalibratedSpec(24.6, 7.4, 0.32, False, False, False, True),   # Jahiem White RB1
    "137431-183376": CalibratedSpec(11.2, 7.2, 0.14, False, False, False, False),  # Peterson RB Q
    "137431-209290": CalibratedSpec(14.8, 5.6, 0.10, False, False, False, True),   # Will Henderson
    "137431-183963": CalibratedSpec(8.8, 4.5, 0.04, False, False, False, False, "UTSA"),  # High Jr.
    "137431-183994": CalibratedSpec(16.6, 6.1, 0.22, False, True, False, False),   # Justin Stevenson
    "137431-202587": CalibratedSpec(13.4, 5.4, 0.13, False, False, False, False),  # Kyle Koch WR2
    "137431-170656": CalibratedSpec(11.8, 4.9, 0.10, False, False, True, False),   # Max Reese TE
    "137431-209289": CalibratedSpec(13.2, 5.4, 0.11, False, True, False, False, "UTSA"),  # Anderson
    "137431-183957": CalibratedSpec(10.6, 4.8, 0.06, False, False, False, False, "UTSA"),  # Amador
    "137431-175311": CalibratedSpec(9.8, 5.1, 0.05, False, False, False, False, "UTSA"),   # AJ Wilson
    # UCLA @ IND (Total 39.0, IND 26.50 vs UCLA 12.50)
    "137431-166972": CalibratedSpec(18.8, 6.2, 0.14, True, False, False, False),   # Josh Hoover QB
    "137431-183659": CalibratedSpec(11.6, 5.0, 0.06, False, False, False, False),  # Ty Dieffenbach
    "137431-202362": CalibratedSpec(19.6, 6.8, 0.27, False, True, False, False),   # Charlie Becker
    "137431-200557": CalibratedSpec(14.8, 5.7, 0.13, False, False, False, False),  # Nick Marsh WR2
    "137431-208820": CalibratedSpec(14.4, 5.3, 0.12, False, False, False, True),   # Turbo Richard RB1
    "137431-176169": CalibratedSpec(10.8, 4.5, 0.08, False, False, False, False),  # Lee Beebe Jr. RB2
    "137431-202359": CalibratedSpec(8.8, 4.6, 0.04, False, False, False, False),   # Khobie Martin RB3
    "137431-171058": CalibratedSpec(12.6, 5.2, 0.17, False, False, False, True),   # Wayne Knight fade
    "137431-183260": CalibratedSpec(11.2, 5.0, 0.08, False, True, False, False),   # Aidan Mizell WR1
    "137431-183744": CalibratedSpec(9.8, 4.6, 0.06, False, False, False, False),   # Semaj Morgan WR2
}


def build_calibrated_pool(slate_id: str = "cfb_2026-12-05_137431") -> Path:
    """Build slates/<slate_id>/player_pool_calibrated.json from raw pool + CALIBRATION_SPEC."""
    raw_path = Path("slates") / slate_id / "raw" / "fanduel_pool_raw.json"
    raw_data = json.loads(raw_path.read_text(encoding="utf-8"))
    raw_by_id = {p["player_id"]: PlayerRecord.model_validate(p) for p in raw_data["players"]}

    own_sum = sum(spec.own for spec in CALIBRATION_SPEC.values())
    if abs(own_sum - 7.0) > 1e-6:
        raise ValueError(f"Active pool ownerships must sum to 7.0000, got {own_sum:.6f}")

    qb_own = sum(s.own for pid, s in CALIBRATION_SPEC.items() if raw_by_id[pid].position == "QB")
    rb_own = sum(s.own for pid, s in CALIBRATION_SPEC.items() if raw_by_id[pid].position == "RB")
    wr_own = sum(
        s.own for pid, s in CALIBRATION_SPEC.items() if raw_by_id[pid].position in {"WR", "TE"}
    )
    if wr_own < 3.05:
        raise ValueError(f"WR+TE ownership must be >= 3.05 to fill 3 WR slots, got {wr_own:.4f}")

    calibrated: list[dict[str, object]] = []
    for pid, spec in CALIBRATION_SPEC.items():
        base = raw_by_id[pid]
        if base.confirmed_out:
            raise ValueError(f"Confirmed-out player {base.name} ({pid}) cannot enter active pool.")
        updated = base.model_copy(
            update={
                "projected_mean": spec.mean,
                "projected_std": spec.std,
                "projected_ownership": spec.own,
                "is_pocket_passer": spec.pocket_passer,
                "is_wr1": spec.is_wr1,
                "is_te1": spec.is_te1,
                "is_rb1": spec.is_rb1,
                "football_team": spec.football_team,
            }
        )
        calibrated.append(updated.model_dump())

    out_path = Path("slates") / slate_id / "player_pool_calibrated.json"
    out_path.write_text(json.dumps(calibrated, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "calibrated_pool": str(out_path),
                "count": len(calibrated),
                "qb_own": round(qb_own, 4),
                "rb_own": round(rb_own, 4),
                "wr_te_own": round(wr_own, 4),
            }
        )
    )
    return out_path


if __name__ == "__main__":
    build_calibrated_pool()
