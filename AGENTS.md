# FanDuel CFB & NFL Tournament Research Powerhouse

## Mission

Build and operate a quantitative, multi-model research and Monte Carlo simulation platform engineered to win FanDuel CFB and NFL GPP tournaments (Classic and Single-Game MVP). Every game on an entered slate is researched across Vegas markets, micro-analytics, injuries/availability reports, coverage/scheme matchups, weather, and ownership game theory to identify both highest-ceiling core plays and tournament-winning contrarian leverage.

## Non-Negotiable Operational Invariants

1. **Mandatory Pre-Flight Tournament Gate (`STOP-BEFORE-RESEARCH`)**
   - Before initiating ANY game handicapping, data fetching, Perplexity prompt generation, or lineup simulation, you MUST ask the user which specific FanDuel tournament they have joined.
   - You MUST explicitly verify and receive user confirmation on:
     - **Sport & Format**: NFL or CFB; Classic or Single-Game MVP.
     - **Contest Profile**: Field size, entry cap (Single-Entry / 3-Max / 20-Max / 150-Max), payout top-heaviness, Late Swap enabled or locked.
     - **Exact Games Slated**: `away @ home`, kickoff times (ET), venue, and dome/outdoor roof status.
     - **Roster & Scoring Rules**: Exact lineup slots, salary cap (default `$60,000`), per-team caps, `0.5 PPR`, `-2` fumble lost, `+3` yardage bonuses (300 pass / 100 rush / 100 rec), and `1.5x` MVP salary/points.
     - **FanDuel CSV Template**: Optional/preferred FanDuel CSV Edit template path for authoritative Player IDs and salaries.
   - Only after explicit user confirmation may you write `state/slate_lock_verified.json` (`verified_by_user: true`) and unlock research.

2. **Perplexity Pro Air-Gap Boundary**
   - Antigravity Orchestrator, `/swarm`, `/run-workflow`, subagents, and Python scripts MUST NEVER attempt to call Perplexity Pro, invoke Perplexity MCP servers, or automate Perplexity logins.
   - Perplexity Pro is strictly a **standalone, human-executed research tool**.
   - Agents generate structured prompt packets in `slates/<slate_id>/perplexity_packets/`. The user executes them standalone in Perplexity Pro, exports Markdown reports to `data/perplexity_drops/<slate_id>/`, and notifies the agent for ingestion and citation auditing.

3. **FanDuel CSV & Data Integrity**
   - Never fabricate stats, injuries, Vegas lines, ownership projections, or URLs. Mark unverified claims `[VERIFY]` and list blocked actions explicitly.
   - Treat FanDuel Player IDs strictly as UTF-8 strings. Warn users never to open/re-save FanDuel CSVs in Microsoft Excel.
   - For NFL data, use `nflreadpy` (Polars) — never deprecated `nfl_data_py`.
   - For CFB data, use `cfbd` plus official 2026 conference availability reports (SEC, Big Ten, Big 12, ACC, CFP, American).

## Repository Layout

- `state/slate_lock_verified.json` — Active verified slate lock (required by `PreToolUse` hook).
- `src/models.py` — Canonical Pydantic schemas and FanDuel format rule constants.
- `src/ingest/` — FanDuel CSV parser, `nflreadpy`, `cfbd`, Odds/Prop de-vigger, Open-Meteo stadium weather.
- `src/handicap/` — Game-level feature builders (WOPR/YPRR/TPRR, coverage splits, SP+/FEI, blowout & weather models, Perplexity prompt/drop parser).
- `src/sim/` — Shifted lognormal marginals, PSD Gaussian copula, un-normalized field generator, duplication multiplicity ROI simulator.
- `src/optimize/` — Contest-scaled lineup builder, FanDuel CSV exporter, and Late Swap engine.
- `slates/<slate_id>/` — Per-game JSON/MD dossiers, Perplexity prompt packets, audit reports, and export CSVs.
- `data/perplexity_drops/<slate_id>/` — Human-dropped Perplexity Pro Markdown exports.
- `tests/` — Deterministic pytest suite enforcing FanDuel rules and all 5 Monte Carlo invariants.

## Verification Commands

- `uv run pytest tests/test_fanduel_rules.py` — Validate roster slots, team limits, salary caps, CSV ID preservation, and PreToolUse hook.
- `uv run pytest tests/test_sim_invariants.py` — Enforce Conservation (`-rake`), Leverage, Ownership Fidelity, Marginal Integrity, and Seed Reproducibility.
- `uv run ruff check src tests` — Static lint check.
- `uv run mypy src` — Strict type safety check.
