# One owner loop · inspect, apply, delegate, verify, recover

Use the [setup skill](../skills/repo-compass-setup/SKILL.md) first. These commands implement its approved-copy workflow for two concrete projects. Adopt uses this repository's real bundle entry point from eight bundled files pinned by content digest. Init builds the same first public interface from an empty state. Both leave a working directory with guidance, implementation and discoverable tests, initially red for the next task. No checkout switch, shared Git files or writes back to the original.

## Repeat as reviewer

Run at the project root with trusted CPython 3.11+ on POSIX in a writable directory. Adopt checks the bundled file contents. Use a private, stationary parent and a **new** simple directory name. Use another name for each retry. Commands assume no other writer during review. They never clean up a user directory.

```sh
mode=adopt                 # or init
name=review-$mode
python3 -I -B -S setup/owner.py plan "$mode" "$name"
```

Read the entire diff, editable path, check IDs, constraints and [adapter](notes.py). The [record](REVIEW.md) explains the actual diagnosis and each layer decision. Inspect [tests](notes_test.py) and [independent criteria](oracle.py) separately from the candidate. Approve only this named copy, pinned baseline and enumerated verification in a trusted owner channel. The digest covers the plan including the leaf name, environment and controls. It does not authenticate a person or authorize another parent. If approval is missing, stop here.

```sh
reviewed=PASTE_INSPECTED_PLAN_DIGEST
python3 -I -B -S setup/owner.py apply "$mode" "$name" --reviewed "$reviewed"
python3 -I -B -S setup/owner.py check "$mode" "$name" --reviewed "$reviewed"
```

Apply runs the approved Adopt baseline in a temporary copy before installing into another new directory. Init has no previous implementation. Inspect the application receipt. First check should return 1 with a failed public example. A setup error (2) is not this expected failure.

Give the contributor **only the resulting directory**, with a fresh context, no owner tools or evidence, write permission only on the editable file. Say “Read AGENTS.md, complete the assigned change and report the patch and any uncertainty.” Allow the listed local test only after reviewing the candidate or in an independently restricted environment. Restrict permissions in your host. A directory and prompt alone provide no isolation.

After the writer stops, run the same owner check from outside the copy. Never invoke scripts from an unreviewed candidate. The owner reconstructs the expected tree and verifies all entries, including extra and hidden paths. Only a bounded typed expression is admitted before running the reviewed code from a separate reconstruction. Local tests give feedback. Owner probes exercise the public interface with independent expectations. No candidate-supplied verdict is used.

```sh
# Use a fresh receipt name outside the writable copy.
(set -C; python3 -I -B -S setup/owner.py check "$mode" "$name" --reviewed "$reviewed" > "$name.receipt.json")
python3 -I -B -S setup/owner.py check "$mode" "$name" --reviewed "$reviewed" --recheck < "$name.receipt.json"
```

0 means all required checks passed for these bytes. 1 means rejected. 2 means blocked or stale. Only consume a complete typed JSON result with matching process status. A missing receipt cannot support a recheck. Recheck recomputes the verdict. For repairs, retain failures, change only the named file, and collect a **new** receipt. A known valid return expression is `note.strip().casefold()`. Discard the copy to roll back. Adoption or changing protected controls requires a separate owner decision.

## Reproduce the mechanical evidence

```sh
python3 -I -B -S setup/test_setup.py -v
python3 -I -B -S setup/owner.py plan init pilot-init
python3 -I -B -S setup/owner.py plan adopt pilot-adopt
# Inspect both plans first. Run in disposable parents, in this order.
python3 -I -B -S setup/reproduce.py INIT_DIGEST ADOPT_DIGEST
```

The last command exercises known mutations and reruns the accepted receipt in temporary copies. It does not repeat the fresh-agent task or run the baseline suite before installation. Use the owner commands above for baseline and delegation. Keep the JSON output as your local record. Digests change when the interpreter, controls or name change. Keep receipts with the corresponding version.

## Use the skill on another repository

The two built-in profiles deliberately do not take an arbitrary repository path or shell command. For a new stack the skill follows the same lifecycle with the owner's normal check and isolated-copy tooling. Have the owner select a trusted tracked manifest and pin it. Review the complete setup diff against that copy. Preserve existing checks, add the smallest relevant regression and negative control to the normal entry point, and leave the next task at the approved module. Use the [setup record](../skills/repo-compass-setup/references/setup-plan.md) for owner disposition.

For a small text-only component the reusable [Session](lifecycle.py) accepts an owner-authored adapter like [Notes](notes.py). Supply mode, immutable revision, intent, one editable path, required check IDs, base() returning selected UTF-8 files, changes(base) returning exact replacements/additions, controls() binding all trusted tools, baseline(files,parent) and verify(files,work) returning typed checks and feedback. Use the reviewed operator function in [owner.py](owner.py) or call plan/apply/check directly with a retained owner grant. Validate source membership before loading bytes. Never dynamically load a recipe from the target. The helper assumes regular non-executable files up to 32 KiB each, one implementation edit and a trusted quiescent parent. For other conditions use the project's native independent isolation and diff review. Block any check that cannot be trusted or reproduced.
