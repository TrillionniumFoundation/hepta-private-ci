# Original provider-result recovery: actual validation

This change adds durable original-result recovery to the actual ProductEvaluationRunner and artifact-bound evaluation entry points. A previously consumed plan can only recover its exact original result. A durable claim without a recoverable original result remains pending; it does not call the provider again.

## Source and execution identity

The observed source was commit 2eed190439b668456728b766e02df526e4990668 plus the frozen 29-file working overlay. Every original command receipt retains tested_source_commit=null. Subsequent source commits describe the reviewed delivery; they are not retroactively represented as the tested commit.

The V4 freeze binds 324 source inputs, 46 build inputs and 22 source-directory links. Of these, 295 source inputs match original Git objects. The new isolated leaf retains eight local package manifests and the original versions, sources and checksums of all 102 retained lock entries. It adds no dependency package or edge. The original repository Cargo.lock is unchanged. Execution used Rust 1.96.0 on aarch64-apple-darwin, with --locked, --offline and nextest retries=0.

The complete pre-test input copy was reconstructed after execution from the already frozen patch and original Git blobs, then matched against all 324 pre-test hashes. Its creation time is not presented as a pre-test observation.

## Actual outcomes

| Observation | Actual result |
| --- | --- |
| First locked leaf gate, controls-v1 | Cargo exit 101 before tests; zero controls executed |
| Unrestricted offline leaf metadata | Missing cached libredox for a foreign platform; failure retained |
| Actual-host locked/offline metadata | Exit 0, unchanged contracted lock |
| Selected intelligence-eval crate gate | 186 passed, 2 ignored helpers skipped, 7 binaries |
| Registered recovery controls | All 16 executed and passed; summed per-control time 4.060 s |
| Nextest elapsed test time | 3.263 s |
| Whole just command | 16.189495125 s wall, 27.616392 s owned CPU including compilation |
| Scoped clippy fix / just fmt | Exit 0 / exit 0 |
| Repeated tests after style steps | None |

The two skipped helpers are not additional passing tests. JUnit contains the 186 executed test cases and omits the ignored helpers; the original nextest stderr supplies the two-skip count. The Linux-only memory_cell_faults module was excluded by its target_os guard and is not counted as a Linux result.

## What the controls establish

The controls cover fresh result persistence, cold recovery after later journal growth, process exits after consumption, claim, provider entry and complete result, provider error, invalid retained provider output, corrupt/truncated/rolled-back original bytes, full plan binding, real process-lock contention, unchanged risk-budget rejection, bounded complete codec behavior, artifact-bound recovery, separately measured original reads and comparisons, and an actual post-comparison authoritative currentness check.

Seven actual Rust helper invocations have retained OS wait4 receipts. Their exit statuses are 73, 74, 75, 76, 0, 0 and 0. All seven original JSON receipts match the fixed-width wait4 frames, the parent-retained byte copies and the acknowledged collector handoffs. The executable SHA is identical before and after every invocation. The parent never treats a group kill request as a completed child receipt.

All 209 case files and four command directories are retained. The intermediate command archive contains 226 regular-file members and was read back member by member. The original locked-gate failure, foreign-platform metadata failure, original warnings and injected failures remain separate observations.

## Cost interpretation

The original-input read invocation used 0.008810 s owned CPU and 0.029502042 s wall. The separate original-input recovery plus comparison invocation used 0.016115 s owned CPU and 0.030645541 s wall.

These are whole child invocation costs, including harness startup and waited descendants. Collector CPU, file digesting, receipt writing and parent handoff are excluded from those two child measurements. The whole just receipt has its own broader scope. These values are not subtracted from each other and are not represented as full inference/training costs or a speedup experiment.

## Post-test source changes

Clippy made exactly one test-only rewrite: the final use of a Vec changed from bytes.clone() to bytes. The resulting intermediate byte sequence matches the actual fix receipt. Production code had no clippy rewrite. Rustfmt changed layout/import order in 21 reviewed overlay paths; no source outside the 29-path overlay changed. The complete pre-test/final diff is retained, and tests were not rerun after either style step.

## Remaining boundaries

The guarantee is for the stated cooperative local file owner and authoritative current-store read. It does not implement cross-host consensus or exactly-once execution of arbitrary external side effects. A complete result with uncertain sync is accepted on cold recovery only after resynchronizing the same retained file; the poisoned live handle stays refused. The sync-return-error control is an injected returned error in the real append path, not a physical power-loss experiment.

Recovery unconditionally preserves the original input and consumption identities. Equality of a recomputed temporal receipt additionally requires the same actual comparator, configuration and numerical semantics. Cross-version migrations do not inherit the old result identity.

The fixtures do not establish prospective source independence, full model costs, reward entitlement, release authority or production activation. They do not convert Python rational risk allocations to Rust ppm. Existing grants and risk-budget thresholds remain unchanged.

## Source delivery and independent review

The reviewed source is committed in ten ordinary commits, ending at ffb579418aa26f719d18ac1747fb610d61f4fcf2. Their order and exact path hashes are in DELIVERY.json. The normal Git hooks were preserved, and no test was rerun during commit creation.

Independent root post-review verified all 29 source paths, reproduced the final Rust bytes using the actual formatter plus the one reviewed test-only clone removal, and independently checked the 209 cases, 226-member intermediate archive and seven original process receipts. Its report SHA-256 is df182df182b1f449b94bffe95619d20ee58a919d3f6fd4f05af10db878734ff1; the complete report, original readback and verifier source are retained in the evidence archive.

The archive contains 1844 retained regular-file originals plus MANIFEST.json. Every member was read back against its original byte sequence. Compiled build directories and live symlinks are excluded; exact build metadata, frozen source copies, original command receipts and observed executable digests are included. No Chain private original payload is included.

The archival file is provider_original_result_evidence_v1.tar.gz, SHA-256 da169986e9aa5aa7d2e0e0ddb91c8a7b5e53e6100d97cab5935cd9b8306d9432. DELIVERY.json binds its member manifest and the actual source/validation identities. Original failed observations and later successful observations remain separate.
