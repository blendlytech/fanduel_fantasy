---
name: verify-fanduel-slate
description: Verifies the user's entered FanDuel CFB or NFL tournament, parses the FanDuel CSV template, confirms exact games slated, roster slots, salary cap, and scoring rules, and writes state/slate_lock_verified.json. Use before starting any slate research or when switching contests. Do not use for game handicapping (use handicap-slate-swarm).
---

# Verify FanDuel Slate (Pre-Flight Gate)

## Step 1: Collect Contest Inputs

If not already provided in the conversation, ask the user for:

1. FanDuel tournament name, sport (`NFL` or `CFB`), and format (`Classic` or `Single-Game MVP`).
2. Entry cap (`SE`, `3-Max`, `20-Max`, `150-Max`), approximate field size, entry fee, and Late Swap status.
3. Path to the downloaded FanDuel CSV Edit template (or manual game list if CSV is not yet downloaded).

## Step 2: Parse & Cross-Verify Slate

1. If a FanDuel CSV path is provided, run `uv run python src/ingest/parse_fanduel_csv.py --csv <path>` to extract:
   - Exact Player IDs (preserved strictly as UTF-8 strings), player names, positions, salaries, teams, opponents, and injury indicators.
   - Distinct games slated on this exact tournament.
   - Confirmed roster slot headers directly from the entry columns.
2. Cross-check games slated against official schedules (`nflreadpy` or `cfbd`) to confirm kickoff times (ET) and stadium roof types (`dome`, `retractable_closed`, `retractable_open`, `outdoor`).
3. Verify exact scoring rules (specifically `+3` yardage bonuses, `0.5 PPR`, `-2` fumble lost, DEF PA tiers, or `1.5x` MVP salary/points).

## Step 3: Present Confirmation Gate

Display a crisp Markdown summary table to the user showing every slated game, kickoff window, venue/roof, roster slots, salary cap, scoring rules, and contest entry profile. Ask: **"Confirm this slate and contest specification to unlock research?"**

## Step 4: Write Lock Artifact

Only AFTER explicit user confirmation, write `state/slate_lock_verified.json` with:

- `slate_id`, `sport`, `format`, `tournament_name`, `entry_cap`, `field_size`, `entry_fee`, `rake`, `late_swap`
- `salary_cap`, `roster_slots`, `max_per_team`, `min_teams`, `yardage_bonuses_active`, `mvp_salary_multiplier`
- `games`: list of `{away, home, kickoff_et, venue, roof_type}`
- `csv_path`, `verified_at_utc`, `verified_by_user: true`

Run `uv run pytest tests/test_fanduel_rules.py -k test_slate_lock_schema` to confirm validity.
