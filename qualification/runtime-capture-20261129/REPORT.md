# Runtime capture and shell snapshot repair

## Exact observed failures

The source is Hepta commit `d2728b75c8ecf0285f9876748ab8d622ccc2d151`. [Scoped job 141374820431](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46271777565/job/141374820431) ran 5,839 tests: 5,662 passed, 177 failed, 14 skipped. Most failures are being traced to missing runtime executables; they are not all attributed to the changes here.

Three exec-server shell snapshot cases failed both original attempts. Pipe and TTY recovery captured `xxxx` where the original assertion requires `xx`. The read-only sandbox case reran `.bashrc`, encountered a read-only capture file, and returned status 41 instead of zero. The large-output Core test separately retained its HEAD and TAIL markers but failed its original omission-marker assertion in both attempts. That assertion and its original three-second requested yield remain unchanged.

## Bash restoration

The Linux sandbox denies `getpeername` with EPERM in its restricted profile. GNU Bash's remote-input heuristic treats this differently from the expected non-socket errors. Its automatic remote startup path can read `.bashrc` even with `-p`; GNU's [startup-file documentation](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html) identifies `--norc` as the control for this path.

The candidate adds `--norc` only to the Bash restoration command, after locating the shell within the already prepared sandbox prefix. Capture, state filtering, restoration script, retries, cache identity, sandbox rules and original integration assertions remain unchanged. The existing successful unit case gains an exact Bash argument-prefix assertion.

A child-only diagnostic added a seccomp EPERM rule to the local Bash process. Using the exact capture script and restoration shape, the old flags produced `xxxx`; the new flags produced `xx`. Both restored user commands still returned `recovered` and status zero. The diagnostic used GNU Bash 5.2.37 and records the executable hash. It is not a Rust exec-server, bubblewrap, cache or official CI execution.

## Captured output

The original terminal transcript was populated by the streaming-event consumer of a bounded broadcast channel. That consumer discards lagged notifications, and it subscribes only after process creation and attribution work. Output may therefore have reached the process's polling buffer while being absent from the terminal transcript. Keeping HEAD and TAIL does not establish that the middle or its omitted-byte count survived. The observed CI failure is consistent with this defect; its old diagnostic did not print the actual full value, so exact failure attribution remains subject to the candidate CI run.

The process now owns the cumulative bounded transcript from construction. Each of the three producer paths records a chunk there before making it available to polling, broadcasting, and notifying. Polling still drains its own response buffer. Streaming retains its original UTF-8 framing and event quota, and the manager uses the process-owned transcript for the terminal event.

The two locks are taken in separate statements, with no nested hold. The single producer preserves order. Normal output close is published after capture. There remain two persistent one-MiB head/tail buffers; the existing temporary per-call collection buffer is unchanged. No event quota, buffer cap, sandbox rule, requested yield or grace period is increased.

The new native unit case uses the actual `from_spawned` producer and terminal watcher. It delivers 16 KiB and 1.25 MiB before any streaming subscriber exists, waits for source capture, drains the polling buffer, then checks the completed event's exact prefix, suffix, byte count and omission marker. The existing invalid-UTF-8 and quota test still checks the same bytes and frames, now through the actual capture helper. The previously failing large-output integration assertion remains intact.

The final event snapshots bytes when `resolve_aggregated_output` takes its lock. If the existing network monitor or interaction lock delays completion beyond the unchanged grace interval, the snapshot can include output captured during that delay. This does not extend a wait. It also does not recover bytes lost before the producer, guarantee capture to EOF, or make the streaming event channel lossless.

## Validation status

The four output-capture files received independent source, caller, type, lock-order and byte-preservation review. After restoring the pinned Rust 1.96.0 and just 1.51.0 toolchain, the original `just fmt` and whitespace checks passed using byte-verified original configuration files. The two Bash files and lease wrapping correction also passed the original formatter and check mode. A second review confirmed the output-test formatter changes only wrap method chains. The shell diagnostic is an observed mechanism reproduction. Full Rust compilation and exact native tests for these new capture and Bash edits remain pending; source review, formatting and the Python diagnostic are not counted as Rust test passes.

The first PR #7404 head was tested as merge `1060d2ebc395a163b2218af2456186dfc95212f3` in run 46276442041. Guardian, Memory extension and queue targets passed on the macOS ARM job. The whole job failed on `forwarder_runs_commands_and_transfers_files`; GNU and musl jobs failed on the connected-peer FinalUse authority timeout. Their original core retry attempts also show terminal HEAD loss while the tool response retained HEAD, which supports the distinction between producer capture and streaming-consumer history. GNU core finished FLAKY (2 failed attempts out of 18), and musl core finished FLAKY (3 out of 19). These automatic retries and additional failures are retained, not presented as clean passes. Those runs did not include the new capture/Bash edits. The three separately compressed job logs preserve the complete original outputs; their identities and lengths are recorded in the manifest.

The accompanying gzip JSON preserves the source identities, exact proposed files, original scoped failure log, shell diagnostic source and results, and review limits. The later three complete Bazel job logs each have their own gzip file. The manifest records compressed and uncompressed SHA256 values. Every artifact remains within the original 512,000-byte blob policy; no allowlist or threshold is changed. Ordinary repository checks remain required; original failures and failed checks have not been relabeled as successes.
