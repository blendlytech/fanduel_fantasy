"""Air-gapped Perplexity Pro prompt packet generator and exported Markdown drop parser."""

from __future__ import annotations

import re
from pathlib import Path

from src.models import PerplexityClaim, PerplexityParsedBrief, SlatedGame, SlateLockVerified

_URL_RE = re.compile(r"https?://[^\s\)\]>]+")


def generate_perplexity_packet(
    slate_lock: SlateLockVerified,
    games: list[SlatedGame],
    recency_days: int = 7,
) -> str:
    """Build a standalone copy-paste Perplexity Pro Deep Research prompt packet."""
    matchup_lines = "\n".join(
        f"- **{g.away} @ {g.home}** ({g.kickoff_et}, {g.venue}, roof: {g.roof_type})" for g in games
    )
    return f"""# Perplexity Pro Standalone Deep Research Packet — {slate_lock.slate_id}

**Sport / Format**: {slate_lock.sport} ({slate_lock.format})
**Tournament**: {slate_lock.tournament_name}

## Target Matchups
{matchup_lines}

## Mandatory Research Constraints
1. **Strict Recency Cutoff**: Only use sources published in the last {recency_days} days;
   exclude prior-season articles.
2. **Source Priority Hierarchy**: Official team/conference availability portals and
   credentialed beat reporters first; demote secondary aggregator blogs.
3. **Required Coverage**: Practice participation/injury designations, snap-count & role
   quotes from coordinators, depth-chart shifts, stadium roof/wind notes, and DFS
   field ownership consensus.
4. **Mandatory Uncertainty Rule**: If no verified primary source confirms a claim,
   write `[VERIFY]` instead of guessing.

## Required Output Schema
Return:
1. A concise Markdown table: `| Player / Team | Category | Verified Update | Source URL |`
2. Bulleted tactical findings with clickable inline source URLs on every factual claim.
"""


def write_perplexity_packets(
    slate_lock: SlateLockVerified,
    output_dir: Path | str,
    cluster_size: int = 4,
) -> list[Path]:
    """Write grouped game packets plus one slate-wide ownership consensus packet."""
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    games = slate_lock.games
    for idx in range(0, len(games), max(1, cluster_size)):
        chunk = games[idx : idx + max(1, cluster_size)]
        packet_path = target_dir / f"packet_cluster_{idx // max(1, cluster_size) + 1}.md"
        packet_path.write_text(generate_perplexity_packet(slate_lock, chunk), encoding="utf-8")
        written.append(packet_path)

    consensus_path = target_dir / "packet_ownership_consensus.md"
    consensus_text = f"""# Perplexity Pro Ownership & Chalk Consensus Packet — {slate_lock.slate_id}

**Sport / Format**: {slate_lock.sport} ({slate_lock.format})

## Research Mandate
1. **Strict Recency Cutoff**: Only use sources published in the last 72 hours.
2. **Focus**: Identify top projected FanDuel chalk plays, steam/late-week value pivots,
   and sharp GPP fades.
3. **Mandatory Uncertainty Rule**: Tag any unconfirmed projection or injury rumor `[VERIFY]`.
4. **Output Schema**: Markdown table
   `| Player | Position | Consensus Ownership Band | Leverage Note | Source URL |`.
"""
    consensus_path.write_text(consensus_text, encoding="utf-8")
    written.append(consensus_path)
    return written


def parse_perplexity_markdown(
    slate_id: str,
    markdown_path: Path | str,
) -> PerplexityParsedBrief:
    """Parse a human-exported Perplexity Pro Markdown drop into structured JSON-ready schema."""
    path = Path(markdown_path)
    text = path.read_text(encoding="utf-8")
    claims: list[PerplexityClaim] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if (
            line.startswith("|")
            and not line.startswith("|---")
            and not line.lower().startswith("| player")
        ):
            parts = [p.strip() for p in line.strip("|").split("|")]
            if len(parts) >= 3:
                urls = _URL_RE.findall(line)
                source_url = urls[0] if urls else None
                needs_verify = "[VERIFY]" in line or source_url is None
                claims.append(
                    PerplexityClaim(
                        player_or_team=parts[0],
                        category=parts[1],
                        summary=parts[2],
                        source_url=source_url,
                        needs_verify=needs_verify,
                    )
                )
        elif line.startswith(("- ", "* ")):
            content = line[2:].strip()
            urls = _URL_RE.findall(content)
            source_url = urls[0] if urls else None
            needs_verify = "[VERIFY]" in content or source_url is None
            subject = content.split(":", 1)[0].strip("* ") if ":" in content else "General"
            claims.append(
                PerplexityClaim(
                    player_or_team=subject,
                    category="BulletFinding",
                    summary=content,
                    source_url=source_url,
                    needs_verify=needs_verify,
                )
            )

    return PerplexityParsedBrief(
        slate_id=slate_id,
        source_file=path.name,
        claims=claims,
    )
