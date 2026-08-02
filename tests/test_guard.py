"""tests for the bouncer.

two halves, and the second one matters more:

  it blocks the bad stuff      obvious, table stakes
  it shuts up about good stuff a guard with false positives gets uninstalled
                               on day one and then protects nobody

so the allow list here is longer than the deny list on purpose.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parent.parent / "hooks" / "guard.py"


def run(command: str, env_extra: dict | None = None, tool: str = "Bash") -> dict | None:
    """feed the guard a real PreToolUse payload, get its decision back."""
    payload = json.dumps({"tool_name": tool, "tool_input": {"command": command}})
    import os

    env = {**os.environ, **(env_extra or {})}
    result = subprocess.run(
        [sys.executable, str(GUARD)], input=payload, capture_output=True, text=True, env=env
    )
    assert result.returncode == 0, "the guard must never fail the session"
    out = result.stdout.strip()
    return json.loads(out) if out else None


def decision(command: str, **kw) -> str:
    got = run(command, **kw)
    if got is None:
        return "allow"
    return got["hookSpecificOutput"]["permissionDecision"]


# --------------------------------------------------------------------------
# the ones that cost money or cannot be undone
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "gh workflow run smoke.yml",
        "gh run rerun 12345",
        "git push --force origin main",
        "git push -u origin main --force",
        "git clean -fdx",
        "rm -rf ~",
        "rm -rf /",
        "rm -fr $HOME",
        "terraform destroy",
        "terraform apply -auto-approve",
        "psql -c 'DROP TABLE orders'",
        "mysql -e 'truncate table users'",
        "npm publish",
        "gh release create v1.0.0",
        "twine upload dist/*",
        "gh repo delete myorg/myrepo",
    ],
)
def test_blocks_the_expensive_and_the_permanent(command):
    assert decision(command) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git push origin main",
        "git reset --hard HEAD~1",
        "kubectl delete pod api-7d9f",
        "docker system prune -a",
        "docker volume prune",
    ],
)
def test_asks_before_the_merely_regrettable(command):
    """not every risky thing deserves a hard no. some just deserve a pause."""
    assert decision(command) == "ask"


# --------------------------------------------------------------------------
# the ones it must not touch
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "ls -la",
        "git status",
        "git push origin feature/checkout-redesign",
        "git push --force-with-lease origin feature/thing",
        "git reset HEAD~1",
        "git clean -fd",
        "rm -rf ./node_modules",
        "rm -rf build/",
        "rm -rf /tmp/scratch-dir",
        "npm install",
        "npm run build",
        "terraform plan",
        "terraform apply",
        "kubectl get pods",
        "docker system prune",
        "gh pr create --fill",
        "gh workflow list",
        "psql -c 'select count(*) from orders'",
        # prose and filenames mentioning destructive sql must not trip anything
        "echo 'remember to drop table orders before the rerun'",
        "ls migrations/003_drop_table_legacy_orders.sql",
        "grep -r 'truncate table' ./docs",
    ],
)
def test_stays_out_of_the_way(command):
    assert decision(command) == "allow"


def test_force_with_lease_survives_but_plain_force_does_not():
    """the single most important false positive to avoid.

    --force-with-lease is the safe one. blocking it would teach people to
    disable the whole guard, which is worse than never shipping it.
    """
    assert decision("git push --force-with-lease origin topic") == "allow"
    assert decision("git push --force origin topic") == "deny"


# --------------------------------------------------------------------------
# behaviour under stress
# --------------------------------------------------------------------------


def test_catches_it_hiding_in_a_chain():
    """the interesting case. the first half is innocent."""
    assert decision("npm test && gh workflow run deploy.yml") == "deny"


def test_ignores_tools_that_are_not_bash():
    assert run("gh workflow run deploy.yml", tool="Write") is None


def test_survives_rubbish_on_stdin():
    result = subprocess.run(
        [sys.executable, str(GUARD)], input="not json", capture_output=True, text=True
    )
    assert result.returncode == 0
    assert result.stdout.strip() == ""


def test_survives_an_empty_command():
    assert run("") is None


def test_the_escape_hatch_works():
    assert decision("gh workflow run smoke.yml") == "deny"
    assert decision("gh workflow run smoke.yml", env_extra={"NOMB_ALLOW": "ci-trigger"}) == "allow"


def test_the_escape_hatch_is_specific():
    """letting one rule through must not open the gate for everything."""
    assert decision("rm -rf ~", env_extra={"NOMB_ALLOW": "ci-trigger"}) == "deny"


def test_reason_explains_itself_and_names_the_way_out():
    got = run("gh workflow run smoke.yml")
    reason = got["hookSpecificOutput"]["permissionDecisionReason"]
    assert "ci-trigger" in reason
    assert "NOMB_ALLOW=ci-trigger" in reason
    assert "minutes" in reason


def test_every_rule_carries_a_reason_and_a_story():
    """the stories are the point. a rule you cannot justify gets deleted."""
    rules = json.loads((GUARD.parent.parent / "rules" / "rules.json").read_text())["rules"]
    assert len(rules) >= 10
    for rule in rules:
        assert rule["verdict"] in ("deny", "ask"), rule["id"]
        assert len(rule.get("why", "")) > 30, rule["id"]
        assert len(rule.get("story", "")) > 30, rule["id"]


def test_rule_ids_are_unique():
    rules = json.loads((GUARD.parent.parent / "rules" / "rules.json").read_text())["rules"]
    ids = [r["id"] for r in rules]
    assert len(ids) == len(set(ids))
