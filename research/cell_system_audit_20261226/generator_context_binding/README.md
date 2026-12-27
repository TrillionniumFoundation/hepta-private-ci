# V3 empty-signal mutation-policy context binding

## Change

`generate_parameter_candidates_v3` now requires the verified mutation policy to
refer to the profile's exact artifact and complete proposal window before it
canonicalizes norms, scales or signals. The policy's own integrity check still runs
first. The two new comparisons return the existing `MutationPolicy(ArtifactMismatch)`
and `MutationPolicy(WindowMismatch)` errors.

This adds six lines of production logic and a dedicated six-test regression module.
The candidate encoding, public types, digest framing, default Rust numerical backend,
generator recomputation, owner evidence, signatures and adoption guards are unchanged.
For invalid profiles with multiple problems, an otherwise valid policy's context
mismatch is now reported before norm/scale/signal errors. No mutation is authorized.

## Why the contract supports the fix

At source commit `26eb2d635916be55600fdd1c47cc4d07d24e2805`:

- `generator_v3.rs:52` describes its policy as bound to this artifact/window.
- `parameter_mutation_policy_v1.rs:129–149` verifies policy integrity and requires
  exact artifact and window equality before authorizing an individual signal.
- The separate public `coverage_v1` module already checks the same context
  unconditionally, before signal processing, at `coverage_v1.rs:108–112`.

V3 previously reached the equality checks only through its per-signal authorization
loop. A profile with zero signals skipped that loop while still producing a context-
bound no-change ID, generator digest and coverage terminal. Its internally valid
policy could therefore belong to a different artifact or window. No actual runtime
mutation or unauthorized adoption was demonstrated; the verified defect was an
inconsistent proposal/coverage contract.

Fixed-source links can be obtained from the integrating commit. Original references:

- [V3 profile and generation](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-plasticity/src/generator_v3.rs)
- [Per-signal mutation authorization](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-plasticity/src/parameter_mutation_policy_v1.rs)
- [Existing unconditional coverage context check](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-plasticity/src/coverage_v1.rs)

## Actual regression evidence

The tests ran on configured host `ai395`, under the task-owned directory
`/home/qq/hepta-g3-context-20261226-r5o4gdjk`. The workspace contained the two exact
production source crates plus the existing research transport, with independent
temporary/build directories and one Cargo build job. Rust was **1.96.0** and
cargo-nextest **0.9.151**. `just test` invoked the exact pinned repository
`scripts/run-nextest.py`, which invoked nextest. No direct `cargo test` was used.

| Source variant | Actual execution | Result |
|---|---|---|
| Original production logic plus new test module | Six scoped context regressions | 3 expected failures, 3 passes; nextest exit 100 |
| Fixed production logic | Entire `codex-hepta-plasticity` crate | 86 passes, 0 failures, 0 skipped; exit 0 |

The three original failures independently showed acceptance of an empty-signal
profile with a different artifact, different window ID, or different window digest.
The existing nonempty rejection behavior, valid zero/nonzero signals, policy-integrity
ordering, and all four valid coverage terminals were exercised. The repaired crate's
other 80 tests also ran. These are functional regression results, not agent-capability
or learning measurements.

`just fmt` ran on the changed Rust files. The final generator diff contains only the
six guard lines and the dedicated test-module declaration; there is no unrelated
format churn. The original 62 other production files were checked byte-for-byte
against the source manifest after testing. The crate's Bazel rule already includes
`src/**/*.rs` through `defs.bzl`; no dependency or lockfile change is needed.

The 102-profile Rust/HIA qualification package remains frozen at the original source
and records its historical acceptance of the unbound empty profile. This fix has
separate evidence and does not rewrite that package or claim that its old reference
output is the new production contract.

## Preserved first failure and continuation

The first orchestration job `1a2b6ae2949-d253-3c16a` completed the original six tests
and retained the expected failing assertions. Its collector then looked for JUnit
under the task's custom Cargo target directory. The actual nextest store was under
the workspace-relative `repo/codex-rs/target/nextest/local/junit.xml`.

The initial script, its receipt, complete process output and traceback are retained.
The collector path was corrected only after that actual location was observed.
Continuation job `1a2b6b57254-d253-3c207` read and validated the already-produced
original JUnit, applied the guard, formatted the changed files and ran the full crate.
It did not relaunch the completed original tests or treat the collection error as a pass.

Final evidence identities:

- `REGRESSION_RECEIPT_FIXED.json`:
  `6823ccc51f021983cbff92bb960cf30738be10a9527f50716a9f8fd85a40664b`.
- Original JUnit:
  `8d6a98b4ae930c1c85c26d52f0fea609f89b5f789dec33c0f4ce66817c1d9e53`.
- Fixed JUnit:
  `2f8c4163f1b32bdacbd8c0fe7c2701ac386f5d3979c0a43abbc1a1b98746aac0`.

`SOURCE_IDENTITY.json` records the original Git blob/SHA256 and both final source
identities. `CONTEXT_BINDING.patch` contains the complete reviewable diff. The raw
MCP attempt ledger retains integer metadata as tool text instead of reparsing it
through JavaScript number arithmetic.

## Reproduction in a regular checkout

For the fixed production version, run from `codex-rs`:

```sh
just test -p codex-hepta-plasticity --retries 0
```

To reproduce the original failures, use an isolated checkout of the pinned base,
add only the new regression test file and its module declaration from the patch,
and run:

```sh
just test -p codex-hepta-plasticity -E 'test(generator_v3::context_tests::)' --retries 0
```

The expected original failure count is three, with the exact names retained in the
JUnit and receipt. The archived task runner is a record of the isolated-host workflow;
its absolute `just` path and archive hash describe that execution environment.
Its source archive remains retained on the remote host. It is not an application
deployment or a production HIA executor.
