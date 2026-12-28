# `auth.authbus` current implementation

## Current executable contract

The current candidate contains two deliberately separate AuthBus surfaces.

Signed message ingress verifies issuer-bound Ed25519 claims and consumes replay
state in the existing evidence SQLite owner. `SignedMessage::authenticate`
binds issuer/key epoch, message, subject, scope, payload, sequence and expiry.
`HeptaEvidenceStore::enqueue_authbus_message` atomically advances replay and
inserts the immutable delivery. Agentd's signed-text ingress is a named product
caller: it binds the Agent subject/thread scope, uses the durable outbox, and
delivers through the existing App Server queue.

Production-configured signed ingress also requires an independently retained
replay checkpoint outside the Agent home. Agentd opens and reconciles that
witness before attaching the ingress. Every successful replay mutation is
published as local-pending -> external fsync/rename/directory-sync -> local
promotion before admission success is reported. An older restored evidence
database therefore fails closed against the newer external witness.

The public policy/quota owner is `AuthBusAuthorityOwner`. Its borrowed
`AuthBusAdminPort`, `AuthBusEffectPort` and `AuthBusReadPort` expose separate
administrative, effect and observation operations. The crate-private
`AuthBusAuthorityHost` and private store module implement durable policy
revisions, issuer lifecycle, trusted-time floor, quota, reservations and
settlement behind that owner.

The owner retains distinct writer leases for the database and independently
retained authority checkpoint in separate canonical private parent directories.
Mutations enter a bounded 64-command owner queue; accepted commands remain owned
by the worker when a caller drops its response wait. Every authoritative table
mutation marks the semantic frontier dirty in the same SQLite commit, and
mutating owner calls acknowledge success only after the matching checkpoint
publication and writer-lease revalidation.

Trusted time can no longer be fabricated by external callers:
`TrustedTimeSample` is opaque outside the crate and is produced by verification
of a signed `SignedTrustedTimeAttestation` from an active registered
`TrustedTime` issuer. Policy decisions remain `AuthorityPosture::DENY_ALL`;
they permit reservation decisions but do not mint final-use authority.

Quota accounting uses checked integer
`available + reserved + consumed == limit` semantics. A reservation binds the
stable operation ID, quota, amount, effect digest, policy identity/revision and
decision digest. The lifecycle is
`Held -> DispatchAttempted -> {Indeterminate, Settled, Released}` with
`Held -> {Cancelled, Expired}` for proven pre-dispatch terminal outcomes.
Restart detects pre-crash `DispatchAttempted` rows, blocks new reservation
issuance, and converts them to `Indeterminate`; their quota remains held until
authenticated terminal evidence arrives. Terminal rows may be moved to an
immutable archive without freeing their operation identity for reuse.

`BaoClient::consume_kv_v2_with_authbus` is the current source-composed external
effect path. It combines the caller-supplied durable operation identity,
AuthBus policy/quota reservation, the exact `FinalUseBinding`, a durable
dispatch fence immediately before the existing final-use protected HTTPS call,
and independently signed settlement evidence. Timeout, transport loss,
consumer-indeterminate or ambiguous final-use failure preserves the reservation
as indeterminate instead of refunding it.

The legacy `PreverifiedAuthEnvelope` / `ReplayWindow` API remains an
in-process compatibility surface. It does not authenticate signatures, survive
restart, reserve quota or grant effect authority.

## Public symbols and source bindings

- signed authentication: `IssuerRegistration`, `SignedMessageClaims`,
  `SignedMessage::authenticate`, `AuthenticatedMessage` in
  `codex-rs/hepta-authbus/src/signed.rs`;
- public durable owner and borrowed ports: `AuthBusAuthorityOwner`,
  `AuthBusAdminPort`, `AuthBusEffectPort`, `AuthBusReadPort` in
  `codex-rs/hepta-authbus/src/owner.rs`, re-exported by `src/lib.rs`;
- public policy/reservation/settlement values and private implementation in
  `codex-rs/hepta-authbus/src/{authority,quota,settlement,host,authority_store,quota_store,settlement_store}.rs`;
- issuer/trusted-time lifecycle in
  `codex-rs/hepta-authbus/src/{trust,trust_store}.rs`;
- authority rollback/restart reconciliation in
  `codex-rs/hepta-authbus/src/recovery.rs` and migration
  `0004_recovery_retention.sql`;
- durable signed ingress/replay/outbox in
  `codex-rs/hepta-evidence/src/authbus_{store,outbox,outbox_worker,recovery}.rs`;
- Agentd source composition in
  `codex-rs/hepta-agentd/src/{authbus_ingress,authbus_checkpoint,runtime}.rs`;
- final-use/quota provider composition in
  `codex-rs/hepta-bao-adapter/src/https_consumer.rs`.

## Durability and activation

Policy, quota, reservation, issuer and trusted-time state use WAL SQLite with
FULL synchronous writes and `BEGIN IMMEDIATE` serialization. Policy revisions
are retained in an append-only history; revoked policy heads can be retired only
after live reservation references are gone. Retired issuer epochs remain
tombstones while no longer consuming active-lifecycle capacity.

Both replay state and the policy/quota/trust state have separate external
anti-rollback witnesses. These are source-implemented host protocols, not proof
that a production operator has provisioned independent checkpoint storage or
trust roots. Product source composition exists for Agentd signed text and the
Bao read boundary; activation, target-host qualification and operator acceptance
remain separate gates.

## Target-only design

The following are not established by this candidate:

- a production deployment of independently governed trusted-time/checkpoint and
  issuer-key services;
- production qualification of the existing SQLite `kernel.operations` owner and
  its composition with the Bao caller. AuthBus binds the supplied stable
  operation ID but does not replace that owner;
- generic provider/effect coverage beyond the registered Agentd signed-text and
  Bao KV-v2 read paths;
- distributed multi-host AuthBus ownership or consensus;
- independent security acceptance, canary/promotion or release.

## Known limits and non-claims

`AuthBusAuthorityHost` is crate-private and `AuthBusAuthorityStore` is in a
private module. External product callers use the owner ports, so a public
low-level store cannot bypass checkpoint acknowledgement. The owner leases and
external checkpoint hardening currently rely on Unix ownership, single-link,
private-directory and fsync semantics; the non-Unix owner path fails closed.

The Bao path still consumes a caller-provided stable operation identity.
`codex-rs/hepta-operations` contains both bounded reference semantics and a
standalone durable SQLite owner. The separate integrated SQLite implementation
is in `codex-rs/hepta-memory/src/production_writer.rs`, using the local
lease/outbox journal and `operation_claims.rs`. Neither owner is implicitly
selected by the Bao quota API.
`production_cognitive_source_target.rs` implements the explicit cognitive-source
destination. The lower-level `local_lease_outbox.rs` development API does not
itself grant production authority.

The named Agentd caller is `AgentdProductionWriterHost` in
`codex-rs/hepta-agentd/src/production_writer_host.rs`; `runtime.rs` starts its
observer-only `run_production_operation_reconciler` when explicitly configured.
`config.rs` defaults both `production_writer_host` and `production_operations`
to `None`. A host must supply the recovered writer, current authority, registered
destination and grant provider. These source paths do not establish a default
writer bootstrap, a Bao-to-operation-owner composition, or completed
cross-owner and target-host production qualification.

Queue acceptance is not provider/model terminality. AuthBus receipts and policy
decisions do not grant final-use authority. An indeterminate reservation is not
automatically retried or refunded.

## Verification

Focused native tests cover signed-field substitution, replay contention and
reopen, outbox crash-after-send-before-ack, last-unit reservation races,
idempotent settlement, explicit cancellation, database-level illegal
state/deletion rejection, terminal compaction, real old-database rollback
detection and restart reconciliation. Bao product tests exercise real local TLS
through policy -> reserve -> dispatch fence -> final-use -> signed settlement,
plus timeout/indeterminate quota holding. Agentd product tests exercise the real
daemon/App Server signed-text queue with the external replay witness.

These are source test identities until the exact source-head and deterministic
synthetic-merge workflows for this unchanged candidate reach terminal success.

## Integration prerequisites

Production enrollment must provide independently governed issuer keys,
revocation feeds, trusted-time attestations and both external checkpoint stores.
A provider host must supply the canonical operation identity and current
`FinalUseAuthority`; the same final payload/effect binding must be used for the
reservation and final-use grant. Operators must complete target-host
crash/power-loss, capacity, backup/restore and independent security
qualification before activation.
