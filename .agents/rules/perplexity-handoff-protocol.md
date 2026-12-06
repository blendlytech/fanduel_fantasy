---
trigger: model_decision
description: Load when generating Perplexity Pro standalone research prompts or ingesting and auditing exported Perplexity Markdown files from data/perplexity_drops/.
---

# Standalone Perplexity Pro Air-Gap & Verification Protocol

## Strict Isolation

- Orchestrator, `/swarm`, and automated scripts MUST NEVER invoke Perplexity Pro directly.
- When live qualitative intelligence is needed (beat-writer practice reports, snap-count coaching quotes, CFB depth-chart shifts, late weather/field notes, industry DFS ownership consensus), write self-contained, copy-paste Markdown prompts into `slates/<slate_id>/perplexity_packets/`.

## Prompt Packet Engineering Standards

Every generated Perplexity Pro Deep Research prompt MUST include:

1. Exact matchup, game date, and strict recency cutoff (e.g., `"Only use sources published in the last 7 days; exclude prior-season articles"`).
2. Source priority hierarchy (official team/conference availability portals and credentialed beat reporters first; secondary blogs demoted).
3. Explicit output schema (concise Markdown table + bulleted findings with clickable inline source URLs on every factual claim).
4. Mandatory uncertainty rule: `"If no verified primary source confirms a claim, write [VERIFY] instead of guessing."`

## Ingestion & Adversarial Audit Flow

1. User drops exported `.md` files into `data/perplexity_drops/<slate_id>/`.
2. **Claude Sonnet 5.5** (`medium` effort) parses files into `slates/<slate_id>/intel/perplexity_parsed.json`, retaining every inline URL.
3. **Claude Opus 5.5** (`medium`/`high` effort) audits high-impact claims (starters ruled out, snap limits, shadow CB assignments, wind gusts, chalk ownership spikes) against official APIs and primary sources to catch errors hidden inside valid URLs. Unconfirmed rumors cannot override confirmed official depth charts or inactive lists.
