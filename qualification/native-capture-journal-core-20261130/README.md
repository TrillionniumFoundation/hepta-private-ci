# Durable native capture attempt journal

## Purpose and boundary

A caller can lose an Observer response or a learning append reply after the physical Agent task has already completed. An in-memory intent does not survive a caller restart. This layer adds a durable request and response journal to the existing native control owner so a later caller can query the exact prior attempt and its historical ledger receipt without dispatching the teacher task again.

This is the storage layer. The public driver, authenticated Observer transport and cold reconciliation caller are a separate dependent change. Journal entries contain untrusted claims; they grant no training, execution, usefulness, reward, adoption or FinalUse authority.

## Identity

- Canonical parent: `85ac91c1a66f38a053e375f7f3d22f76f3659aba` (#7569).
- Canonical parent tree: `ff7ac5cd824c86a1542649a0377216370db89c6b`.
- Tested local checkpoint: `4cce742832e0e2da362fbef33860e153c9285447`.
- Final local checkpoint after formatting: `3dc18d6cf3b89c2d359f83140f84ed331faaa4bc`.
- Final source tree: `ecd686717a7bbbe257951d8f21ab422190b56654`.
- GitHub publication uses these exact source blobs and a new commit with the canonical parent. API commit metadata is not claimed to be the locally executed commit.

[Source and validation identity](VALIDATION.json) distinguishes tested and formatted bytes. [Evidence member index](EVIDENCE_MEMBERS.json) records all 15 members of [the lossless evidence archive](journal-core-evidence.tar.gz).

## Behavior

The existing `DurableInferenceControl` file, exclusive writer and poisoned state own the new namespace. A capture is admitted only after the original native task is released with a physically observed terminal, correlated thread and turn, and observed owner authority.

The attempt commits the full physical record digest, original ledger binding, configured Observer endpoint, expected predecessor and exact bounded request body. There is at most one attempt per physical task. An exact repeat reads the existing record; changed endpoint, predecessor, request or source identity is a conflict.

The request is flushed and synced before external submission. A complete bounded response is flushed and synced before any subsequent learning append. Replaying the journal checks the same body hashes, identities and event order. A response remains an untrusted claim for the existing learning owner to authenticate. Neither missing response nor a stored response proves remote execution or ledger acknowledgement.

The request limit is 64 KiB and the response limit is 256 KiB. Capture admission preserves the existing native dispatch headroom and a bounded response reserve. Persistence uncertainty poisons this same owner until explicit reopen; the journal does not report uncertain writes as absent.

## Validation

The full original `codex-hepta-infer-core` library target passed: **61 passed, 1 original skipped**, including all 6 new journal cases. This used the actual workspace and original control owner, not a validation facade. The cases cover cold reopen, unchanged original records, exact retry and identity conflicts, malformed or tampered replay, bounds, and actual write failure with the original writer lock retained.

Scoped `just fix` with the strict await and unused-import gates exited 0 with no source changes. Explicit `just fmt --base` covered all three source paths and only formatted the two new modules. Tests were not rerun merely after formatting. The lockfile did not change.

The original sparse checkpoint failures are preserved. They occurred before Cargo because an unrelated tracked blob was not materialized. A tree-preserving `write-tree --missing-ok` checkpoint kept the exact canonical tree entries; all materialized files and changed source blobs were independently pinned.

## Review size and remaining work

This layer adds 403 production lines, including 9 lines of original-owner integration, and 386 test lines: **789 source lines across 3 paths**. Splitting request and response persistence would leave the recovery state machine incomplete. The caller and its integration tests are kept out of this layer.

This does not close real-user/provider authorization, full tool trajectory capture, usefulness measurement, general model training, cross-user improvement or FinalUse. It also does not include the later parallel #7511 writer-unlock change; final integration must retain that change and run a new combined gate.
