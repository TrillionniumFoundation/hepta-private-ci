# Environment proxy connection lifetime: component qualification

The specialized capability-discovery **test proxy** had a reproducible listener-lifetime defect: a fully established physical WebSocket connection ending without a close exchange could terminate the whole listener. The candidate scopes the declared connection-termination errors to that connection. The fixed component matrix passed against the candidate while preserving the two strict error controls.

**The cause of the original Windows CI failure remains unproven.** This work does not execute or qualify production RPC session recovery, the original four full integration cases, or the Windows platform. It changes test fixture code only. All outcomes, including an invalid candidate invocation caused by reuse of the original binary, are retained.

## Baseline and failure retained

The real upstream baseline is `TrillionniumFoundation/hepta-private-ci@b81713c2c7632d8c4450e79d2937e633d22bef42`, tree `00f3e8e74daf3110f34d4431514122d49504b39f`. The local snapshot commit is not an upstream parent.

The original Windows failure is [run 46292133405, job 141437984627](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46292133405/job/141437984627), target `//codex-rs/exec-server:exec-server-environment-test`. Its four-case binary reported three passes and one failure, `capability_discovery_retries_executor_disconnect_within_same_request`, with `exec-server transport disconnected`. Repeated output in that log is the same attempt. The observed 8.85-second total does not identify the failing recovery stage.

The complete original log is preserved inside the archive as `evidence/original-windows-job141437984627.log`: 404,043 bytes, SHA-256 `ce2038e6f1a65206d230833b87d5a5fd4e51554592074aa89e5b2aea9a89b8d6`.

## Candidate and unchanged contract

Only two repository source files change:

- `codex-rs/exec-server/tests/environment.rs` extracts the specialized listener, limits its forwarding-loop termination handling to the declared physical connection errors, and observes its task result alongside the snapshot under the original deadline. Directional contexts and the discovery counter expose future failures.
- `codex-rs/exec-server/tests/environment/proxy_tests.rs` supplies four real Tokio/WebSocket component cases, included through an explicit nested module path.

The original first-capability-request disconnect, the later nine-second delay, the single twelve-second outer discovery timeout, the exact two-request assertion and the original discovery-ID assertion remain. The other three original test function bodies are byte-identical. Production `src/environment.rs`, including its eight-second recovery wait and one capability replay, remains the original blob `251de95d7d9b3abd7795f85e5cb1e4b2a530bbda`. No production behavior, permission, sandbox setting, retry policy, skip or CI gate changes.

Both WebSocket handshakes remain outside the forwarding-loop error boundary. Only `ConnectionClosed`, `Protocol(ResetWithoutClosingHandshake)` and I/O `ConnectionReset`, `ConnectionAborted`, `BrokenPipe` or `UnexpectedEof` permit the listener to accept the next connection. Malformed JSON, other protocol errors, handshake errors and other unexpected errors continue to propagate. `AlreadyClosed` is excluded because a sink returning it indicates API misuse in the pinned implementation.

All generated integration-test forms in the pinned `defs.bzl` already include `native.glob(["tests/**"])` in `compile_data`. The new nested module is covered without a BUILD change.

## Fixed real component results

Every case first completes an exact non-capability JSON echo through both proxy directions. That barrier establishes that both proxy handshakes have returned and the forwarding loop is active. There are no scheduling sleeps, fake transport errors, extra capability requests or deadline extensions in these cases.

| Fixed case | Actual original | Actual candidate |
| --- | --- | --- |
| Downstream unclosed EOF, then a replacement connection and exact echo | FAIL: listener returned `Protocol(ResetWithoutClosingHandshake)` | PASS |
| Upstream unclosed EOF, then a replacement connection and exact echo | FAIL: listener returned `Protocol(ResetWithoutClosingHandshake)` | PASS |
| Malformed JSON must terminate the listener with the real JSON error | PASS | PASS |
| Masked reserved opcode 3 must terminate it with `Protocol(InvalidOpcode(3))` | PASS | PASS |

Each component keeps one overall twelve-second deadline and checks that its ordinary messages produced zero capability-discovery RPCs. The original failures are read from the proxy task itself; connection refusal or an elapsed timeout alone would not meet the counterexample criterion. Each actual invocation used the repository's `just test` wrapper and explicit `--offline --locked --retries 0`.

The original listener body was extracted mechanically into the same three owned inputs. Its only body transformation is removing four leading ASCII spaces from each nonempty line. The candidate helper and classifier are copied byte-for-byte from the formatted repository source. `EXTRACTION.json` records the original byte range, both helper hashes, the shared regression module and all transformation exceptions.

The harness uses real Tokio 1.53.3, tokio-util 0.7.20, tokio-tungstenite at `0e5b2d73aa18dd9f0a50ee9ff199d5aef7594186`, and tungstenite at `4fffad30fe373adbdcffab9545e9e9bf4f2fc19f`. It retains the proxy and rustls-native-roots features. Every dependency identity in the pruned lock matches the upstream lock by name, version, source and checksum. The only extracted protocol declaration is the exact capability-method constant; the full protocol crate and production client/session stack are excluded.

## Execution identity deviation retained

The planned budget was one original four-case invocation and one candidate four-case invocation. The second command correctly selected the `after` manifest, but both independent, identically named workspaces shared one Cargo target directory. Their sources had been created before the first compilation. Cargo treated the existing relative-path fingerprint as fresh and reused the original binary. The retained nextest source shows that the supplied metadata selects the requested workspace manifest; the pinned Cargo fingerprint source explains its relative-path and mtime behavior.

The second invocation therefore executed **four original-artifact cases again**, with two failures and two passes. It is not reported as candidate execution or as a candidate failure repaired by changing assertions. Both its complete log and its separate JUnit remain preserved. The binary SHA was unchanged, it replayed the original projection's unused-import warnings, and its fingerprint timestamp was unchanged.

After this identity diagnosis, root authorized exactly one genuine candidate invocation in the initially absent directory `/tmp/c157b0961ca8-environment-proxy-component-after-target`. No source, test, manifest, lock, timeout or retry setting changed. No original cache was deleted and no source timestamp was touched. The new invocation explicitly compiled the `after` package and produced a different binary with the candidate's diagnostic strings. All four cases passed.

| Actual invocation | Nextest run ID | Binary SHA-256 | Result |
| --- | --- | --- | --- |
| Original baseline | `0a65a7a8-9b49-4586-b96b-b0cdaa59d6c5` | `fc75673fd4ebd2c08c0d6c1762e6091e5496bb7f9d17fb341565b02e6f67ecfc` | 2 pass, 2 fail |
| After-labelled command that reused original artifact | `11ae0959-fe92-4c27-93fe-58275c0f40bd` | `fc75673fd4ebd2c08c0d6c1762e6091e5496bb7f9d17fb341565b02e6f67ecfc` | 2 pass, 2 fail; candidate not executed |
| Genuine candidate in empty independent target | `a54e0059-1972-42d9-aaeb-b2b2d5ef1291` | `166d40a1034278897f6f975e57d7de65d77f279bcb1d4907b5e27ea108f061ba` | 4 pass, 0 skip |

There were twelve actual case executions: eight using the original artifact and four using the candidate. Every execution was single-attempt. Pre-spawn fsynced claims, completed receipts, source hashes, commands, build logs, JUnit and the cache-identity diagnosis are included. An incomplete claim would remain UNKNOWN and would not be retried.

The first full-target offline metadata command also failed before any compilation or test because it requested unavailable macOS `core-foundation`. Preparation then restored the original local getrandom patch and filtered metadata to the actual Linux host. The failure and correction are preserved. No dependency release was substituted. Nextest's warnings about `profile.local.inherits` and dependency IDs absent from scoped metadata are also retained; the explicit zero-retry argument is present in every invocation.

## Scope, cost and remaining qualification

The genuine candidate ran on Linux with rustc 1.96.0 and nextest 0.9.103, from 2026-11-29 18:53:24.442770 to 18:53:44.522269 UTC. Its complete build in an empty target and validation consumed 20.0794 seconds of parent wall time and 37.5547 seconds of child CPU; the original baseline used 18.8039 seconds and 36.1988 seconds. These are resource records from a shared container, not a speed comparison. The two target directories occupy about 211 MB each.

The result establishes only the declared established-connection EOF mechanism and the two strict error controls. It does not test every whitelisted I/O kind, a separate handshake fault, the full session-reattachment interleaving, or Windows. The proposed `SESSION_ALREADY_ATTACHED` sequence remains a source-level hypothesis for the original job. Official exact-candidate integration and platform qualification remain necessary.

The final owning `just fmt` completed successfully at 18:54:20 UTC; staged and unstaged diff checks both passed. Both final source files have the exact hashes used for the component build. No test was run after that formatter. Final source blobs are `b70b68b23d83ca04fce7705ae161c9ce7f2e08af` and `fecbce01e63e941aea6586c93acb73c8f561a949`.

## Evidence contents and reproduction

`RESULTS.json` contains the complete fixed matrix, actual execution receipts, executable/JUnit/log identities and explicit scope exclusions. `EVIDENCE_MANIFEST.json` enumerates every archived logical member by byte size, SHA-256 and Git blob. `EVIDENCE.tar.xz` contains the standalone generated sources and locks, generator and single-use runners, frozen source manifest, exact extraction records, preparation failures, all three complete test logs/JUnit files, the original Windows log, final patch, formatter receipt and the historical pre-execution design.

Extract with `tar -xJf EVIDENCE.tar.xz`; the raw final diff is `evidence/implementation.patch`. Its SHA-256 is `b65513e3a7ac737d4ef8e9007947a054094ad1e48953a3c7a334e5486bc16e94`. A byte-identical gzip copy is also retained. The execution claims contain the exact commands and local source layout. Different source projections require independent empty target directories; reusing the two original same-name manifests in one target would recreate the recorded qualification error. Compiled executables are identified by complete hashes but excluded from this small source-and-log archive; the exact dependency sources are referenced by the lock and upstream commits.
