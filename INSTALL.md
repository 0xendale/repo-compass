# Install Repo Compass · alpha

Install one explicit skill named `repo-compass`. No plugin marketplace, API key or background process is required. Use a trusted release outside the project you want to inspect. The CLI uses Node 20+ and Python 3.11+ on PATH. Full verification requires macOS with sandbox-exec, Git and Node 24. See [evidence and limits](RELEASE.md).

## Choose the CLI

**From an extracted archive or checkout**, run the following in its root. The shell function works for this terminal session. Keep the source directory in place.

```sh
compass_cli="$PWD/cli.mjs"
repo-compass() { node "$compass_cli" "$@"; }
repo-compass doctor
```

**For a persistent command**, use the local npm artifact instead. If you have the source, run `npm pack --ignore-scripts` there first. Use a user-owned npm prefix on PATH. Do not use sudo. The package is private and has no registry release.

```sh
npm install --global --offline --ignore-scripts ./repo-compass-0.1.0-alpha.tgz
repo-compass --version
```

**For a one-time local installer**, use the tarball path explicitly. This example previews the destinations. Remove `--dry-run` to install. It does not put a permanent CLI on PATH. Do not use a cached npm execution path for a persistent hook.

```sh
npx --offline --yes --package=./repo-compass-0.1.0-alpha.tgz repo-compass install --host both --dry-run
```

## Pick hosts and scope

Run `repo-compass install` interactively to choose a host and personal or current-project scope. For scripts, specify the host explicitly. Use one of the following examples.

```sh
repo-compass install --host both --dry-run
repo-compass install --host both
repo-compass install --host codex --project /absolute/path/to/project
repo-compass install --host claude --project /absolute/path/to/project
```

The default with an explicit host is personal. Project installation adds visible files. Review and commit those separately if your team agrees before starting a clean-clone workflow. Choose one scope per host to avoid duplicate names. Installation leaves existing settings, unrelated skills and hooks alone. Each destination contains a management record. Keep it with the skill. Do not edit during an update.

| Host | Personal destination | Project destination | Invoke in a fresh session |
|---|---|---|---|
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/repo-compass` | `.claude/skills/repo-compass` | `/repo-compass` |
| [Codex CLI / IDE](https://learn.chatgpt.com/docs/build-skills) | `~/.agents/skills/repo-compass` | `.agents/skills/repo-compass` | `$repo-compass` |

The installer requests explicit invocation using Claude's `disable-model-invocation` and Codex's `allow_implicit_invocation` settings. Host support varies. Verify the skill appears in the host's skill list. In Codex CLI use `/skills`. The spelling of slash commands in third-party clients is unverified. For a session-only CLI, give the host the trusted absolute path to `cli.mjs` when it needs to run a command. Shell functions are not inherited by other sessions.

## Try it in chat

```text
/repo-compass audit How does the order preview choose its public fields?
$repo-compass adopt Round fractional fees down without changing public fields.
```

Use either prefix with the same modes. Plain `repo-compass` with the host prefix shows the menu. `doctor` reports local prerequisites. `audit` is read-only. `adopt` previews an existing clone. `init` previews a greeting exercise on an empty first commit. `check` requires an authorized owner session. `hook` previews an optional Claude configuration. Chat instructions are guidance. Review the actual CLI receipt before making decisions.

## Owner checks in a terminal

Use a clean ordinary clone, outside the installation. Keep the reviewed digest yourself. Inspect the complete plan and proposed commands before proceeding. For example, preview an existing Node project with a reviewed test command.

```sh
repo-compass adopt --intent "Round down" --test '["node","test.cjs"]'
```

Only after approval, supply the exact digest and the same options. A clean clone without a new test normally blocks. Ask for a focused regression under `scripts/added/case-<name>.mjs`. Stop writers before checking.

```sh
repo-compass apply --intent "Round down" --test '["node","test.cjs"]' --reviewed DIGEST
repo-compass check --reviewed DIGEST --model LABEL
```

Use `repo-compass init` followed by `repo-compass apply --init --reviewed DIGEST` only for the exercise. See [workspace procedures](setup/WORKSPACE.md) for counted tests, retries and limitations. The CLI forwards the same options to the owner scripts. It never retrieves an approval from the target. A project-local skill cannot establish trust in a verifier.

## Optional early warning

No hooks are enabled at installation. Start with the manual gate. For a recurring Claude Code workflow, run `repo-compass hook --reviewed DIGEST` after apply. Inspect its JSON and merge only the relevant [PreToolUse](https://code.claude.com/docs/en/hooks) entry into the intended clone's local settings. Keep existing entries. Do not apply a clone-specific command globally. Review the absolute paths. Recreate the preview after moving or updating the CLI or changing the plan.

This command can refuse covered edits before they occur. It can also block harmless shell commands. It does not cover every tool or replace the final check. No automatic SessionStart, Stop, Git commit or network triggers. [Codex hooks](https://developers.openai.com/codex/hooks) have a different patch payload. The Claude adapter does not handle Codex patches. Use the owner gate with Codex.

## Migrate the previous alpha name

If you installed the earlier `compass` skill, use the new CLI with the original host and scope. For example, for a personal Codex installation run:

```sh
repo-compass update --from-compass --host codex --dry-run
repo-compass update --from-compass --host codex
```

Migration moves only an unchanged installer-managed skill and refuses an occupied destination. A normal install leaves unrelated skills named `compass` alone. There is no short alias. Restart the host and update saved prompts. The CLI command and the project's `.compass/` workspace keep their names.

## Update or remove

To update, obtain a reviewed newer release and switch the CLI to it first. Use the original host and scope. Preview before changing files. For a project add the same `--project DIR` to every command.

```sh
repo-compass update --host both --dry-run
repo-compass update --host both
repo-compass uninstall --host both --dry-run
repo-compass uninstall --host both
```

Update and removal refuse unmanaged or modified skills. Review local changes manually. Remove any manually configured hook before removing its CLI. Uninstall leaves the target workspace, receipts and host settings in place. For the persistent CLI only, finish with `npm uninstall --global repo-compass`.
