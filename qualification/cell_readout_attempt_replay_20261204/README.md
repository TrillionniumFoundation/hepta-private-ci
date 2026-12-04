# Retain failed admitted readout attempts

## Result

This change closes one in-memory training-attempt replay defect on top of
[Cell integration #8000](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8000),
whose exact base commit is `3a001eaa79bdfc149d42afbd3120a327c80a1939`.

The diagonal readout learner previously retained only `Candidate` and `NoUpdate`.
A fit rejected for excessive retention drift or an invalid parameter left the
same learner eligible to fit again. Changing the parameter mask after a failed
fit could produce a candidate under that same admitted dataset. The native
baseline test reproduced precisely that transition: training both channels
failed a retention probe, and retrying only the unaffected channel returned a
real candidate instead of `CommitConflict`.

The learner now retains the `Result` of its first numerical attempt. An exact
request returns that result without refitting. A different request conflicts.
Preflight errors still allow correction before numerical work begins. Failed
fits retain no candidate artifact. The retained candidate clone remains inside
the original elapsed-time cap; the two successful return copies keep identical
original elapsed and work counts. This does not turn the cap into preemption.

## Native evidence

`native_evidence.tar.xz` contains the complete stdout/stderr logs, command
receipts, source inventory, historical test inputs and final patch. `receipt.json`
pins the archive and source hashes. No GPU training was run. Every audit process
was configured with one CPU and 4 GiB memory; existing source, caches and other
jobs were preserved by using independent copies.

| Stage | Observed result | Runner elapsed |
| --- | --- | ---: |
| Exact old implementation plus regression tests | 2 failed, 0 passed, 374 filtered out | 32.495 s |
| Initial implementation compilation | failed: an existing private-field assertion needed `Ok(...)` | 27.760 s |
| First corrected implementation | 376 passed, 0 failed, 0 skipped | 43.652 s |
| Final implementation preserving the prior clone timing boundary | 376 passed, 0 failed, 0 skipped | 43.504 s |

The final package's test execution itself took **13.858 seconds**. The first two
assertions failed on the actual Rust implementation, not a Python model of it.
The first successful implementation was amended after independent review found
that a refactor had moved the candidate clone outside the measured fit interval.
The final run verifies that corrected implementation. All intermediate outcomes
are retained, including the compile failure.

Final native command, run from `codex-rs`:

```sh
just test -p codex-hepta-neuron --locked --offline --test-threads 1
```

The original regression run used the same command plus this filter:

```text
test(failed_admitted_readout_attempt_cannot_be_replaced_by_a_new_mask) | test(retention_drift_weight_limits_and_out_of_range_solution_leave_no_artifact)
```

`just fix -p codex-hepta-neuron --locked --offline` and
`just fmt --base HEAD` were run after the final tests. Their exact results and
before/after file hashes are in `fix-fmt-v3.receipt.json` inside the archive.
Tests were not repeated after that final formatting pass.

## Source identity

The isolated native source was compared against every Git blob at the pinned
base, excluding the seven published files under
`qualification/cell_main_integration_20261204/`. All **11,669** remaining entries
matched before adding the regression tests. The inventory records sorted
`[relative_path, git_blob_sha1]` pairs; the SHA256 of their compact JSON is:

```text
c9763ce4face4d4d6a1d0b4782e1e998756b3d55f6c5426ac41f0d7fb6294bea
```

The existing native cache was copied independently (133,644,498 logical bytes),
not shared for mutation. Its previous source had only one publication-time
allowlist difference and one untracked JUnit result; the new source corrected
the allowlist and excluded that result before the full inventory comparison.
The source snapshot's local Git commit is not represented as the upstream
commit: byte matching provides the binding. Rust 1.96.0 and the existing
repository `just`/nextest path were used without dependency changes.

## Scope of closure

This is one bounded learner-instance correction. Reconstructing a learner or
restarting the process still requires the host to enforce durable source
admission, single-attempt accounting and replay. No publication capability,
runtime adoption, source consent, cross-user gain or payment authority is added.
Both successful and failed results remain proposals under the existing
`DENY_ALL` boundary. The elapsed-time check still occurs after bounded work.

The package regression does not qualify the entire workspace, Bazel builds,
all capture binaries, distributed deployment, a learned foundation model or
post-publication CI. The broader source audit notes are in `AUDIT_SCOPE.md`.
