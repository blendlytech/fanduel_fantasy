---
trigger: always_on
description: Enforces the mandatory pre-research FanDuel tournament, slate, and lineup verification stop-gate on every new slate session.
---

# Mandatory FanDuel Pre-Flight Tournament Gate

1. Whenever the user requests CFB or NFL DFS research, projections, Perplexity prompts, or lineups, FIRST inspect `state/slate_lock_verified.json`.
2. If `state/slate_lock_verified.json` does not exist, is expired, or does not match the tournament the user is discussing, **STOP IMMEDIATELY**. Do not fetch data, spawn `/swarm` workers, or generate player picks.
3. Ask the user concisely for:
   - Exact FanDuel tournament name and sport (`NFL` or `CFB`).
   - Contest type (`Classic` or `Single-Game MVP`), entry cap (`Single-Entry`, `3-Max`, `20-Max`, `150-Max`), approximate field size, and whether Late Swap is active.
   - Either the downloaded FanDuel CSV Edit file path OR the list of slated games so you can verify matchups, kickoff windows, salary cap, roster slots, and scoring rules (including `+3` yardage bonuses and `1.5x` MVP multiplier).
4. Present a concise **Pre-Flight Verification Table** (`Games Slated | Kickoff ET | Venue/Roof | Roster Slots | Salary Cap | Scoring Rules | Entry Structure`) and require explicit user confirmation (`"Confirmed"` / `"Proceed"`).
5. Upon confirmation, invoke `/verify-fanduel-slate` to write `state/slate_lock_verified.json` (`verified_by_user: true`) before starting Phase 1 research.
