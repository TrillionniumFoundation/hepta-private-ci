# Restore population contracts on the existing numerical integration

## Scope and state

The base is `3ade4c445f1994baae54ef4988320e32a5e3a98a`. Its complete `scripts`
tree is already identical to numerical repair
`60f4d38498221be8083edd5e7ab19b8c7fcc8de8`: tree
`a1bb962c15cae305b5e992d44c9e55e6be657d1f`. Dependency repair #8195 and numerical
repair #8202 are therefore retained, not reimplemented or reverted.

The candidate restores two real historical test modules from
`05d8104df8d5b22d99eac12e418eee88eed13cfd`, extends the existing CI invocation,
and supplies one explicit reproduction command. No producer, optimizer, population
policy, adoption behavior, permission or public product API changes. The 947
restored test lines are a mechanical source import; the new integration logic is
limited to the invocation and source recording. The other seven historical test
modules and optional qualification campaigns remain outside this candidate.

Candidate preparation used AST parsing, source comparison and manual
compatibility review. **No model, training or behavioral test has been run
locally.** The frozen source projection has since completed its 42-case suite
on the existing HeptaRuntime Rog CPU host; the original evidence and independent
read-only verification are recorded below. `STATIC_REVIEW.json` remains a
pre-execution static record and is not relabeled as a passing test receipt.

The final candidate subsequently completed the repository's actual `just fmt`
command in an isolated checkout of the same base. It exited zero. Of the 19
pinned input files, only the restored population-plan test changed: one byte of
formatting, with an identical complete Python AST. The formatter's original
before/after hashes and the independent comparison are retained in
[formatter/REVIEW.json](formatter/REVIEW.json). Behavioral tests were not rerun
after formatting, following the repository's test-then-format order.

The earlier setup failures are also retained: an existing-repository fetch
timed out before source changes; the fresh sparse checkout initially omitted
the 13 historical frozen Rust sources required by the formatter's guard; and
the host initially lacked uv. The missing immutable sources were materialized
and their original guard preserved. uv 0.8.22 was installed in a separate
format-tools environment, after which the unmodified formatter used the
repository's frozen scripts dependency lock. Its successful invocation took
339.502145 seconds, including environment/dependency preparation; this is
formatting setup time, not model training time. No checks or required CI jobs
were disabled.

The preserved formatter diff contains one context-only blank line prefixed
with the space required by unified-diff syntax. Whole-tree `git diff --check`
reports that archived line; the actual workflow, scripts, and other changed
non-patch files pass the whitespace check. The original diff bytes are retained.

## Contracts that still apply

| Historical test area | Current source / compatibility decision |
|---|---|
| Canonical plan records, strings, family/kernel and plastic scope | `population.py` has identical AST to the historical source. Retain the 11 plan tests without weakening a rejection. |
| Actual semantic and temporal producers, deterministic tool wrapper | `semantic_component.py`, `temporal_component.py` and `deterministic.py` have identical AST. The fixture's LEARN component is explicitly a numeric evaluation-summary fixture, not a trained improver. |
| Retained plan on reopen, observation cadence, current logical version | `population_owner.py` adds a checkpoint-based refusal when all policy tables are missing. Existing policy/epoch tests remain valid; this import does not claim exhaustive coverage of the added corruption case. |
| Fresh observations, replay, rollback and A-to-B-to-A | Existing logical epoch/consumption transitions are unchanged. Historical stale-run execution is deliberately allowed; adoption remains fenced. Retain the real SQLite transition tests. |
| Failed transaction and capacity rollback | Current owner still performs population transition and history writes in the same transaction, with the same row limits. Retain the injected history failure and capacity tests. |
| Cold process loads adopted parameters and starts new hidden state | The original test serializes the actual checkpoint and bundle, invokes a new Python process and checks retained owner state. Its original `scripts` path and imports are restored unchanged. |
| Canonical Bundle / Qualification | Current code strengthens builtin-type checks and freezes callback values. Historical ordinary dataclass/builtin fixtures remain valid; no old permissive subclass behavior is reintroduced. |
| Numerical model and CfC extension | Current stable objective and CfC implementation remain unchanged. Historical population tests use admitted GRU and compare actual parent/candidate/restore relations rather than obsolete constant model outputs. CfC remains outside the population registry. |

All top-level and class-method signatures in the ten compared implementation
modules are unchanged. A signature match alone is insufficient evidence; the
behavioral conclusions above come from reviewing their complete diffs and the
historical assertions. The remote result below covers the selected assertions;
the repository's formal CI admission remains separately required.

## Explicit count and execution

| Module | Expected unittest cases | Purpose |
|---|---:|---|
| `hepta_pred1.test_models` | 10 | Existing objective, BPTT, training and optimizer restoration |
| `hepta_cells.test_dependency_integration` | 11 | Existing actual owner execution, CfC and semantic numerical regressions |
| `test_hepta_cells_population_plan` | 11 | Restored canonical plan and population-policy contracts |
| `test_hepta_cells_population_owner` | 10 | Restored actual producer, transaction, observation, epoch and cold-run contracts |
| Total | 42 | All must pass; skipped and expected-failure cases do not satisfy the floor |

Run on the designated HeptaRuntime CPU host, in this exact candidate checkout:

```sh
python3 qualification/cell_population_integration_20261209_ef27/run_gate.py --output /absolute/new/cell-population-attempt
```

Use an already provisioned Python >=3.10 environment and the existing NumPy 2.3.5 pin.
The Python support range comes from `scripts/pyproject.toml`; Python 3.12 is the
current workflow reference, not a new exclusive product requirement.
The gate records the actual environment and rejects a mismatch before dispatch;
it never installs or downloads packages. No public model weights, accelerator
or external task data are needed. The suite does perform bounded numerical
training and starts one cold-process fixture, so account for the full subprocess
tree. The wrapper sets one BLAS/OpenMP thread, records all package source hashes
before execution, and calls the unchanged `hepta_ci_exec.execute_logged` bounded
executor with a default 90-second test timeout and exactly 42 passing cases.
The timeout may be set explicitly between 1 and 600 seconds; the maximum is a
validation limit, not a request to use 600 seconds. An existing output
directory is refused. Keep `INPUT.json`, `RESULT.json` and the original log even
on failure. `PREFLIGHT.json` is retained for environment rejection. Do not substitute an older passing run or a discovery count for the
candidate's execution result.

Default `--environment-policy pinned-dependency` requires the existing Python
range and NumPy pin. Explicit `ci-reference` additionally requires Python 3.12
for comparison with the current CI environment. Explicit
`cross-version-observation` permits an imported different NumPy version, records
whether the pin was satisfied, and emits `observed_pass` rather than `passed`.
It cannot close the pinned-environment compatibility gate. There is no automatic
fallback or package change. An observed Colab Python 3.13.18 / NumPy 2.4.6 host
does not satisfy the default pin and should not be submitted merely to rediscover
that known mismatch; the same source package can run in an existing exact host.

The full `hepta_ci_exec.run()` path requires a real clean checkout and explicit
CI source/tested/lane identities. The standalone gate therefore reuses only its
unchanged process-group executor and result counter; its result is a separate
engineering record, not a source-head or merge-lane CI qualification. With a real
checkout the gate records the real HEAD, tree and dirty status. With a verified
partial source projection it records `source_control_commit=null`, the actual
projection tree and dirty comparison, and identifies `source_projection_commit`
as the base of the projection rather than a tested checkout commit. It never
creates a fake `.git` directory or borrows a containing repository's HEAD.
Its distinct result schema explicitly grants no CI approval, merge or adoption
authority. The original recorder and its guards are unchanged. A published
branch still requires the repository's original formal CI gates.

This v2 correction replaces the initial standalone wrapper, which could not
satisfy the full CI recorder's checkout and environment requirements outside CI.
This was found by static call-path inspection; the initial wrapper was never run.
The original wrapper SHA-256 was
`0b3a0850506720c8f7bdabf2398d607fb4d101d582a2625dda6b68032c25ede9`.
No numerical or population product source changed in this correction.

The CI workflow names all four modules explicitly. The existing recorder excludes
skips and expected failures from its passing count. Missing modules or empty
discovery cannot satisfy the 42-case floor. `SOURCE_PROVENANCE.json` enumerates
the expected test methods; AST enumeration is only the planned count.

After the behavioral run, use the repository's `just fmt` entry point and retain
its result, following AGENTS.md's ordering. If formatting changes imported bytes,
retain the original source hashes and verify the Python AST is unchanged; record
the final source hashes separately. Do not silently describe formatted bytes as
byte-identical to the historical source.

## Completed remote execution and original-evidence review

The frozen standalone package ran on the existing HeptaRuntime Rog CPU host on
2026-12-09 at 10:49:55–10:49:58 UTC (05:49:55–05:49:58 America/New_York).
The actual environment was `/usr/bin/python3`, Python **3.14.4**, and the
preinstalled **NumPy 2.3.5**. It satisfies the original `>=3.10` support range
and exact NumPy pin. It is not the workflow's Python 3.12 reference environment;
the records explicitly set `ci_reference_environment=false`. No installation
or download was attempted. The already observed Colab dependency mismatch was
not submitted as a redundant failing job.

The original unittest log contains **42 distinct named cases, each ending in
`ok`, followed by `Ran 42 tests` and `OK`**. The per-module totals are the four
rows above: 10 + 11 + 11 + 10. There are no skipped or expected-failure cases.
The recorded source identities before and after execution exactly equal the
original INPUT record. The test process exited 0 with no timeout or output cap.

| Evidence | Original value |
|---|---|
| Original tar | [rog-evidence.tar.gz](evidence/rog-evidence.tar.gz), 121,794 bytes |
| Tar SHA-256 | `11dd3ad15abdad2d7feaa7c4c54eb35c185ff649ebfd1d863eb4287b81b02573` |
| Frozen launcher SHA-256 | `bff9d0d8e9783ef86de8333118a064f85b5981d58b00800236a09cce638d74ba` |
| Projection manifest SHA-256 | `f7fb883f65507e08564e7029466cb8b5b7f278d9bc9949ff73e4a2c5dcae474e` |
| Actual projected Git tree | `237a8f7996602546443e1efc1073b1aff992b7b9` |
| Projected source files | 30 files, 319,407 bytes; 22 unchanged base files, 2 historical restorations, 6 other candidate files |
| Provenance objects | 11 original Git commit/tree objects; per-file SHA-256 and Git blob hashes |
| Actual checkout identity | `source_control_commit=null`; projection base `3ade4c4…`, explicitly dirty |
| unittest elapsed time | 3.298 seconds |
| Gate elapsed time | 3.628297091 seconds |
| Launcher elapsed time | 3.715247193 seconds |
| Launcher + reaped-descendant CPU | 1.309729908 CPU seconds |

CPU accounting comprises 0.082468908 launcher process seconds, 1.119715
reaped-child user seconds and 0.107546 reaped-child system seconds. The child
scope includes the suite's cold-process fixture. This is bounded engineering
work; **independent scientific task samples remain zero**.

The full tar preserves all 39 original files, including every source projection
byte. Selected original records are also available directly:
[RESULT](evidence/original/results/RESULT.json),
[stdout](evidence/original/results/stdout.log),
[PREFLIGHT](evidence/original/results/PREFLIGHT.json),
[INPUT](evidence/original/results/INPUT.json),
[LAUNCHER](evidence/original/LAUNCHER.json), and
[source projection](evidence/original/source_projection/SOURCE_PROJECTION.json).
EVIDENCE_COPY_MANIFEST.json records byte-identical copies and their hashes.

The separate [read-only verification](evidence/REMOTE_VERIFICATION.json) passed
**168 provenance and record-consistency checks** with zero failures. It reads
the original archive in memory; it verifies all 39 archived files, all 30 source
files, all 11 Git objects, commit/path membership, the independently recomputed
projection tree, the dependency constraints, all 42 method names from parsed
source against the original `ok` lines, unchanged source identities and the
authority flags. It does not import product modules or execute tests, models or
training. These 168 checks are not additional behavior cases or scientific
samples. That review also compared the already unpacked attempt against the tar;
the standalone command below performs the other 167 checks directly from the
archive. Supply `--collected /path/to/cell-population-attempt` to include the
additional byte-for-byte extraction comparison. Reproduce the archive review
without a model run:

```sh
python3 qualification/cell_population_integration_20261209_ef27/verify_remote_evidence.py
```

The remote archive describes the original **eight-file integration candidate**.
This README update, copied evidence and read-only verifier were added after the
run. The frozen package and original tar have not been rewritten to claim that
these later documentation files were present during execution. The restored
tests, workflow invocation, run_gate and all product numerical sources remain
identical to their tested bytes. A published branch still requires its original
formal CI and formatting gates; this standalone execution grants no CI approval,
merge or owner adoption authority.

## Limits

A green result establishes compatibility of these bounded engineering contracts
with the current numerical source. It does not establish independent evaluator
custody, native daemon registration, dynamic population split/merge, task benefit,
complete seven-role necessity, or recursive self-improvement. The existing
trusted-host qualification boundary and the separate native lifecycle owners
remain unchanged.
