# Pre-gate scope review addendum — 2026-12-21

This records a real independent static finding, its repair, and a new targeted regression before any §9B Rust gate. The original protocol remains byte-for-byte preserved.

## Finding and repair

The original extend operation checked parent artifact/head/anchor and historical member inclusion, but it did not compare the historical member-index coordinate system with the newly supplied parent. A different real Ledger storage binding can replay the same signed events, keep exactly equal records and dataset receipts, and cold-load the same published g2 artifact. Therefore artifact/row equality alone does not preserve the pending state's original Ledger scope.

After taking the old opaque state, extend now recomputes row_index_digest(current_parent, old_rows) and compares it with the saved member_index_digest before collecting new rows. A mismatch leaves the old state consumed, takes the supplied parent's loaded capability, and returns fixed-anchor original row scope. The index already binds the actual Ledger identity, consumer/workspace, principal, schemas, cell, semantic members and row values; no new permission or owner is introduced.

The original state implementation is retained separately as STATE_BEFORE_SCOPE_FIX.rs, SHA256 1fb89e93 (full SHA is recorded in the file manifest). The repaired pre-format implementation SHA256 is 3e6b7c3425c3c130ac69a952e3b8804bea5b33cd370e0b3d8ba90b480979bcca.

## Regression design

fresh_equal_parent_in_other_real_ledger_cannot_migrate_pending_state constructs two real DurableLedger / LedgerWitnessStore / LedgerWriter owners with distinct storage binding digests and the same activated test trust. The second owner receives the same four facts by normal append_decision / append_outcome calls using deterministic fixture signature reconstruction. This is fixture signing, not unsigned Ledger recovery.

It requires complete records and chain equality, successful reading of the original frozen dataset receipt, a real cold read of the same g2 published payload through the second Ledger, equal fixed-anchor moments/member values, and unequal scope-bound member indexes. Extending the first pending state using the second fresh parent must reject, close the old state, and close that supplied parent. Artifact registry state must remain unchanged.

The integration source now has seven new real-owner tests; the separate codec unit module has two numeric/format tests. Normal just test gates will report their actual discovery and execution counts. This addendum does not claim those tests have run.

## Scope

Published-parent input/state reconstruction only. No new g3 fit, candidate, publication, installation owner, descendant grant, anti-rollback service, cross-store atomic fence, or performance advantage. The original g1 fixed-anchor and V1 first-hop admission guards remain in force.
