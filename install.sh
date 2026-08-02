#!/usr/bin/env bash
# puts the guard into your claude code settings and gets out of the way.
#
# it will not clobber hooks you already have. if it finds an existing PreToolUse
# block it merges into it, and if it finds this guard already installed it says
# so and stops. an installer that silently overwrites your config is its own
# kind of incident.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GUARD="$REPO_DIR/hooks/guard.py"
SETTINGS="${CLAUDE_SETTINGS:-$HOME/.claude/settings.json}"

say() { printf '%s\n' "$*"; }

command -v python3 >/dev/null 2>&1 || {
  say "need python3, which is the only thing this asks of you"
  exit 1
}

[ -f "$GUARD" ] || { say "cannot find $GUARD, run this from inside the repo"; exit 1; }
chmod +x "$GUARD"

if [ "${1:-}" = "--uninstall" ]; then
  python3 - "$SETTINGS" <<'PY'
import json, sys
from pathlib import Path

path = Path(sys.argv[1])
if not path.exists():
    print("no settings file, so nothing to remove")
    sys.exit(0)

settings = json.loads(path.read_text(encoding="utf-8") or "{}")
groups = settings.get("hooks", {}).get("PreToolUse", [])
removed = 0

for group in groups:
    keep = [h for h in group.get("hooks", []) if "guard.py" not in str(h.get("command", ""))]
    removed += len(group.get("hooks", [])) - len(keep)
    group["hooks"] = keep

# drop any group we just emptied, and any key left holding nothing
settings["hooks"]["PreToolUse"] = [g for g in groups if g.get("hooks")]
if not settings["hooks"]["PreToolUse"]:
    del settings["hooks"]["PreToolUse"]
if not settings.get("hooks"):
    settings.pop("hooks", None)

path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
print(f"removed {removed} hook(s). your other settings were left alone.")
PY
  say ""
  say "gone. no hard feelings."
  exit 0
fi

mkdir -p "$(dirname "$SETTINGS")"
[ -f "$SETTINGS" ] || echo '{}' > "$SETTINGS"

python3 - "$SETTINGS" "$GUARD" <<'PY'
import json, sys, shutil
from pathlib import Path

settings_path, guard = Path(sys.argv[1]), sys.argv[2]

try:
    settings = json.loads(settings_path.read_text(encoding="utf-8") or "{}")
except json.JSONDecodeError:
    print(f"your {settings_path} is not valid json. fix that first, i am not")
    print("going to guess what you meant and make it worse.")
    sys.exit(1)

command = f'python3 "{guard}"'
hooks = settings.setdefault("hooks", {})
pre = hooks.setdefault("PreToolUse", [])

for group in pre:
    for hook in group.get("hooks", []):
        if "guard.py" in str(hook.get("command", "")):
            print("already installed. nothing to do.")
            sys.exit(0)

for group in pre:
    if group.get("matcher") == "Bash":
        group.setdefault("hooks", []).append(
            {"type": "command", "command": command, "timeout": 10}
        )
        break
else:
    pre.append({
        "matcher": "Bash",
        "hooks": [{"type": "command", "command": command, "timeout": 10}],
    })

backup = settings_path.with_suffix(".json.nomb-backup")
if settings_path.exists():
    shutil.copy2(settings_path, backup)
    print(f"backed up your settings to {backup}")

settings_path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
print(f"installed into {settings_path}")
PY

say ""
say "done. restart claude code, or open /hooks once so it reloads config."
say ""
say "try it:  ask your agent to run  gh workflow run whatever.yml"
say "turn one rule off:  NOMB_ALLOW=ci-trigger <command>"
say "uninstall:  ./install.sh --uninstall"
