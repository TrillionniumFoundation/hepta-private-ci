# A02: the remaining default-debug five-pair timeout

The existing evidence localizes the five-pair timeout to preparation of a registered release, before the first child process starts. The dominant supported explanation is repeated full-program SHA-256 validation of a large debug test executable. The records do not support attributing this particular failure to loading ten children or to a failed adoption, generation fence, restart or socket exchange: those phases have not yet begun in the retained failed attempts.

This review adds no test executions, diagnostic processes, feature changes or production changes. `EXISTING_EVIDENCE_V1.json` binds the original result files, complete retained directory observations and every reviewed main-source Git blob. The source is main `494689d10dde0883f9140b9ed6c42f1c97833fac`; the already published short-root fixture repair is `4ab42519d7161007a097c0a80116c23d36ee40bb`.

## Explicit call path and byte count

`hepta-supervisor/tests/paired_process_product.rs` takes `current_exe()` as both registered child programs. Each installed file is therefore the entire 318,323,272-byte debug integration-test executable, including code needed by its parent-side fleet and supervisor scenarios. `PairFleet::new` calls `install_release_bundle`, then `allow_release` separately for each of five agents. `warm_first_pair` resolves the admitted release again before invoking `start_release`.

| Phase before the first child spawn | Complete program copies | Complete program SHA operations | Program bytes hashed |
|---|---:|---:|---:|
| Install agentd and matrixd files | 2 | 0 | 0 |
| Install metadata for the two programs | 0 | 2 | 636,646,544 |
| Final catalog resolution returned by install | 0 | 2 | 636,646,544 |
| Five separate agent allowances | 0 | 10 | 3,183,232,720 |
| Resolve the warm pair's admitted release | 0 | 2 | 636,646,544 |
| Explicit lower bound | 2 | 16 | 5,093,172,352 |

The two copies add 636,646,544 bytes copied. These counts exclude small manifest and admission-marker hashes, directory validation, registration, fsync and later start/restart/adoption work.

The relevant code is `hepta-fleet/src/release.rs`: install copies at 273/279, metadata hashes at 282/294, final catalog resolution at 324; each allowance resolves the catalog at 338; catalog resolution at 613–620 enters `resolve_release_contents`, whose two `resolve_program` calls at 672–675 reach the complete file SHA check at 698. `sha256_file` at 964–980 reads every file byte in 64 KiB blocks. `PairFleet::new` performs the five allowances at 255–258, and `warm_first_pair` resolves again at 289–290. These are source references within the pinned blobs, not a dynamic profiler trace.

The fresh initial recovery has no current/previous release, process lease, matrix lease, release transaction or signed intent. Its relevant branches return without spawning a child. The recorded generation-zero stopped states and absence of leases agree with this path. The actual child command is not launched until `start_release_slot` has passed the stopped-state checks and transitions the agent to Starting.

## The retained timing agrees with the repeated hash path

Both complete five-agent timeout directories were retained without another test execution. Their final writes show approximately 8.5 seconds from the last matrix-program copy write to the release manifest. This interval contains the two install metadata hashes. The release manifest to the first binding takes about 16 seconds: the install's final two-program catalog verification is followed by the first allowance's two-program verification. Each subsequent agent binding is separated by approximately 8 seconds, matching another two-program validation.

| Retained directory | Copy-final-write to manifest | Manifest to first binding | Median subsequent allowance/binding interval |
|---|---:|---:|---:|
| `hsup-pairs-S4KnHP` | 8.477 s | 16.075 s | 7.939 s |
| `hsup-pairs-yoa21k` | 8.538 s | 16.206 s | 7.968 s |

All five recorded lifecycles remain stopped at generation zero. No warm-pair completion marker was printed. These observations are more specific than a general CPU-contention explanation. They still are not a CPU profile: write times cannot partition hash computation from read latency or prove an exact per-function duration.

The already executed default-debug serial comparison passed two pairs in 49.489 seconds, while five pairs exceeded the unchanged 60-second nextest watchdog twice. The separately qualified debug=0 executable was 49,732,640 bytes, about 6.40 times smaller, and completed five pairs in 31.692 seconds. That is supporting evidence for the size-sensitive preparation cost. It is not a default-debug pass.

The fixture's `static Mutex` only serializes tests inside one process. Nextest executes selected tests as separate processes, so that mutex cannot enforce cross-test isolation there. The original `-j 2` run therefore allows the two product scenarios to compete despite the source comment. Explicit `--test-threads 1` removed that competition and the two-pair timeout, while the five-pair preparation cost remained. A nextest test group with `max-threads = 1` is the appropriate harness-level isolation if the scenario continues to need it; it does not alone fix the five-pair case.

## Minimal repair to prepare for review

The preferred repair is to stop registering the entire parent integration-test executable as the two child programs. Extract the existing child handlers into one private shared fixture module and build a small dedicated fixture binary under the same default debug profile. Install that binary as the separate regular agentd and matrixd program files through the unchanged production registry. Reuse `codex_utils_cargo_bin::cargo_bin` and its existing Cargo/Bazel runfiles support to locate the built fixture. The two installed program copies still each receive their complete real SHA validation at every existing admission and resolution boundary.

A single fixture binary can preserve the existing environment-based agent/matrix role choice and be installed under both existing program names. Two thin role-specific binaries are also possible, but they add a second target without reducing the required validation semantics. No already compiled, role-equivalent smaller fixture binary is declared in the supervisor package: its existing binaries are production daemons or authority/recovery tools, and substituting one would change the test behavior.

The handler extraction should be mechanical. Preserve the agent health and exact drain-generation responses, matrix binding/release/incarnation/epoch fields, lifecycle-file selection, newline JSON framing, handling of closed or partial probes, and actual Unix socket loop. Preserve all five pairs, PID and generation assertions, the killed-matrix replacement check and every runtime/security check. Keep the closed-probe regression using the same shared request/response functions. The dedicated main only replaces the Rust test-harness dispatch that currently invokes the ignored `paired_child_process` function; it must fail on missing fixture context and must not offer a product authority interface.

The build wiring needs an explicit Cargo binary target (`test = false`) and the corresponding generated Bazel dependency/target metadata. `defs.bzl` already exposes same-crate binary targets as `CARGO_BIN_EXE_*` and integration-test runfiles; its binary sources default to `src/**/*.rs`, so the shared child module should live under a private binary-support directory in `src`, with the integration test using an explicit module path. This avoids introducing a new third-party dependency or a run-time compiler/tool requirement. No fixture stripping, hash caching, trusted-path exception or validation bypass is proposed.

This repair changes the test artifact submitted to the same production verifier, not the verifier. Its adequacy must be established by inspecting the built fixture's actual size and then running only the affected default-debug product checks under the original watchdog and resource profile. A smaller linked artifact is a design expectation, not yet a measured fact. The extracted source and final binary pins must be retained. A nextest group may additionally enforce the isolation the source comment already intends.

Moving all registration and SHA work outside the watchdog is not equivalent to passing the existing default 60-second test. It would change the measured boundary and requires a separately declared harness contract. Increasing the watchdog, using debug=0, or caching validation results would likewise not close the original gate as requested.

## Current boundary

The original 49-package result and every targeted failure remain intact. The default-debug five-pair gate is still open. This source/timing review supplies a concrete cause hypothesis with exact byte-count support and a reviewable repair direction. No new bounded diagnostic or repair test has been dispatched.
