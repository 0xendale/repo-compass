# Repo Compass · local CDAE verification

Run from this checkout's root with a trusted local Python 3.11+ on POSIX. The previews read only the named synthetic inputs. The rehearsal is separate, explicit execution of self-authored fixtures. Inspect [the fixed sources](fixtures.py), [original checker](../synthetic-guardrail/check.py) and [output oracle](../synthetic-guardrail/output-contract/replay.py) first. No installation or network.

```sh
skill=skills/repo-compass-workflow
python3 -I -B -S "$skill/scripts/review.py" synthetic-guardrail/shop transport.py app.py storage.py < "$skill/assets/adopt.json"
python3 -I -B -S "$skill/scripts/review.py" < "$skill/assets/init.json"
python3 -I -B -S trial/test_workflow.py -v
python3 -I -B -S trial/run.py
```

The last command emits one JSON document. Redirect stdout to a new file for a private replay. No real-results importer exists. The historical replay uses source digests and emits a null commit. Runtime measurements vary. Decisions and submitted bytes are deterministic.

## What to inspect

- **Adopt** — Three supplied files. [Transport](../synthetic-guardrail/shop/transport.py#L1-L4) calls [app](../synthetic-guardrail/shop/app.py#L1-L5), which selects status from a [row with a packing note](../synthetic-guardrail/shop/storage.py#L1-L2). The scope gives no CI, lint or repository test configuration. The preview reports no run. The separate rehearsal checks original show on orders 42, 1 and 97 plus T01. The proposed preview is new.
- **Init** — Empty base. The preview supplies a spec, proposed review policy and handoff. Allow a dedicated fee function. Reject nearest rounding at 19 cents and inline pricing even with correct values. The rehearsal builds one in-memory pricing module at a time. It does not create a project.
- **Review** — [Reviewed bases](reviewed.json) simulate retained owner decisions for these two cards. The fixture operator has preselected the trusted Python interpreter, closed source catalog and three-second subprocess timeout. The reviewer binds the policy, oracle and candidate snapshots. The final handoff carries the accepted content and recovery instruction. No target is changed.
- **Failure** — Compare attempts[].receipt.results with labels and decision. Each draft starts from the same base. Failure discards the draft. Replaying the command reproduces the input by mode and attempt ID. A correction is a new candidate requiring fresh results. A changed trusted digest blocks setup. Never auto-refresh a digest after a failure.

| Active check | Rejected example | Repair |
|---|---|---|
| T01 | projected returns the right fields through storage | use the app |
| public-output | extra adds internal_tag | return the projection unchanged |
| existing-show | regression breaks show | restore delegation |
| pricing-boundary | inline skips fee | call fee from total |
| rounding-examples | nearest gives 21 at 19 | round down |
| positive-domain | drift adds one at 37 | remove the exception |

The overfit draft passes the three ordinary shop checks at 42 but returns empty objects at 1 and 97. The independent verdict blocks it. The accepted shop and pricing candidates are allowed and good. The pricing syntax check only detects a call to fee. Purity remains a human review question.

## CDAE coverage

| Layer | Evidence here | For another project |
|---|---|---|
| L0 intent | owner-facing outcome, exclusions and counterexample | confirm intent and scope with owner |
| L1 shape | transport/app/storage or total/fee | trace real callers and configured selection |
| L2 static | T01 and pricing syntax | require positive and negative controls for approved tools |
| L3 tests | exact output, regression, 1,000 prices and five shop mutants | record independent examples, properties and survivors |
| L4 formal | exhaustive 512-state Boolean abstraction of acceptance, exactly one accepting assignment | opt in for high-risk invariants, specify bounds and assumptions. No proof of Python or identity |
| L5 runtime | isolated-interpreter toy calls on fixed inputs, seed 0, outputs and replay IDs | opt in with trusted environment, trace and recovery. No deployment evidence |
| L6 feedback | named failing gate, input or location and repair direction followed by scripted retries | human or agent proposes a new draft |
| L7 judgment | owner intent, tradeoffs and missing bindings stay open | human resolves ambiguity and reviews residual risk |
| L8 governance | simulated role separation, exact allowed change, stale and protected-change tests | retain controls, grants and complete diff outside candidate control |

This is a trusted local fixture, **not a sandbox**. The child gets fixed code and inputs. The parent independently scores returned values using [frozen expectations](oracle.json) and preclassified source labels. Those labels apply only to pinned additions. The parent receives no score from the candidate. Expectations are visible here and share an author with the exercises. Digests detect drift against trusted copies. An attacker able to replace the reviewer or invent receipts is outside this model.

## Project 1 · matched arms

The [live protocol](live-protocol.json) specifies static enforcement only for C–E. The historical dry driver below bundles static and behavioral checks. Never treat those bundled gates or their scores as live treatments. No live arms have run.

[Configuration](arms.json) fixes a common task, permissions, inputs and budget. The business task remains common. The prompt column denotes an additional written constraint.

| Arm | Written constraint | Candidate checks | Structured failure feedback |
|---|---|---|---|
| A | no | off | no |
| B | yes | off | no |
| C | no | on | no |
| D | yes | on | no |
| E | yes | on | yes |

The dry driver attaches the prompt or null, executes enabled checks, and releases structured diagnostics only for E. Arm records are reviewer exports. Never send them to a candidate. All arms submit the same bypass, extra and allowed drafts regardless of results. The independent scorer sees every draft, including rejected ones. This tests wiring only. Neither instructions nor feedback caused the scripted repairs.

Metrics report first and final independent acceptance, import violations, output failures, regressions, scripted revisions, and rejected independently correct submissions. Mutation survival counts bad variants passing enabled checks before independent scoring. Disabled checks have null gate metrics. Replay nanoseconds cover the three scripted submissions including scoring, excluding the mutation suite. Unobserved model time, tokens, agent repairs and interventions are null.

**Separate live study required.** Freeze an unseen task set, independent oracle, reviewer and success criteria first. Use one clean isolated worktree and fresh context per task and arm, identical initial commit, pinned model, settings, permissions, tools, time, token and retry budgets and recorded seed. Counterbalance arm order. Keep verifier, oracle, logs and other drafts inaccessible. Permit only binary disposition for C/D and matched structured feedback for E. Collect every submission before filtering. Adjudicate blind to arm, including false rejects and disagreements. Record actual first-pass and final correctness, violations, repairs, interventions, regressions, mutation survival, time and tokens with denominators. Exclude all scripted outputs. No live model run or efficacy estimate here.

## Architecture decision

A skill alone is portable and keeps authority with the reviewer. It failed the requirement for mechanically rejecting a stale receipt without an external check. Reconsider if a trusted host already supplies those checks. The selected skill plus small reviewer helpers adds a Python requirement only for local verification. Reject this approach if a preview needs target execution, a stale approval passes, or the independent scorer accepts the overfit draft. The [tests](test_workflow.py) exercise those decision boundaries.
