# Prepared-only recovery with an older terminal release journal

Status: static followup finding; no repair to recovery authorization in F18-02 v2, no project execution.

## Exact source chain

- F18-01 supervisor.rs a6abd840d58e0988e0fa0d9c9e5dedcda4a8728c: recover 61–117; recover_signed_intent 730–925; resolve_production_recovery 1007–1223.
- release.rs 394464915486a2e5e1db97bdd66d5c11a2a2bf31: prepare transaction 95–147; upgrade_slot 245–325; recover_release_transaction 474–509.
- signed_intent.rs f6ef049a06e57cd523da4de40f6071fa34529abb: statuses 32–44, original unresolved guard 243–265.
- recovery.rs 039992f36735a70d88f76937ec4152ec69e2d187: recover_slot 195–366.

These are normal lifecycle and persistence contracts. The finding does not assert a live incident or a reproduced fault.

## State supported by the code

A completed signed Upgrade leaves a terminal release transaction and terminal intent. The next admitted operation may attempt its new Prepared before upgrade_slot replaces the release transaction. If the writer returns an ambiguous error there, the old terminal transaction remains unchanged. V2 supplies a live recovery gate and best-effort durable recovery for the new intent.

On cold recovery, recover_release_transaction assigns that old transaction to slot.release_transaction and immediately returns because its phase is terminal. recover_signed_intent cannot infer the new intent terminal from it, because grant/source/target/kind must match. Keeping the new intent unresolved is correct.

## Current explicit recovery limitation

The local digest-bound Abort ceremony additionally requires either no transaction or a transaction for this exact new intent, with phase RecoveryRequired or Aborted. An older different-grant Committed/RolledBack/Aborted transaction fails this predicate. The external signed recovery RPC requires a matching RecoveryRequired release transaction, so it also cannot resolve a Prepared-only operation lacking that transaction.

Consequently, in that legitimate history, existing recovery can quarantine correctly yet offer no supported terminalization through these two code paths even after the original clean process-free requirements are met. This conclusion is about available branches in the reviewed code, not a claim that any service is currently stuck.

## Boundaries retained

- No old record is deleted, rewritten as current, or treated as evidence of current completion.
- No UNKNOWN or RecoveryRequired transaction is made terminal without its original evidence and authority.
- No automatic Abort is introduced.
- The original directive digest, lease-absence-before-adoption, no-runtime, no-matrix-runtime, no-release-change and identity checks remain unchanged.
- Abort continues to mean rejection of the exact ambiguous grant, not proof that no process action occurred or that the source release is unchanged.
- Two writes leaving no current durable intent cannot promise a cold witness. This is reported explicitly.

A possible later change would need to distinguish a preserved unrelated historical terminal transaction from every unresolved/current transaction, and re-prove the exact original clean-cut and identity predicates before allowing the explicit Abort directive. That proposal is not implemented or approved here. Any future patch needs its own pinned preimage, narrowly scoped normal regression tests, and ROOT review.
