# PTY hangup cancellation: source recovery and observed qualification

## Problem and minimal repair

A flow-controlled, hung-up Unix PTY can remain closed-ready while write returns
EAGAIN. The pinned Tokio 1.53.3 async_io helper retries that result without
committing its cooperative budget. The retry loop can prevent a current-thread
runtime from polling a cancellation or timeout future.

The private write loop now uses writable readiness plus try_io and yields on
blocked or interrupted writes. Successful writes consume the Tokio budget, so
continuous successful I/O retains its previous scheduling fairness. Partial
writes, WriteZero and other I/O errors preserve their prior behavior.

The new Linux regression uses an actual portable-pty master, TCOOFF and a closed
slave. A separate OS-thread watchdog issues TCOON after three seconds only to
release the broken implementation. It distinguishes a real timeout from an early
successful or failed write. This is a kernel-I/O regression, not simulated
readiness. Existing macOS/Unix process, EOF and shutdown tests remain unchanged.

## Exact restored source

Base: b738c187016371a60165fdf82ca2a57112f5082a.

The local execution environment became unavailable after tests, formatting and a
local commit had completed. These two Rust files were recovered through GitHub
from the exact base and the retained complete diff. GitHub create_blob returned
the exact Git blob IDs recorded before the outage, proving that the restored
source bytes match the tested/final source. This newly written report is not
presented as a recovered byte-identical copy of the local report.

| Path | Verified Git blob | Previously recorded SHA-256 |
| --- | --- | --- |
| codex-rs/utils/pty/src/unix_io.rs | 7ed6db30ee12b8d580b378c7e9bc3f4c83f8119f | 38b308115bd016edbf2bfa84826cee66db922408cc546ed977c25018a1ed622e |
| codex-rs/utils/pty/src/unix_io_tests.rs | 6607d41a1c728817ad789fc3192f2ef3356155c4 | 6ebfe6774c751fc2ee450b4af0e7004bc0f5702c186a63edfc19c1257c75693d |

The original tests.rs remains Git blob
743eb1672caaf0a88a1b716acb0408819d73884c. Its five-second large-input EOF deadline,
payload size and assertions are unchanged. No workflow, retry, dependency,
production configuration or acceptance threshold changes.

## Observed original-workspace execution

Rust 1.96.0, the original Cargo workspace/lockfile and repository just test recipe
were used, with the existing Nextest local profile and zero retries.

| Execution | Actual observation before environment loss |
| --- | --- |
| Unmodified main: just test --locked -p codex-utils-pty --retries 0 | 27 passed, 0 skipped; 0.268 s tests |
| Original write loop plus final new regression, filtered to hung_up_pty_write_remains_cancellable | 1 failed, 27 filtered; 3.040 s; watchdog required and cancellation assertion failed |
| Repaired source: just test --locked -p codex-utils-pty --retries 0 | 28 passed, 0 skipped; 0.269 s tests; new regression 0.106 s |
| just fix -p codex-utils-pty --locked | Exit 0; no source changes |
| Final just fmt and just fmt --check | Exit 0; final source matched the tested snapshot byte for byte |

Tests were not rerun after final formatting. An independent source reviewer
checked both the write-loop change and real-terminal regression.

The first discarded regression omitted flow control and failed because Linux
could consume/discard the input after hangup. It is not counted as reproduction.
A subsequent diagnostic invocation exited before running tests; a separate cargo
check succeeded. The corrected flow-controlled regression produced the valid
negative control above.

The local full evidence archive had 16 members, 244408 bytes and SHA-256
ef86b9cf1dc4f39250e4f33c31b4a1e2dc9d59636de06a5281ac69a9a5df98db.
It had been reopened and all members checked before the outage. The archive is
currently inaccessible and is NOT uploaded by this PR. Its logs cannot be
downloaded from this report. The observations above were directly read before
the outage; fresh hosted execution of this publication is still required.

## Scope of the macOS investigation

The historical #7614 Intel job 141721579295 had three real PTY failures and an
app-server shard 1/16 exit 101 before cancellation. This new regression proves
one Unix write-cancellation defect; it does not prove that this one defect
caused all historical failures. The failed app-server attempt body was not
present in the available job log and no Intel execution artifact was uploaded.

Existing #7619 used the readiness/yield repair in a37dc854, along with different
Python fixtures and a longer EOF timeout. Its PTY and app-server targets passed
on Intel and ARM, but other failures kept its full gates unsuccessful. Those
results are not native qualification for this smaller candidate. The longer
timeout and unrelated owner changes are not imported here.

This PR requests the unchanged original hosted gates. It does not claim native
macOS acceptance, app-server root-cause closure, or a full repository pass.
