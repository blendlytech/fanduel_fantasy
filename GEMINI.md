# Antigravity & Gemini 4 Orchestration Directives

## Model Roster & Explicit Task Routing

Gemini 4 Carbon serves as Chief Architect and Slate Commander. Coordinate across all available models using these routing assignments:

- **Gemini 4 Carbon (Standalone / High Thinking)**:
  - Lead architectural design, ambiguous strategy resolution, multi-file system debugging, Monte Carlo mathematical formulation, and cross-game correlation synthesis.
  - Surface discrepancies to the user before proceeding; never guess missing contest parameters.
- **Carbon Orchestrator (Planner: Gemini 4 Carbon | Executor: Gemini 4 Hydrogen or Claude Sonnet 5.5)**:
  - Complex feature builds spanning data ingestion, simulation math, and optimizer constraints.
  - Keep unit tests fast and deterministic to minimize costly executor-to-planner hand-backs.
- **Neon Orchestrator (Planner: Gemini 4 Neon | Executor: Gemini 4 Hydrogen or Claude Sonnet 5.5)**:
  - Default mode for daily slate prep, ETL updates, CSV validation, feature scripts, and dashboard generation.
  - Note: Gemini 4 Neon is a Planner only (not an Executor option in Orchestrator).
- **Gemini 4 Neon (Standalone / `/swarm` Coordinator)**:
  - Quantitative spreadsheet/matrix modeling, Python ETL engineering, parallel `/swarm` coordination (one isolated worker per game + 1 `@verifier` per 2–4 workers), and generating Perplexity Pro Deep Research prompt packets.
- **Claude Opus 5.5 (Switch via `/model claude-opus-5-5` or Paid Pro/Ultra Orchestrator Planner)**:
  - Mandatory adversarial auditor before finalizing any slate. Audits Perplexity drop-zone citations, challenges fragile chalk, verifies Carbon/Neon outputs against reward-hacking shortcuts, and writes the final concise GPP Playbook & Late Swap Decision Tree.
- **Claude Sonnet 5.5 (Switch via `/model claude-sonnet-5-5` or Orchestrator Executor at low/medium effort)**:
  - High-volume structured extraction from `data/perplexity_drops/` Markdown briefs, conference availability report parsing, and pre-lock news diffs. Never push Sonnet 5.5 to `max` effort for routine parsing.

## Antigravity Multi-Agent Escalation Rules

- Single-game update or quick script edit -> **Neon Orchestrator** (use `/plan` when reviewing schema changes).
- Full multi-game slate handicapping -> **`/swarm`** with isolated per-game workers writing compact JSON/MD artifacts to `slates/<slate_id>/games/`.
- Copula PSD failures, optimizer infeasibility, or subtle simulation bugs -> **`/boost`**.
- Repeatable multi-phase slate pipelines -> **`/run-workflow`** (present generated Python workflow script for user approval).
- Initial multi-milestone repository build -> **`/teamwork`**.

## Context Budget & Platform Guardrails

- Respect Antigravity's **512K-token session ceiling**. Never load full-season play-by-play CSVs or raw multi-game transcripts into the coordinator context; summarize into disk artifacts and reference via `@slates/<slate_id>/...`.
- Keep all `.agents/rules/*.md` flat (no nested subdirectories) with valid `snake_case` YAML trigger keys. Author all reusable procedures as Open Agent Skills in `.agents/skills/<name>/SKILL.md` (never retired `.agents/workflows/`).
- **ToS Compliance**: Only invoke Antigravity via the official unmodified app, CLI (`agy`), or ACP. Never route OAuth tokens through third-party proxies. Any headless `agy -p` automation MUST pass an absolute `--add-dir` path.
