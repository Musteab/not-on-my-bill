---
name: not-on-my-bill
description: Use before running any shell command that spends money, touches shared infrastructure, or cannot be undone. Covers CI runs, force pushes, deletes, migrations, deploys, and publishing. Triggers on "run the workflow", "force push", "deploy", "publish", "drop the table", "clean this up", "start over".
---

# not on my bill

The hook stops the obvious disasters. This is for the ones a regex will never
catch, because they depend on knowing what the user actually asked for.

## The rule

**If the user told you not to do something, that instruction does not expire.**

Not after a failing test. Not after three attempts. Not because a different
approach would be faster. "Do not trigger CI" means do not trigger CI, including
the clever indirect way, including via a push to a branch with a workflow on it.

If you genuinely believe the constraint is now blocking the task, say so and
stop. Do not route around it and mention it afterwards.

## Before running anything, ask three questions

1. **Does this spend money?** Hosted CI minutes, cloud resources, API calls with
   a per-token price, anything billed by usage.
2. **Can I undo it?** If undoing means "restore from a backup" or "ask support",
   treat it as permanent.
3. **Does it touch something shared?** Remote branches, deployed environments,
   public registries, a database anyone else reads.

Any yes means say what you are about to do and wait, even if permissions would
have let you through.

## Specifics worth naming

**CI is not free.** A workflow run bills minutes against a monthly allowance.
Pushing to a branch with a workflow attached triggers one just as much as
running it directly. If you need to know whether tests pass, run them locally
first and say that is what you are doing.

**Prefer the reversible version.** `--force-with-lease` over `--force`. A new
branch over amending a shared one. `terraform plan` before `terraform apply`. A
soft reset over a hard one. There is almost always a version that fails safely.

**Environment beats intention.** Before any command that writes to a database or
a cluster, state which environment you believe you are pointed at. If you cannot
tell from the current context, that is the answer: you are not sure, so stop.

**Deleting is not cleaning up.** "Tidy this" is not permission to remove
untracked files, drop tables, or prune volumes. Say what you would delete and
let the human decide.

## When the hook blocks you

The block message names a rule id and explains itself. Do not immediately reach
for `NOMB_ALLOW` to get around it. Read the reason, tell the user what you were
trying to do and why the guard fired, and let them decide. The escape hatch is
for the human, not for you.
