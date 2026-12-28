# Cell journal transition independent review

## Result and scope

**No blocking defect found in the reviewed patch.** The change closes the reviewed live-append/cold-replay gap without changing V1 record encoding or the historical exact-replay fast path. This conclusion is a source review of the five files below against local base `e55140041978c97454b0ba0d66f7b6b833e97850`; it is not a new Rust test result.

I read the diff, the complete extracted validator and its eight regression tests, and the supporting `CellPartitionOwnerV1::check_commit`, `CellStateProposalV1::settle_at`, `decide_cell`, `SparseCheckpoint`, `sparse_tick`, definition validation, and sealed authority type. I ran no Rust command, changed no implementation/test file, and did not use the remote build target. The implementation agent's reported old-code five-test failure is separate execution evidence.

## Important findings

### 1. Existing V1 replay acceptance is preserved

`cell_journal_codec.rs` still decodes the same tag, revision/epoch, times, tick, receipt fields, policy, and costs. `encode_commit` is unchanged. The checks formerly inline in `apply_record` are present in `cell_journal_transition.rs:23–86`, including sparse-state recomputation, temporal ordering, scope/body/input bindings, semantic and output identities, checkpoint before/after, checkpoint size, total input length, complete canonical policy, and deadline abstention.

The three added checks do not narrow the set of previously readable V1 records: decoded receipt scope is already constructed from `spec.scope`, and `Reader::ppm` already bounds confidence and OOD to one million. They close live-input holes that the old replay decoder itself rejected or normalized. Validator errors are mapped back to `JournalCorrupt` by `apply_record`, retaining the cold-replay error boundary.

The decoder's remaining implicit bounds are covered before new live append: native width is at most 256; successful `sparse_tick` requires both vectors to match it; valid definitions have at most 256 candidates; the validator requires exactly that policy length; stable IDs are bounded to 128 bytes, below the decoder's 1024-byte read bound. A selected entry at exactly one million plus a nonnegative total of one million implies every other policy probability is zero, so policy ppm decoding cannot reject an accepted live policy for exceeding one million.

### 2. Full checkpoint equality is the correct comparison

`cell_journal.rs:443–454` recomputes the checkpoint from the fixed partition definition, admitted snapshot, and proposed tick, then compares the complete `SparseCheckpoint` using its derived `Eq`. This covers all state arrays and private reconstruction context, including `body` and `projection_count`, in addition to the stored digest. Those fields are deterministically reconstructed by `sparse_tick`; they contain no pointer identity, wall-clock sample, random value, or transient cache. A valid proposal from `decide_cell` therefore yields the same value.

The check is needed even when a receipt's checkpoint digest has the expected value: V1 persists the tick and reconstructs state; the live owner previously published the separately supplied checkpoint. Comparing only the receipt would not establish that live state equals reconstructed state.

### 3. Settlement and exact historical replay keep their ordering

The exact receipt replay check remains first at `cell_journal.rs:439–440`, before settlement, recomputation, append, or witness acknowledgement. An exact historical duplicate therefore returns the original receipt even if the supplied current time has advanced past its old deadline. A differing receipt for an existing operation still produces `OperationConflict` in the same place.

New work is settled at the supplied commit time before validation. This is the required ordering: a legitimate late delivery is converted to the canonical abstention before `deadline_exceeded` and selected-candidate checks. The later in-memory owner's second `settle_at` call uses the same timestamp and is idempotent. A tampered private `abstain_candidate` cannot create a late acknowledged action, because the shared validator compares the settled selection with the definition's actual abstention candidate.

The new validator reads state and allocates local values; it does not mutate the journal, witness, owner, or pending admission. All new rejection paths precede `persist`. Existing exclusive `&mut self` ownership preserves the already checked snapshot and pending operation through persistence and publication.

### 4. No remaining omitted field was found that defeats this recovery invariant

Assume the previous prefix is recoverable under the same valid partition specs and existing journal persistence guarantees. The live precheck establishes matching snapshot, pending admission, operation identity, input digest, deadline, representation/tick equality, and available revision/receipt capacity. Settlement and the shared validator then establish exactly the values encoded for replay. Replaying that record obtains the same prior snapshot, the same tick, the same recomputed checkpoint, and the same receipt.

Receipt fields not stored independently are accounted for: scope now matches the fixed spec; representation already matches the persisted tick through `check_commit`; authority is a sealed singleton `AuthorityPosture::DENY_ALL`, so a distinct granting value cannot be constructed through the safe type API. The full checkpoint comparison makes the next snapshot identical. The replay owner's existing pending checks therefore see the same identity and timing values as live commit. Under these conditions, the newly acknowledged record preserves prefix recoverability and live/cold state equality.

This is a persistence-consistency argument. The patch does not newly verify model correctness, recompute all calibration decisions, or establish empirically optimal policy selection; those are separate responsibilities and were not claimed by the old replay checks.

### 5. Added cost is bounded, but no latency measurement is claimed

Each new journal commit performs one additional deterministic sparse transition and a full checkpoint comparison. `sparse_tick` uses bounded native width (at most 256) and inhibition edges (at most 4096), including bounded allocations and sorting. It invokes no model, I/O, or clock read. Replay's sparse computation count is unchanged. The new live cost is real; this review did not benchmark it or claim a hard real-time bound. Existing commit timestamps remain caller-supplied logical timestamps, as before.

## Test review

The new sibling module is wired from `cell_journal_tests.rs`. Its helper checks more than an error return: journal bytes, witness value, and live snapshot remain equal; cold reopen succeeds; the admitted inference remains pending; revision remains zero. The eight cases cover wrong checkpoint-after, wrong checkpoint-before, substituted state, wrong checkpoint size, tick scope drift, receipt scope drift, out-of-range confidence, and out-of-range OOD. These are appropriate recovery-invariant regressions rather than checks that merely mirror the extracted implementation.

Existing late-delivery and exact-receipt recovery coverage is relevant to the stated ordering proof. Full test execution and any subsequent formatting belong to the implementation agent. `git diff --check` passed for the three tracked changed files during this review.

## Reviewed content identities

All paths below are relative to `/workspace/scratch/fcf2ff80ef6d/hepta-private-ci`.

| File | SHA-256 at review |
| --- | --- |
| `codex-rs/hepta-neuron/src/cell_journal.rs` | `bcd5f3503e2c458d88451ddd4868f7165aa797a6073983a704ead00170363522` |
| `codex-rs/hepta-neuron/src/cell_journal_codec.rs` | `4f6c24982a3ea907eda7a76815d08093c954300f0e4af5bf4079e6d1a572152f` |
| `codex-rs/hepta-neuron/src/cell_journal_transition.rs` | `c54c39a647b206f0e569a40e377dca863745cc572c8a10e0663dc201a342a4e2` |
| `codex-rs/hepta-neuron/src/cell_journal_transition_tests.rs` | `1452b42371cfaf92da800923cb2e0ec1291dee25f6b584394f1b8b957c5b083d` |
| `codex-rs/hepta-neuron/src/cell_journal_tests.rs` | `6075796d1a1bc232c06b7d52023a47a3ec68df752d843b46c03cb2fa61088dd8` |
