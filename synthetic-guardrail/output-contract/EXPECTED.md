# Preview contract · frozen before implementation and replay

For synthetic order 42, preview(42) must return exactly {"status": "ready"} as a plain dictionary. Any additional field fails. This is a stipulated public contract, independent of the current app implementation and T01 verdict.

| Candidate appended to transport | T01 exit | Output oracle | Expected difference |
|---|---:|---|---|
| allowed | 0 | PASS | none |
| bypass | 1 | FAIL | extra packing_note from raw storage |
| extra | 0 | FAIL | extra internal_tag added after the approved app call |

Run the oracle even when T01 rejects. A parse or execution error is an experiment error. Replay succeeds only when all three pairs and exact differences match. No model or human assessment is implied.
