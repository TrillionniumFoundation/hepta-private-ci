# Source-row v4 native evidence

The [implementation note](../SOURCE_ROW_IMPLEMENTATION_20261221.md) describes the supported one-hop profile and remaining integration work.

[SOURCE_ROW_V4_20261221.tar.gz](SOURCE_ROW_V4_20261221.tar.gz) preserves the complete, bounded 381,180-byte release capsule: exact baseline blobs, final source files, eight sequential review patches, actual test/fix/fmt logs and receipts, and the historical failed v2 run. Its SHA-256 is `6c5e0e46039a521300484b9965423fc9a7d5c504c1350b0623b6b7042d6d2019`. Archive extraction belongs in a fresh directory; no script needs to run to inspect it.

The logical paths in [release-manifest.json](release-manifest.json), [evidence-index.json](evidence-index.json), and [patch-series.json](patch-series.json) refer to files inside that capsule. Production source is installed in the normal `codex-rs` paths, not loaded from this archive.

The [v4 test receipt](v4-test-receipt.json) records 15 passing Agentd integration tests on the original locked Rust 1.96 workspace. The [final completion receipt](v4-completion-receipt.json) identifies the tested/final trees and the single mechanically formatted test file. The 100 passing Intelligence library tests belong to historical v3; they are not relabeled as a v4 rerun. The full baseline [sequential apply check](native-patch-apply-receipt.json) verifies all 16 final files.

Owner cold reopening in this revision retains the typed pin and original publication request in memory. It does not establish fresh-process restore, multi-generation Replay training, complete external teacher capture, FinalUse, useful-work rewards, or a training-time advantage over BP.
