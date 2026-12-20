# Owner and reviewer contract

1. Confirm an observable outcome, a disallowed example, non-goals and rollback. A source pattern alone does not establish a rule. Keep the proposal pending until an owner other than the author approves it.
2. Inventory existing checks. Before granting execution, a human reviewer separately selects trusted tooling, exact inputs, environment, limits and isolated workspace. Keep credentials and network out. No automatic grants. Record baseline revision, scope, dirty digest, command identity, outcome and any pre-existing failures. For an empty project record baseline as inapplicable. A missing run is never green.
3. Require a known good candidate and a rejected bad candidate per active check. Record their digests. Keep policy, CI, tests, reviewer tools, oracle and scoring inputs outside candidate control. Allow only explicitly reviewed implementation changes. Any other path, deletion, rename, control change or missing diff requires separate review and a new baseline. Owner approval of the candidate does not approve the controls.
4. Retain the reviewed base separately. Bind scope and byte digest, plan, permitted path, check IDs, author, owner, verifier and oracle versions. Compare a fresh base and complete candidate change map. Obtain approval and receipts from the trusted reviewer channel, never from target files or candidate self-report. Recompute before accepting. Drift, failed setup, exceptions, skipped checks or missing records block closure.
5. For a failure give the violated rule, smallest reproducer, expected and observed values and a repair direction. Keep rejected drafts. Discard the patch to recover. Recheck even a small revision. An independent oracle assesses the same submitted bytes, including rejected submissions. Acceptance only hands a result to the owner. Publishing and applying are separate decisions.

## Optional reviewer helper

The reviewer supplies the stationary POSIX root and each already-screened path separately. The card cannot select extra paths. Use only known, non-sensitive files. The helper does not detect secrets or verify Git membership. It hashes selected contents and checks citation bounds. A human checks the meaning of the claims. The preview is always pending. Optional `check_prerequisites` maps existing
check IDs to lists of single-line setup notes. Record only what is known;
omission means setup is not documented. The export binds these notes to the
preview, but does not verify availability, execute them or declare a check
passed. Record blocked setup or actual results separately through the trusted
reviewer.

The Python functions policy and decide expect a trusted caller. Bind the complete reviewed scope, outside checks and oracle to their digests. The candidate map is one approved path to full proposed content. A trusted reviewer must compute the entire diff independently. Supply a separate approval containing approved, reviewer and policy digest. A check receipt includes binding = digest([base, candidate]), policy = digest(base), oracle digest, exact results by check ID and independent verdict. No identity verification, signatures or sandbox are provided. If provenance cannot be verified, report blocked.

## Optional evidence

For consequential finite decisions, specify state variables, transitions, invariant and bounds. Retain a counterexample trace or record the explored domain, assumptions and exclusions. For runtime claims supply a trusted environment identity, version, seed, input, expected and actual result and a replay method. Treat simulated dependencies as a limit. Without those artifacts mark the layer unverified or inapplicable.
