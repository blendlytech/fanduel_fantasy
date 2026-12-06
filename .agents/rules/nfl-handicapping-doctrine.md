---
trigger: model_decision
description: Load when handicapping NFL games, building nflreadpy feature pipelines, evaluating coverage matchups, weather thresholds, or NFL FanDuel stacking rules.
---

# NFL FanDuel Handicapping Doctrine

## Data Stack

- Use `nflreadpy` (Polars) for `load_pbp`, `load_player_stats`, `load_snap_counts`, `load_nextgen_stats`, `load_ftn_charting`, `load_ff_opportunity`, `load_schedules`, and `load_depth_charts`. Never import deprecated `nfl_data_py`.
- Cross-check weekly injuries against official NFL.com feeds and standalone Perplexity Pro beat-writer drops (do not rely solely on `nflreadpy.load_injuries()`).
- Pull betting totals, spreads, and alternate player props via Odds/FanDuel APIs; de-vig alternate lines to build empirical distributions.
- Pull hourly kickoff weather via Open-Meteo only after verifying stadium roof status (`dome` vs. `retractable` vs. `outdoor`).

## Required Per-Game Metrics & Thresholds

- **Game Environment**: Implied team total (prioritize top-3 totals), spread, situation-neutral pace, and PROE.
- **WR/TE Opportunity**: `WOPR = 1.5 * target_share + 0.7 * air_yards_share`, Route Participation %, TPRR, YPRR, red-zone target share.
  - Elite WR benchmarks: Target Share `>= 25%`, YPRR `>= 2.00`, TPRR `>= 24%`.
  - Top-3 TE benchmarks: `33 RPG`, `2.07 YPRR`, `24% TPRR`; Top-10 TE: `30 RPG`, `1.68 YPRR`, `21% TPRR`.
- **Coverage Splits**: Match opposing Man/Zone and Single-High (Cover 1/3) vs. Two-High (Cover 2/4) rates against player split YPRR/TPRR and opponent yards-per-target allowed by shell.
- **Trenches & RB Volume**: OL PBWR, Pressure Rate Allowed, Adjusted Line Yards, YBC, goal-line/inside-the-5 carries, and `21+` carry threshold (`56.81%` chance of 100-yard bonus).
- **Weather Tiers**: `<10 mph` negligible; `10-15 mph` slight (`-5%` pts); `15-20 mph` significant aerial/kicking downgrade; `20-25+ mph` severe (`-15%` pts, `-19%` pass yds, `-17.9%` QB YPA, upgrade RBs/DEF). Never double-count weather already priced into Vegas totals; flag calm-wind rain/snow overreactions as contrarian spots.

## FanDuel NFL Construction Invariants

- **Classic (9 slots, `$60K`, max 4/team, min 3 teams)**: `0.5 PPR` + `-2` fumble penalty elevates workhorse RBs (RB at FLEX `>50%` of FD winners). Prioritize `QB+WR1` and `QB+TE1` stacks; when QB hits `300+` pass yds, expect `72.2%` chance of a `100-yd` teammate. Leave `~$300-$800` salary flexibly; target low-owned top-5 projected DEF (`~$4,100` median).
- **Single-Game (6 slots: `1.5x` MVP + 5 FLEX, `$60K`, min 1/team)**: WRs (`32.8%`) and bellcow RBs (`27.3%`) overtake QBs (`24.1%`) under `1.5x` salary pricing. Exclude Kickers from MVP. Enforce max `2` combined K/DEF, max `1` additional WR/TE with MVP WR, max `3` opposing players with DEF, and optimize for low Product Ownership (`prod(own_i)`).
