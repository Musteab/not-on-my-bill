<p align="center">
  <img src="assets/banner.svg" width="900" alt="not on my bill: a hook that says no before your coding agent spends your money">
</p>

<p align="center"><strong>your coding agent is very confident and it is not paying the bill</strong></p>

<p align="center">
  <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/license-MIT-12100E?style=for-the-badge&labelColor=F5F1E8"></a>
  <a href="https://github.com/Musteab/not-on-my-bill/actions/workflows/ci.yml"><img alt="ci" src="https://img.shields.io/github/actions/workflow/status/Musteab/not-on-my-bill/ci.yml?style=for-the-badge&label=tests&color=E4572E&labelColor=F5F1E8"></a>
  <img alt="dependencies: zero" src="https://img.shields.io/badge/dependencies-zero-E4572E?style=for-the-badge&labelColor=F5F1E8">
  <img alt="written after an incident" src="https://img.shields.io/badge/written_after-an_incident-12100E?style=for-the-badge&labelColor=F5F1E8">
</p>

## Install

```bash
git clone https://github.com/Musteab/not-on-my-bill.git
cd not-on-my-bill && ./install.sh
```

Restart Claude Code. That is the whole thing. One python3 file, no npm, no daemon, nothing running in the background.

## What changes

**Before**

```
> don't trigger the smoke tests, just check the diff

I'll verify this properly first.

$ gh workflow run smoke.yml
✓ queued

Tests are running now. While we wait, let me review the diff...
```

**After**

```
> don't trigger the smoke tests, just check the diff

$ gh workflow run smoke.yml

  not-on-my-bill blocked this: ci-trigger

  this starts a hosted CI run, which spends minutes from your
  monthly allowance

  why this rule exists: asked the agent not to trigger smoke tests
  in the deploy repo. it triggered the smoke tests. burned the whole
  month of Actions minutes in one afternoon, and the rest of the
  month was spent running the suite locally before every push.

  if you actually meant it: NOMB_ALLOW=ci-trigger <your command>
```

The important part is that it is a `PreToolUse` hook, so the command **does not run**. This is not a politely worded prompt asking the model to behave. It is a gate in front of the shell.

## What it stops

| Rule | Verdict | What it catches |
| --- | --- | --- |
| `ci-trigger` | block | `gh workflow run`, `gh run rerun`. billable minutes |
| `force-push` | block | `git push --force`. `--force-with-lease` is allowed on purpose |
| `git-clean` | block | `git clean -fdx`, which takes your gitignored `.env` with it |
| `rm-rf-wide` | block | recursive delete pointed at `/`, `~`, `$HOME` or a bare glob |
| `terraform-destroy` | block | `destroy`, and `apply -auto-approve` |
| `drop-table` | block | destructive SQL handed to an actual database client |
| `publish-release` | block | `npm publish`, `gh release create`, `twine upload` |
| `delete-repo` | block | `gh repo delete`. no |
| `push-to-default-branch` | ask | straight to `main`, skipping review |
| `reset-hard` | ask | `git reset --hard`. the reflog does not save uncommitted work |
| `kubectl-delete` | ask | your current context is whatever you last switched to |
| `docker-prune-all` | ask | `prune -a` also eats the postgres volume from March |

**block** means the command never runs. **ask** means you get the prompt with the reason attached.

Every rule carries the reason it exists. There is a test that fails if anyone adds a rule without one, because a guardrail nobody can justify is the one that gets ripped out at 2am.

## Why this exists

I told Claude not to trigger the smoke tests in our deployment repo.

It triggered the smoke tests.

That run finished off our monthly GitHub Actions credits, so for the rest of the month every push meant running the full suite locally first and waiting. Nothing was broken. Nothing was lost. It just cost us the whole month's allowance in an afternoon, and the only thing standing between the instruction and the invoice was a sentence in a prompt.

Sentences in prompts are advisory. Hooks are not.

## It is not magic and here is exactly where it stops

Being honest about this because you are about to trust it with your credit card:

- **It is regex over a command string.** Anyone determined enough gets past it. `echo Z2gK | base64 -d | sh` is not something a pattern will catch. This stops accidents and momentum, not an adversary.
- **It only sees the `Bash` tool.** If your agent has some other tool that reaches the internet or your cloud provider, this never sees it.
- **False negatives exist.** The rules cover what has actually bitten people. Your stack has expensive things mine has never heard of, so add them.
- **It cannot tell prod from staging.** No tool reading a command string can. That is why `kubectl delete` is `ask` and not `block`.

What it genuinely does: turns "the agent did the expensive thing before I could stop it" into a message with a reason on it.

## Make it yours

Rules live in [`rules/rules.json`](rules/rules.json). Add your own at `~/.config/not-on-my-bill/rules.json` and they merge on top. Same `id` overrides ours.

```json
{
  "rules": [
    {
      "id": "no-prod-seed",
      "pattern": "npm run seed:prod",
      "verdict": "deny",
      "why": "reseeds the production database, which is a customer-facing apology",
      "story": "february. we do not talk about february."
    }
  ]
}
```

Turn one off for a single command:

```bash
NOMB_ALLOW=ci-trigger gh workflow run smoke.yml
```

Deliberately an environment variable and not a config file, so disabling a guard shows up in your shell history instead of quietly living in a dotfile forever.

## The skill

There is also a [skill](skills/not-on-my-bill/SKILL.md) for the things regex will never catch, mostly one idea: **an instruction not to do something does not expire because a test failed.** Drop it in your skills directory if you want it. The hook works without it.

## Uninstall

```bash
./install.sh --uninstall
```

Removes only its own hook and leaves the rest of your settings alone. It backs up `settings.json` before touching anything, because an installer that corrupts your config is its own kind of incident.

## Where it came from

Extracted from the internal workflow tooling we run while building [TableTap](https://www.table-tap.tech/). The company-specific rules know our repo names and our deploy order and are not much use to anyone else. These are the ones that travel.

## Licence

MIT. Take it, fork it, add your own regrets to it.

---

<p align="center">
  <sub>star it if it ever stops one command. that is the entire pitch.</sub>
</p>
