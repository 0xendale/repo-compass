# Repo Compass

A skill for **Claude Code and Codex** that helps you trace how a repository works and review proposed changes. See which files support an answer, which tests ran, and what still needs a human decision.

[Download the alpha](https://github.com/0xendale/repo-compass/releases/tag/v0.1.1-alpha) · [Install options](INSTALL.md) · [Evidence and limits](RELEASE.md)

## Install

Download [repo-compass-0.1.1-alpha.tgz](https://github.com/0xendale/repo-compass/releases/download/v0.1.1-alpha/repo-compass-0.1.1-alpha.tgz). You need Node 20+, npm and Python 3.11+ on your PATH. Start in the download folder.

```sh
npm install --global --offline --ignore-scripts ./repo-compass-0.1.1-alpha.tgz
repo-compass install --host both
```

This installs the skill for your user account in both hosts. Replace `both` with `claude` or `codex` to choose one. For a single project, [choose project scope](INSTALL.md#pick-hosts-and-scope) instead. No hooks are installed.

## First run

Open a fresh session in a trusted repository. Start with a read-only question.

**Claude Code**
```text
/repo-compass audit Where does this project validate user input? Cite the code and flag missing tests.
```

**Codex CLI**
```text
$repo-compass audit Where does this project validate user input? Cite the code and flag missing tests.
```

Want to try it without an agent account? Follow the [offline example](setup/GUIDE.md#offline-preview).

## What can I ask?

Type `/repo-compass` or `$repo-compass` for the menu. Add a mode to go straight to a task.

| Mode | What it does |
| --- | --- |
| `audit` | Trace one behavior and identify gaps in the evidence. |
| `adopt` | Preview a setup plan for an existing clean clone. |
| `init` | Preview a greeting exercise in a repository with an empty first commit. |
| `check` | Review a submission against an owner-approved plan. |
| `doctor` | Check local prerequisites without running project tests. |
| `hook` | Preview an optional Claude Code hook for the current clone. |

## Alpha limits

Full checks were tested on macOS with Node 24, Git and `sandbox-exec`. Codex detected the skill offline. Interactive use in either host and Claude Code discovery remain unverified.

A passing check can miss incorrect behavior. The studies have not established fewer repairs, better code or lower costs. Keep a human reviewer responsible for acceptance.

[Update or uninstall](INSTALL.md#update-or-remove) · [Owner workflow](setup/WORKSPACE.md) · [Worked examples](setup/GUIDE.md) · [Research protocol](trial/README.md)
