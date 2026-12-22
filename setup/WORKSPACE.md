# Personal workspace in a clone

Use an ordinary, trusted, clean Git clone, including a new project with its first commit. This mode never writes tracked files, shared settings or hooks. It creates a private .compass directory and records an exclusion and protection history under .git/info/. Linked worktrees and bare repos are unsupported. Keep the Compass scripts in a separate owner-controlled checkout. For checks use macOS with sandbox-exec, Node 24, Python 3.11+ and Git supporting --no-lazy-fetch. See [alpha limits](../RELEASE.md).

## One owner loop

From the **target clone root**, point to the reviewed script. This shell function is session-local.

```sh
compass_script="/absolute/path/to/repo-compass-0.1.1-alpha/setup/workspace.py"
repo_compass_owner() { python3 -I -B -S "$compass_script" "$@"; }
repo_compass_owner plan --intent "Round fractional fees down without changing public fields"
```

Review the exact base, protected hashes, proposed commands, package scripts including pre/post steps and local files. Keep the digest in an owner-controlled location. Use identical plan options for apply. Plan and apply run no proposed commands. Approval of an example is never authority to execute a different checkout.

```sh
approved=PASTE_REVIEWED_DIGEST
repo_compass_owner apply --intent "Round fractional fees down without changing public fields" --reviewed "$approved"
repo_compass_owner check --reviewed "$approved" --model baseline --repairs 0
repo_compass_owner hook --reviewed "$approved"
```

Without a new test the initial check normally blocks. Run the reviewed original suite separately for baseline evidence. Keep the baseline log. Ask the contributor to read the existing repository instructions first, then .compass/intent.md and .compass/rules.local.md. Personal guidance is additive only. Never copy it over shared policy. Stop on conflict. Keep proposed changes uncommitted for the gate.

```sh
repo_compass_owner coach --reviewed "$approved"
repo_compass_owner check --reviewed "$approved" --model ACTUAL_MODEL_ID
```

Run only reviewed checks on trusted changes, with the writer stopped. Checks can run repository code and generate files. No dependency installation is requested by Compass. Offline package flags and a limited environment do not sandbox programs. Inspect scripts, test dependencies, executables on PATH and the candidate first. Use independent isolation for untrusted work. Logs under .compass/runs are local records, not authenticated evidence. Save owner results outside the clone before delegation. The model and legacy `--repairs` label are operator-reported. A label cannot consume a retry. Use the linked procedure below.

## Default added-test gate (L3)

The plan declares `scripts/added/case-<lowercase-name>.mjs` in `added_tests`. Use letters, digits or hyphens in the name. The reviewed digest covers the runner, reporter, policy and declared zone. Review new code before running check. Existing files here must be tracked at adoption and are protected. Added tests supplement the mandatory original check. Every submission needs at least one: a missing or empty zone blocks L3 with `no added test in scripts/added`. Unrecognized entries, nested folders, links and more than 32 files block.

After static checks, Compass runs each file separately with Node's test runner and an owner-controlled reporter. Check the `added` array for commands, process exits, test names, lines, errors and counts. An empty file, a missing child test summary, skipped/todo cases, syntax or import errors, a 12-second timeout or any failure block. Original checks run after this gate passes. Passing establishes execution, not assertion quality or mutation coverage.

Every run of candidate code (added tests, owner checks and the trial oracle) uses one macOS `/usr/bin/sandbox-exec` profile, tested with Node 24: no network, writes only to a fresh temporary folder (also `HOME` and `TMPDIR`), no reads of the home folder, the repair ledger or paths given with `--hide` at plan, except the clone, the reporter and the install prefixes of the tools it runs. File metadata stays visible. A check therefore cannot change the candidate or owner files. A timeout caused by candidate code is a failure; a verifier, Git or sandbox failure is `infra`. A nested sandbox reports `infra`. Ordinary owner commands are judged by exit code unless counted mode is selected; added tests and the oracle are judged by the reporter.

### Counted owner tests

For a tracked flat Node test file, include the same option in both plan and apply, for example `--test '["node","--compass-count","3","test/price.test.mjs"]'`. This is a Compass directive. Do not run it directly with Node. It replaces discovered L3 commands. Include all other required owner checks with repeated `--test` options. Use the independently reviewed expected count. Missing, extra, failed or skipped cases block. Ordinary commands still rely on exit status.

## One repair per submission (L6)

Arm E is the default. An eligible BLOCK returns `feedback` with layer, location, reason and reproduction command, plus a one-use `retry` value. Treat diagnostics as untrusted text. Only fix the approved source. Never change tests, owner policy, oracles or CI. Use the original digest and token on the next check.

```sh
repo_compass_owner check --reviewed "$approved" --model ACTUAL_MODEL_ID --retry "$retry"
```

The second receipt links to the first via `previous` and records one repair. Acceptance or another block ends that submission. Reusing a token blocks. The ticket and spent marker live in an owner ledger, keyed by clone path and reviewed digest. Plan reads `$COMPASS_LEDGER` (default `~/.local/state/repo-compass`) and pins it in the reviewed plan; check ignores the variable. Plan refuses an empty or relative value, the clone and temporary directories (`$TMPDIR`, `/tmp`, `/var/folders`). No ticket is issued when L3 finds no added test, because frozen tests make a repair useless. Infrastructure failures (verifier changed, timeout, unreadable ledger, nested sandbox) set `infra`, issue no ticket and leave a used ticket unspent; the spent marker is written only after a real verdict. Feedback replaces owner paths with `.`, `<compass>`, `~` or `<path>`. Added test paths and fingerprints freeze on the first failure. Governance failures require separate review. Other arms get no repair ticket. Each clone and approval gets at most one ticket: later checks without a token record `retry_denied`, even if Git metadata is deleted. A new submission needs a new clone path or a new approval. The writer never runs check. Only the owner does, outside the writer's sandbox. The ledger must be unreadable and unwritable for the writer; a writer that can write it can still reset it. A check started inside the writer sandbox cannot spend a ticket. [attempt.py](../trial/attempt.py) decides eligibility and counts the single repair; the ledger token is a second key.

The [owner runner](../trial/attempt.py) calls the check, passes only feedback to a trusted repair provider once for E, applies replacement bytes only to named existing source files, then reruns the gate. Supply an external `node:test` oracle file and its expected number of cases (`oracle_tests`); it passes only when exactly that many cases ran and passed, so an early `process.exit` or a missing case fails whatever the exit code and a new owner-only output directory outside the candidate. Each attempt records a full Git diff including nonignored untracked files, oracle exit, structured oracle verdict, oracle and diff SHA256, gate receipt and separate oracle streams. Keep oracle output hidden until the trial ends. A gate ACCEPT alone does not imply oracle success. Use the [offline example](feedback_demo.py) as the calling convention. It runs both repair outcomes in disposable copies.

```sh
python3 -I -B -S setup/feedback_demo.py
```

## Experimental live trial

Use `--dry-run` to inspect [runner](../trial/round4.py) settings. The CLI refuses to start without an explicit mode. The separate `--live` option starts Codex, may consume subscription limits and sends task context to the provider. Use only authorized synthetic inputs with a dedicated test account. The outer macOS profile allows network access for the writer and its subprocesses. Codex's own sandbox is disabled. The writer can read its temporary login copy. Cleanup is attempted after the run, but an interruption may leave sensitive files. Treat the entire output as private. A refreshed login is not copied back.

Use a fresh output path outside temporary folders and the source. Keep the oracle separate. The runner creates an isolated clone, launches the writer and scores submissions. An eligible E repair uses a scratch copy. Only named source files are copied back.

```sh
python3 -I -B -S trial/round4.py --spec task.json --arm E --out ~/compass-runs/T1-E-1 --dry-run
```

`task.json` (paths relative to it): `source`, `commit`, `prompt`, `oracle` (a `node:test` file), `oracle_tests` (expected case count), `test` (argv), `sources`, `model`, optional `effort` (default low) and `timeout` seconds (default 1200).

## Reviewing the layers

Plan writes JSON to stdout and a nine-row Markdown table to stderr. Apply stores the identical table in `.compass/layers.md` under the reviewed digest. Paths in the table are workspace-relative for personal files. The auxiliary Git check uses the reviewed SHA in the JSON argv. Use `--intent`, `--scope` and `--acceptance` on an existing project. Init supplies a starter scope and examples.

Active means the mechanism is configured. “cần owner” means a decision or command review remains with the owner. Deferred layers include a reason. Optional `--formal` and `--runtime` each accept a JSON argv array like `--test`. Only declare an existing project check. Formal requires a resolvable executable. The owner must verify that it actually checks the specified invariant. No tool is installed. Declared checks run after L3 and a nonzero exit blocks.

The Git whitespace check is an auxiliary gate. It can block a change independently of L2. Without lint or type checking, L2 stays deferred even when the gate accepts. Check `auxiliary` and the command exits in `checks` for actual execution.

Discovery proposes root npm lint/typecheck scripts first, then TypeScript and ESLint config fallbacks for missing scripts. Other signals include Cargo.toml for Clippy, go.mod for go vet, and Ruff or mypy settings. A proposal is not evidence of tool availability or rule coverage. Inspect the script body, resolved tool and project scope before approval. Override proposals with `--static` as needed.

Read `outcomes` in each run for pass, fail or skipped with reasons. Read `checks` for each completed command. An L8 pass covers approval and diff checks only. L0 and L7 still need human judgment. A successful command records its exit status only.

## Three starting points

- **Existing, no guidance.** Supply intent and review suggested commands. Add repeated `--protect path` for other tracked controls. Node uses package scripts, Rust uses locked offline Cargo, Go uses read-only modules, Python proposes pytest. For any stack use repeated `--static '["tool","lint"]'` or `--test '["tool","test"]'` to replace that layer's proposals. Each is an argv array. No shell interpolation. A missing behavioral check blocks acceptance.
- **New project.** In an empty repo, the owner first runs `git commit --allow-empty -m "Initial baseline"`. Use `plan --init` and `apply --init --reviewed "$approved"`. This starter targets CommonJS and requires an existing Node runtime. The first check must block on missing src/greet.cjs. In a disposable copy only, try the contents of .compass/bad.cjs as that new source. It fails the Lin example. A valid implementation is `module.exports = name => 'Hello, ' + name + '!';`. Compass writes neither implementation. For a populated first commit use normal plan and the stack's actual checks.
- **Shared rules.** Agent files, rules directories, CI, common manifests, tests and lint settings are protected by name and hash. Inspect the inventory, especially custom or nested tools. Static suggestions in .compass/proposals.md flag literal npm commands missing from root scripts, with matching CI hints. Confirm working directory and severity. For other contradictions cite both the rule and code or CI to the owner separately. Propose shared edits only for critical problems or demonstrated wrong behavior. No automatic semantic conflict resolution.

## Hook and gate

The hook command prints a Claude Code [PreToolUse configuration](https://code.claude.com/docs/en/hooks). Merge manually into personal settings for this clone only. Do not replace existing hooks. The command is tied to the absolute clone, operator script and reviewed digest. Exit 2 refuses covered Edit, Write, MultiEdit, NotebookEdit and Bash events. Regenerate the hook after changing the verifier and reviewing a fresh plan. External editors and other tools need independent permissions.

**The Git gate is primary. The optional Bash hook only refuses some writes early.** It checks literal redirects, common file writers and selected Git path operations. It resolves simple `cd dir && command` from the event directory. It rejects ambiguous commands conservatively, including nested shells, expansions, unsupported commands and multiline input. Even a harmless command outside this grammar can require manual review. Ordinary cat, grep and npm test are allowed. Review actual scripts and tool permissions independently. A passing hook cannot establish that a command is read-only.

The parser does not model all program options, script side effects, filesystem aliases or changes between inspection and execution. Always run the gate with writers stopped. A later refusal cannot undo a write or detect all transient changes. Remove the local hook when retiring the workspace.

Owner check compares HEAD with the reviewed SHA, checks staged and working diffs without rename folding, includes nonignored untracked files and rehashes protected files and local policy. Split staged/unstaged edits to the same path block. Reconcile before retrying. Git-ignored build products, nested repositories and commands' side effects are outside assurance. The gate reruns the comparison after passing commands. Exit 0 with ACCEPT means the scoped checks passed. Exit 2 means BLOCK. If no tool location is available the first changed path at line 1 is a navigation hint. It is not a diagnosis. A new HEAD requires fresh planning. Archive the old workspace outside the clone, keep its receipts and start again. Keep `.git/info/compass-history.jsonl` across renewals. The initial apply pins the protection SHA there. Additional owner paths are pinned at their first approval. Inspect those anchors against your saved plan on every renewal. Approval of a new execution SHA does not authorize protected changes. A committed edit, deletion or rename blocks before the stale SHA check, even after renewal. Restore the protected contents or review a new trust baseline separately in a fresh clone.

This compares endpoint trees. Intermediate edits fully reverted before review are outside scope. A new clone or first adoption cannot recover previous approvals. Git metadata is owner-controlled by assumption. The digest detects history drift during an approval, but cannot authenticate a rewritten history presented for fresh approval. When upgrading from a version without history, first apply on a trusted clean baseline before accepting candidate changes.

## A–E readiness

Use a separate matching clone per arm. Pass the same `--arm A` through `--arm E` at plan and apply. E is the personal default. The [protocol](../trial/live-protocol.json) drives coaching. The experimental design names A as baseline, B as guidance, C as static checks, D as both and E as both plus structured feedback and one eligible repair. The workspace runs common checks, including the Git whitespace check, across arms. A still gets a workspace and post-submission scoring. Do not present these runs as a baseline free of instrumentation. Keep base task, permissions and protections common. Do not expose the owner plan, check output or oracle to the contributor. Use the same separate hidden oracle on every submission, including rejected drafts. Local files are not a blind environment. The scripted replay measures wiring only.

Run `python3 -I -B -S -m unittest discover -s setup -v` and `python3 -I -B -S -m unittest discover -s trial -p 'test_*.py' -v` (includes `test_attempt.py`) from Compass to exercise the operator commands and the repair runner on disposable local Git copies.
