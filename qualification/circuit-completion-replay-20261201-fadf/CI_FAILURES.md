# Circuit replay CI failure and repair

This records the first hosted attempt for PR #7784, candidate `a3cd99ebf663d2e0ac7cb946057c60c7b13fd09f`, based on `a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4`. The original failed attempt remains failed.

## Original observations

Scoped run [46575974028](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46575974028), job [142398418851](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46575974028/job/142398418851), checked out the exact candidate. The original production blob was substituted while the candidate's three integration tests were retained. Compilation completed. Nextest then reported **1 passed, 2 failed, 0 skipped**, with the two intended `StaleFence` panic messages. The baseline command returned 100 after 168.432297043 seconds, including compilation; the nextest test-body summary was 0.163 seconds. These are engineering test costs, not training or inference performance.

The qualification stopped immediately afterward at `baseline: missing fresh JUnit report, not a test result`. It never reached candidate all-targets testing, `just fix`, or `just fmt`. The finally block restored the exact candidate production blob. The archived final diff and status were empty. There is no retrospective JUnit pass for this attempt.

Blocking run [46575973965](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46575973965) checked out merge ref `4f80042c83d577bed66ea54aef5c3c3eb548d5c6`, which names the same candidate and base. Rust format job 142398677212 and repository format job 142398572966 both reported Rust formatting differences in the two Circuit files. Ubuntu Clippy job 142398573650, Windows job 142398573516, and macOS job 142398573896 each rejected the same `expect_used` in the unannotated `terminal_definition` helper. These are separate failures; none is described as a passed gate.

The original artifact is retained byte-for-byte as `failed-46575974028/ORIGINAL_QUALIFICATION.zip`: artifact 15453600168, 63,782 bytes, SHA-256 `1a870e90097d049fc178485ca1ec81f44dca5a3926b8ddf688d391b81a25e0ab`. All six complete decoded job logs are retained losslessly as gzip files. `failed-46575974028/READBACK.json` binds their compressed and decompressed hashes, API metadata, archive members, and the original result document. Every added evidence blob is under the existing 512,000-byte limit.

## The two JUnit configuration errors

The actual runner installs Nextest 0.9.103, and the repository's `just test` forces profile `local`.

1. The repository enabled `junit.path` only for profile `default`. In the exact [0.9.103 JUnit implementation](https://github.com/nextest-rs/nextest/blob/cargo-nextest-0.9.103/nextest-runner/src/config/elements/junit.rs), a custom profile's optional path is selected without falling back to the default path. A `local` profile with no `junit.path` therefore disables reporting.
2. The exact [0.9.103 default configuration](https://github.com/nextest-rs/nextest/blob/cargo-nextest-0.9.103/nextest-runner/default-config.toml) sets `store.dir = "target/nextest"`. The [profile implementation](https://github.com/nextest-rs/nextest/blob/cargo-nextest-0.9.103/nextest-runner/src/config/core/imp.rs) joins it to `workspace_root` and the profile name. It is independent of `CARGO_TARGET_DIR`. The old qualification script searched under the separate Cargo build directory.

The repair explicitly enables `[profile.local.junit]` with `path = "junit.xml"`, reads `codex-rs/target/nextest/local/junit.xml`, records the actual build/report paths, and pins the configuration blob. No timeout, retry, filter, test group, default profile, or test command is altered. The report is still removed before each run. Fresh XML, the complete nextest summary, exact baseline failure names and panic messages, the expiry control, and the complete candidate crate are still required. Missing or inconsistent reports remain fatal.

## Source repair and validation boundary

`terminal_definition` now returns `Result<CircuitDefinitionV2, TaskFlowError>`. Its two test callers retain the same `expect("terminal definition")` check inside their `#[tokio::test]` bodies. No lint is suppressed and no test assertion is removed.

The actual formatter result and final candidate source/configuration pins are recorded in `CI_REPAIR_PREPARATION.json`. The hosted qualification must still run the same baseline reproduction, the complete candidate crate, `just fix -p codex-hepta-automation`, and `just fmt --base` with no tests afterward. A formatter change fails and preserves the diff for a new source epoch. A syntax check or a formatter success is not a native test pass. Interrupted earlier local compilations remain UNKNOWN.

This repair does not recover expired Claimed activations, authorize TaskFlow effects, validate external Fleet authority, learn Circuit topology, or prove useful training.
