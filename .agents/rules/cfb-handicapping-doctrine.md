---
trigger: model_decision
description: Load when handicapping College Football (CFB) games, querying cfbd APIs, checking mandatory conference availability reports, evaluating blowout risk, or setting FanDuel S-FLEX rules.
---

# CFB FanDuel Handicapping Doctrine

## Data Stack & 2026 Availability Reporting

- Query `cfbd` Python API for SP+, PPA/EPA, team/player usage, play-by-play, rosters, and betting lines. Cross-check depth charts via Ourlads and standalone Perplexity Pro beat-writer drops.
- Track mandatory 2026 conference player availability reports on exact release windows:
  - **SEC & CFP**: 3 days pre-game, daily updates, final **90 minutes pre-kick**.
  - **Big Ten (2026 4x/week rule)**: Wed, Thu, Fri at 8:00 PM ET, final **2 hours pre-kick**.
  - **ACC, Big 12, American**: Midweek updates + game-day Available / Game-Time Decision / Out (plus Out 1st Half targeting).

## Required Per-Game Factors

- **Five Factors & Tempo**: SP+ / FEI (F+) Success Rate, IsoPPP explosiveness, Field Position, Finishing Drives, Turnovers, net adjusted EPA/play, and plays/game tempo on both sides.
- **Blowout Risk (#1 CFB Lever)**: Flag spreads `>= 21` points. Penalize 4th-quarter snap volume for starting favorites; identify cheap backup RBs poised for garbage-time carries. Prioritize two-sided high-total (`60+`) fast-tempo shootouts.
- **Rotations & Sacks**: Prioritize proven touch concentration over recruiting stars (60–70 dressed rosters rotate 6–7 RBs / 10+ WRs). Subtract expected sack yardage from pocket-passer QB rushing projections (NCAA counts sacks as negative rushing yards, costing immobile QBs `~3-4` FDP/game).

## FanDuel CFB Construction Invariants

- **Classic (7 slots: QB, 2 RB, 3 WR, S-FLEX; no TE/DEF)**: Default **S-FLEX to QB2** on slates `>3` games (dual-threat QBs hold premier ceiling); non-QB S-FLEX viable on `<=3`-game slates.
- **Stacking**: Pocket passers MUST be stacked with 1–2 WRs; mobile QBs on WR-rotating teams may run naked. Enforce **max 2 WRs per team** (`0%` triple-stack win rate). Use game stacks selectively in underpriced shootouts.
- **Ownership**: Include `>=2` players `<20%` owned and `>=1` player `<10%` owned (ideally 1 player `<5%` owned in large-field GPPs); never blindly fade elite volume chalk.
