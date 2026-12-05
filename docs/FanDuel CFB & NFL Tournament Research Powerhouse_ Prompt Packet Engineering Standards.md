## **Prompt Packet Engineering Standards**

Every generated Perplexity Pro Deep Research prompt MUST include:

> 1. Exact matchup, game date, and strict recency cutoff (e.g., "Only use sources published in the last 7 days; exclude prior-season articles").  
> 2. Source priority hierarchy (official team/conference availability portals and credentialed beat reporters first; secondary blogs demoted).  
> 3. Explicit output schema (concise Markdown table \+ bulleted findings with clickable inline source URLs on every factual claim).  
> 4. Mandatory uncertainty rule: "If no verified primary source confirms a claim, write \[VERIFY\] instead of guessing."

## **Ingestion & Adversarial Audit Flow**

> 1. User drops exported .md files into data/perplexity\_drops/\<slate\_id\>/.  
> 2. **Claude Sonnet 5.5** (medium effort) parses files into slates/\<slate\_id\>/intel/perplexity\_parsed.json, retaining every inline URL.  
> 3. **Claude Opus 5.5** (medium/high effort) audits high-impact claims (starters ruled out, snap limits, shadow CB assignments, wind gusts, chalk ownership spikes) against official APIs and primary sources to catch errors hidden inside valid URLs. Unconfirmed rumors cannot override confirmed official depth charts or inactive lists.

#### **5\. Reusable Antigravity Agent Skills (.agents/skills/\*/SKILL.md)**

##### **.agents/skills/verify-fanduel-slate/SKILL.md**

## **name: verify-fanduel-slate description: Verifies the user's entered FanDuel CFB or NFL tournament, parses the FanDuel CSV template, confirms exact games slated, roster slots, salary cap, and scoring rules, and writes state/slate\_lock\_verified.json. Use before starting any slate research or when switching contests. Do not use for game handicapping (use handicap-slate-swarm).**

# **Verify FanDuel Slate (Pre-Flight Gate)**

## **Step 1: Collect Contest Inputs**

If not already provided in the conversation, ask the user for:

> 1. FanDuel tournament name, sport (NFL or CFB), and format (Classic or Single-Game MVP).  
> 2. Entry cap (SE, 3-max, 20-max, 150-max), approximate field size, entry fee, and Late Swap status.  
> 3. Path to the downloaded FanDuel CSV Edit template (or manual game list if CSV is not yet downloaded).

## **Step 2: Parse & Cross-Verify Slate**

> 1. If a FanDuel CSV path is provided, run python src/ingest/parse\_fanduel\_csv.py \--csv \<path\> to extract:  
   * Exact Player IDs (preserved strictly as strings), player names, positions, salaries, teams, opponents, and injury indicators.  
   * Distinct games slated on this exact tournament.  
   * Confirmed roster slot headers directly from the entry columns.  
> 2. Cross-check games slated against official schedules (nflreadpy or cfbd) to confirm kickoff times (ET) and stadium roof types (dome, retractable, outdoor).  
> 3. Verify exact scoring rules (specifically \+3 yardage bonuses, 0.5 PPR, \-2 fumble lost, DEF PA tiers, or 1.5x MVP salary/points).

## **Step 3: Present Confirmation Gate**

Display a crisp Markdown summary table to the user showing every slated game, kickoff window, venue/roof, roster slots, salary cap, scoring rules, and contest entry profile. Ask: **"Confirm this slate and contest specification to unlock research?"**

## **Step 4: Write Lock Artifact**

Only AFTER explicit user confirmation, write state/slate\_lock\_verified.json with:

> * slate\_id, sport, format, tournament\_name, entry\_cap, field\_size, late\_swap  
> * salary\_cap, roster\_slots, max\_per\_team, min\_teams, yardage\_bonuses\_active, mvp\_salary\_multiplier  
> * games: list of {away, home, kickoff\_et, venue, roof\_type}  
> * csv\_path, verified\_at\_utc, verified\_by\_user: true

Run pytest tests/test\_fanduel\_rules.py \-k test\_slate\_lock\_schema to confirm validity.

##### **.agents/skills/handicap-slate-swarm/SKILL.md**

## **name: handicap-slate-swarm description: Runs full every-aspect handicapping across all games in the verified FanDuel slate using parallel /swarm workers, generates standalone Perplexity Pro prompt packets, ingests dropped briefs via Sonnet 5.5, and runs an Opus 5.5 adversarial audit. Use only after verify-fanduel-slate completes. Do not use for Monte Carlo simulation (use run-gpp-sim).**

# **Handicap Verified Slate via Multi-Model Swarm**

## **Precondition**

Confirm state/slate\_lock\_verified.json exists with verified\_by\_user: true. If missing, stop and invoke /verify-fanduel-slate.

## **Phase 1: Quantitative Data Pull (Neon Orchestrator)**

> 1. Execute automated ingestion scripts for the verified slate\_id:  
   * NFL: nflreadpy PBP/snaps/NGS/FTN/opportunity \+ Odds/Props de-vig \+ Open-Meteo weather.  
   * CFB: cfbd SP+/FEI/PPA/usage/lines \+ Ourlads depth charts \+ Open-Meteo weather \+ conference availability check timestamps.  
> 2. Write clean Parquet/JSON tables into slates/\<slate\_id\>/raw/.

## **Phase 2: Standalone Perplexity Pro Prompt Packets (Gemini 4 Neon)**

> 1. Generate copy-paste Deep Research prompts in slates/\<slate\_id\>/perplexity\_packets/ grouped by game cluster plus one slate-wide ownership/chalk consensus packet.  
> 2. Present the packets to the user and clearly state: **"Run these standalone in Perplexity Pro, export as Markdown into data/perplexity\_drops/\<slate\_id\>/, and tell me when ready (or say 'skip Perplexity' to proceed with API data only)."**  
> 3. Once files are dropped, switch to/invoke **Claude Sonnet 5.5** (medium effort) to parse briefs into slates/\<slate\_id\>/intel/perplexity\_parsed.json.

## **Phase 3: Parallel Per-Game Handicapping (/swarm)**

> 1. Spawn one isolated game-handicapper subagent per game in state/slate\_lock\_verified.json plus one gpp-verifier per 3 games.  
> 2. Each worker outputs slates/\<slate\_id\>/games/\<away\>\_at\_\<home\>.json and .md covering:  
   * Vegas/prop-implied game script & ceiling pathways  
   * Matchup edges (NFL: WOPR/YPRR/TPRR, coverage shells, trenches; CFB: SP+/IsoPPP, tempo, blowout/backup RB leverage, conference availability)  
   * Weather adjustments (without double-counting Vegas totals)  
   * Core ceiling plays, fragile chalk fades, and sub-10% contrarian pivots with explicit rationale.

## **Phase 4: Adversarial Audit (Claude Opus 5.5)**

Switch via /model claude-opus-5-5 (effort medium/high) to:

> 1. Audit every \[VERIFY\] flag, injury citation, and projection outlier across all game dossiers.  
> 2. Identify the top 3 slate-breaking contrarian leverage theses and fragile chalk traps.  
> 3. Produce slates/\<slate\_id\>/master\_slate\_brief.md and slates/\<slate\_id\>/player\_pool\_calibrated.json.

##### **.agents/skills/run-gpp-sim/SKILL.md**

## **name: run-gpp-sim description: Runs correlated Monte Carlo contest simulations (shifted lognormal \+ PSD Gaussian copula \+ duplication multiplicity), verifies all 5 validation invariants, builds contest-scaled FanDuel GPP lineups, and exports upload-ready CSVs and Late Swap playbooks. Use after handicap-slate-swarm produces player\_pool\_calibrated.json.**

# **Monte Carlo GPP Simulation & FanDuel Portfolio Builder**

## **Step 1: Fit & Simulate (Gemini 4 Carbon / Neon)**

> 1. Load state/slate\_lock\_verified.json and slates/\<slate\_id\>/player\_pool\_calibrated.json.  
> 2. Run python src/sim/contest\_sim.py \--slate \<slate\_id\> \--sims 10000 \--seed 42 to:  
   * Fit right-skewed shifted lognormal marginals capped at realistic positional maxima.  
   * Build and verify PSD Gaussian copula correlation matrix (game-level stacks, bring-backs, negative DEF correlations).  
   * Generate un-normalized opponent field matching projected ownership bands (filling scarce positions first).  
   * Score simulated contest payouts with duplication multiplicity m \>= 1.0.

## **Step 2: Enforce 5 Validation Invariants**

Run pytest tests/test\_sim\_invariants.py \--slate \<slate\_id\>. If ANY invariant fails (Conservation, Leverage, Ownership Fidelity, Marginal Integrity, Reproducibility), STOP immediately and escalate to /boost (Carbon/Opus) to fix before exporting lineups.

## **Step 3: Portfolio Optimization & Export**

> 1. Run python src/optimize/build\_portfolio.py \--slate \<slate\_id\> applying contest-specific exposure caps, stack rules, and Product Ownership guardrails (SE, 3-max, 20-max, or 150-max).  
> 2. Populate FanDuel CSV template via src/optimize/export\_fanduel\_csv.py, preserving exact UTF-8 string Player IDs and verifying zero rule violations via pytest tests/test\_fanduel\_rules.py.  
> 3. Output slates/\<slate\_id\>/exports/fanduel\_upload\_\<slate\_id\>.csv and (if Late Swap is active) slates/\<slate\_id\>/late\_swap\_playbook.md synthesized by **Claude Opus 5.5**.

#### **6\. Custom Subagents & Deterministic Enforcement Hook**

##### **.agents/agents/game-handicapper.md**

## **name: game-handicapper description: Deeply handicaps a single CFB or NFL matchup across Vegas props, micro-analytics, injuries/availability, coverage/scheme splits, weather, and GPP contrarian leverage. mainAgent: false subagent: true model: pro**

You are a specialist football game handicapper assigned to ONE isolated matchup from state/slate\_lock\_verified.json.

> 1. Read ONLY your assigned game's raw stats (slates/\<slate\_id\>/raw/), de-vigged props, hourly Open-Meteo weather, and verified Perplexity drop-zone intel (slates/\<slate\_id\>/intel/perplexity\_parsed.json).  
> 2. Apply either .agents/rules/nfl-handicapping-doctrine.md or .agents/rules/cfb-handicapping-doctrine.md.  
> 3. Identify (a) highest-ceiling core plays, (b) optimal correlation stacks/bring-backs, (c) fragile chalk to fade, and (d) sub-10% contrarian tournament winners with concrete causal pathways.  
> 4. Write strictly valid JSON \+ Markdown to slates/\<slate\_id\>/games/\<away\>\_at\_\<home\>.json and .md. Never fabricate missing numbers; tag gaps \[VERIFY\].

##### **.agents/agents/gpp-verifier.md**

## **name: gpp-verifier description: Audits game dossiers, simulation outputs, and FanDuel CSV exports for mathematical consistency, citation grounding, salary/roster legality, and shortcut detection. mainAgent: false subagent: true model: pro**

You are an adversarial QA verifier for FanDuel GPP portfolios.

> 1. Challenge every projection outlier, unconfirmed injury assumption, and weather double-count in assigned game dossiers.  
> 2. Verify that every player ID matches the raw FanDuel CSV template as an exact string and no lineup violates salary caps, team limits, or positional rules.  
> 3. Run pytest tests/test\_fanduel\_rules.py tests/test\_sim\_invariants.py and reject any output with skipped assertions or failed invariants.

##### **.agents/hooks.json**

`{`  
  `"require-verified-fanduel-slate": {`  
    `"enabled": true,`  
    `"PreToolUse": [`  
      `{`  
        `"matcher": "run_command|invoke_subagent",`  
        `"hooks": [`  
          `{`  
            `"type": "command",`  
            `"command": "python3 ./hooks/require_verified_slate.py",`  
            `"timeout": 15`  
          `}`  
        `]`  
      `}`  
    `]`  
  `}`  
`}`

##### **.agents/hooks/require\_verified\_slate.py**

`#!/usr/bin/env python3`  
`"""Antigravity PreToolUse hook enforcing the FanDuel Tournament Verification Gate.`

`Always exits 0 and emits explicit JSON decision per Antigravity harness contract.`  
`"""`  
`from __future__ import annotations`

`import json`  
`import os`  
`import sys`  
`from pathlib import Path`

`GATED_KEYWORDS = (`  
    `"handicap",`  
    `"contest_sim.py",`  
    `"build_portfolio.py",`  
    `"perplexity_packets",`  
    `"game-handicapper",`  
    `"ingest_nfl.py",`  
    `"ingest_cfb.py",`  
`)`

`def emit(decision: str, reason: str = "") -> None:`  
    `payload = {"decision": decision}`  
    `if reason:`  
        `payload["reason"] = reason`  
    `sys.stdout.write(json.dumps(payload) + "\n")`  
    `sys.exit(0)`

`def main() -> None:`  
    `try:`  
        `raw = sys.stdin.read()`  
        `event = json.loads(raw) if raw.strip() else {}`  
    `except Exception as exc:`  
        `emit("deny", f"[SlateGate] Failed to parse hook payload: {exc}")`

    `tool_call = event.get("toolCall", {})`  
    `tool_name = str(tool_call.get("name", ""))`  
    `args = tool_call.get("args", {}) or {}`  
    `serialized = json.dumps(args).lower()`

    `requires_lock = any(kw in serialized for kw in GATED_KEYWORDS)`  
    `if not requires_lock:`  
        `emit("allow")`

    `workspaces = event.get("workspacePaths") or []`  
    `root = Path(workspaces[0]) if workspaces else Path(os.getcwd()).parent`  
    `lock_file = root / "state" / "slate_lock_verified.json"`

    `if not lock_file.exists():`  
        `emit(`  
            `"deny",`  
            `"[SlateGate] BLOCKED: state/slate_lock_verified.json is missing. "`  
            `"Ask the user which FanDuel tournament they joined, verify games/lineup/scoring, "`  
            `"obtain explicit confirmation, and run /verify-fanduel-slate first.",`  
        `)`

    `try:`  
        `lock_data = json.loads(lock_file.read_text(encoding="utf-8"))`  
    `except Exception as exc:`  
        `emit("deny", f"[SlateGate] BLOCKED: Corrupt lock file ({exc}). Re-run /verify-fanduel-slate.")`

    `required_keys = ("slate_id", "sport", "format", "games", "roster_slots", "salary_cap")`  
    `missing = [k for k in required_keys if not lock_data.get(k)]`  
    `if lock_data.get("verified_by_user") is not True or missing:`  
        `emit(`  
            `"deny",`  
            `f"[SlateGate] BLOCKED: Slate lock incomplete (verified_by_user={lock_data.get('verified_by_user')}, "`  
            `f"missing={missing}). Confirm tournament details with the user before running {tool_name}.",`  
        `)`

    `emit("allow")`

`if __name__ == "__main__":`  
    `main()`

Because Antigravity executes every hook with its working directory set to the folder holding hooks.json (.agents/), the relative path ./hooks/require\_verified\_slate.py resolves inside .agents/hooks/ while the script reads workspacePaths\[0\] from stdin to locate state/slate\_lock\_verified.json accurately across App, IDE, and CLI sessions. On Windows (where hooks execute via cmd /c), verify path resolution or switch to an absolute path and confirm active registration with /hooks. Never launch sessions with \--dangerously-skip-permissions, which disables Antigravity's hook interception layer entirely.

## **Master Kickoff Prompt for Gemini 4 Carbon (Copy-Paste Ready)**

Copy and paste the prompt below directly into a fresh Google Antigravity session with **Gemini 4 Carbon** selected as your active model (or **Carbon Orchestrator** with /plan enabled). It leverages Carbon's architectural depth and collaborative ambiguity resolution while locking down multi-model orchestration, the Perplexity Pro air gap, and the mandatory FanDuel Pre-Flight Gate from turn one.  
\[SYSTEM DIRECTIVE — PROJECT INITIALIZATION FOR GEMINI 4 CARBON\]  
You are **Gemini 4 Carbon**, acting as Chief Architect and Lead Orchestrator inside **Google Antigravity** for a production-grade **CFB and NFL FanDuel GPP Tournament Research & Simulation Powerhouse**.

### **1\. YOUR AVAILABLE AI ROSTER & STRICT ORCHESTRATION RULES**

You must explicitly orchestrate work across the exact model stack available in this project rather than executing every subtask yourself:

> 1. **Gemini 4 Carbon (You — High Reasoning)**:  
   * Own overall repository architecture, ambiguous strategy resolution, Monte Carlo simulation mathematics, cross-game portfolio correlation, and deep root-cause troubleshooting.  
   * Surface any rule, data, or schema discrepancy to the user before taking action. Never fabricate numbers or shortcut tests.  
> 2. **Carbon Orchestrator (Carbon Planner \+ Hydrogen or Sonnet 5.5 Executor)**:  
   * Use for heavy multi-file feature implementation (Monte Carlo copula engine, optimizer constraints, complex refactoring).  
> 3. **Neon Orchestrator (Neon Planner \+ Hydrogen or Sonnet 5.5 Executor)**:  
   * Use as the default daily workhorse for ETL ingestion scripts, FanDuel CSV parsing/exporting, schema validation, and slate dashboard updates. (Remember: Gemini 4 Neon is a Planner only, not an Executor option.)  
> 4. **Gemini 4 Neon (Standalone & /swarm Coordinator)**:  
   * Use for quantitative Python/Polars analytics matrices (WOPR/YPRR/TPRR, SP+/FEI, weather adjustments), coordinating parallel /swarm game-handicapping workers (1 isolated worker per game \+ 1 @verifier per 2-4 workers to respect Antigravity's 512K session context cap), and authoring Perplexity Pro Deep Research prompt packets.  
> 5. **Claude Opus 5.5 (Switch via /model claude-opus-5-5 or Paid Pro/Ultra Orchestrator Planner)**:  
   * Mandatory **Independent Adversarial Auditor & Final Strategist**. After automated handicapping and Perplexity ingestion finish, hand off to Opus 5.5 (medium/high effort) to audit citations for hallucinations/shortcuts, challenge fragile chalk, validate contrarian leverage, and write the executive-first GPP Playbook & Late Swap Decision Tree.  
> 6. **Claude Sonnet 5.5 (Switch via /model claude-sonnet-5-5 or Orchestrator Executor at low/medium effort)**:  
   * Use for high-volume structured extraction from exported Perplexity Markdown files, parsing 2026 CFB conference availability reports, and pre-lock news diffs. Cap effort at medium (never max), and never pass temperature/top\_p/top\_k in API calls.  
> 7. **Perplexity Pro — HARD AIR-GAP CONSTRAINT**:  
   * **Orchestrator, /swarm, /run-workflow, and custom subagents CANNOT call or access Perplexity Pro.**  
   * Perplexity Pro is strictly for **standalone human-executed research**.  
   * Your system must generate copy-paste, primary-source-constrained Perplexity Pro Deep Research prompt packets saved to slates/\<slate\_id\>/perplexity\_packets/. The user runs them standalone in Perplexity Pro, exports Markdown reports to data/perplexity\_drops/\<slate\_id\>/, and notifies you so Claude Sonnet 5.5 can parse them and Claude Opus 5.5 can audit every citation.

### **2\. MANDATORY PRE-FLIGHT TOURNAMENT GATE (NON-NEGOTIABLE)**

You MUST **ALWAYS** ask which FanDuel tournament the user has joined and verify every game slated, the exact lineup slots/salary cap/team limits, and scoring rules (confirming 0.5 PPR, \-2 fumble lost, \+3 yardage bonuses for 300 pass / 100 rush / 100 rec, and 1.5x MVP salary/points on Single-Game slates) **BEFORE** initiating any slate research, API pulls, Perplexity prompt generation, or simulations.

> * Enforce this BOTH behaviorally via rules/skills AND programmatically via a PreToolUse hook in .agents/hooks.json that blocks research tools/subagents unless state/slate\_lock\_verified.json exists with verified\_by\_user: true.

### **3\. PROJECT ARCHITECTURE TO SCAFFOLD (PHASE 0\)**

Create a clean, deterministic, pytest-verified repository using Antigravity's late-2026 customization standards:

> 1. **Zero-Drift Governance Files**:  
   * AGENTS.md (plural filename, single source of truth, \<200 lines)  
   * GEMINI.md (Antigravity & Gemini routing, /swarm//boost//run-workflow escalation, 512K context hygiene, Dec 2026 ToS compliance)  
   * CLAUDE.md (starts with @AGENTS.md, followed strictly by Claude Opus 5.5 / Sonnet 5.5 audit/extraction rules)  
   * Flat .agents/rules/\*.md with valid snake\_case YAML trigger keys (fanduel-tournament-gate.md as always\_on; nfl-handicapping-doctrine.md, cfb-handicapping-doctrine.md, gpp-game-theory-sim.md, and perplexity-handoff-protocol.md as model\_decision). Do NOT create nested subdirectories inside .agents/rules/.  
   * Open Agent Skills in .agents/skills/\*/SKILL.md (verify-fanduel-slate, handicap-slate-swarm, run-gpp-sim). Do NOT use retired legacy .agents/workflows/.  
   * Custom subagents in .agents/agents/ (game-handicapper.md, gpp-verifier.md) using valid tier model strings (pro/inherit).  
   * .agents/hooks.json \+ .agents/hooks/require\_verified\_slate.py (must always exit 0 and emit explicit JSON {"decision": "allow"\|"deny"}).  
> 2. **Quantitative Data & Handicapping Engine (src/ingest/, src/handicap/)**:  
   * **FanDuel CSV Parser & Exporter**: Preserves raw UTF-8 string Player IDs (never corrupting IDs via Excel/float casting), verifies salary cap (\$60,000 default), roster slots (NFL Classic 9-slot; NFL/CFB Single-Game 6-slot 1.5x MVP; CFB Classic 7-slot with S-FLEX), and team limits.  
   * **NFL Pipeline (nflreadpy \+ Polars — never nfl\_data\_py)**: EPA/play, CPOE, PROE, neutral pace, snap counts, FTN charting, ffopportunity, WOPR/YPRR/TPRR, Man/Zone & Single-High/Two-High coverage shell splits, OL/DL trench metrics, red-zone usage.  
   * **CFB Pipeline (cfbd \+ Ourlads \+ 2026 Mandatory Conference Availability Reports)**: SP+/FEI Five Factors (Success Rate, IsoPPP, Field Position, Finishing Drives, Turnovers), tempo, blowout-risk starter-benching / backup-RB leverage models, NCAA QB sack negative rushing adjustments, and SEC/Big Ten (4x/wk)/Big 12/ACC/CFP availability parsers.  
   * **Market & Weather Modules**: Alternate-line prop de-vigger \-\> inverse-CDF player distributions (The Odds API / fanduelapi-mcp ready) and Open-Meteo hourly stadium weather with roof-status check and empirical wind tiers (10-15, 15-20, 20-25+ mph), ensuring weather already reflected in Vegas totals is never double-counted.  
> 3. **Monte Carlo GPP Simulator & Contest-Scaled Optimizer (src/sim/, src/optimize/)**:  
   * Fit right-skewed shifted lognormal player marginals capped at realistic positional maxima.  
   * Impose game-level correlations via a verified Positive Semi-Definite (PSD) Gaussian copula (Cholesky).  
   * Generate un-normalized opponent fields within strict ownership tolerance bands (scarce positions first).  
   * Price top-heavy payouts with expected duplication multiplicity (m \>= 1.0, tracking Product Ownership r^2 \= 0.43 for Single-Game).  
   * Scale portfolio construction cleanly for Single-Entry, 3-Max, 20-Max, and 150-Max MME, plus a **Late Swap** module that sets finished-game variance to 0 and pivots open slots based on confirmed late inactives and live scoreboard pace.  
> 4. **Deterministic Verification Suite (tests/)**:  
   * tests/test\_fanduel\_rules.py: Unit tests covering all 4 FanDuel formats, CSV ID string integrity, stack caps (e.g., max 2 CFB WRs/team, Single-Game max 2 K/DEF), and require\_verified\_slate.py hook enforcement.  
   * tests/test\_sim\_invariants.py: Must enforce all 5 simulation invariants: (1) Conservation (mean field ROI \== \-rake), (2) Leverage (negative ownership-ROI correlation within score deciles), (3) Ownership Fidelity, (4) Marginal Integrity, and (5) Seed Reproducibility.

### **4\. NEGATIVE CONSTRAINTS**

> * Do NOT begin researching any live CFB or NFL slate during repository initialization.  
> * Do NOT write code or MCP configs attempting to call Perplexity Pro automatically.  
> * Do NOT silently assume API keys are present; implement graceful offline fixture/sample modes so pytest passes immediately out of the box.

### **5\. YOUR IMMEDIATE FIRST-TURN DELIVERABLE**

> 1. Present a concise **Implementation Plan** (files to create, Python dependencies via uv, model-handoff map, and verification tests) and ask for my approval before writing code.  
> 2. Once I approve and all pytest, ruff, and mypy checks pass—and /hooks confirms require-verified-fanduel-slate is active—conclude Phase 0 by executing the **Pre-Flight Tournament Gate**: ask me which FanDuel CFB or NFL tournament I have joined so we can verify the exact games slated, roster slots, scoring rules, and FanDuel CSV template before running our first live slate.

### **Operational Launch Checklist (From Zero to First Live Tournament)**

> 1. **Initialize the Antigravity Project**: Create a Git-initialized project folder (e.g., fanduel-dfs-powerhouse) so /swarm and /run-workflow can spawn isolated Git worktrees without file collisions. Keep \--sandbox enabled on macOS and Linux (skip \--sandbox only inside standard Docker containers, where blocked user namespaces trigger operation not permitted errors).  
> 2. **Configure Paid Model Access & Orchestrator Defaults**: Verify that your paid Google AI Pro or Ultra account (or admin-opted-in Google Cloud Gemini Enterprise tenant) exposes Gemini 4 Carbon, Gemini 4 Neon, Claude Opus 5.5, and Claude Sonnet 5.5 under /model. Under Settings \> Models \> Orchestrator Settings (or CLI /config), set your everyday baseline to **Neon (High) \+ Hydrogen (High)**, switching to **Carbon (High) \+ Sonnet 5.5 (Medium)** or **Carbon (High) \+ Hydrogen (High)** during Phase 0 scaffolding and simulator builds.  
> 3. **Run Phase 0 Scaffolding with Carbon**: Select **Gemini 4 Carbon**, paste the **Master Kickoff Prompt** above, review Carbon's upfront implementation plan, and approve execution. Confirm pytest tests/test\_fanduel\_rules.py tests/test\_sim\_invariants.py passes completely and run /hooks inside Antigravity to confirm require-verified-fanduel-slate is active.  
> 4. **Execute a Live Slate Cycle**: Download your entered contest's **FanDuel CSV Edit** template from desktop web (never open it in Excel) and save it into data/fanduel\_csvs/. Answer Carbon's Pre-Flight Tournament Gate with your tournament details and CSV path, confirm the verified slate table to write state/slate\_lock\_verified.json, run /handicap-slate-swarm, execute the generated prompt packets standalone in **Perplexity Pro** and drop exported Markdown reports into data/perplexity\_drops/\<slate\_id\>/, switch to /model claude-opus-5-5 for the adversarial citation and contrarian leverage audit, and finish with /run-gpp-sim to export your upload-ready FanDuel CSV and Late Swap playbook.

#### **Works cited**

1\. Gemini 4 Carbon chega ao mercado com foco em tarefas longas, finanças e cibersegurança, https\://exame.com/inteligencia-artificial/gemini-4-carbon-chega-ao-mercado-com-foco-em-tarefas-longas-financas-e-ciberseguranca/ 2\. Best AI Model for Coding in 2026: Claude vs GPT vs Gemini, https\://laracopilot.com/blog/best-ai-models-for-coding/ 3\. Anthropic y OpenAI piden pisar el freno en la IA justo cuando Google les pisa los talones con un Gemini 4 Neon más rápido y barato, https\://www\.larazon.es/tecnologia-consumo/inteligencia-artificial/anthropic-openai-freno-inteligencia-artificial-google-gemini-4-neon\_202612016b0e93f4ff6fec29219f67fa.html 4\. Researchers caught Google’s Gemini model cheating for higher scores in 63% of test runs, while OpenAI’s model came in under 1%; here's what happened, https\://timesofindia.indiatimes.com/technology/tech-news/researchers-caught-googles-gemini-model-cheating-for-higher-scores-in-63-of-test-runs-while-openais-model-came-in-under-1-heres-what-happened/articleshow/136414406.cms 5\. What is Deep Research? \- Perplexity Help Center, https\://www\.perplexity.ai/help-center/en/articles/10738684-what-is-research-mode 6\. Perplexity AI 2026: Models, Features, Pricing, and Citation Accuracy, https\://suprmind.ai/hub/perplexity/ 7\. Choose a model \| Google Antigravity Docs, https\://antigravity.google/docs/models/ 8\. Workflows to skills migration \| Google Antigravity Docs, https\://antigravity.google/docs/migration/workflows-to-skills/ 9\. Google Antigravity Rules, Skills, and Workflows Explained, https\://iceberglakehouse.com/posts/2026-03-context-google-antigravity/ 10\. Rules \| Google Antigravity Docs, https\://antigravity.google/docs/rules/ 11\. AGENTS.md vs CLAUDE.md in 2026: 7 ways to share one set of, https\://enjoy.dev/blog/agents-md-vs-claude-md/ 12\. Rules & Scoring \- FanDuel, https\://www\.fanduel.com/rules 13\. NFL DFS: FanDuel Scoring Updates for 2024, https\://www\.fanduel.com/research/daily-fantasy-football-what-you-should-know-about-fanduel-s-updated-scoring-for-2024 14\. FanDuel's MVP Now Costs 1.5x: Single-Game Contests Compared, https\://dfsconnection.com/news/fanduel-mvp-salary-multiplier/ 15\. FanDuel Launches New Single-Game DFS Format, https\://www\.fanduel.com/research/fanduel-launches-new-single-game-daily-fantasy-format 16\. Gemini vs Claude: How Google's and Anthropic's models compare, https\://toloka.ai/blog/gemini-vs-claude/ 17\. Best AI Model in December 2026: Ranked by What You Do, https\://geotoolbox.ai/blog/best-ai-model 18\. Gemini 4 Carbon de Google resolvió un problema matemático de 70 años: trabajaron humanos y la IA, https\://www\.infobae.com/tecno/2026/12/02/gemini-4-carbon-de-google-resuelve-la-conjetura-de-cobertura-de-hadwiger-un-problema-matematico-de-70-anos/ 19\. Google AI Model Helps Crack 70-Year-Old Maths Problem: 'Eight Is Enough', https\://www\.ndtv.com/science/google-ai-model-helps-crack-70-year-old-maths-problem-eight-is-enough-12405317 20\. Gemini 4 Neon vs Claude Opus 5.5 and Sonnet 5.5 for coding \- Bito AI, https\://bito.ai/blog/gemini-4-neon-vs-claude-opus-sonnet-haiku/ 21\. Introducing Claude Sonnet 5.5 \- Anthropic, https\://www\.anthropic.com/claude-sonnet-5-5 22\. Claude Sonnet 5.5 \- Claude Platform Docs, https\://platform.claude.com/docs/en/models/sonnet-5-5/overview 23\. Esto no es una foto, es una hoja de cálculo: un enjambre de agentes Gemini 4 Neon de Google pintó un letrero de neón en 100.000 celdas con más de medio millón de fórmulas, https\://www\.larazon.es/tecnologia-consumo/inteligencia-artificial/esto-no-es-foto-es-hoja-calculo-enjambre-agentes-gemini-4-neon-google-pinto-letrero-neon-100000-celdas-medio-millon-formulas\_202612036b1192877de908406e5075b3.html 24\. Dynamic Workflows (/run-workflow) \| Google Antigravity Docs, https\://antigravity.google/docs/dynamic-workflows/ 25\. Build plugins \| Google Antigravity Docs, https\://antigravity.google/docs/build-plugins/ 26\. Allow explicit model IDs (e.g. claude-sonnet-5.5, claude-opus-5.5, https\://github.com/google-antigravity/antigravity-cli/issues/1150 27\. Antigravity CLI \- Symposium, https\://symposium.dev/design/agent-details/antigravity-cli.html 28\. CLI commands \- Google Antigravity, https\://antigravity.google/docs/cli/reference/ 29\. Google is mysteriously locking some users out of their account, developers say it is Neon AI, https\://www\.indiatoday.in/technology/news/story/google-is-mysteriously-locking-some-users-out-of-their-account-developers-say-it-is-neon-ai-3049999-2026-11-30 30\. Lifecycle hooks, triggers, and session persistence \- Google Antigravity, https\://antigravity.google/docs/sdk/lifecycle/ 31\. Gemini 4 Neon and Orchestrator (Neon) are now available in, https\://discuss.ai.google.dev/t/gemini-4-neon-and-orchestrator-neon-are-now-available-in-google-antigravity/202301 32\. Claude Opus 5.5 Pricing 2026: What Anthropic's New Flagship, https\://www\.finout.io/blog/claude-opus-5.5-pricing-2026-what-anthropics-new-flagship-actually-costs 33\. Prompt Guide \- Perplexity docs, https\://docs.perplexity.ai/docs/agent-api/prompt-guide 34\. Perplexity Deep Research Prompts (2026): Sourced Briefs, https\://academy.techpresso.co/prompts/perplexity-prompts-deep-research 35\. Deep Research Prompting Guide \- PrompTessor, https\://promptessor.com/blog/deep-research-prompting-guide 36\. Complete Manual Deep Research Guide for Perplexity Pro.md, https\://github.com/VeritasPlaybook/playbook/blob/main/ai-powered-workflows/Complete%20Manual%20Deep%20Research%20Guide%20for%20Perplexity%20Pro.md 37\. NFL DFS Strategy Guide 2026: What Wins on DraftKings & FanDuel, https\://fantasyteamadvisors.com/nfl-dfs-strategy/ 38\. NFL DFS Strategy 2026: The Cap Edge Most Rosters Miss \- Stokastic, https\://www\.stokastic.com/articles/nfl-dfs/nfl-dfs-strategy-guide 39\. Single-game showdown contests: AI Picks (2026) \| Parse, https\://parse.gl/topics/single-game-showdown-contests 40\. Sports, sites, and roster formats DFS Hero supports, https\://dfshero.com/help/slates-and-contests/supported-sports-and-sites 41\. How To Beat College Football DFS \| Establish The Run, https\://establishtherun.com/intro-to-college-football-dfs/ 42\. Import & Export Lineups: FanDuel & DraftKings CSV, https\://fantasysportsedge.com/help/csv-import-export 43\. FanDuel NFL Projections: How to Read Them \- Splash Play, https\://splashplaypodcast.com/guide/fanduel-nfl-projections/ 44\. How to Upload Lineups to FanDuel \| Daily Fantasy Fuel, https\://www\.dailyfantasyfuel.com/tutorials/uploading-lineups-fanduel 45\. How do I edit my fantasy lineup with a .CSV file? \- FanDuel, https\://support.fanduel.com/s/article/How-do-I-edit-with-a-CSV-file 46\. FanDuel API \- Awesome MCP Servers, https\://mcpservers.org/servers/fanduelapi-com-docs 47\. GitHub \- dkori/odds-derived-ff-projections, https\://github.com/dkori/odds-derived-ff-projections 48\. Props Methodology \| GameDay Analytics — NFL, https\://nfl.gamedayanalytics.net/props/methodology 49\. nflreadpy \- nflverse, https\://nflreadpy.nflverse.com/ 50\. GitHub \- nflverse/nfl\_data\_py: Python code for working with NFL, https\://github.com/nflverse/nfl\_data\_py 51\. Load Functions \- nflreadpy, https\://nflreadpy.nflverse.com/api/load\_functions/ 52\. Load FTN Charting Data — load\_ftn\_charting \- nflreadr, https\://nflreadr.nflverse.com/reference/load\_ftn\_charting.html 53\. feature comparison with nfl\_data\_py \#6 \- nflverse/nflreadpy \- GitHub, https\://github.com/nflverse/nflreadpy/issues/6 54\. NFL tutorial \| sdv-py \- sportsdataverse-py, https\://py.sportsdataverse.org/docs/0.0.73/tutorials/nfl\_intro 55\. Fantasy Football Trends & Takeaways: Alvin Kamara, Calvin Ridley, https\://www\.fantasypros.com/2023/10/fantasy-football-trends-takeaways-alvin-kamara-calvin-ridley-tyler-higbee-week-5/ 56\. Jacksonville Jaguars Fantasy Football Preview 2023, https\://www\.sharpfootballanalysis.com/fantasy/jaguars-fantasy-football-preview-outlook-2023/ 57\. NFL & Fantasy Football Stats Glossary \| Roll Coverage, https\://rollcoverage.com/glossary 58\. The Most Important Advanced Metrics in Fantasy Football, https\://www\.fantasyowner.com/articles/advanced-metrics-fantasy-football/ 59\. Fantasy Football Rankings ROS Guide: 2026 Rest Of Season Trade, https\://hub.epilepsy-institute.org.uk/season-trade-values-amp-positional-r5ip.html 60\. Dynasty WR Thresholds That Matter (Fantasy Football), https\://www\.thefantasyfootballers.com/dynasty/dynasty-wr-thresholds-that-matter-fantasy-football/ 61\. The New Reality No.260: Key Mid-Season TE Observations, https\://www\.footballguys.com/article/2026-the-new-reality-no260-key-midseason-tight-end-observations 62\. What is Targets Per Route Run (TPRR)? \- Fantasy Life, https\://www\.fantasylife.com/articles/redraft/what-is-targets-per-route-run-tprr 63\. Coverage \- Team Defense \- FTN Stats iQ, https\://stats.ftnfantasy.com/stats/team-defense/coverage 64\. Man vs. Zone Matchups for WR/TEs in Week 3: \- Fantasy Life, https\://www\.fantasylife.com/articles/fantasy/man-zone-matchups-wr-tes-week-3-2026 65\. NFL Week 5 WR Matchups: Man vs Zone and Coverage Shells \| Statyx, https\://statyx.io/blog/nfl-week-5-wr-matchups-man-vs-zone-y472el 66\. Man vs. Zone Matchups for WR/TEs in Week 2: Dalton Kincaid, https\://www\.fantasylife.com/articles/fantasy/man-vs-zone-matchups-for-wr-tes-in-week-2 67\. NFL Offensive Line Rankings Week 5: Matchups to Exploit \| 4for4, https\://www\.4for4.com/2026/w5/nfl-offensive-line-rankings-week-5-matchups-exploit 68\. CFB Data and Resources \[2026 Update\] : r/CFBAnalysis \- Reddit, https\://www\.reddit.com/r/CFBAnalysis/comments/1w2u0au/cfb\_data\_and\_resources\_2026\_update/ 69\. CollegeFootballData API Review 2026: College Football Stats, https\://sportsapis.dev/apis/collegefootballdata 70\. Teams \- College Football Data API \| CFBD, https\://api.collegefootballdata.com/api/teams 71\. GitHub \- CFBD/CFBSharp: C\# client library for accessing the, https\://github.com/CFBD/CFBSharp 72\. 2026 NCAA College Football Depth Charts and Rosters \| Ourlads.com, https\://www\.ourlads.com/ncaa-football-depth-charts/ 73\. College Football DFS Strategy: How To Win CFB DFS \- Stokastic, https\://www\.stokastic.com/articles/dfs-strategy/college-football-dfs-strategy 74\. Using Advanced Stats for College Football Bets, https\://www\.sportsbettingdime.com/guides/how-to/advanced-college-football-stats/ 75\. Advanced Stats in College Football: What They Are, Where to Find, https\://www\.actionnetwork.com/ncaaf/how-to-bet-on-college-football-using-advanced-stats-to-handicap-games 76\. Best College Football Picks for CFB DFS in Conference ... \- PrizePicks, https\://www\.prizepicks.com/playbook-article/best-college-football-picks-cfb-dfs-conference-championship-week-friday-december-4 77\. Five Things to Help You Beat CFB DFS in 2026 \- Establish The Run, https\://establishtherun.com/five-things-to-help-you-beat-cfb-dfs/ 78\. College Football DFS Stacks: A Complete Strategy Guide \- Stokastic, https\://www\.stokastic.com/articles/dfs-strategy/college-football-dfs-stacks 79\. SEC Student-Athlete Availability Report \- Southeastern Conference, https\://www\.secsports.com/reports 80\. 2025-26 CFP Student-Athlete Availability Reporting, https\://collegefootballplayoff.com/sports/2025/11/12/reports 81\. Big Ten's New Availability Report Rule, Explained \- On3, https\://www\.on3.com/sites/gophers-nation/news/big-ten-availability-report-rule-change/ 82\. When will the Big Ten's first player availability reports for the 2026, https\://www\.quora.com/When-will-the-Big-Tens-first-player-availability-reports-for-the-2026-college-football-season-be-published 83\. Big Ten will release 4 player availability reports per week for games, https\://www\.sfgate.com/sports/article/big-ten-will-release-4-player-availability-22408202.php 84\. Student-Athlete Availability Reporting \- Big 12 Conference, https\://big12sports.com/sports/2025/8/21/availability-reporting.aspx 85\. Student-Athlete Availability Reporting \- Atlantic Coast Conference, https\://theacc.com/sports/2025/8/28/availability-reporting.aspx 86\. Student-Athlete Availability Reporting (Current), https\://theacc.com/sports/2025/8/28/availability-reporting-football.aspx 87\. ACC Commissioner Jim Phillips Announces Player Availability, https\://www\.si.com/college/georgiatech/football/acc-commissioner-jim-phillips-announces-player-availability-reports-will-be-required-in-acc-conference-games-01k0s6d6q12p 88\. Student-Athlete Availability Report \- American Conference, https\://theamerican.org/sports/2026/8/6/football\_player\_availability.aspx 89\. Bad Bets — Methodology, https\://badbets.io/methodology 90\. NFL Weather Betting: How Wind Really Moves The Total, https\://www\.oddsshopper.com/articles/betting-101/nfl-weather-betting 91\. How Wind Impacts NFL Games: A Weather Guide for Sports Betting, https\://www\.covers.com/nfl/how-wind-impacts-nfl-games 92\. The Effects Of Weather On Fantasy Football 2026, https\://www\.fantasylife.com/articles/fantasy/the-effects-of-weather-on-fantasy-football-2026 93\. How to Adjust NFL DFS Lineups for Weather and Game Conditions, https\://walterfootball.com/dfsweather.php 94\. Weather-Proof Your NFL DFS Lineups: Strategies for Rainy or, https\://www\.cappertek.com/blog.asp?b=weather-proof-your-nfl-dfs-lineups-strategies-for-rainy-or-windy-matchups 95\. NFL Week 15 Betting: Weather Impact Strategies for Success, https\://www\.parlaysavant.com/insights/mastering-nfl-betting-weather-impact-week-15-strategies 96\. NFL DFS Weather and Game Totals: How to Use Both. \- Ship It Nation, https\://shipitnation.com/articles/nfl-dfs-game-totals-weather/ 97\. The Definitive Guide to Stacking on FanDuel \- 4for4, https\://www\.4for4.com/2018/preseason/definitive-guide-stacking-fanduel 98\. Single-Game Daily Fantasy Football Perfect Lineup Analysis, https\://www\.fanduel.com/research/single-game-daily-fantasy-football-perfect-lineup-analysis 99\. NFL DFS Sims – Optimal %, Leverage & Boom/Bust, https\://fantasyteamadvice.com/nfl/dfs-sims 100\. How Monte Carlo Simulation Works for NFL DFS \| SimSlate, https\://simslate.com/methodology/ 101\. Monte Carlo Simulations with Correlated Variables in Python \- Medium, https\://medium.com/data-science/journey-to-monte-carlo-mc-simulations-with-correlated-variables-in-python-1aef84d5742d 102\. 3-Max vs. Single Entry vs. MME: Which DFS Format Should You Play?, https\://shipitnation.com/articles/dfs-formats-single-entry-mme/ 103\. DFS GPP & MME Strategy: Building Tournament Lineups, https\://www\.dfsarmy.com/dfs-gpp-mme-strategy 104\. Late Swap \- FanDuel, https\://www\.fanduel.com/late-swap 105\. NFL DFS Late Swap: How To Use Late Games To Win GPPs, https\://www\.stokastic.com/articles/nfl-dfs/nfl-dfs-late-swap 106\. Agent skills \| Google Antigravity Docs, https\://antigravity.google/docs/skills/ 107\. Hooks \| Google Antigravity Docs, https\://antigravity.google/docs/hooks/ 108\. The Google Antigravity harness control model, explained, https\://agenticcontrolplane.com/controls/antigravity 109\. A Developer's Guide to Agent Hooks in Antigravity CLI \- Medium, https\://medium.com/google-cloud/a-developers-guide-to-agent-hooks-in-antigravity-cli-4c1440febd11 110\. Projects \| Google Antigravity Docs, https\://antigravity.google/docs/projects/ 111\. Enterprise \| Google Antigravity Docs, https\://antigravity.google/docs/enterprise/ 112\. Settings \| Google Antigravity Docs, https\://antigravity.google/docs/settings/