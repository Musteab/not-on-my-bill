#!/usr/bin/env python3
"""the bouncer.

reads a PreToolUse payload on stdin, looks at the bash command inside it, and
says no if it matches something expensive or unrecoverable.

python3 and nothing else. no npm install, no jq, no runtime you have to explain
to your teammate. if this script needed dependencies to stop you spending money
it would be a slightly ironic script.

exit code is always 0. a guard that crashes and takes your session with it is a
worse guard than no guard, so anything unexpected fails open and stays quiet.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_RULES = HERE.parent / "rules" / "rules.json"

# where a user drops their own rules to override or extend ours
USER_RULES = Path.home() / ".config" / "not-on-my-bill" / "rules.json"


def load_rules() -> list[dict]:
    """ours first, then the user's on top. later ids win, so overriding a rule
    is just redeclaring it with the same id."""
    rules: dict[str, dict] = {}

    for path in (Path(os.environ.get("NOMB_RULES", DEFAULT_RULES)), USER_RULES):
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for rule in data.get("rules", []):
            if rule.get("id") and rule.get("pattern"):
                rules[rule["id"]] = rule

    return list(rules.values())


def disabled_ids() -> set[str]:
    """NOMB_ALLOW=ci-trigger,force-push turns specific rules off.

    an escape hatch that is obvious and greppable beats one that is clever. if
    you have to disable a rule to get work done, that should be visible in your
    shell history rather than hidden in a config file nobody reads.
    """
    raw = os.environ.get("NOMB_ALLOW", "")
    return {part.strip() for part in raw.split(",") if part.strip()}


def first_match(command: str, rules: list[dict]) -> dict | None:
    skip = disabled_ids()
    for rule in rules:
        if rule["id"] in skip:
            continue
        try:
            if re.search(rule["pattern"], command):
                return rule
        except re.error:
            # a broken pattern in somebody's custom rules file should not take
            # down every other rule with it
            continue
    return None


def verdict_message(rule: dict) -> str:
    lines = [
        f"not-on-my-bill blocked this: {rule['id']}",
        "",
        rule.get("why", "no reason given, which is itself a bug"),
    ]
    if rule.get("story"):
        lines += ["", f"why this rule exists: {rule['story']}"]
    lines += [
        "",
        f"if you actually meant it: NOMB_ALLOW={rule['id']} <your command>",
    ]
    return "\n".join(lines)


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0  # not our payload, not our problem

    if payload.get("tool_name") != "Bash":
        return 0

    command = (payload.get("tool_input") or {}).get("command")
    if not isinstance(command, str) or not command.strip():
        return 0

    rule = first_match(command, load_rules())
    if rule is None:
        return 0

    decision = "deny" if rule.get("verdict", "deny") == "deny" else "ask"

    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decision,
                    "permissionDecisionReason": verdict_message(rule),
                }
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
