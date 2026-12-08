# Ordinary5b25: complete14-path disposition

Source: `5b25b9e8e10101b519079425d55f8e5b65ed98ee`. Reviewed current: `e26c934c5aaa41ee5401f5c4a51b3cdfec8e27a9` (tree `d8d4136a7aa3810cbd292a797cbac91de066a6b6`). All14 changed source paths have an explicit disposition. Seven Rust/dependency paths retain stronger current implementations; seven Python/workflow source paths are covered by nine final integration paths, including two additional regression paths. This document records the review and qualified source boundaries; it does not itself attach a parent or move a ref.

## Original14 paths

| Path | Original5b25 blob | Final e26 blob | Disposition |
|---|---|---|---|
| `.github/workflows/hepta-cell-split-matrix-integrity.yml` | `c5f2927f7e6528ce762f53b57b08f6718f63309c` | `d05b9ba268d578961a642d357f09ddb4eb857c4e` | forward_ported_with_current_test_wiring |
| `.github/workflows/hepta-temporary-bazel-lock.yml` | `a4563796e4d9b3886b6119df29ff0afaab2c99ed` | `104df37c3fb4f14c8659c1c8224fb5903686f126` | forward_ported_with_current_action_wiring |
| `.github/workflows/hepta-windows-scope-lane-wal.yml` | `c0c54fc52ccd3cb819357169dbab2b950d217b39` | `9c52d9116b9a2b89832c64c7213f501b43970ddc` | forward_ported_explicit_unexecuted_platform_gate |
| `codex-rs/Cargo.lock` | `232fc40e53a20d597a5faa7b0737d642909d26ed` | `2bde018a8ce0ecc6065e6e79f99ef5fc13bfb749` | superseded_by_current |
| `codex-rs/hepta-control-plane/Cargo.toml` | `eac52190589d64a7b6809c313c044d28d70e1252` | `8b0331506ba1ec54e083fe552ee9d9e85e052074` | superseded_by_current |
| `codex-rs/hepta-control-plane/src/scope_lane_wal.rs` | `373c6d35415d4dc8872031352918576e3f960396` | `ef641500672ba39caceacd0578e9a0b42feb82e0` | superseded_by_stronger_current |
| `codex-rs/hepta-control-plane/src/scope_lane_wal_tests.rs` | `dd1c0e2904f18c0d1f68e2ea3f24a1f5e2a47286` | `989975dcc34623d40c1941fd017a3099a494d69c` | superseded_by_stronger_current_tests |
| `codex-rs/hepta-supervisor/src/tick.rs` | `c416f28b9b5bf0c2a62ce782d36ba6a3151f11c8` | `144a5d409a8056bdaf9d8c9546c412c72a10a37c` | superseded_by_stronger_current |
| `codex-rs/hepta-supervisor/tests/restart_budget.rs` | `8cc2c85f6f8f81ae8ef97c63cd867eefc8941296` | `a27100074e9155972ed9b0b931a1426cf92f9ca6` | preserved_with_stronger_assertion |
| `codex-rs/hepta-supervisor/tests/restart_budget_recovery.rs` | `2354d4ced699c872c3143ff7d45235fa1518ad17` | `e8e468b6198fb575abaea1519d0b9c9c38eb058b` | preserved_and_extended |
| `scripts/hepta-cell-split-target-matrix.py` | `145adc8d346ee21a72fdaf2e09b3fa407ae7410c` | `f6493f91794410abe94d07b3737a52a35b86b6e0` | forward_ported_and_merged_with_current_semantics |
| `scripts/hepta_cell_split_observer_crypto.py` | `6072906ab8804b42f067817284477c79de011169` | `83be966932c47f03e2a1b3e932335f03509e320e` | forward_ported_with_descriptor_bound_key_read |
| `scripts/test_hepta_cell_split_matrix_integrity.py` | `6206c73e6615b4e8f01bd84151e518a68a872abd` | `7f2b05935067cb69de24bc74e4ce9e6d85ef3527` | forward_ported_and_extended |
| `scripts/test_hepta_cell_split_signed_observer.py` | `adc8c090a92b8ec34f675fabe185b30e149a3458` | `881d9c2b1e2b55913476ed6bed37f40d5670e13e` | forward_ported_original_case_inventory_retained |

## Contract preservation

- **.github/workflows/hepta-cell-split-matrix-integrity.yml**: Retain exact-source checkout, contents:read and10-minute integrity scope; include all four current unittest modules and the four unchanged legacy helper regressions. This workflow is source-reviewed, not claimed executed by the local50-case job.
- **.github/workflows/hepta-temporary-bazel-lock.yml**: Keep30-minute exact-PR lock-candidate generation, existing prepare-bazel-ci action, lock/log artifact retention and cancel-in-progress:false. The local Python qualification did not execute this Bazel workflow.
- **.github/workflows/hepta-windows-scope-lane-wal.yml**: Retain70-minute Windows WAL gate, jobs2, pinned Rust1.96.0/just1.51.0/nextest0.9.103, exact checkout, actual scope_lane_wal filter, single test thread and formatting/immutability checks. No Windows runtime pass is asserted.
- **codex-rs/Cargo.lock**: Preserve the current workspace lock. The source branch's libc addition is superseded by the current target-Unix rustix dependency; reverting the old lock would regress unrelated current packages.
- **codex-rs/hepta-control-plane/Cargo.toml**: Preserve current cfg(unix) rustix fs/process wiring and production Ed25519 dependency scope; do not reintroduce the older libc/dev-only arrangement.
- **codex-rs/hepta-control-plane/src/scope_lane_wal.rs**: Retain writable torn-tail recovery and subsequent append. Current Unix uses RDWR|CREATE|APPEND|NOFOLLOW|CLOEXEC, and Windows uses read/write with exclusive locking and explicit append seeking. Current link-count rejection precedes header access/truncation; parsing, poisoning and fsync boundaries remain.
- **codex-rs/hepta-control-plane/src/scope_lane_wal_tests.rs**: The source name torn_tail_recovery_can_append_again_without_overwriting_predecessor is explicitly subsumed by file_wal_syncs_frames_and_repairs_torn_tail (two committed frames, partial body, repair, third append and full replay). Retain incomplete-length, symlink/hardlink target-integrity and pre-truncation hardlink rejection tests. Preserve the Windows-specific body-repair case without claiming Linux executed it.
- **codex-rs/hepta-supervisor/src/tick.rs**: Preserve durable-attempt AutomaticRestartQueued, legacy RestartQueued compatibility, durable budget exhaustion plus typed event/fault, and current ExitedPendingLogs drain handling. Replacing with the old branch would regress later drain semantics.
- **codex-rs/hepta-supervisor/tests/restart_budget.rs**: Keep the same unexpected_agent_crashes_back_off_and_stop_after_three_restarts case and backoff/no-early-spawn/exhaustion checks. Current exact RestartBudgetExhausted error-string equality strengthens the source substring assertion.
- **codex-rs/hepta-supervisor/tests/restart_budget_recovery.rs**: Keep restart_budget_survives_repeated_supervisord_recovery with typed attempts2/3 and499/999ms no-early-spawn checks. Current additionally verifies30s no retry, durable schema2/attempt3/pending=false and exact journal bytes, repeated recovery/manual-refusal/no-extra-spawn.
- **scripts/hepta-cell-split-target-matrix.py**: Combine strict signed observer verification and frozen16-case source/workload/factor binding with current --check behavior and exact boolean observer_verified validation. Synthetic signing evidence remains synthetic-only. Preserve the original13 validation cases using valid signed positive fixtures and re-signed semantic mutations.
- **scripts/hepta_cell_split_observer_crypto.py**: Retain original Ed25519/signature algorithms and11 signature regressions. Replace precheck/read_bytes with one16KiB-bounded NOFOLLOW|NONBLOCK|CLOEXEC descriptor, regular/type/identity and before/after named metadata binding. Preserve public modes and existing hardlinks; OpenSSL uses captured bytes. Unsupported platforms/primitives fail closed. Correct backend docstring and omit __future__ per AGENTS.
- **scripts/test_hepta_cell_split_matrix_integrity.py**: Keep all15 source integrity cases and add one exact boolean-type regression. Actual16 selected cases passed, including replay/digest/factor/source/workload/blocked-state checks.
- **scripts/test_hepta_cell_split_signed_observer.py**: Retain all11 signature cases with actual test OpenSSL signing, including missing/wrong trust roots, principal/signature/message/reordering and low-order-key rejection. Temporary test keys do not establish a production observer deployment.

## Additional integration test paths

- **scripts/test_hepta_cell_split_observer_key_reader.py** (`1853725d9a5636f9f6cc5b17610b847dad680686`): Ten actual Linux/source-platform regressions: real FIFO/symlink/new-inode/hardlink swaps, bounded oversized/growth reads, same-inode overwrite/truncation, permitted public modes/hardlinks, and explicit unavailable-platform/primitive rejection. It is outside the original14-path delta.
- **scripts/test_hepta_cell_split_target_matrix_validation.py** (`092300708989a822ac9f25ab8b61f3d670ae9b40`): Keep all13 current validation/legacy regression cases, supply real trusted signed positive fixtures and re-sign semantic tampering so negatives do not pass for missing trust arguments. Includes four OriginalMatrixRegressions delegating to the unchanged legacy helper. It is outside the original14-path delta.

## Actual execution and limits

Python job `ai395/1a252ce9727-e37d-19a2e` naturally exited0:50 selected,50 passed,0 failures and0 skipped. The original39 cases are13 validation,15 integrity and11 signature cases;11 additions are one boolean-type regression and ten descriptor-reader cases. The recorded groups are13/16/11/10. Six Python ASTs are unchanged after Ruff; the last command was Ruff format-check, and no tests ran after formatting. Test private keys were temporary fixtures only.

The exact seven Rust/dependency blobs are unchanged from e089 through8611 to e26 and match the three Stage4 source manifests. The three Supervisor scopes passed189/195/195 cases with0 flaky passes, including the two restart product cases and three related unit cases in each scope. Their tested tree is9252b8988f699be19ca9d011eb17af5e7742bf8d. The original V4 job later failed fix101; that failure is preserved, and its subsequent fix/fmt-only continuation is separately recorded. This does not qualify the entire current e26 tree.

The actual e089 remote BEP records the control-plane unit target and runtime-retirement target as PASSED. The whole RBE run remains FAILED and its Windows cross target was SKIPPED. Per-case CAS unit logs were not fetched for this bridge, so the available claim is target-level success. No Windows or macOS native qualification is asserted.

The three workflow deadlines remain10/30/70 minutes with read-only contents permissions. The local50-case job did not execute those GitHub workflows, Windows Rust or Bazel. The staged Windows workflow retains its own nextest0.9.103 pin; it does not change the separate AuthBus native0.9.137 control.

## History and integration

The reviewed Python/workflow integration objects, in order, are `3c32974d3a41a6ff2f17915fe70814fb255a560e`, `270814a031a39e73605d7704edd768b5fed27377`, `a86f95db4efa77cc24de16749e15b85ab6744d20`, `32b033f89d3e10ab3320900355f4c5956f97ff69`, `e26c934c5aaa41ee5401f5c4a51b3cdfec8e27a9`. All original source content and old test bodies remain recoverable through5b25 and the sealed three-way blobs. In particular, the old torn-tail test name is deliberately subsumed by the stronger current test described above, not silently deleted. The original source has five commits relative to main and six relative to its merge base; the earlier5/6 diagnostic failure is not rewritten. Root may combine this complete disposition with the original source parent using the normal reviewed integration path. No blanket ours resolution, branch retirement, HIA change or remote ref mutation is performed here.

The JSON companion carries exact per-path identities, result hashes and platform limits. This preparation wrote only these data artifacts.
