# Explicit short socket roots for native test fixtures

This branch adds one explicit test-only directory setting to two fixtures at main commit `494689d10dde0883f9140b9ed6c42f1c97833fac`. It fixes the fixtures' inability to use a writable short root when `/tmp` has exhausted the user's quota. The default remains `/tmp`, because an ordinary deep `TMPDIR` can exceed the portable Unix socket path limit.

The original full default-feature audit remains **3,572 passed, 5 failed, 28 skipped out of 3,577 executed tests**. The evidence below does not replace that result or claim a later full-suite pass.

## Change

`HEPTA_TEST_SOCKET_TMPDIR` may select an existing absolute writable short directory. Both fixtures continue to use their real fleet, process, observer, and socket implementations. A relative override fails explicitly. The actual agentd, matrixd, App Server, and relevant observer socket paths are checked against the smaller 104-byte Darwin `sun_path` capacity, with room for the terminating NUL. Invalid or unwritable overrides do not fall back and do not skip tests. Existing protected-directory checks remain active.

The only executable source changes are:

- `codex-rs/hepta-agentd/tests/support/native_capture_driver_host.rs`
- `codex-rs/hepta-supervisor/tests/paired_process_product.rs`

The exact two-file patch is [PATCH.diff](PATCH.diff), and [SOURCE_PINS.json](SOURCE_PINS.json) records the base and formatted bytes. `just fmt` passed in a complete isolated checkout whose 11,575 base files reconstructed Git tree `33e293f02f9cceb339ffeb8aea77832d1cd924f5`. The formatter changed only these two files. See [formatting/FORMATTING_V2.json](formatting/FORMATTING_V2.json). An earlier tree-versus-commit comparison error failed before patching or formatting and is preserved separately.

## Diagnosis and actual validation

| Configuration | Actual result | Interpretation |
|---|---|---|
| Original main, full 49-package default-feature run | 3,572 pass; 5 fail; 28 skip | Three agentd failures reported SQLite `IOERR_WRITE` 778. Both supervisor pair tests reported OS error 122, disk quota exceeded. |
| New small private filesystem probes | `/tmp` regular write: errno 122; `/tmp` SQLite WAL: 778; private home-root write and WAL: success | The probe touched only its own new files and removed them. It explains the original storage failures without changing authority checks. |
| Patched fixtures, default debug, five selected tests, explicit `-j 2` | 3 pass, including one retry; 2 supervisor timeouts | The history test's first attempt failed on observer timeout, then passed. Both supervisor tests exceeded the unchanged 60-second watchdog on both attempts. |
| Same patched source, default debug, only the two supervisor tests, `--test-threads 1` | Two-pair passed in 49.489 s; five-pair timed out on both attempts | Serialization resolves the observed two-pair timeout in this run. The default-debug five-pair failure remains. |
| Same source/features/opt-level 0, independent target, only five-pair, `--test-threads 1`, `CARGO_PROFILE_TEST_DEBUG=0` | 1 pass in 31.692 s; 3 nonselected tests skipped | This is a separate build-profile qualification. It does not turn the default-debug result into a pass. No timeout, assertion, hash validation, or production source was changed. |

The initial targeted command supplied `-j 2` to the nextest wrapper. That flag controls test concurrency and overrides `NEXTEST_TEST_THREADS=1`; Cargo build concurrency was independently limited with `CARGO_BUILD_JOBS=2`. The later commands used the explicit `--test-threads 1` option. Every targeted job had an actual two-CPU cgroup limit, 8 GiB memory limit, and nice 15. The original nextest watchdog and retry configuration were retained.

The five-pair default-debug timeout directories still had all five agents at lifecycle generation zero and stopped; no pair had reached the warm-pair completion marker. Their two installed fixture programs were each 318,323,272 bytes. The real release-registry paths copy and repeatedly hash these programs during installation, catalog resolution, and per-agent admission. With debug information removed, the same test program was 49,732,640 bytes and the full five-pair test passed. This supports a pre-start verification-overhead explanation; it is not a CPU profile or a universal proof that all default-profile timing failures share that cause. The full checks were preserved.

The earlier historical build target was absent when observed. A fresh same-source `codex` build was made; no missing binary is described as reused. See [diagnosis/BUILD_CACHE_OBSERVATION.json](diagnosis/BUILD_CACHE_OBSERVATION.json).

## Reproduction

Start from this branch and use a short existing private writable root. In the actual run it was `/home/qian-qi/ha456586`, mode 0700. Do not use a long build-workspace path, and retain the production ancestry protections.

```sh
export HEPTA_TEST_SOCKET_TMPDIR=/absolute/short/private/root
export TMPDIR="$HEPTA_TEST_SOCKET_TMPDIR"
export CARGO_BUILD_JOBS=2
export CARGO_TARGET_DIR=/absolute/path/to/an/isolated/target
```

From `codex-rs`, the explicit serial default-profile supervisor check is:

```sh
just test -p codex-hepta-supervisor --test paired_process_product --locked \
  --test-threads 1 \
  -E 'test(=five_real_pairs_adopt_all_ten_children_and_isolate_one_matrix_crash) | test(=two_real_pairs_restart_one_without_peer_pid_churn)'
```

The separate qualification changes only the test debug-information setting and target directory:

```sh
CARGO_PROFILE_TEST_DEBUG=0 CARGO_TARGET_DIR=/absolute/path/to/another/isolated/target \
  just test -p codex-hepta-supervisor --test paired_process_product --locked \
  --test-threads 1 \
  -E 'test(=five_real_pairs_adopt_all_ten_children_and_isolate_one_matrix_crash)'
```

The complete actual command arrays, resource limits, binary SHA-256 values, and nextest configuration pin are in the three result receipts. The `codex` executable needed by the agentd fixtures was built from the same main source; the actual initial five-test command and executable pin are in [targeted_default_v1/RESULTS.json](targeted_default_v1/RESULTS.json). No `cargo test`, ignored/live test activation, or full 49-package rerun was used for this repair.

## Evidence boundaries

- [original_main49/RESULTS.json](original_main49/RESULTS.json) preserves the original full-run outcome and full log hash. [original_main49/FAILURE_EXCERPTS.log](original_main49/FAILURE_EXCERPTS.log) is explicitly an excerpt, not the complete 607,358-byte original stderr file.
- [diagnosis/FILESYSTEM_WITNESS.json](diagnosis/FILESYSTEM_WITNESS.json) preserves the paired private-file and SQLite WAL probes.
- [targeted_default_v1/RESULTS.json](targeted_default_v1/RESULTS.json), [targeted_serial_v2/RESULTS.json](targeted_serial_v2/RESULTS.json), and [targeted_nodebug_v3/RESULTS.json](targeted_nodebug_v3/RESULTS.json) are preserved unchanged. Each accompanying `TEST.stderr.log` is complete and matches its receipt SHA-256.
- [diagnosis/SERIAL_TIMEOUT_READONLY.json](diagnosis/SERIAL_TIMEOUT_READONLY.json) records the post-timeout observation without starting another product test.
- No neural training, forward-generation requests, or statistical evaluations were performed for this fixture repair. It is separate from the multimodal NDU studies.

The patch is reviewable on an isolated branch. Main was not merged or modified. The remaining default-debug five-pair timeout is recorded as an open environment/performance limitation; the debug-zero qualification is separately successful.
