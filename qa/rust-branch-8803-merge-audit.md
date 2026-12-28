# Rust branch #8803 merge review

## Scope and status

- Incoming branch commit: `a9d6327fa7f6d7a60a984bd3563ee92de5088e7f`.
- Candidate parent: `651d4f14b456de6fad7a12f8cef55c2d0bcda503`.
- All 126 add/add index conflicts were reviewed and resolved. The adjacent JSON records per-file source decisions; it also records a supporting nonconflict guard change.
- No remote refs or protected HIA branches were changed by this review.
- This is a source merge candidate. It is not a claim that every restored file is reachable, that all features work, or that the branch consolidation is finished.

## Composed behavior

- Selected-artifact cached guards retain exclusive expiry and current selector checks while also enforcing the existing token/issuance checks and unchanged artifact-owner trust. A trust-rotation denial regression is registered in the current suite.
- The complete-provenance original-read service entry delegates to the existing complete-provenance constructor, retaining its mandatory withdrawal-floor and observation fences.
- Automation migration preflight rejects foreign-owner task rows even when metadata names the requested owner. Current migration lineage reconciliation stays intact; the new regression checks preserved full migration history and task facts.
- Legacy V3 exit records retain exact V2 serialization compatibility and bind the complete modern observation. The active current Unix witness codec supplies bridge conversion and descriptor-bound acknowledgement. Recovery preserves modern launch/absence gates and pending Kill ownership; it requires the exact secondary observation before removal or lifecycle changes. Missing or substituted secondary records fail closed rather than using V2 cleanup.
- Five new real-journal exit regressions cover importing an exact existing observation, secondary ACK retries, retry after unlink ACK failure, absent/substituted secondary denial, and a different full lifecycle successor.
- The Cell runtime fixture performs the real stopped-owner image preparation through the existing test support, then supplies its separately signed V4 fixture frontier before the ordinary runtime starts. No production startup gate was relaxed.
- Current V2 execution/retry coverage and Windows private token filesystem characterization are preserved. Additive donor digest-binding, public-factory refusal, native reconciliation-marker refusal, V2 publication substitution, and restart-budget tests are retained.
- The incoming hepta-agent-components Cargo manifest named an integration test that existed only under rollup-rescue. Its test and common fixture are restored to the actual Cargo paths, with the repository assertion dependency; the feature still needs real compilation and execution.

## Validation performed here

- The normal Git merge has no unmerged index entries.
- `git diff --cached --check` passes.
- The added component Cargo manifest parses, and its explicitly named test path exists.
- The changed active source areas contain no conflict markers.
- Rust, Cargo, just, and Bazel were unavailable in this executor. Formatting, compilation, clippy, nextest, and Bazel lock verification were not run here and remain required on the execution host.

## Required execution and remaining integration work

Run the repository formatter and scoped `just fix`/`just test` for the changed active packages, including supervisor, learning-artifacts, automation, infer-core, types, and agentd. Run the restored component test with its `frozen-generator-wire` feature on Linux, plus the Windows token tests on Windows. The Agentd real-run test requires the existing actual Codex binary fixture.

The incoming branch also restores many rollup-rescue files and unregistered source modules. Their presence preserves source history only. Audit their active module/Cargo/Bazel registration and current API compatibility before counting their behavior as integrated. In particular, the old restart_lineage runtime references fields absent from the current runtime, and the duplicate observed_exit_witness source is not independently registered: its useful bridge methods were composed into the existing active codec instead.

Because workspace manifests and Cargo.lock changed, run the repository Bazel lock verification/update gate and review any resulting drift. Keep real Linux, macOS and Windows qualification failures visible; do not replace them with source-presence counts or disabled tests.
