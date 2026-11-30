# Current-use callback prerequisite for native CrossOwner reuse

## Implemented boundary

The existing owner-read preview can now run a host-owned synchronous admission callback immediately before its final real clock sample. Validation still checks all original A provenance, B current source/evaluation/selection, current trust and original artifact publication. The callback runs while the two original writer locks are held; no writer guard crosses a Memory await.

The public preview entry retains its existing behavior and calls the internal helper with an empty callback. The later sole native owner supplies its actual Fleet/cancellation admission check. A callback failure propagates before model use. Signature and grant windows are sampled after the callback, so callback latency cannot extend already verified authority.

The fixture registers its existing source owner with a real Fleet manifest before opening that source's CognitiveStore. This keeps the actual Fleet complete for the later runtime composition.

## Scope and provenance

**5 source files, +111/-13 lines** by the retained diff (72 production additions, 39 test additions). Actual Git numstat is checked at publication. Evidence files are separate.

The canonical parent is #7576, commit 4e5b918e2f0b5779bb69671ff8146c9643d5979c. All five preimages are exact files from that scope. The isolated validation context also retains the separately published c3b cache repair, as recorded in its full source manifest; this draft does not add that repair. This is not a claim of current main or full-head CI success.

The three production files and the complete Fleet fixture match the frozen 41-source native/Capture combination byte for byte. The existing clock test is newly specialized here: it uses the actual admission callback, not the earlier delayed-work placement. The native test-module registration is deferred to the later native-owner stage.

## Actual independent validation

The original eight real-component cases ran: **8 passed, 227 filtered**, all 23 tracked source identities unchanged. Real Memory, original durable Ledger/witness owners, artifact publication, sealed evaluation and opaque selection are used with explicit test keys and deterministic synthetic evaluation data.

For each original clock domain, the test signs evidence while live, invokes the actual callback, records that it ran, performs real synchronous elapsed work in it, and verifies that the final newly sampled clock refuses the expired proof. Original signature timestamps are never shifted. Long-lived original evidence still succeeds after both negative controls.

Scoped just fix exited 0 and restored its two unrelated inherited proposals. Canonical just fmt covered the five exact target paths and exited 0. Tested and final source identities are separate; no behavioral tests were rerun after formatting. Raw logs and the input source bytes are archived losslessly.

## Following layers

This prerequisite separates the synchronization change from the bounded native owner configuration/resident-cache/typed-reply implementation. The complete historical 41-source combination separately passed 27 library cases, a fresh CLI build and one original public-driver case, followed by strict await/unused lint, fix and format. Those are a different source epoch and are not substituted for this draft's eight-case gate.

The separately published relation-material first slice (#7582) remains a staged replacement for definitions in the larger #7558 draft; do not blindly duplicate its types into this branch. The final unified caller must preserve the native module registration while importing this improved clock-test body. An exact test-only delta for that handoff is retained in the qualification artifacts.

No production signer, source grant, effect or FinalUse permission is created. Memory withdrawal remains non-atomic across its database and the two Ledger owners. External B FinalUse, real-user utility and useful-work settlement remain open.
