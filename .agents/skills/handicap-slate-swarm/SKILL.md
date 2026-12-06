---
name: handicap-slate-swarm
description: Runs full every-aspect handicapping across all games in the verified FanDuel slate using parallel /swarm workers, generates standalone Perplexity Pro prompt packets, ingests dropped briefs via Sonnet 5.5, and runs an Opus 5.5 adversarial audit. Use only after verify-fanduel-slate completes. Do not use for Monte Carlo simulation (use run-gpp-sim).
---

# Handicap Verified Slate via Multi-Model Swarm

## Precondition

Confirm `state/slate_lock_verified.json` exists with `verified_by_user: true`. If missing, stop and invoke `/verify-fanduel-slate`.

## Phase 1: Quantitative Data Pull (Neon Orchestrator)

1. Execute automated ingestion scripts for the verified `slate_id`:
   - NFL: `nflreadpy` PBP/snaps/NGS/FTN/opportunity + Odds/Props de-vig + Open-Meteo weather.
   - CFB: `cfbd` SP+/FEI/PPA/usage/lines + Ourlads depth charts + Open-Meteo weather + conference availability check timestamps.
2. Write clean Parquet/JSON tables into `slates/<slate_id>/raw/`.

## Phase 2: Standalone Perplexity Pro Prompt Packets (Gemini 4 Neon)

1. Generate copy-paste Deep Research prompts in `slates/<slate_id>/perplexity_packets/` grouped by game cluster plus one slate-wide ownership/chalk consensus packet.
2. Present the packets to the user and clearly state: **"Run these standalone in Perplexity Pro, export as Markdown into `data/perplexity_drops/<slate_id>/`, and tell me when ready (or say 'skip Perplexity' to proceed with API data only)."**
3. Once files are dropped, switch to/invoke **Claude Sonnet 5.5** (`medium` effort) to parse briefs into `slates/<slate_id>/intel/perplexity_parsed.json`.

## Phase 3: Parallel Per-Game Handicapping (`/swarm`)

1. Spawn one isolated `game-handicapper` subagent per game in `state/slate_lock_verified.json` plus one `gpp-verifier` per 3 games.
2. Each worker outputs `slates/<slate_id>/games/<away>_at_<home>.json` and `.md` covering:
   - Vegas/prop-implied game script & ceiling pathways
   - Matchup edges (NFL: WOPR/YPRR/TPRR, coverage shells, trenches; CFB: SP+/IsoPPP, tempo, blowout/backup RB leverage, conference availability)
   - Weather adjustments (without double-counting Vegas totals)
   - Core ceiling plays, fragile chalk fades, and sub-10% contrarian pivots with explicit rationale.

## Phase 4: Adversarial Audit (Claude Opus 5.5)

Switch via `/model claude-opus-5-5` (effort `medium`/`high`) to:

1. Audit every `[VERIFY]` flag, injury citation, and projection outlier across all game dossiers.
2. Identify the top 3 slate-breaking contrarian leverage theses and fragile chalk traps.
3. Produce `slates/<slate_id>/master_slate_brief.md` and `slates/<slate_id>/player_pool_calibrated.json`.
