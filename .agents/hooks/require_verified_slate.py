#!/usr/bin/env python3
"""Antigravity PreToolUse hook enforcing the FanDuel Tournament Verification Gate.

Always exits 0 and emits explicit JSON decision per Antigravity harness contract.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

GATED_SCRIPTS = (
    "contest_sim.py",
    "build_portfolio.py",
    "export_fanduel_csv.py",
    "late_swap.py",
    "nfl_pipeline.py",
    "cfb_pipeline.py",
    "ingest_nfl.py",
    "ingest_cfb.py",
    "perplexity_packets",
)

GATED_SUBAGENT_KEYWORDS = (
    "game-handicapper",
    "handicap",
    "contest_sim",
    "perplexity_packets",
)

DEV_TOOL_PREFIXES = (
    "pytest",
    "ruff",
    "mypy",
    "git ",
    "uv run pytest",
    "uv run ruff",
    "uv run mypy",
    "python -m pytest",
    "python -m ruff",
    "python -m mypy",
)

REQUIRED_LOCK_KEYS = (
    "slate_id",
    "sport",
    "format",
    "games",
    "roster_slots",
    "salary_cap",
)


def emit(decision: str, reason: str = "") -> None:
    payload: dict[str, str] = {"decision": decision}
    if reason:
        payload["reason"] = reason
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.exit(0)


def _command_requires_lock(command_line: str) -> bool:
    cmd = command_line.strip().lower()
    if not cmd:
        return False

    # Always allow pure CSV pre-flight parsing (used by /verify-fanduel-slate)
    # unless chained with a gated script.
    segments = [seg.strip() for seg in re.split(r"[;&|]+", cmd) if seg.strip()]
    for seg in segments:
        if any(script in seg for script in GATED_SCRIPTS):
            return True

    # Pure dev/lint/test commands with no gated script chained are allowed.
    if all(seg.startswith(DEV_TOOL_PREFIXES) for seg in segments):
        return False

    return False


def _subagent_requires_lock(args: dict[str, object]) -> bool:
    fields = (
        str(args.get("TypeName", "")),
        str(args.get("Role", "")),
        str(args.get("Prompt", "")),
    )
    combined = " ".join(fields).lower()
    return any(kw in combined for kw in GATED_SUBAGENT_KEYWORDS)


def _resolve_root(event: dict[str, object]) -> Path:
    workspaces = event.get("workspacePaths")
    if isinstance(workspaces, list) and workspaces:
        first = str(workspaces[0]).strip()
        if first:
            return Path(first)
    cwd = event.get("cwd")
    if isinstance(cwd, str) and cwd.strip():
        return Path(cwd.strip())
    return Path(__file__).resolve().parents[2]


def main() -> None:
    try:
        raw = sys.stdin.read()
        event: dict[str, object] = json.loads(raw) if raw.strip() else {}
    except Exception as exc:
        emit("deny", f"[SlateGate] Failed to parse hook payload: {exc}")
        return

    tool_call_obj = event.get("toolCall")
    tool_call: dict[str, object] = tool_call_obj if isinstance(tool_call_obj, dict) else {}
    tool_name = str(tool_call.get("name", ""))
    args_obj = tool_call.get("args")
    args: dict[str, object] = args_obj if isinstance(args_obj, dict) else {}

    if tool_name == "run_command":
        requires_lock = _command_requires_lock(str(args.get("CommandLine", "")))
    elif tool_name == "invoke_subagent":
        requires_lock = _subagent_requires_lock(args)
    else:
        serialized = json.dumps(args).lower()
        requires_lock = any(kw in serialized for kw in GATED_SCRIPTS)

    if not requires_lock:
        emit("allow")
        return

    root = _resolve_root(event)
    lock_file = root / "state" / "slate_lock_verified.json"

    if not lock_file.exists():
        emit(
            "deny",
            "[SlateGate] BLOCKED: state/slate_lock_verified.json is missing. "
            "Ask the user which FanDuel tournament they joined, verify games/lineup/scoring, "
            "obtain explicit confirmation, and run /verify-fanduel-slate first.",
        )
        return

    try:
        lock_data = json.loads(lock_file.read_text(encoding="utf-8"))
    except Exception as exc:
        emit("deny", f"[SlateGate] BLOCKED: Corrupt lock file ({exc}). Re-run /verify-fanduel-slate.")
        return

    if not isinstance(lock_data, dict):
        emit("deny", "[SlateGate] BLOCKED: Slate lock JSON must be an object.")
        return

    missing = [k for k in REQUIRED_LOCK_KEYS if not lock_data.get(k)]
    if lock_data.get("verified_by_user") is not True or missing:
        emit(
            "deny",
            f"[SlateGate] BLOCKED: Slate lock incomplete "
            f"(verified_by_user={lock_data.get('verified_by_user')}, missing={missing}). "
            f"Confirm tournament details with the user before running {tool_name}.",
        )
        return

    emit("allow")


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    main()
