# Real runtime helper component validation

## Result and scope

The unchanged runtime helper successfully built the real `codex-rmcp-client/test_stdio_server` binary, verified its Cargo metadata/artifact identity, generated its test environment, and ran the existing resources integration through the original `just test` entry point. The observed result was **1 passed, 0 failed, 0 skipped**.

This is one real stdio/resources component validation. It does not qualify the original 143-package planner matrix, the codex executable, code-mode host, infer source-built binding, or other runtime consumers. No repository source, tests, assertions, deadlines, configuration, package selection rule, or CI gate was changed for this probe.

## Exact source identity

| Field | Value |
|---|---|
| Upstream PR | #7410 |
| Upstream commit | `95d82e09d9770f13f89cff702cd66b5b35afba61` |
| Upstream complete tree | `6c576145275a2a8f0cc102fe1f887a7a023dc742` |
| Local source-only commit | `0152c04a46396ddfec564f2a59ecdbb6ea3c20d3` |
| Local complete tree | `6c576145275a2a8f0cc102fe1f887a7a023dc742` |
| Helper blob | `96ddaaa079d549c89335b9af5868105df4c23be6` |

The complete local Git tree was reconstructed and verified equal to the upstream tree. Local history is not the upstream commit history. The original execution recorder therefore received the actual local commit for both SOURCE_SHA and TESTED_SHA, with HEPTA_CI_LANE=source-head. Both build and test records report the same clean commit/tree before and after execution. `source-identity.json` records the verified overlay; `source-closure-manifest.json` binds the relevant helper, recorder, runner, manifest, lockfile, binary and test sources.

The metadata snapshot, helper build and original test used the same complete workspace at `/tmp/c157b0961ca8-runtime-probe/repo/codex-rs`. The target directory came from actual Cargo metadata: `/workspace/scratch/c157b0961ca8/native-cargo-target`.

## Actual helper and commands

The outside-workspace driver imports the exact unchanged helper. It obtains the existing plan for `codex-app-server`, selects its existing `codex-rmcp-client` owner entry, and requires that entry to contain exactly `test_stdio_server`. This deliberately scoped component selection is not presented as the complete planner invocation.

It calls the real `build_binaries(workspace, plan, record_output)` and then the real `test_environment(artifacts, ["codex-rmcp-client"], os.environ)`. No Cargo command, metadata response, artifact event, executable or environment binding is mocked.

```text
cargo metadata --no-deps --format-version=1 --locked
cargo build --locked -p codex-rmcp-client --bin test_stdio_server --message-format=json-render-diagnostics
just test --locked -p codex-rmcp-client --test resources
```

The build and original test are both run through the unchanged `hepta_ci_exec.py` recorder. The integration command keeps normal Cargo/nextest automatic binary construction; it does not use a prebuilt-test or no-build shortcut. The package's five ordinary binary targets remain discoverable.

## Preserved original test

The executed test is `codex-rmcp-client::resources::rmcp_client_can_list_and_read_resources`. It calls the repository cargo-bin resolver, starts the real local stdio server, initializes MCP, lists resources, lists resource templates, and reads the resource. All original exact object/content assertions and all four 5-second operation deadlines remain byte-identical. Nextest reported the original `local` profile, 1 test across 1 binary, and a 0.015-second passing test. That duration is a test observation, not a performance benchmark.

## All attempts and records

| Attempt | Outcome | Cargo/test dispatch |
|---|---|---|
| 01 | Recorder rejected `invalid source_sha`, exit 2 | Cargo build was not dispatched; no test was run |
| 02 build | Passed, exit 0 | Actual locked Cargo binary build |
| 02 test | Passed, exit 0; 1 passed, 0 skipped | Original just/nextest resources integration |

Attempt 01 omitted the recorder identity environment. The recorder correctly rejected it. Its full original records are retained, including their historical pre-relocation log path. Attempt 02 supplied the truthful local source-only identity; no recorder rule was changed. The records, raw metadata snapshots, full build/test stdout/stderr logs and exact outside-workspace driver versions are retained for both attempts.

Attempt 02 build: 2026-11-29T16:56:02.245703+00:00 to 2026-11-29T16:59:00.571624+00:00; original recorder duration 178.326 seconds. Test command: 2026-11-29T16:59:00.635248+00:00 to 2026-11-29T17:02:36.551735+00:00; 215.916 seconds including normal dependency construction and target-lock waiting. The build includes cached dependencies; the selected binary compiler-artifact event has fresh=false and profile.test=false. This is not a clean-build timing experiment.

The native environment used Rust/Cargo 1.96, nextest 0.9.103 and just 1.51, CARGO_BUILD_JOBS=2, CARGO_INCREMENTAL=0, CARGO_PROFILE_DEV_DEBUG=0 and CARGO_PROFILE_TEST_DEBUG=0, with the shared approved native Cargo home/target. The recorded binary profile is opt_level=0, debuginfo=0, debug_assertions=true, overflow_checks=true. Tool version observations were captured after the run and are labeled accordingly.

## Hash boundary observed in this run

| Observation | SHA-256 |
|---|---|
| Helper preflight executable | `6486a97729f226029822472b3571b1f1240b1a6015b1cc06e7eb8caffac0c744` |
| Same path after original test command | `c036ff1d8db6b5d023816efb5bd923f1b0f42eb986d80ed2bfdc2601b71cca7d` |

The unchanged helper matched the exact metadata package ID, expected binary target, source path and non-test compiler artifact. It validated the real file inside the actual target_directory and rechecked its hash when creating the test environment. Its generated CARGO_BIN_EXE_test_stdio_server value was `/workspace/scratch/c157b0961ca8/native-cargo-target/debug/test_stdio_server`.

The before/after hashes are different. Normal Cargo/nextest testing may rebuild the same-package binary, and this probe deliberately preserved that behavior. The post-test hash is a file observation after the command, not an attestation of the bytes opened at the exact spawn instant. Neither value should be described as an immutable or final-spawn proof. The evidence establishes a working current-source artifact supply and successful real component execution, with this explicit boundary.

## Raw evidence integrity

Build log SHA-256: `58b9dcbf98d424f22737f8085ed98077617b4ef5ca8e2dedf02359b3191229eb`; 787689 bytes.

Test log SHA-256: `f3ba3bb89f2dcfad6fa4612d3fef155020eccf544b06c54c97bddc776994f0d5`; 31230 bytes.

The full test log preserves existing warnings, including nextest package-ID metadata warnings. They did not prevent collection or execution of the original one-test resources target. No rerun was used to obtain the passing test result.

`evidence-manifest.json` lists every archived evidence file, its size, and SHA-256. The archive intentionally excludes the full source checkout and compiled executable; the exact upstream tree, relevant blob identities, complete Cargo artifact event, metadata, path/hash observations and full execution logs bind the reported scope.
