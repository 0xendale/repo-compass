# Repo Compass v0.1.1-alpha

**For local evaluation on trusted, disposable projects. Keep a human reviewer responsible for acceptance.** Start with the [offline preview](setup/GUIDE.md#offline-preview). No model account is needed for the preview, examples or tests.

## Changes since v0.1.0-alpha

A candidate check that reaches its time limit now stops every process in its group. In v0.1.0-alpha, a test with an endless loop kept running after the check had failed and used about one CPU core. To find leftovers from that version, run `pgrep -fl 'scripts/added/case-'` with no check in progress. Review the list before you stop anything.

Update the CLI, then preview and approve existing plans again. The verifier files changed, so earlier approvals no longer match.

## Skill name

Use `/repo-compass` in Claude Code or `$repo-compass` in Codex CLI. Earlier alpha users can [migrate the managed skill](INSTALL.md#migrate-the-previous-alpha-name). The CLI stays `repo-compass`. Existing project workspaces and hooks are unchanged.

## What ships

- [One explicitly invoked skill](INSTALL.md) for Codex and Claude Code, with local installation, update, removal and dry-run modes. No automatic hooks. Codex CLI 0.179.0 listed the installed skill for both user and repository scope in an offline check. Claude Code discovery and interactive invocation in both hosts remain unverified. The optional Claude hook is a manual preview. Codex users should run the owner gate.

- A setup skill for existing repositories and new projects, plus a read-only assessment workflow.
- Two runnable owner examples. Adopt uses eight bundled files checked against a SHA-256 digest. Init starts with an empty validator. Neither needs private Git history.
- A personal workspace for ordinary clean clones. Review the plan, keep the approved digest separately, inspect the uncommitted changes and retain the receipt. Eligible failures in mode E allow one source-only correction.
- Optional exact case counts for a tracked Node test file. See [workspace instructions](setup/WORKSPACE.md). A failed writer stops the experimental trial. Live execution requires explicit opt-in.

## What the evidence supports

These are development observations on selected tasks. The private task data and logs are excluded. The package contains reproducible synthetic examples. No independent replication of the complete alpha is claimed.

| Observation | Limit for users |
|---|---|
| A pilot had 15 first submissions pass, five tasks under three conditions. | All used the same instrumented workspace and one component. No repairs occurred. This cannot establish better correctness, fewer retries, less supervision or lower cost. |
| A synthetic gate admitted two of five deliberately incorrect submissions. One rounding error passed at 20 cents and failed at 19. | The examples were hand-picked. This is a counterexample to treating ACCEPT as correctness, not a field failure rate. Retain independent edge cases. |
| In 12 short synthetic sessions, explicit separator rules matched the chosen intent in 6/6 sessions versus 0/6 with a short prompt. | The shorter prompt lacked the rule. This measures agreement after clarification. Automatic ambiguity detection remains unproven. |
| A failure example accompanied 6/6 correct repair selections versus 4/6 with a binary rejection. | Both misses came from one multiple-choice problem. The hint added information. Actual editing effort and repair cycles were not measured. |
| Both groups matched 24/24 citation labels and line numbers. | Both already had to label evidence. No advantage from extra prompting was established. A valid citation range can still support a mistaken claim. Check the quoted source yourself. |

The last three rows share the same 12 sessions and three repeated exercise types. The results do not establish effects across languages, repositories, models or subscription plans. Token counts cannot establish subscription savings. Finite tests provide no formal proof or production equivalence. The nine layers describe review coverage. Some checks remain manual or deferred.

## Before using real code

- The documented evaluation platform is macOS with Python 3.15, Node 24, Git and `/usr/bin/sandbox-exec`. Other platforms and tool versions remain unverified. Use a writable directory under your home outside system temp folders. Personal mode requires an ordinary clone, not a linked worktree.
- Inspect commands, lifecycle scripts and test code before running them. Treat the project and tools as trusted. Isolation is limited. File metadata may be visible. Receipts and hashes do not authenticate the reviewer. Keep the verifier, approval and logs outside writer control.
- A plain owner command uses its exit status. An early successful exit can hide missing tests. Counted Node checks require a matching case count. Neither mode evaluates assertion quality. Never auto-merge based on a receipt.
- Skip the experimental live runner for ordinary use. It allows network access, disables the inner Codex sandbox and can expose local login data to the writer. See the [trial warning](setup/WORKSPACE.md#experimental-live-trial) before opting in. The live path has not been retested on this release candidate.
- Use a new clone and a fresh plan for this version. Old approvals and receipts are not portable. Keep your work outside disposable examples. To roll back, retain needed changes and discard only your disposable copy. No shared hooks are installed by the quick start.
