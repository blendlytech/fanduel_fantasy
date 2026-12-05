# **FanDuel CFB & NFL Tournament Research Powerhouse**

## **Mission**

Build and operate a quantitative, multi-model research and Monte Carlo simulation platform engineered to win FanDuel CFB and NFL GPP tournaments (Classic and Single-Game MVP). Every game on an entered slate is researched across Vegas markets, micro-analytics, injuries/availability reports, coverage/scheme matchups, weather, and ownership game theory to identify both highest-ceiling core plays and tournament-winning contrarian leverage.

## **Non-Negotiable Operational Invariants**

> 1. **Mandatory Pre-Flight Tournament Gate (STOP-BEFORE-RESEARCH)**  
   * Before initiating ANY game handicapping, data fetching, Perplexity prompt generation, or lineup simulation, you MUST ask the user which specific FanDuel tournament they have joined.  
   * You MUST explicitly verify and receive user confirmation on: a. Sport (NFL or CFB) and Format (Classic or Single-Game MVP). b. Contest profile (field size, entry cap: Single-Entry / 3-Max / 20-Max / 150-Max, payout top-heaviness, Late Swap enabled or locked). c. Exact games slated (away @ home, kickoff times, dome/outdoor status). d. Exact lineup slots, salary cap (default \$60,000), per-team caps, and scoring rules (confirming 0.5 PPR, \-2 fumble lost, \+3 yardage bonuses, and 1.5x MVP salary/points). e. Optional/preferred FanDuel CSV Edit template path for authoritative Player IDs and salaries.  
   * Only after user confirmation may you write state/slate\_lock\_verified.json and unlock research.  
> 2. **Perplexity Pro Air-Gap Boundary**  
   * Antigravity Orchestrator, /swarm, /run-workflow, subagents, and Python scripts MUST NEVER attempt to call Perplexity Pro, invoke Perplexity MCP servers, or automate Perplexity logins.  
   * Perplexity Pro is strictly a **standalone, human-executed research tool**.  
   * Agents generate structured prompt packets in slates/\<slate\_id\>/perplexity\_packets/. The user executes them standalone in Perplexity Pro, exports Markdown reports to data/perplexity\_drops/\<slate\_id\>/, and notifies the agent for ingestion and citation auditing.  
> 3. **FanDuel CSV & Data Integrity**  
   * Never fabricate stats, injuries, Vegas lines, ownership projections, or URLs. Mark unverified claims \[VERIFY\] and list blocked actions explicitly.  
   * Treat FanDuel Player IDs strictly as UTF-8 strings. Warn users never to open/re-save FanDuel CSVs in Microsoft Excel.  
   * For NFL data, use nflreadpy (Polars) — never deprecated nfl\_data\_py.  
   * For CFB data, use cfbd plus official 2026 conference availability reports (SEC, Big Ten, Big 12, ACC, CFP, American).

## **Repository Layout**

> * state/slate\_lock\_verified.json — Active verified slate lock (required by PreToolUse hook).  
> * src/ingest/ — FanDuel CSV parser, nflreadpy, cfbd, Odds/Prop de-vigger, Open-Meteo stadium weather.  
> * src/handicap/ — Game-level feature builders (WOPR/YPRR/TPRR, coverage splits, SP+/FEI, blowout & weather models).  
> * src/sim/ — Shifted lognormal marginals, PSD Gaussian copula, un-normalized field generator, duplication multiplicity ROI simulator.  
> * src/optimize/ — Contest-scaled lineup builder, FanDuel CSV exporter, and Late Swap engine.  
> * slates/\<slate\_id\>/ — Per-game JSON/MD dossiers, Perplexity prompt packets, audit reports, and export CSVs.  
> * data/perplexity\_drops/\<slate\_id\>/ — Human-dropped Perplexity Pro Markdown exports.  
> * tests/ — Deterministic pytest suite enforcing FanDuel rules and all 5 Monte Carlo invariants.

## **Verification Commands**

> * pytest tests/test\_fanduel\_rules.py — Validate roster slots, team limits, salary caps, and CSV ID preservation.  
> * pytest tests/test\_sim\_invariants.py — Enforce Conservation (-rake), Leverage, Ownership Fidelity, Marginal Integrity, and Seed Reproducibility.  
> * ruff check src tests && mypy src — Static lint and type safety.

#### **2\. GEMINI.md (Root — Google Antigravity & Gemini-Specific Rules)**

# **Antigravity & Gemini 4 Orchestration Directives**

## **Model Roster & Explicit Task Routing**

Gemini 4 Carbon serves as Chief Architect and Slate Commander. Coordinate across all available models using these routing assignments:

> * **Gemini 4 Carbon (Standalone / High Thinking)**:  
  * Lead architectural design, ambiguous strategy resolution, multi-file system debugging, Monte Carlo mathematical formulation, and cross-game correlation synthesis.  
  * Surface discrepancies to the user before proceeding; never guess missing contest parameters.  
> * **Carbon Orchestrator (Planner: Gemini 4 Carbon \| Executor: Gemini 4 Hydrogen or Claude Sonnet 5.5)**:  
  * Complex feature builds spanning data ingestion, simulation math, and optimizer constraints.  
  * Keep unit tests fast and deterministic to minimize costly executor-to-planner hand-backs.  
> * **Neon Orchestrator (Planner: Gemini 4 Neon \| Executor: Gemini 4 Hydrogen or Claude Sonnet 5.5)**:  
  * Default mode for daily slate prep, ETL updates, CSV validation, feature scripts, and dashboard generation.  
  * Note: Gemini 4 Neon is a Planner only (not an Executor option in Orchestrator).  
> * **Gemini 4 Neon (Standalone / /swarm Coordinator)**:  
  * Quantitative spreadsheet/matrix modeling, Python ETL engineering, parallel /swarm coordination (one isolated worker per game \+ 1 @verifier per 2-4 workers), and generating Perplexity Pro Deep Research prompt packets.  
> * **Claude Opus 5.5 (Switch via /model claude-opus-5-5 or Paid Pro/Ultra Orchestrator Planner)**:  
  * Mandatory adversarial auditor before finalizing any slate. Audits Perplexity drop-zone citations, challenges fragile chalk, verifies Carbon/Neon outputs against reward-hacking shortcuts, and writes the final concise GPP Playbook & Late Swap Decision Tree.  
> * **Claude Sonnet 5.5 (Switch via /model claude-sonnet-5-5 or Orchestrator Executor at low/medium effort)**:  
  * High-volume structured extraction from data/perplexity\_drops/ Markdown briefs, conference availability report parsing, and pre-lock news diffs. Never push Sonnet 5.5 to max effort for routine parsing.

## **Antigravity Multi-Agent Escalation Rules**

> * Single-game update or quick script edit \-\> **Neon Orchestrator** (use /plan when reviewing schema changes).  
> * Full multi-game slate handicapping \-\> **/swarm** with isolated per-game workers writing compact JSON/MD artifacts to slates/\<slate\_id\>/games/.  
> * Copula PSD failures, optimizer infeasibility, or subtle simulation bugs \-\> **/boost**.  
> * Repeatable multi-phase slate pipelines \-\> **/run-workflow** (present generated Python workflow script for user approval).  
> * Initial multi-milestone repository build \-\> **/teamwork**.

## **Context Budget & Platform Guardrails**

> * Respect Antigravity's **512K-token session ceiling**. Never load full-season play-by-play CSVs or raw multi-game transcripts into the coordinator context; summarize into disk artifacts and reference via @slates/\<slate\_id\>/....  
> * Keep all .agents/rules/\*.md flat (no nested subdirectories) with valid snake\_case YAML trigger keys. Author all reusable procedures as Open Agent Skills in .agents/skills/\<name\>/SKILL.md (never retired .agents/workflows/).  
> * **ToS Compliance**: Only invoke Antigravity via the official unmodified app, CLI (agy), or ACP. Never route OAuth tokens through third-party proxies. Any headless agy \-p automation MUST pass an absolute \--add-dir path.

#### **3\. CLAUDE.md (Root — Claude Opus 5.5 & Sonnet 5.5 Specific Layer)**

@AGENTS.md

## **Claude-Specific Operational Directives**

### **Role Calibration (Opus 5.5 vs. Sonnet 5.5)**

> * **When running as Claude Opus 5.5 (Adversarial Auditor & GPP Strategist)**:  
  * Default to medium effort; escalate to high only for multi-game correlation audits, simulation validation reviews, or final contrarian leverage construction.  
  * Perform an explicit **Anti-Fabrication & Shortcut Audit** on all upstream artifacts from Gemini 4 Carbon, Gemini 4 Neon, and Perplexity Pro: verify that every claimed injury status, Vegas total, wind forecast, and ownership figure traces to a verified local API file or an opened primary URL. Flag unsupported or misread citations \[AUDIT-FAIL\].  
  * Lead every strategic brief and lineup dossier with the single most decisive conclusion up front (key stacks, fragile chalk fades, highest-leverage pivots), followed by supporting evidence.  
> * **When running as Claude Sonnet 5.5 (High-Volume Extractor & Executor)**:  
  * Run at low or medium effort (never max, to prevent token inflation and out-of-scope edits).  
  * Cross-check extracted figures against source Markdown/HTML tables before emitting JSON.  
  * API constraint: never pass temperature, top\_p, or top\_k parameters to Claude Sonnet 5.5 endpoints (returns HTTP 400).

### **Prompt Caching & Verification Discipline**

> * Preserve static prefixes (system directives, schema definitions, FanDuel rule tables) at the top of prompts and place changing per-game or late-news payloads at the end to maximize 90%+ prompt-cache hit rates.  
> * Before approving any lineup portfolio, confirm pytest tests/test\_fanduel\_rules.py tests/test\_sim\_invariants.py exits green with zero skipped invariants.

#### **4\. Modular .agents/rules/ Files (Flat Directory, Valid YAML Triggers)**

##### **.agents/rules/fanduel-tournament-gate.md**

## **trigger: always\_on description: Enforces the mandatory pre-research FanDuel tournament, slate, and lineup verification stop-gate on every new slate session.**

# **Mandatory FanDuel Pre-Flight Tournament Gate**

> 1. Whenever the user requests CFB or NFL DFS research, projections, Perplexity prompts, or lineups, FIRST inspect state/slate\_lock\_verified.json.  
> 2. If state/slate\_lock\_verified.json does not exist, is expired, or does not match the tournament the user is discussing, **STOP IMMEDIATELY**. Do not fetch data, spawn /swarm workers, or generate player picks.  
> 3. Ask the user concisely for:  
   * Exact FanDuel tournament name and sport (NFL or CFB).  
   * Contest type (Classic or Single-Game MVP), entry cap (Single-Entry, 3-Max, 20-Max, 150-Max), approximate field size, and whether Late Swap is active.  
   * Either the downloaded FanDuel CSV Edit file path OR the list of slated games so you can verify matchups, kickoff windows, salary cap, roster slots, and scoring rules (including \+3 yardage bonuses and 1.5x MVP multiplier).  
> 4. Present a concise **Pre-Flight Verification Table** (Games Slated \| Kickoff ET \| Venue/Roof \| Roster Slots \| Salary Cap \| Scoring Rules \| Entry Structure) and require explicit user confirmation ("Confirmed" / "Proceed").  
> 5. Upon confirmation, invoke /verify-fanduel-slate to write state/slate\_lock\_verified.json (verified\_by\_user: true) before starting Phase 1 research.

##### **.agents/rules/nfl-handicapping-doctrine.md**

## **trigger: model\_decision description: Load when handicapping NFL games, building nflreadpy feature pipelines, evaluating coverage matchups, weather thresholds, or NFL FanDuel stacking rules.**

# **NFL FanDuel Handicapping Doctrine**

## **Data Stack**

> * Use nflreadpy (Polars) for load\_pbp, load\_player\_stats, load\_snap\_counts, load\_nextgen\_stats, load\_ftn\_charting, load\_ff\_opportunity, load\_schedules, and load\_depth\_charts. Never import deprecated nfl\_data\_py.  
> * Cross-check weekly injuries against official NFL.com feeds and standalone Perplexity Pro beat-writer drops (do not rely solely on nflreadpy.load\_injuries()).  
> * Pull betting totals, spreads, and alternate player props via Odds/FanDuel APIs; de-vig alternate lines to build empirical distributions.  
> * Pull hourly kickoff weather via Open-Meteo only after verifying stadium roof status (dome vs. retractable vs. outdoor).

## **Required Per-Game Metrics & Thresholds**

> * **Game Environment**: Implied team total (prioritize top-3 totals), spread, situation-neutral pace, and PROE.  
> * **WR/TE Opportunity**: WOPR \= 1.5 \* target\_share \+ 0.7 \* air\_yards\_share, Route Participation %, TPRR, YPRR, red-zone target share.  
  * Elite WR benchmarks: Target Share \>= 25%, YPRR \>= 2.00, TPRR \>= 24%.  
  * Top-3 TE benchmarks: 33 RPG, 2.07 YPRR, 24% TPRR; Top-10 TE: 30 RPG, 1.68 YPRR, 21% TPRR.  
> * **Coverage Splits**: Match opposing Man/Zone and Single-High (Cover 1/3) vs. Two-High (Cover 2/4) rates against player split YPRR/TPRR and opponent yards-per-target allowed by shell.  
> * **Trenches & RB Volume**: OL PBWR, Pressure Rate Allowed, Adjusted Line Yards, YBC, goal-line/inside-the-5 carries, and 21+ carry threshold (56.8% chance of 100-yard bonus).  
> * **Weather Tiers**: \<10 mph negligible; 10-15 mph slight (-5% pts); 15-20 mph significant aerial/kicking downgrade; 20-25+ mph severe (-15% pts, \-19% pass yds, \-17.9% QB YPA, upgrade RBs/DEF). Never double-count weather already priced into Vegas totals; flag calm-wind rain/snow overreactions as contrarian spots.

## **FanDuel NFL Construction Invariants**

> * **Classic (9 slots, \$60K, max 4/team, min 3 teams)**: 0.5 PPR \+ \-2 fumble penalty elevates workhorse RBs (RB at FLEX \>50% of FD winners). Prioritize QB+WR1 and QB+TE1 stacks; when QB hits 300+ pass yds, expect 72.2% chance of a 100-yd teammate. Leave \~$300-$800 salary flexibly; target low-owned top-5 projected DEF (\~\$4,100 median).  
> * **Single-Game (6 slots: 1.5x MVP \+ 5 FLEX, \$60K, min 1/team)**: WRs (32.8%) and bellcow RBs (27.3%) overtake QBs (24.1%) under 1.5x salary pricing. Exclude Kickers from MVP. Enforce max 2 combined K/DEF, max 1 additional WR/TE with MVP WR, max 3 opposing players with DEF, and optimize for low Product Ownership (prod(own\_i)).

##### **.agents/rules/cfb-handicapping-doctrine.md**

## **trigger: model\_decision description: Load when handicapping College Football (CFB) games, querying cfbd APIs, checking mandatory conference availability reports, evaluating blowout risk, or setting FanDuel S-FLEX rules.**

# **CFB FanDuel Handicapping Doctrine**

## **Data Stack & 2026 Availability Reporting**

> * Query cfbd Python API for SP+, PPA/EPA, team/player usage, play-by-play, rosters, and betting lines. Cross-check depth charts via Ourlads and standalone Perplexity Pro beat-writer drops.  
> * Track mandatory 2026 conference player availability reports on exact release windows:  
  * **SEC & CFP**: 3 days pre-game, daily updates, final **90 minutes pre-kick**.  
  * **Big Ten (2026 4x/week rule)**: Wed, Thu, Fri at 8:00 PM ET, final **2 hours pre-kick**.  
  * **ACC, Big 12, American**: Midweek updates \+ game-day Available / Game-Time Decision / Out (plus Out 1st Half targeting).

## **Required Per-Game Factors**

> * **Five Factors & Tempo**: SP+ / FEI (F+) Success Rate, IsoPPP explosiveness, Field Position, Finishing Drives, Turnovers, net adjusted EPA/play, and plays/game tempo on both sides.  
> * **Blowout Risk (\#1 CFB Lever)**: Flag spreads \>= 21 points. Penalize 4th-quarter snap volume for starting favorites; identify cheap backup RBs poised for garbage-time carries. Prioritize two-sided high-total (60+) fast-tempo shootouts.  
> * **Rotations & Sacks**: Prioritize proven touch concentration over recruiting stars (60-70 dressed rosters rotate 6-7 RBs / 10+ WRs). Subtract expected sack yardage from pocket-passer QB rushing projections (NCAA counts sacks as negative rushing yards, costing immobile QBs \~3-4 FDP/game).

## **FanDuel CFB Construction Invariants**

> * **Classic (7 slots: QB, 2 RB, 3 WR, S-FLEX; no TE/DEF)**: Default **S-FLEX to QB2** on slates \>3 games (dual-threat QBs hold premier ceiling); non-QB S-FLEX viable on \<=3-game slates.  
> * **Stacking**: Pocket passers MUST be stacked with 1-2 WRs; mobile QBs on WR-rotating teams may run naked. Enforce **max 2 WRs per team** (0% triple-stack win rate). Use game stacks selectively in underpriced shootouts.  
> * **Ownership**: Include \>=2 players \<20% owned and \>=1 player \<10% owned (ideally 1 player \<5% owned in large-field GPPs); never blindly fade elite volume chalk.

##### **.agents/rules/gpp-game-theory-sim.md**

## **trigger: model\_decision description: Load when designing or running Monte Carlo DFS contest simulations, calculating GPP leverage, scaling builds by contest size, or executing FanDuel Late Swap.**

# **GPP Game Theory, Monte Carlo Simulation & Late Swap Doctrine**

## **Simulation Mathematics (src/sim/)**

> 1. **Marginals**: Fit right-skewed shifted lognormal distributions matching player mean, volatility, and prop-derived ceiling; cap tails at realistic football maxima.  
> 2. **Thresholds**: Calibrate position-specific boom/bust thresholds dynamically from the slate (reject naive 5x fixed multipliers).  
> 3. **Correlations**: Apply a verified positive semi-definite (PSD) Gaussian copula (Cholesky) encoding same-team QB-WR1/TE1/WR2/RB, opposing bring-back, and negative DEF-vs-offense correlations, mapping draws back to skewed marginals.  
> 4. **Opponent Field**: Never normalize ownership to 100%. Fill scarce positions (DEF, TE) first. Enforce hard exposure tolerance bands (min(2 pp, 15% relative), keeping \<1% strictly \<1%).  
> 5. **Prize Sharing**: Apply expected duplication multiplicity m \>= 1.0 (derived from joint/product ownership) to split rank-band payouts realistically.

## **Mandatory Pre-Export Validation Invariants**

Every sim run MUST pass all 5 assertions in tests/test\_sim\_invariants.py:

> 1. Conservation: Entry-weighted mean simulated ROI across field \== \-contest\_rake.  
> 2. Leverage: Negative correlation between ownership and simulated ROI within each projected-score decile.  
> 3. Ownership Fidelity: Every player's simulated field exposure sits within tolerance band.  
> 4. Marginal Integrity: Simulated moments match fitted inputs and respect position maxima.  
> 5. Reproducibility: Pinned seed produces bit-identical output.

## **Contest-Size Scaling & Late Swap**

> * **Single-Entry**: High conviction core \+ 1-2 leverage pivots; avoid spray diversification.  
> * **3-Max**: 3 distinct game-script theses around a tight player pool.  
> * **20-Max / 150-Max MME**: Hard pre-build max exposure caps, unique-player rules, positive Leverage (Optimal % \- Projected Ownership %), and simulated ROI ranking.  
> * **Late Swap (Unlocked Padlock Contests)**: Zero out variance on finished games; react strictly to confirmed official 4:05/4:25 PM ET or late CFB inactive/availability reports; pivot toward ceiling when trailing top-1% pace and toward floor protection when leading.

##### **.agents/rules/perplexity-handoff-protocol.md**

## **trigger: model\_decision description: Load when generating Perplexity Pro standalone research prompts or ingesting and auditing exported Perplexity Markdown files from data/perplexity\_drops/.**

# **Standalone Perplexity Pro Air-Gap & Verification Protocol**

## **Strict Isolation**

> * Orchestrator, /swarm, and automated scripts MUST NEVER invoke Perplexity Pro directly.  
> * When live qualitative intelligence is needed (beat-writer practice reports, snap-count coaching quotes, CFB depth-chart shifts, late weather/field notes, industry DFS ownership consensus), write self-contained, copy-paste Markdown prompts into slates/\<slate\_id\>/perplexity\_packets/.

