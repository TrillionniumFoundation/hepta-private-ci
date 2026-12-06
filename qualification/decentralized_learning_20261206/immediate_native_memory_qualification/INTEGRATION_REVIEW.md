# Immediate native Memory ingress: integration review

Reviewed against common branch parent 47e6feafa036e6cfd423fd0fc21a6b9539955253. This commit composes the exact ten source/test blobs in FINAL_SOURCE_AND_EVIDENCE_MANIFEST.json with the already published formatter, predictor and failed-provider diagnosis.

The nine existing product paths were checked against their expected parent Git blob IDs. Three overlap the prior failed-provider/re-export patch: operator_action_sample.rs retains the allowed shared dataset re-export, operator_runtime.rs still persists the failed terminal before refusing capture, and native_operator_binary.rs retains the quota-diagnosis case. The predictor binary, predictor module and its fixtures remain the parent versions. The BUILD.bazel delta includes the new private source module; no Cargo manifest or lockfile changes occur.

The new ingress accepts only the still-private native capture type. It writes the original evidence Source and a compact cited Memory record before the next teacher request. A private bounded receipt checks the exact current Memory head, citation identity, content digest, length, scope, source kind and observed reception time. Reentry verifies that receipt without a second append/create. The ingress fences itself before writes and reopens only after both writes and current receipt checks succeed; ambiguous partial writes are not retried.

Training checks the same dataset evidence against original receipts and reuses their citations. Original Replay and ModelUpdate gates remain. On capture-stage failure the runtime retains the original failure, closes SQLite and attempts descriptive readback under the retained actual current-cut authority. It does not turn saved JSON into a native capability.

## Actual validation

The archived original jobs contain one CurrentCut case and four worker cases that passed. The worker suite asserted 17 synthetic provider calls and zero real provider calls. The archive also preserves the pre-Rust wrapper syntax failure, the Digest32 compilation failure, an unrelated Clippy rewrite and its exact restoration. Scoped fixes and final formatting completed with exit 0; tests were not repeated after them. The final source and post-run binary identities are descriptive records, not a claim of a new test of this composed Git head.

This root review inspected the complete ingress and the changed runtime flow and the relevant tests. It is a static composition review. Remote CI for the composed branch and a combined native deployment are separate, unclaimed gates.

## Remaining boundaries

Receipt state is process-local and bounded to 16 samples. Pending recovery, whole-host rollback, fresh-process reconstruction and a persistent online ingestion queue remain outside this patch. The cold-read path covers capture-stage failures; later dataset/fit failures were not universally refactored. Memory Verified means checked association and bytes, not teacher truth or useful work. No source grant, training, candidate adoption, independent utility evaluation or Chain credit is authorized by reception itself.

The two old real-provider captures remain historical evidence. This patch does not recover their ended private capability lifetimes. The Dense CellHead publication layer is a separate pending change; its CurrentCut with_replay callback must be explicitly composed with the new guarded read methods.
