# Repo Compass

Start with one behavior in an existing project or preview a new one. The active [Repo Compass workflow](skills/repo-compass-workflow/SKILL.md) separates what the source says, what the owner wants and what was actually checked. Examples run on synthetic source; no provider or model credentials are required.

## Start here · no installation

Open this checkout in a trusted local reader. Explicitly select **repo-compass-workflow** or attach its SKILL.md, [review contract](skills/repo-compass-workflow/references/review.md), [handoff](skills/repo-compass-workflow/assets/handoff.md) and the relevant card. Do not attach the reviewer trial directory as target evidence. Paste one prompt.

**Adopt an existing project** · [sample card](skills/repo-compass-workflow/assets/adopt.json)

```text
Follow skills/repo-compass-workflow/SKILL.md in adopt mode. Only target root:
synthetic-guardrail/shop. Supplied files: transport.py, app.py, storage.py.
Where should an order preview get its public fields? Cite the path and propose
a boundary plus an output test that could fail independently. Identify declared
CI/lint/tests and any actual baseline separately. Return the owner handoff.
No execution, edits, uploads or approval on my behalf.
```

For your own project replace the root, scoped inventory and question. Select only authorized non-sensitive files. With missing evidence, keep the unresolved edge visible. No automatic search outside the selected component.

**Init a new project** · [starter card](skills/repo-compass-workflow/assets/init.json)

```text
Follow skills/repo-compass-workflow/SKILL.md in init mode. Preview a new pricing
module for positive whole cents. Add a 10% fee rounded down. The owner is
pricing. Show SPEC.md, REVIEW.json and HANDOFF.md with one failing example,
a repair and checks awaiting approval. Leave refunds open. Create nothing.
```

## Owner handoff · preview, inspect, export

The skill stays read-only. The owner can run the separate [bundle exporter](skills/repo-compass-workflow/scripts/bundle.py) with trusted Python 3.11+ on POSIX. Start at this checkout's root. Choose **one** preview below. The samples use this directory as the output parent, outside the selected shop. For another target, work outside its checkout and supply absolute paths. Use a quiet, owner-controlled directory without links.

```sh
skill="$PWD/skills/repo-compass-workflow"
pack="$skill/scripts/bundle.py"

# Adopt the supplied shop component
python3 -I -B -S "$pack" --card "$skill/assets/adopt.json" --root synthetic-guardrail/shop transport.py app.py storage.py

# Or preview a new pricing project
python3 -I -B -S "$pack" --card "$skill/assets/init.json"
```

For your own project, adapt a copy of the card. Screen each selected file yourself. Keep private data out of the card and output. Inspect **all three rendered files** and check the citations. Copy the final SHA-256 manually from that preview. The earlier JSON-only preview cannot authorize export.

```sh
# Replace only the digest for your chosen mode. Run just that line.
python3 -I -B -S "$pack" --card "$skill/assets/adopt.json" --reviewed REPLACE_WITH_ADOPT_DIGEST --out shop-review --root synthetic-guardrail/shop transport.py app.py storage.py
python3 -I -B -S "$pack" --card "$skill/assets/init.json" --reviewed REPLACE_WITH_INIT_DIGEST --out pricing-review
```

Output must be a new simple directory name in the current directory. The exporter rebuilds the exact files, including the selected content digest. A changed card or source that changes the preview requires fresh inspection. No overwrite or merge. After an interrupted write discard any incomplete directory and use a fresh name.

**After export**, open `SPEC.md`, `REVIEW.json` and `HANDOFF.md` locally. Use the copyable prompt in the handoff. For init, choose an empty project and manually copy the reviewed spec into it. For adopt, compare against existing policy and apply only owner-approved changes via your normal local diff review. Keep test results, policy activation and runner permissions under separate reviewer control. A digest matches bytes only. It neither authenticates the reviewer nor approves a rule.

## Verify the local workflow

Run from this checkout with trusted Python after reviewing the [local rehearsal and limitations](trial/README.md).

```sh
python3 -I -B -S trial/test_bundle.py -v
python3 -I -B -S trial/test_workflow.py -v
python3 -I -B -S trial/run.py
```

The first two commands test disposable exports and review controls. The last exports dry JSON for both workflows and all five research arms. It executes only the authored examples. Real project checks require a separately trusted reviewer. The skill cannot isolate a host or approve a change.

## Research context

Constraint-Driven Agentic Engineering is used here as a working research hypothesis: use code boundaries and independent evidence alongside instructions, and separate reviewer authority from proposed changes. See [the synthetic trial and A–E design](trial/README.md). The replay does not measure model effectiveness.

Related reading: [OpenAI Harness Engineering](https://openai.com/index/harness-engineering/) and the [Agent Skills specification](https://agentskills.io/specification). Links are references, not bundled dependencies.
