# Setup plan and adoption record

One scoped setup at a time. Keep this plan outside the target unless the
owner wants it versioned.

- **Mode / destination / base:** adopt or init; isolated copy; revision (or
  empty state); expected writable paths and excluded areas.
- **Intent:** what a future coding agent should be able to change safely.
- **Observed:** repo structure, guidance, local check, CI wiring and test
  prerequisites. Cite paths and lines; mark inference and unknowns.
- **Keep:** effective controls and the entry points using them.
- **Change:** concrete gap; the narrowest change that covers it; every file
  to add or edit; why a mechanical check or a human decision is appropriate.
- **Defer:** out of scope, unresolved risks, and the reason not to automate.
- **Apply:** confirmation and scope. State who authorized the isolated trial;
  a proposed patch or digest is not authorization.
- **Proof:** tested revision or patch, command and actual outcome for the
  baseline, accepted case and rejected case; note which environment or
  fixture prerequisites were verified. Confirm the final diff and record
  skipped checks explicitly.
- **Rollback / adoption:** how to discard the isolated setup without
  touching the original; what the owner would review before adopting it.

For each L0–L8 record keep/change/defer, evidence, owner and remaining risk.
Use [one completed record](../../../setup/REVIEW.md) for the level of detail.
Record baseline, reviewed setup and candidate separately. Bind each check to
the selected revision, setup and candidate digests, control versions, runtime,
inputs, result and missing evidence. Record any fresh context and limitations.
Do not promote a declared command, missing result or unreviewed exception.
