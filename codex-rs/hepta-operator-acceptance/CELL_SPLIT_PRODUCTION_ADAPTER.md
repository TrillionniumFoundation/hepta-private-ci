# CellSplit production target-host adapter

`ProductionTargetHostRuntime` is the owner-bound composition root for the real
CellSplit target-host lifecycle. It has no filesystem, network, signer-key,
token, password, CAS, CNS, telemetry, or hardware side effects. The deployment
must provide every handle in `ProductionTargetHostRuntimeConfig`; absent or
misbound handles return `MissingExternalInput`, `UnboundOwner`, or
`WrongTrustRoot`. `blocked_packet()` is diagnostic and always carries
`productionEvidence: false`.

The adapter requires one explicit namespace and trust-root binding for each
owner: artifact/CAS registry, CNS route, fault injector, tombstone, TaskFlow,
host telemetry, hardware attestation, learning ledger, future-window evaluator,
and evidence signer/observer. Each owner returns an immutable predecessor-bound
receipt; the adapter checks generation fences, receipt-chain predecessors,
operation idempotency, and abort state before advancing.

The fourteen steps are `OwnersBound`, artifact/CAS load, CNS route cutover,
dispatch, clean restart, approved power-loss, recovery, rollback, tombstone,
old-generation rejection, future-window evaluation, host/observer signing,
TaskFlow/learning-ledger replay, and independent verification.

Exported packets cover artifact/CAS/registry, CNS dispatch, route-fence restart
replay, restart/power-loss/rollback/tombstone/no-resurrection, resource samples
and attestation, baseline/future-window observer evidence, signed target-host
evidence, TaskFlow event chains, learning-ledger witness frontiers, and
independent evaluator receipts. TaskFlow run, learning-ledger append, and
no-resurrection tombstone receipts are retained as transient packet evidence
even when a later step blocks. The canonical packet/signed-envelope verifier
must attest the exact packet digest before `run_production_lifecycle` can set
`productionEvidence: true`; missing or failed verification returns a blocked
receipt with `productionEvidence: false`. The existing signed-evidence
verifier remains the only path that can accept a host/observer envelope.

The packet layout containing these verifier and transient-receipt fields is
exported as schema V2. V2 readers default missing new fields so previously
stored V1 packets remain readable; V1 consumers must reject V2 packets by
schema before processing them.

No target host, hardware attestation, fault injector, observer/evaluator, or
production owner is connected in this repository checkout. Therefore no
production evidence or activation claim is emitted here.

## Supervisor monotonic readback

The read-only Supervisor RPC takes a journal domain and a fresh challenge.
Its service requires three matching durable-source observations, each checked
against independently signed custody, before creating a positive response.
The separately pinned custody key must differ from the RPC signing key.

The service also retains a process-local high-water mark for at most 4,096
journal domains. It rejects lower authority epochs or revisions, regressed
durable source sequences, and changed identities at the same frontier.
Advancing a frontier requires a new durable source sequence and new checkpoint
and original-store record identities. Once the domain limit is reached, a new
domain is refused; existing floors are never evicted to make room. The floor
is retained before sending the response, including when socket delivery fails.

These local floors last for the process lifetime. Restart and disk restoration
still require the separately administered monotonic custody owner and its
current durable record. The repository disk fixtures exercise source behavior;
deployment must supply independent signer custody, current NDU/Selector
admission, and original-owner and observer evidence. A successful challenged
readback supplies evidence to those checks and does not authorize a split,
activation, or promotion.
