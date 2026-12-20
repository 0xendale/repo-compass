# Scope of the local examples

The [walkthrough](README.md) runs two examples with the same validator task. Adopt starts with the packaged bundle scripts, cards, regression suite and three shop inputs. Init starts empty. The adapter in [notes.py](notes.py) fixes the file set and content digest. Inspect the setup diff before applying it. These examples do not adopt an arbitrary project automatically.

## Reproduce the review

Run [test_setup.py](test_setup.py) for the owner journey and stale evidence cases. Follow the walkthrough to generate fresh receipts with [reproduce.py](reproduce.py). The table summarizes the earlier development exercise. Counts apply to that exercise only. Use your current receipts for decisions.

| Layer | Keep, change or defer | Proof and limits across both modes |
|---|---|---|
| L0 | Change | Require unique printable notes per check after trimming and Unicode case folding. Keep spelling and order. Exclude normalization and locale tailoring. Owner decides whether duplicates should be rejected rather than merged. |
| L1 | Keep and change | Keep the Adopt call path and tests. Init supplies the same public function. Only the typed key is editable. Annotations communicate intent. N1 constrains the implementation. |
| L2 | Change | N1 in unittest discovery and the external verifier checks a restricted syntax tree. An import was rejected before runtime. This deliberately narrow policy may reject equivalent implementations. |
| L3 | Change | Public duplicate and preservation tests, existing seven Adopt regressions, Init validation smoke and an external differential check. Seven example pairs plus a 6 × 6 product, including overlaps. Starter missed 7/43. Lowercase missed 4/43. Both final patches missed 0/43. Of three known bad variants per mode one survived public checks, zero survived the combined gates. Neither reference repair was falsely rejected. |
| L4 | Defer | No stateful protocol in this transformation. The finite sample is a test, not a proof over Unicode. The legacy 512-state exercise does not certify this verifier. |
| L5 | Keep | CPython 3.15.2 ran actual local calls in temporary reconstructions. Fixed ordered inputs from [oracle.py](oracle.py) and [notes.py](notes.py), no random seed or concurrency. Each trace hash covers pairs and answers. No production simulation claim. |
| L6 | Change | Both modes rejected an ASCII-only repair on Straße and STRASSE. The receipt shows actual retained notes versus expected rejection. The single-line casefold repair passed and reproduced. |
| L7 | Change | The installed [task](agent.md) states scope, examples and what to escalate. Ambiguous owner expectations remain outside automatic decisions. |
| L8 | Keep and change | Operator retains the plan and reviewer code separately. Test weakening, extra paths and stale evidence blocked in both copies. Missing or skipped checks block in [additional tests](test_setup.py). A new policy requires separate owner review. Digests do not authenticate the operator. |

## Recovery and remaining limits

Retain the reviewer artifacts. Discard only the isolated pilot to recover the original behavior. Before real adoption, review the exact change against a fresh base, reestablish OS permissions, verify the full project environment and decide whether the constraint is appropriate. The verifier assumes a stationary parent, trusted runtime and reviewer files inaccessible to writers. It is not a sandbox for hostile code. No original checkout was reconfigured.
