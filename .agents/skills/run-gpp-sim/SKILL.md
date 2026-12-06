---
name: run-gpp-sim
description: Runs correlated Monte Carlo contest simulations (shifted lognormal + PSD Gaussian copula + duplication multiplicity), verifies all 5 validation invariants, builds contest-scaled FanDuel GPP lineups, and exports upload-ready CSVs and Late Swap playbooks. Use after handicap-slate-swarm produces player_pool_calibrated.json.
---

# Monte Carlo GPP Simulation & FanDuel Portfolio Builder

## Step 1: Fit & Simulate (Gemini 4 Carbon / Neon)

1. Load `state/slate_lock_verified.json` and `slates/<slate_id>/player_pool_calibrated.json`.
2. Run `uv run python src/sim/contest_sim.py --slate <slate_id> --sims 10000 --seed 42` to:
   - Fit right-skewed shifted lognormal marginals capped at realistic positional maxima.
   - Build and verify PSD Gaussian copula correlation matrix (game-level stacks, bring-backs, negative DEF correlations).
   - Generate un-normalized opponent field matching projected ownership bands (filling scarce positions first).
   - Score simulated contest payouts with duplication multiplicity `m >= 1.0`.

## Step 2: Enforce 5 Validation Invariants

Run `uv run pytest tests/test_sim_invariants.py`. If ANY invariant fails (Conservation, Leverage, Ownership Fidelity, Marginal Integrity, Reproducibility), STOP immediately and escalate to `/boost` (Carbon/Opus) to fix before exporting lineups.

## Step 3: Portfolio Optimization & Export

1. Run `uv run python src/optimize/build_portfolio.py --slate <slate_id>` applying contest-specific exposure caps, stack rules, and Product Ownership guardrails (`SE`, `3-Max`, `20-Max`, or `150-Max`).
2. Populate FanDuel CSV template via `src/optimize/export_fanduel_csv.py`, preserving exact UTF-8 string Player IDs and verifying zero rule violations via `uv run pytest tests/test_fanduel_rules.py`.
3. Output `slates/<slate_id>/exports/fanduel_upload_<slate_id>.csv` and (if Late Swap is active) `slates/<slate_id>/late_swap_playbook.md` synthesized by **Claude Opus 5.5**.
