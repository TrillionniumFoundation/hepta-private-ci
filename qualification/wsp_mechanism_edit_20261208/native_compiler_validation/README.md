# Native affine compiler validation — 2026-12-08

This is an executed Rust validation of the new source-bound, frozen-feature affine weight compiler in `codex-rs/hepta-neuron/src/weight_edit.rs`. It is not a checkpoint-quality experiment or full-workspace CI.

## Outcome

The final arithmetic-profile version passed **205 / 205 tests across four binaries, zero skipped** using Rust 1.96.0 on ai395. Compilation took 1.16 seconds and nextest execution took 0.303 seconds. All 11 new compiler behavior tests passed. `just fix -p codex-hepta-neuron --offline --locked` and `just fmt` subsequently exited zero. Tests were not repeated after formatting, in accordance with the repository instructions; the final source hashes are retained in `FINAL_SOURCE_MANIFEST.json` and the remote readback receipt.

The tests cover composed continuation-Q / endpoint-belief constraints, retained outputs, analytic rank-one minimum norm, contradictory targets, event/decoder incompatibility, all five source bindings, decoder temperature binding, rank-degenerate features, empty constraints, nonfinite values, represented parameter budgets, tiny updates at zero radius, huge finite features, and negative-zero preservation.

## Independent review and actual corrections

The first version passed 201 tests. Independent root review found two real numeric defects: squaring a nonzero 1e-200 update underflowed to zero and could bypass a zero-radius check; adding a zero update to negative zero could alter its parameter word. The compiler now uses a stable hypot-fold norm and preserves the original word whenever a computed delta is zero. Three regression tests were added, then the 204-test run was executed. The first run is retained rather than being replaced by the later result.

The compiler's norm check remains an F64 numerical comparison. The applying runtime owner must independently enforce any required exact-word or conservatively rounded budget. Returned semantic tags and source hashes do not authenticate caller-supplied provenance. No activation, deployment, trade, or guard authority is created by this module.

The next experiment used an actual trained fit53 checkpoint and the original native forward kernel. It exposed a third defect: the compiler's fused multiply-add dot product differed from the owner's separate products and left-to-right sum. An unchanged absolute Q target therefore caused 32 protected Q words to change by roughly one ULP. The independent protected-word check rejected that candidate before activation. V1 now explicitly uses separate binary64 products and left-to-right sums, including the final bias coordinate. A cancellation counterexample verifies that a native absolute output requires no edit at zero radius. The 205-test run follows this actual bug fix; the 201- and 204-test results and failed fit53 artifact are retained.

## Dependency-closed build scope

The local execution environment lacked Rust. An isolated ai395 workspace included the exact `hepta-neuron`, `hepta-infer-core`, and `hepta-types` source closure from main commit `494689d10dde0883f9140b9ed6c42f1c97833fac`, plus these changes. `BUILD_SOURCE_MANIFEST_V1.json` records the initial source snapshot; later changes are pinned in `SOURCE_UPDATE_V2.json` and `FINAL_SOURCE_MANIFEST.json`.

The repository's original just recipes, package manifests, lints, and applicable nextest policy were retained. Initial nextest startup failed because the full-workspace configuration mentions eight absent packages. Only those inapplicable override blocks were removed in an isolated configuration; `NEXTEST_SCOPE_ADAPTATION.json` records the exact removals. Initial `--locked` startup then rejected the full-workspace lockfile in the smaller closure. Offline Cargo metadata pruned the lock; all 27 retained packages had exactly the original main version, source, and registry checksum. The comparison and both lock hashes are in `LOCK_ADAPTATION.json`. No dependency version was upgraded.

The `just` executable was built offline from cached just 1.59.0 sources into the task's own tools directory. Build and test artifacts are isolated under `/home/qq/HeptaRuntimeTasks/wsp-neuron-edit-3a475058`; no active user worktree, optimizer, or training service was altered.

Executed command, in the isolated `workspace/codex-rs` directory:

```text
just test -p codex-hepta-neuron --offline --locked --test-threads 2 \
  --config-file /home/qq/HeptaRuntimeTasks/wsp-neuron-edit-3a475058/isolated-nextest.toml
```

Environment selected Rust 1.96.0, two Cargo build jobs, offline dependency access, and a task-specific target directory. This qualification demonstrates the modified crate and its direct dependency closure. It does not establish that the whole application workspace compiles, that a live MCP tool registers the compiler, or that any edited model improves downstream NDU.

## Evidence

- `TEST.log` / `TEST_STATUS.json`: initial 201-test run.
- `TEST_V2.log` / `TEST_V2_STATUS.json`: corrected 204-test run, untruncated and durably completed.
- `test_v3.stderr` / `TEST_V3_STATUS.json` / `TEST_FIX_FMT_V3.json`: final 205-test run and subsequent fix/format outcomes.
- `FIX_FMT_V2.json` / `fix_v2.stderr`: final lint-fix and format outcomes.
- `FINAL_SOURCE_READBACK.json` / `FINAL_SOURCE_MANIFEST.json`: final remote/local file identity.
- `BUILD_SOURCE_MANIFEST_V1.json`, `SOURCE_UPDATE_V2.json`, and the two adaptation records: reproducible build scope.

## Integration formatting

Integration into current main removes one empty final line from each of four historical log/status files. No recorded test result or status field changes. `INTEGRATION_NORMALIZATION.json` pins both byte versions and the original Git blobs at commit `2384abf2ec9250d635bf3976eb81477f29e9c2cc`, whose history is retained. Historical execution byte counters describe the original run and original files.
