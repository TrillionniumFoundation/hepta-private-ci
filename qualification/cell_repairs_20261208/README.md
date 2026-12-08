# Cell runtime repair evidence — 2026-12-08

These records accompany four concrete repairs on base
`ba31fbf3e0e0f63bb123a686159cf2077d76e068`. They establish the specific behavior
below; they do not qualify seven biological cell types, an adopted learned
policy, or recursive self-improvement.

## 1. Restore the missing temporal dependency

`PopulationPolicy.describe` imports the temporal component even for a population
whose actual operations are semantic or deterministic. The branch omitted
`hepta_pred1.models`, so ordinary population creation failed with
`ModuleNotFoundError` before it could execute a cell. Three reference files were
restored byte-for-byte from `3959aac6829a345ef674b7901cbdd62316305d89`;
`scripts/hepta_pred1/SOURCE.json` records their provenance.

The added integration tests execute actual SQLite-backed owners and verify
committed, state-applied receipts; exact semantic and deterministic results;
temporal state advancement; and cold reopen/replay without another provider
call. Six reference gradient/state tests plus three integration tests pass:
**9/9**, 0.583 seconds. Four original temporal-reference probes (two seeds and
two kernels) also pass. These are software checks, not new task-benefit trials.

The local tested commit `4520edb727773c78c81dd72d350d2b3abc4505d5` and published
commit `06849ac13e325a3d5df67d8a07fffa0da85b38e9` have the same tree:
`e66d768e117af561b5929f4914bb1df0aebfabf0`. The separate commit identities reflect
publication metadata, not different source. Formatting completed after testing;
tests were not rerun afterward.

## 2. Make the existing CI execute the population regression

The existing architecture workflow now runs the nine-test command in both its
source-head and base-merge lanes when the cell package is present. The guard
depends on `scripts/hepta_cells/**/*.py`, not on the missing dependency or the
new test file, so deleting either cannot silently disable the check. It uses the
repository's command recorder with `--minimum-tests 9` and the existing pinned
NumPy requirement.

Local execution of the exact workflow command records **9 passed**. A command
that exits zero after only six tests is rejected, and removing the dependency
produces four errors and is rejected. The existing CI scope suite passes
**20/20**. These local records are not GitHub Actions results. Workflow edits
still select the pre-existing full-repository gates; no gate was weakened.

The local tested commit `7e048179aeab46d33e5971e1584bd964595498e1` and published
commit `c0582c7dab1ff15108d02a88e4bfccbf6ba755ef` have the same tree:
`135971d1a7f54f174df6262b315e6f6c0d1efd49`. Formatting completed after testing;
tests were not rerun afterward.

## 3. Preserve representable GoalError loss and gradient tails

The native binary loss and gradient incorrectly became zero for a true
GoalError label at logit +40. The signed-margin loss and label-specific residual
repair this cancellation while preserving the label's original meaning.

[NATIVE_SCOPE.md](NATIVE_SCOPE.md) records the actual-source isolated native
build, original **5 passed / 1 failed**, repaired **8/8**, source identities,
toolchains, numerical results, and limits. An intermediate shared-target build
returned the old executable; its output is retained and explicitly invalid.
The successful build used a separate target and a fresh eight-test executable.
This is not the complete Agentd or workspace test gate.

The final files were formatted and checked on HeptaRuntime Rog with pinned
rustfmt 1.96.0 after tests. A local `just fmt` attempt found no local rustfmt and
failed before modifying source; `local-just-fmt-unavailable.json` records that
failure. Mechanical comparison connects the executed source to the final
comment/whitespace-only format changes. No post-format test execution is claimed.

## 4. Bind research inference to its actual semantic source

The added source-bound research entry consumes a validated semantic observation
and candidate ID. It checks the frozen encoder, base and original checkpoint
before reading that candidate's complete 1024-coordinate signed-FP32 tensor.
The parser already checked the base; it now retains that checked identity for
the cross-module comparison. This estimate does not grant calibration, current
use or adoption authority.

[SOURCE_BOUND_SCOPE.md](SOURCE_BOUND_SCOPE.md) records the larger actual-source
native harness: source parser, process/storage I/O, model, fit and cold recovery.
The final emitted binary passes **12/12** using explicit transport/numerical
fixtures; it does not execute an encoder or a real task. Four new source-contract
tests and the formerly excluded cold-storage test are included. This set overlaps
the earlier eight-test evidence and must not be added to it as 20 unique tests.
The omitted harness dependency, default temporary-directory quota failure, and
an extra test dependency that masked the actual crate dependency boundary are
preserved. The final build removes that extra dependency and retains the
production Cargo files unchanged. Only the successful binary's
task-local TMPDIR changed for the final run; no source or assertion changed.

The five files passed actual pinned per-file formatting/checking after tests.
The local wrapper attempt and unchanged source hashes are recorded separately
in `source-bound-local-format.json`. The original numerical repair record below
belongs to its earlier stage; current source identities for this follow-up are
inside `source-bound-validation-evidence.tar.gz`.

## Evidence files

| File | Contents | SHA-256 |
| --- | --- | --- |
| `population-ci-evidence.tar.gz` | Dependency and exact workflow-command records, negative controls, four reference outputs | `0ae7120e9e3a07492f966626b9ee0b8526badaf5d34c0a30078fa17e9ea855c8` |
| `native-validation-evidence.tar.gz` | Original, invalid intermediate, and fresh repaired build/run logs; source; lock files | `e70379e68348c3df44d53944c9979f3f4b3cf4f97e858eb87f19089d4f8f2905` |
| `native-format-evidence.tar.gz` | Actual pinned formatter/check commands, final source and configuration | `45e577194fe1338a681166d0fec57a8227164da575d277af34bcfe41f73d7691` |
| `source-bound-validation-evidence.tar.gz` | Complete cross-module source, original build/environment failures, successful 12-test binary, formatter and identity records | `5cc6f820fe1d90d29ba1ce16a5b7dd6e6f72e0cfd49e05c1c6f9a2e8f62dc6d2` |

The archives retain observed outcomes, including failures. The PR remains a
draft until its normal review and repository gates are satisfied. This evidence
does not authorize production adoption of a learned model.
