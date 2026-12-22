# Whole-source review: terminal event, environment and launch wiring

Fixed snapshot 22e9f7df460818ba9aaeadd0e08961ca1e81abda; core tree fed0257c34e50cbf9d1b66decadb654cbdcbcb11. Prior ledger 7775eb482c52fb8ff71a0e3bdd7dbcadf9655f54 covers 3785/15206.

## Whole-read scope

Six previously uncovered core files, 77013 bytes, were read fully:
- src/unified_exec/async_watcher.rs, 3fd99edd48a3736a5449e22a9bed1bf0a1ed6700, 15193 bytes.
- src/unified_exec/shell_snapshot.rs, ddd93ec8b54e03dd75c2877816116b824d6b5a98, 1275 bytes.
- src/exec_env.rs, 4daa29eb0cff81a40a55da39a2e6bf16d3bb94a6, 4069 bytes.
- src/unified_exec/async_watcher_tests.rs, 98ce732c69febc2ed20591bf7ac8df8a92f34501, 15712 bytes.
- src/exec_env_tests.rs, b5852325222449ed91ff03d6bcad7ae271268237, 10268 bytes.
- src/tools/runtimes/unified_exec.rs, 84144f674d37cb4474c01cb4d25c4aa07b16f5a8, 30496 bytes.

Thirty declared test methods were read, including platform-gated environment cases. None was run. Exact path/blob membership and non-duplication add six paths: 3791/15206, core369/704, pending11415. No new H, native, model, environment or ref operation occurred.

Four previously covered support files were also read fully without additional coverage: utils/pty/src/lib.rs 1200c1143803145682180c4b351d9e8f96b74c3e (1882 B), pipe.rs 3715ba72a404c94f8d20a0ae34978baa5694c6b4 (10629 B), unix_io.rs 7ed6db30ee12b8d580b378c7e9bc3f4c83f8119f (4679 B), process.rs 5593450b89d0578d59f3ab74cb5cfcf625c908f6 (15105 B). Already-read core process/manager bodies were used to trace their actual calls.

## Distinct output guarantees

async_watcher emits at most the configured number of output-delta events and limits each frame to 8192 bytes. It retains an incomplete UTF8 suffix, leaves malformed bytes raw in event chunks and avoids constructing another chunk after event quota exhaustion. The terminal aggregated string is lossy UTF8 decoded from the separate bounded transcript with an omission marker. A preview quota is not the transcript quota, and neither is a whole-file durability guarantee.

After logical exit, streaming grants up to 100 ms of trailing output grace. When producer output closure is observed, it drains queued events; otherwise the grace ends streaming and signals output_drained. The exit watcher awaits this notification and any deferred denial monitor, then holds the per-process interaction lock while classifying and publishing its terminal event. A later denial is represented as failure/-1 rather than silently preserving ordinary exit0. Missing ordinary exit status is also represented as -1.

The read source tests exercise split UTF8, malformed-byte frame bounds, delayed subscription/polling, graceful close, grace fallback and late denial. They explicitly pace the source transport in the late-subscription test. These source tests were not executed in this review and do not prove arbitrary producer scheduling is lossless.

## Source-established local transport limitation

The previously open local-output question can now be narrowed by the actual producer closure. Pipe readers and Unix PTY readers send through bounded mpsc channels with awaited sends. However utils/pty/process.rs combine_output_receivers then forwards the split channels into a broadcast channel of capacity256 with synchronous send and no downstream acknowledgement.

Actual local UnifiedExecProcess::from_spawned calls this combiner before spawn_local_output_task captures into the response buffer and terminal transcript. That consumer handles broadcast RecvError::Lagged by continuing. Thus the source does not preserve all pre-capture chunks or their byte count when the combined receiver falls behind by more than its ring capacity. The terminal transcript's own head/tail accounting only counts chunks it received. The event-stream consumer's separate Lagged handling is later and cannot repair earlier pre-capture loss.

The source establishes this conditional loss boundary, not an observed production incident or measured frequency. No scheduler/exhaustion experiment was run. The transport guarantee should not be upgraded to lossless merely because the UI-independent transcript is present. The direct local, non-exec-server-snapshot path is reachable through the reviewed runtime/manager launch wiring. Remote exec-server paths use a different sequence/read recovery contract and are not classified by this local combiner argument. A future repair would need the actual local channel/consumer closure and bounded regression, not a forged complete-output claim or a UI quota increase.

This does not invalidate the research's separately accepted native fixture spools and whole-file H readbacks. Those admissions required complete artifact bytes, identities and original source/command gates; they did not use a generic terminal preview as all output.

## Environment and shell snapshot boundaries

create_env delegates to the protocol shell-environment implementation; this file alone is not a fresh proof of that implementation. Existing tests declare that the default policy inherits sensitive-looking variable names, and separate cases enable default exclusion patterns. These are explicit policy semantics, not evidence of an unauthorized upload. Tests use synthetic strings, not actual credentials.

The active permission-profile variable is informational and explicitly writable by the child. Injection overrides stale values, with Windows case-insensitive handling. It must not be treated as enforcement attestation. Thread/session identities and the apply-patch line-ending feature are injected separately.

A shell snapshot is eligible only when the feature and selected environment capability permit it, cwd equals the selected environment cwd, shell mode is direct, the shell is Bash/Zsh/Sh and the launch flag is -lc. Its scope combines thread and environment identity. This helper selects a snapshot request; it does not itself prove snapshot contents or execution equivalence.

## Real launch and approval routing

The runtime binds approval action to selected environment, command, cwd, tty, sandbox and additional permissions. Trusted sandbox cwd remains distinct from process cwd. Runtime command preparation preserves the reviewed parent permissions and merges only explicit sidecar additions under the existing orchestration interfaces.

Remote proxy launches require the executor's advertised capability; absent support is a rejection. Optional Guardian policy-decision timeout is checked for protocol conversion. Local shell snapshots/path prepends, PowerShell adjustments and optional zsh-fork preparation occur before the actual manager spawn. If zsh-fork preparation is unavailable, the source explicitly falls back to direct execution. Remote zsh-fork use is rejected.

These wrappers have no encoder, Hepta cell or global NDU update operation. Their scientific relevance is reliable, source-bound execution and provenance. The completed standalone HIA head and later R1/R2 evaluations retain their own narrower actual evidence contracts. No full multimodal training integration is inferred from generic process success.
