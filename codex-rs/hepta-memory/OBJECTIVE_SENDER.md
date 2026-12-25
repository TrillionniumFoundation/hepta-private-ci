# Objective sender: protected current-cut and migration boundaries

The current product sender remains attached to the original protected writer
and checkpoint owner. Retain-before-send, the exact current-cut ACK,
process-generation binding, original private ticket, and the same SQLite
barrier/settlement checks are part of that contract. A descriptor ACK, raw
snapshot read, local metadata receipt or an unknown transport result does not
satisfy the independent current-cut acknowledgement. Cancellation or uncertain
settlement must not rearm an already attempted operation.

The ordinary compiled migration chain now ends at version 24. Version 23 retains
`migrations/0023_pre_boundary_rejection_insert_guard.sql`; version 24 adds
`migrations/0024_replay_grant_effect.sql`.
`src/cognitive_legacy_lineage.rs` recognizes finite historical families by
their complete original migration identities. Its separate Current-origin and
Source16d migrators preserve the original descriptions and checksums, and
append only their reviewed lineage-specific changes. In particular, the Source
objective migration numbered 17 is historical; it is not installed over the
current objective migration slot.

An incomplete Source16d prefix, including the original version-20 database,
is rejected by the normal open path and requires the explicit independently
authenticated Current transition. Completed retained lineages are checked
against the current schema and exact ledger. A known schema digest alone does
not relabel a mixed or unknown migration history. The old version-22 Current
schema/oracle and Source migration numbering printed in the verbatim parent
sections are historical identities, not instructions to replace the current
compiled migration list or checksums.

The merged Notes and desktop request paths retain their original bounded,
same-writer request records, exact dispatch/source attribution and read-only
recovery interfaces. Historical raw payloads cannot supply a missing typed
retirement grant. The independently authenticated owner, original live verifier,
current lease and matching protected checkpoint remain necessary.

The two complete parent accounts below preserve all original procedure and
failure details. A historical command, test count, recovered object or
successful fixture does not establish a new product execution. Use the live
root sender and explicit Source-named observation interfaces according to
their actual types; do not infer a conversion from a common DTO name.

## Bound implementation files

- [codex-rs/hepta-memory/src/objective_sender.rs](src/objective_sender.rs)
- [codex-rs/hepta-memory/src/production_writer.rs](src/production_writer.rs)
- [codex-rs/hepta-memory/src/cognitive_store.rs](src/cognitive_store.rs)
- [codex-rs/hepta-memory/src/cognitive_legacy_lineage.rs](src/cognitive_legacy_lineage.rs)
- [codex-rs/hepta-memory/migrations/0023_pre_boundary_rejection_insert_guard.sql](migrations/0023_pre_boundary_rejection_insert_guard.sql)
- [codex-rs/hepta-agentd/src/production_composition.rs](../hepta-agentd/src/production_composition.rs)

## How to read the retained parent documents

The current-interface guide above records the resolved routing and compatibility boundaries. The following Current parent text is retained in full with recorded layout normalization, followed by the entire Source16d document in a historical text fence. Original dates, commit identities, migration numbers, test outputs and proposed steps remain attached to their original parent scope. They do not override the guide above or establish a new qualification, activation or execution.

Current parent: `beaa1060ea8ec2b69f2f17cc8b028a7c46c1fcf5`; Source parent: `16d1daa65192b152b232d3536f0a87d1fea7b11f`.

Layout normalization only aligns the original Markdown tables and JSON examples with the repository formatter. All original prose, example values, controls and order are retained; the Source appendix remains exact original bytes.

## Retained Current document

<!-- retained-current-source sha256:2f25a8b3c7d96fb8482b64e9d32acd27a76b54620a44f401313945c4ff5875a8 begin -->

# Original-owner Objective sender retention

This slice implements Objective submission retention inside the existing
`CognitiveStore` and `ProductionDurableWriter`. It uses the writer's original
database, lease, process lock and retained live authority verifier. It does not
open another store, allocate an effect operation or send an Objective.

The original R3 proposal was based on Hepta commit
`16418ddc3416a38a122b883cee46e2d3583cbd41` (tree
`43fde98e9ea789b81b941e48bb65300c76c4292c`, PR #3398). The owner mechanisms described here follow the integrated
Memory source, whose exact identity is recorded by each validation receipt. It retains the shared typed
`codex_hepta_agent_protocol::AuthBusObjectiveIngress` parser, including the
optional `frozen_credit_v1` body field, and its actual Cargo dependency.
The Agentd factory and transport composition described below are integration
requirements; this document does not mark their separate source or native
qualification as complete.

## Owning code and state

| File                                   | Responsibility                                                                                                                                                                                                                                             |
| -------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/objective_sender.rs`              | Original active-writer current-cut ACK, restricted capability on the same `Arc<ProductionDurableWriter>`, one local send transition, checked observation append, cancellation, shared post-commit checkpoint protocol and acknowledged recovery snapshots. |
| `src/objective_sender_model.rs`        | Bounded structural projection of the original `AuthBusObjectiveIngress`, exact input bytes, complete transport origin and writer fence.                                                                                                                    |
| `src/objective_sender_store.rs`        | Original SQLite transactions for atomic retention, immutable events and bounded private enumeration.                                                                                                                                                       |
| `src/objective_sender_integrity.rs`    | Startup/recovery validation of raw bytes, metadata, original historical leases and the complete event chain.                                                                                                                                               |
| `src/objective_sender_read.rs`         | Original-owner enumeration, recovered handles and raw snapshots, with no send permission or independent checkpoint acknowledgement.                                                                                                                        |
| `migrations/0020_objective_sender.sql` | Two domain tables, original lease foreign keys, immutable rows, contiguous events and uniqueness constraints.                                                                                                                                              |

The request and its initial `permit_issued` event commit in one original
`BEGIN IMMEDIATE` transaction. A deferred foreign key prevents a request from
committing without its first event. The request preserves the exact supplied
JSON and its full origin: Agent, generation, outer request ID, expected peer
UID/PID and endpoint identity. The canonical signed-body hash and raw-input
hash supplement the original bytes; neither replaces them or authenticates an
issuer. Parsing does not compile an Objective or create a new signature.

Uniqueness is stronger than the outer request ID. The same owner cannot retain
a second request for a Run, the same issuer/key-epoch/message ID, or the same
issuer/key-epoch/sequence. Reformatting JSON, changing the socket path, replacing
the peer PID, opening a new facade, changing the writer lease or advancing the
generation does not provide another opportunity for an already-retained Run.
The original RunStart publication for that Run remains the receiving owner's
responsibility.

`permit_issued` records that the opportunity has been irreversibly occupied. It
does not say that bytes reached Agentd. A process that dies immediately after
this commit leaves an unknown request with no new sending opportunity.

## Independent current-cut acknowledgement

The embedding host must implement `ObjectiveSenderCheckpoint`. There is no
default implementation. The embedding must supply a provider that independently authenticates,
durably publishes and returns this CognitiveStore current-cut acknowledgement.
Memory constructs no default provider and derives no recovery authority from
the database being recovered.

After each committed request, observation or cancellation, the capability:

1. Acquires the same database's original `BEGIN IMMEDIATE` write serialization.
2. Revalidates the original live lease and captures the entire original
   `CognitiveRecoveryAnchor` with the original capture function. Any intervening
   committed writes are included in this cut.
3. Calls the external acknowledgement under its configured deadline with that
   exact cut and the actual checked original writer fence. The callback must independently
   authenticate the owner and publisher, fence stale publishers, and durably
   establish that the exact cut is current.
4. Requires an exactly matching acknowledgement, rechecks the retained live
   authority and releases the read-only snapshot transaction by rollback, then
   performs a final live-authority check.

The SQLite write lock remains held through the external callback and its first
post-ACK authority check; one final live check follows rollback. A
capability-local mutex would not serialize other original
writers and is not used. The callback must never re-enter this CognitiveStore;
it must also prevent background publication of an obsolete cut after its future
is cancelled. The supplied deadline is positive and at most five seconds.

This is a cooperative Tokio timeout, not a preemptive wall-clock limit. Each
checkpoint future poll and every synchronous verifier, protected-clock or
observation-check callback must be bounded and nonblocking. The embedding must
meet these requirements; the timeout cannot interrupt a blocked callback or
CPU work that does not yield. Cancellation must release external resources
without continuing a stale publication in the background. No extra worker,
runtime or substitute authority service is supplied by this capability.
The deadline applies only to the acknowledgement future. Waiting for the
original transaction, bounded full-state capture, synchronous future construction,
authority checks and rollback are not covered by an overall wall-clock deadline.

An error after the first commit, including acknowledgement refusal, mismatch,
deadline, cancellation or final authority rejection, grants no ticket. Returned
post-commit errors are `AcknowledgementUnknown`; the committed fence is not
rolled back or reset. Future cancellation likewise leaves the first commit and
drops the second snapshot transaction. SQL acquisition and settlement retain
separate ordered guards: cancellation or unknown settlement fences the owner
before the pending future is dropped. The protected ACK and SQL rollback are
acknowledged separately. Later independent exact-cut readback can establish
evidence but never reset that generation's write/effect gate. A retry through
a fresh facade finds the existing record and cannot receive another ticket.

This callback acknowledges database recovery state. It is distinct from an
Objective history publication anchor and from AuthBus replay checkpoints. A
call to `recovery_anchor()` is only a local integrity witness and cannot stand
in for the external acknowledgement. A provider that simply echoes its input
does not meet the production contract.

The acknowledgement establishes a current cut at this serialized boundary.
This slice does not retrofit checkpoint publication onto every other original
writer operation. Later writes in other domains require their own host
checkpoint integration; an outdated cut must cause exact recovery to refuse.

### Current active writer without an Objective request

`ProductionDurableWriter::checkpoint_current(&checkpoint, deadline)` exposes
that same original transaction and ACK protocol without creating a request,
sender event, ticket, cancellation right or sending permission. It first
validates the positive, at-most-five-second ACK deadline and the retained live
authority, then captures the full cut with the original active lease and writer
fence under `BEGIN IMMEDIATE`. The independent ACK must match that exact cut.
The write lock remains held through the post-ACK live check; after read-only
rollback, another live check precedes returning the cut.

The sender's post-commit ACK and acknowledged snapshot use the same
transaction/ACK protocol while additionally retaining the original process
binding checks. The snapshot keeps its original transaction throughout. The returned cut describes the serialized checkpoint
boundary; another original mutation after unlock can make it stale. It is not
a claim that the cut remains current at every later observation.

This entry point requires the original **current active lease**. It refuses an
expired, superseded, released or rolled-back writer, and does not call the
publisher after a terminal lease. It cannot publish a cut after `release` or
`rollback_lease`; terminal-cut publication requires a separate original-authority
transaction design. A trusted host may use it at an active-writer success
boundary, but it does not retrofit publication onto every semantic mutation,
dispatch claim or outcome reconciliation. Notes terminal receipt retirement
has its own original transaction and metadata-ACK protocol; this API does not
assert an independent full-cut acknowledgement for that protocol.

The R3 strict Agentd factory design requires an explicit `Arc<C>` of this
same checkpoint and a deadline. Its required sequence preserves the independently
authenticated **initial** recovery cut, recovers the original owner and acquires
its lease, completes any original Notes handoff, then acknowledges the changed
live cut before installing either config handle. Its typed result must return
an Objective sender bound to that same writer and checkpoint Arc. Recovery
authorization must never be derived from the database being recovered. Notes
`attached` remains a descriptor handshake, not a persisted CognitiveStore record
in the cut. This Agentd integration requires its own reviewed source and tests.

## Host call sequence

The trusted host creates the capability from its already-open original writer:
`writer.objective_sender(checkpoint, deadline)`. It supplies the original raw
issuer envelope and configured transport identity to
`ObjectiveSenderRequest::from_original`. That constructor performs structural
and size checks only.

Before any transport I/O:

1. Await `retain_before_send(request)`. Only successful retention and independent
   acknowledgement return an opaque, non-cloneable ticket.
2. Await `mark_send_started(&ticket)` on the same original writer. This first
   consumes the local permission, then rechecks the original authority, lease
   and WAL/FULL durability. Failure cannot rearm the ticket.
3. Enter the existing original Objective transport once. A transport error,
   lost reply, partial write or generation change is never a resend instruction.

The ticket retains a weak reference to its issuing original writer. A new
facade using the same `Arc` can operate on it; dropping and reopening a writer
does not make an old unused ticket transferable to the new owner instance.

Fresh retention requires `origin.spawn_generation` to match the capability's
fixed process generation. The explicit `objective_sender_for_spawn_generation`
constructor uses the retained live verifier to authenticate this binding
independently of the writer lease generation. The compatibility constructor
`objective_sender` selects the lease generation. Supervisor process changes
and lease succession remain distinct transitions. Recovery preserves an old
origin under a current writer but grants only read/observation access, with no
send or unused local cancellation permission.

Original Notes or Desktop navigation references remain exact retained binding
data. Shape and mutual exclusion checks grant no source, write or effect
authority.

`retain_observation` persists bounded exact JSON with a typed Submission or
History kind. It requires a started, previously observed or recovered ticket.
The owner preserves earlier observations when a later query is unavailable.
Only the exact same submission observation is idempotent; a conflicting second
submission observation is refused. Observation contents are data, not an
authenticated publication, a Run completion or an effect receipt. The original
transport/host adapter must validate the original response and retain a real
journal ACK before exposing a history anchor. The ordinary Objective admission
response has no journal publication sequence to synthesize such an anchor.

### Concurrent semantic observation checks

The generic `retain_observation` API preserves exact data but does not interpret
the meaning of history publications. A separate `snapshot`, application-level
check and later generic append do not make a semantic invariant atomic: two
recovered handles can both see no history and then append different first
publications. The generic API retains this existing behavior.

Trusted composition code that must enforce an invariant uses
`retain_observation_checked(ticket, observation, check)`. After the original
ticket and live-authority checks, it acquires the original database-wide
`BEGIN IMMEDIATE` transaction, validates the current writer fence and exact
retained request, reads the current observation snapshot, and invokes the
synchronous predicate. Only an accepting predicate reaches the original
immutable append and final live check in that same transaction. A rejected
predicate rolls back before append and before checkpoint acknowledgement.

The predicate receives bounded retained metadata. It must do no I/O, waiting
or store re-entry and must not grant authority. For the Session host's receipt
format, it compares the previously retained original publication against the
new one; a later response generation does not replace the original publication.
The owner does not supply this domain rule automatically. Other trusted writers
of this publication format must apply the same invariant through the checked
entry point; using the opaque generic API can still violate it.

After a successful checked mutation, the original post-commit checkpoint
protocol still applies. An acknowledgement failure can therefore leave the
observation committed with its independent confirmation unknown. An explicit
retry of the exact same observation runs the check again and, if accepted,
obtains a fresh acknowledgement without adding another event. Neither rejection nor retry
restores sending or local cancellation permission.

### Local cancellation and worker boundary

`retain_local_cancellation` atomically consumes only a still-unused live local
permission. It cannot cancel a started or recovered request. A failed
acknowledgement may be retried only to retain/re-acknowledge the same local
cancellation; it never rearms the send. This record is not a `RunCancel` request
and makes no claim about a running Objective or another sender.

Async calls belong on the trusted host's bounded worker/runtime arrangement.
The renderer does not receive this capability, the raw payload or an independent
database handle. The capability provides no network transport or signing API.

## Recovery without a second UI ledger

`retained_page(Beginning)` reads at most sixteen exact retained requests from
the same original owner. Subsequent calls use the opaque owner-bound cursor.
Every returned request is checked against its original row, original lease and
complete retained event chain in one read snapshot, with live authority checks
before and after the read. Global retention bounds are also checked. The result
contains request data only, with no ticket or sending permission.

This is live keyset pagination. New records inserted before a previously
returned key require a fresh pass from `Beginning`; a page is not presented as
a frozen whole-store snapshot. The host keeps original bytes in its private
capability boundary and must not copy them into a renderer, model or second
request ledger.

After reading a retained request, `recover_pending(request)` independently
checks its exact original bytes and full origin again. It returns a recovered
read/observation handle. Such a handle cannot enter `mark_send_started` or local
cancellation, even when the previous process died before its first socket write.
`snapshot` returns the original ordered observations and local cancellation
fact without rewriting unknown history into a completion claim. This raw read
verifies local retained contents; it does not call the independent checkpoint.
A row may exist after its mutation committed but the checkpoint refused,
timed out or was cancelled. Reading that row, or its local recovery anchor,
cannot by itself promote an unknown acknowledgement to a confirmed
`*_recorded` view flag.

### Acknowledged snapshots for recovery projection

Use `snapshot_acknowledged(&ticket)` when restored observations will be exposed
as independently acknowledged. It validates the same owner-bound ticket and
original live authority/WAL/lease, acquires `BEGIN IMMEDIATE`, verifies and
reads the exact retained request and ordered snapshot, and captures the full
current recovery cut in that same transaction. The original checkpoint helper
checks the current writer fence, requires an exactly matching independent ACK,
and rechecks live authority. Only after read-only rollback and a final live
check does the method return the snapshot.

The database-wide write serialization binds the returned observations to the
cut acknowledged by the external provider; it is not a separate read followed
by an assumption about some later cut. Refusal, timeout, mismatched ACK or loss
of authority returns no acknowledged snapshot. The original committed records
remain available for a later explicit read/ACK. This operation adds no event,
does not alter ticket state, and grants no send or local cancellation right.
It can acknowledge a previously committed cancellation through a recovered
read handle without recreating cancellation permission.

The ACK establishes a cut at that serialized boundary, not a promise that the
store never changes afterward. Other original writers can advance the state
after the transaction releases. Full-store recovery still requires an
independently protected current cut, and this API does not implement that
external production service or a new UI ledger.

The retained domain has hard caps: 1,024 requests, 16,384 events overall, 64
events per request, 32 MiB of accounted retained data, 64 KiB per original
request and 16 KiB per observation. Exhaustion refuses new retention. This
slice does not delete fences or invent a garbage-collection condition that could
permit a duplicate send.

## Schema and upgrade boundary

The canonical SQLx chain retains 22 migrations with their original checksums.
Objective retention is `0020_objective_sender.sql`; the pre-boundary proof is
`0018_operation_pre_boundary_rejections.sql`; the insertion guard is
`0019_kernel_operation_destination_insert_guard.sql`; application retirement
ACK is `0021_application_retirement_ack.sql`; Notes fence exclusion is
`0022_notes_fence_exclusion.sql`. All 147 required schema objects remain checked
against oracle
`2b8f272f51d99825f6a2e87ec015215017851bb1c1199b54bbc6d44301ca64b1`.
The Evidence migration chain is independent.

The historical integrated source
`3115ed9925eecf9556f9933e95e13d63c4e3c83c` used the original ARM lineage:
Objective retention at version 18 and the pre-boundary proof at version 19,
with 19 migrations, 146 required schema objects and oracle
`671f11ffb2885d55c549a33a7aeead91f5ba0daf0301026d9ee7790825e314cb`.
That commit remains source provenance, not the current candidate identity.

The alternative ARM lineage is not installed as duplicate active migrations.
The explicit `CognitiveStore::open_with_legacy_transition` implementation in
`src/cognitive_legacy_transition.rs` already accepts only the finite original
prefixes 18 through 21 or the approved completed `Reconciled22` lineage. It
requires an independently authenticated original Current, the retained live
authority verifier, exact process/lease bindings and the original ledger and
schema identity. It copies through retained descriptors, preserves the old
migration records and data, and publishes the completed image through the
existing Dirty -> Publishing -> Current protocol. A missing or mismatched cut,
unknown lineage, or uncertain acknowledgement does not open the write gate.

`src/cognitive_legacy_lineage.rs` lets ordinary opening recognize only a completed
legacy transition; it rejects an unfinished original prefix. Reconciled22 has
the required current schema while retaining its approved legacy ledger. This
implementation is not automatic schema repair, and renumbering files or
rewriting `_sqlx_migrations` is not a transition. Qualification still requires
receipts for the exact selected implementation and host composition; source
existence and historical receipts do not establish a new native pass.

The original state capture includes all columns and exact TEXT/BLOB bytes of
both sender tables, and `verify_store` invokes the domain semantic audit. The
existing exact migration-ledger and schema-definition checks remain in force.

An old schema anchor is refused by the original recovery profile/schema check
before recovery opens source descriptors. Production `open_with_recovery`
does not migrate an old source; a caller must not fall back to legacy `open`
after this refusal. An authorized production upgrade and independently
authenticated new current cut remain an explicit host capability requirement.
The legacy cognitive record schema version stays at 1, as in the preceding
migration chain; the full 22-entry migration ledger and exact schema oracle identify this layout.

### Legacy fresh initialization boundary

An earlier Unix subprocess diagnostic exposed a distinction in the legacy
initialization path: after a crash under that run's umask, the main file was
`0600` but its WAL/SHM were `0644`. Descriptor-bound recovery correctly refused
those sidecars because it requires private `0600` files. This historical result
does not describe every current platform initialization path. In particular,
the current Windows bootstrap creates or validates the private database through
retained directory/file handles before SQLite opens it. Recovery admission is
not weakened, crashed source files are not repaired, and legacy fresh open is
not a substitute for production recovery.

The process-crash tests first create and close an explicit test-only genesis,
then enter the same original `open_with_recovery` path used by production
composition. Its private generation exists before SQLite opens its sidecars.
Only then do the tests exercise actual request/event commits and process death.
A general production fresh-store provisioning or schema-upgrade service remains
outside this slice and must not be inferred from this test genesis fixture.

## Verification and remaining integration

The original owning-package tests are `objective_sender_model_tests.rs`,
`objective_sender_tests.rs` and, on Unix, `objective_sender_crash_tests.rs`.
They cover exact bytes and complete binding, duplicate and changed-route
retention, generation change, a second actual process, withheld/mismatched/
revoked acknowledgements, actual SQLite write-lock contention, future
cancellation, immutable observations, local cancellation, startup semantic
tampering, stale schema refusal, bounded private pagination and same-owner
ticket affinity.

The checked-append regressions use two actual original capabilities and
recovered tickets. A barrier forces both old-style prechecks to observe empty
history: the real generic API is the negative control and retains both
conflicting records, while checked appends retain one and reject the other.
An exact retry obtains one new checkpoint ACK without another event. The
acknowledged-snapshot regressions preserve the real committed-but-unacknowledged
row as a raw-read negative control, exercise checkpoint refusal and timeout,
require fresh ACK before returning recovery data, and test the original SQLite
write lock through the callback. They also check that recovery adds no sending
or cancellation permission. These are test descriptions, not execution results;
the prior source version's passing count does not qualify either new API.

The crash tests end a real child process without Rust cleanup after the
original request, observation or cancellation commit. A test-host checkpoint
file is synced outside the cognitive directory, then the parent uses the
original `open_with_recovery`, reads the retained bytes from this owner and
verifies that no sending permission can be granted. Test verifier/checkpoint
implementations are explicitly test-only and are not production authority or
external checkpoint qualification.

Run owning tests through the repository entry point:

```text
cd codex-rs
just test --locked -p codex-hepta-memory
```

Actual execution results, toolchain and source hashes belong in the associated
validation receipt. Adding these tests or running the independent schema
derivation alone does not establish that the Rust package has passed.

The separate R3 Agentd composition proposal includes
`AgentdConfig::original_objective_sender(checkpoint, deadline)`, available only
from its installed `AgentdProductionWriterHost`. The required contract checks
the original Agent/generation and delegates to the same
`Arc<ProductionDurableWriter>`, retaining its live verifier. An uninstalled host
must refuse; the getter must open no store and supply no checkpoint. Its
`objective_sender_host_tests.rs` cases cover composition refusal, same-owner
ticket affinity and cross-package wire digests. Typed body compatibility must
retain `frozen_credit_v1`, Unicode, digest spelling and the original empty-source
refusal. These Agentd source and test obligations are separate from the
Memory-only command.

The proposed explicit getter is a trusted-embedding compatibility API and may
receive another checkpoint. The strict factory path instead requires
`AgentdProductionHostAttachment::original_sender`, bound to its writer and
checkpoint. This is not a global prohibition on other trusted callers choosing
a provider, nor a claim that the Agentd integration is qualified.

The no-request checkpoint regressions cover unchanged full cuts and zero sender
rows, exact original fence fields, invalid deadlines, terminal leases with zero
publisher calls, refused/held/mismatched ACKs, final live revocation, actual
SQLite write-lock contention, cancellation and later explicit acknowledgement.
The separate Agentd proposal adds mandatory-bootstrap and real Notes handoff
refusal cases. These are source-level test descriptions; an earlier source
version's execution does not qualify a later checkpoint refactor or the Agentd
factory.

Production composition still requires the real independent checkpoint
provider, the trusted adapter from the original Session owner port to this
capability, and the protected host upgrade/current-cut distribution path. None
may be replaced by a self-signed grant, an echo callback, a UI ledger or an
admission response with an invented publication sequence. This slice provides
the real original-owner persistence mechanism and keeps those remaining trust
requirements explicit.

<!-- retained-current-source end -->

## Source16d historical document (verbatim)

The full Source text below preserves its original claims and procedures for comparison. Its APIs and commands must be interpreted using the explicit routes in the guide above.

<details>
<summary>Open the complete Source16d parent document</summary>

<!-- retained-source-bytes sha256:da55f21ac0644d439b96bd8706b9b0d5fb839707c490c827447ec435745f644d -->

````text
# Original-owner Objective sender retention

This slice implements Objective submission retention inside the existing
`CognitiveStore` and `ProductionDurableWriter`. It uses the writer's original
database, lease, process lock and retained live authority verifier. It does not
open another store, allocate an effect operation or send an Objective.

The original retention slice began at Hepta commit
`16418ddc3416a38a122b883cee46e2d3583cbd41` (tree
`43fde98e9ea789b81b941e48bb65300c76c4292c`, PR #3398). No Cargo dependency or
lockfile change is required.

## Owning code and state

| File | Responsibility |
| --- | --- |
| `src/objective_sender.rs` | Restricted capability on the same `Arc<ProductionDurableWriter>`, one local send transition, checked observation append, cancellation, post-commit checkpoint protocol and acknowledged recovery snapshots. |
| `src/objective_sender_model.rs` | Bounded structural projection of the original `AuthBusObjectiveIngress`, exact input bytes, complete transport origin and writer fence. |
| `src/objective_sender_store.rs` | Original SQLite transactions for atomic retention, immutable events and bounded private enumeration. |
| `src/objective_sender_integrity.rs` | Startup/recovery validation of raw bytes, metadata, original historical leases and the complete event chain. |
| `src/objective_sender_read.rs` | Original-owner enumeration, recovered handles and raw snapshots, with no send permission or independent checkpoint acknowledgement. |
| `migrations/0017_objective_sender.sql` | Two domain tables, original lease foreign keys, immutable rows, contiguous events and uniqueness constraints. |

The request and its initial `permit_issued` event commit in one original
`BEGIN IMMEDIATE` transaction. A deferred foreign key prevents a request from
committing without its first event. The request preserves the exact supplied
JSON and its full origin: Agent, generation, outer request ID, expected peer
UID/PID and endpoint identity. The canonical signed-body hash and raw-input
hash supplement the original bytes; neither replaces them or authenticates an
issuer. Parsing does not compile an Objective or create a new signature.

Uniqueness is stronger than the outer request ID. The same owner cannot retain
a second request for a Run, the same issuer/key-epoch/message ID, or the same
issuer/key-epoch/sequence. Reformatting JSON, changing the socket path, replacing
the peer PID, opening a new facade, changing the writer lease or advancing the
generation does not provide another opportunity for an already-retained Run.
The original RunStart publication for that Run remains the receiving owner's
responsibility.

`permit_issued` records that the opportunity has been irreversibly occupied. It
does not say that bytes reached Agentd. A process that dies immediately after
this commit leaves an unknown request with no new sending opportunity.

## Independent current-cut acknowledgement

The embedding host must supply `ObjectiveSenderCheckpoint`; this capability has
no default implementation. The original Agentd Root composition supplies its
retained protected checkpoint through the original host factory. This module
does not create or independently qualify that service. See the
[Root launcher contract](../hepta-agentd/PRODUCTION_LAUNCHER.md) for the actual
handoff and owner requirements; an echo callback remains insufficient.

After each committed request, observation or cancellation, the capability:

1. Acquires the same database's original `BEGIN IMMEDIATE` write serialization.
2. Revalidates the original live lease and captures the entire original
   `CognitiveRecoveryAnchor` with the original capture function. Any intervening
   committed writes are included in this cut.
3. Calls the external acknowledgement under its configured deadline with that
   exact cut and the actual checked original writer fence. The callback must independently
   authenticate the owner and publisher, fence stale publishers, and durably
   establish that the exact cut is current.
4. Requires an exactly matching acknowledgement, rechecks the retained live
   authority and releases the read-only snapshot transaction by rollback, then
   performs a final live-authority check.

The SQLite write lock remains held through the external callback and its first
post-ACK authority check; one final live check follows rollback. A
capability-local mutex would not serialize other original
writers and is not used. The callback must never re-enter this CognitiveStore;
it must also prevent background publication of an obsolete cut after its future
is cancelled. The supplied deadline is positive and at most five seconds.

This is a cooperative Tokio timeout, not a preemptive wall-clock limit. Each
checkpoint future poll and every synchronous verifier, protected-clock or
observation-check callback must be bounded and nonblocking. The embedding must
meet these requirements; the timeout cannot interrupt a blocked callback or
CPU work that does not yield. Cancellation must release external resources
without continuing a stale publication in the background. No extra worker,
runtime or substitute authority service is supplied by this capability.

An error after the first commit, including acknowledgement refusal, mismatch,
deadline, cancellation or final authority rejection, grants no ticket. Returned
post-commit errors are `AcknowledgementUnknown`; the committed fence is not
rolled back or reset. Future cancellation likewise leaves the first commit and
drops the second snapshot transaction. A retry through a fresh facade finds the
existing record and cannot receive another sending ticket.

This callback acknowledges database recovery state. It is distinct from an
Objective history publication anchor and from AuthBus replay checkpoints. A
call to `recovery_anchor()` is only a local integrity witness and cannot stand
in for the external acknowledgement. A provider that simply echoes its input
does not meet the production contract.

The acknowledgement establishes a current cut at this serialized boundary.
This slice does not retrofit checkpoint publication onto every other original
writer operation. Later writes in other domains require their own host
checkpoint integration; an outdated cut must cause exact recovery to refuse.

## Host call sequence

The trusted host creates the capability from its already-open original writer:
`writer.objective_sender(checkpoint, deadline)`. It supplies the original raw
issuer envelope and configured transport identity to
`ObjectiveSenderRequest::from_original`. That constructor performs structural
and size checks only.

Before any transport I/O:

1. Await `retain_before_send(request)`. Only successful retention and independent
   acknowledgement return an opaque, non-cloneable ticket.
2. Await `mark_send_started(&ticket)` on the same original writer. This first
   consumes the local permission, then rechecks the original authority, lease
   and WAL/FULL durability. Failure cannot rearm the ticket.
3. Enter the existing original Objective transport once. A transport error,
   lost reply, partial write or generation change is never a resend instruction.

The ticket retains a weak reference to its issuing original writer. A new
facade using the same `Arc` can operate on it; dropping and reopening a writer
does not make an old unused ticket transferable to the new owner instance.

Fresh retention in this production composition profile requires
`origin.spawn_generation == writer.generation()`. This is the explicit
Agentd/lease-generation binding required by the original
`production_composition.rs` factory, not a claim that process generations and
lease generations are interchangeable throughout Hepta. Recovery can retain an
old origin generation under a current writer, but the recovered handle is
read/observation-only and cannot send or claim an unused local cancellation.

`retain_observation` persists bounded exact JSON with a typed Submission or
History kind. It requires a started, previously observed or recovered ticket.
The owner preserves earlier observations when a later query is unavailable.
Only the exact same submission observation is idempotent; a conflicting second
submission observation is refused. Observation contents are data, not an
authenticated publication, a Run completion or an effect receipt. The original
transport/host adapter must validate the original response and retain a real
journal ACK before exposing a history anchor. The ordinary Objective admission
response has no journal publication sequence to synthesize such an anchor.

### Concurrent semantic observation checks

The generic `retain_observation` API preserves exact data but does not interpret
the meaning of history publications. A separate `snapshot`, application-level
check and later generic append do not make a semantic invariant atomic: two
recovered handles can both see no history and then append different first
publications. The generic API retains this existing behavior.

Trusted composition code that must enforce an invariant uses
`retain_observation_checked(ticket, observation, check)`. After the original
ticket and live-authority checks, it acquires the original database-wide
`BEGIN IMMEDIATE` transaction, validates the current writer fence and exact
retained request, reads the current observation snapshot, and invokes the
synchronous predicate. Only an accepting predicate reaches the original
immutable append and final live check in that same transaction. A rejected
predicate rolls back before append and before checkpoint acknowledgement.

The predicate receives bounded retained metadata. It must do no I/O, waiting
or store re-entry and must not grant authority. For the Session host's receipt
format, it compares the previously retained original publication against the
new one; a later response generation does not replace the original publication.
The owner does not supply this domain rule automatically. Other trusted writers
of this publication format must apply the same invariant through the checked
entry point; using the opaque generic API can still violate it.

After a successful checked mutation, the original post-commit checkpoint
protocol still applies. An acknowledgement failure can therefore leave the
observation committed with its independent confirmation unknown. An explicit
retry of the exact same observation runs the check again and, if accepted,
obtains a fresh acknowledgement without adding another event. Neither rejection nor retry
restores sending or local cancellation permission.

### Local cancellation and worker boundary

`retain_local_cancellation` atomically consumes only a still-unused live local
permission. It cannot cancel a started or recovered request. A failed
acknowledgement may be retried only to retain/re-acknowledge the same local
cancellation; it never rearms the send. This record is not a `RunCancel` request
and makes no claim about a running Objective or another sender.

Async calls belong on the trusted host's bounded worker/runtime arrangement.
The renderer does not receive this capability, the raw payload or an independent
database handle. The capability provides no network transport or signing API.

## Recovery without a second UI ledger

`retained_page(Beginning)` reads at most sixteen exact retained requests from
the same original owner. Subsequent calls use the opaque owner-bound cursor.
Every returned request is checked against its original row, original lease and
complete retained event chain in one read snapshot, with live authority checks
before and after the read. Global retention bounds are also checked. The result
contains request data only, with no ticket or sending permission.

This is live keyset pagination. New records inserted before a previously
returned key require a fresh pass from `Beginning`; a page is not presented as
a frozen whole-store snapshot. The host keeps original bytes in its private
capability boundary and must not copy them into a renderer, model or second
request ledger.

After reading a retained request, `recover_pending(request)` independently
checks its exact original bytes and full origin again. It returns a recovered
read/observation handle. Such a handle cannot enter `mark_send_started` or local
cancellation, even when the previous process died before its first socket write.
`snapshot` returns the original ordered observations and local cancellation
fact without rewriting unknown history into a completion claim. This raw read
verifies local retained contents; it does not call the independent checkpoint.
A row may exist after its mutation committed but the checkpoint refused,
timed out or was cancelled. Reading that row, or its local recovery anchor,
cannot by itself promote an unknown acknowledgement to a confirmed
`*_recorded` view flag.

### Acknowledged snapshots for recovery projection

Use `snapshot_acknowledged(&ticket)` when restored observations will be exposed
as independently acknowledged. It validates the same owner-bound ticket and
original live authority/WAL/lease, acquires `BEGIN IMMEDIATE`, verifies and
reads the exact retained request and ordered snapshot, and captures the full
current recovery cut in that same transaction. The original checkpoint helper
checks the current writer fence, requires an exactly matching independent ACK,
and rechecks live authority. Only after read-only rollback and a final live
check does the method return the snapshot.

The database-wide write serialization binds the returned observations to the
cut acknowledged by the external provider; it is not a separate read followed
by an assumption about some later cut. Refusal, timeout, mismatched ACK or loss
of authority returns no acknowledged snapshot. The original committed records
remain available for a later explicit read/ACK. This operation adds no event,
does not alter ticket state, and grants no send or local cancellation right.
It can acknowledge a previously committed cancellation through a recovered
read handle without recreating cancellation permission.

The ACK establishes a cut at that serialized boundary, not a promise that the
store never changes afterward. Other original writers can advance the state
after the transaction releases. Full-store recovery still requires an
independently protected current cut, and this API does not implement that
external production service or a new UI ledger.

The retained domain has hard caps: 1,024 requests, 16,384 events overall, 64
events per request, 32 MiB of accounted retained data, 64 KiB per original
request and 16 KiB per observation. Exhaustion refuses new retention. This
slice does not delete fences or invent a garbage-collection condition that could
permit a duplicate send.

## Schema and upgrade boundary

Migration 17 is part of the original compiled SQLx migration chain. The two
tables and five triggers are registered in `REQUIRED_SCHEMA_OBJECTS`; the new
oracle is
`55a697816bedf97c5fa3ef36a4d9d39d98f6f572d825a38541afe62e19203773`.
The original schema oracle was independently reproduced before updating it.
The original state capture includes all columns and exact TEXT/BLOB bytes of
both tables, and `verify_store` now invokes the domain semantic audit. The
existing exact migration-ledger and schema-definition checks remain in force.

An old schema anchor is refused by the original recovery profile/schema check
before recovery opens source descriptors. Production `open_with_recovery`
does not migrate an old source; a caller must not fall back to legacy `open`
after this refusal. An authorized production upgrade and independently
authenticated new current cut remain an explicit host capability requirement.
The legacy cognitive record schema version stays at 1, as in the preceding
migration chain; migration 17 and the exact schema oracle identify this layout.

### Legacy fresh initialization boundary

The actual subprocess diagnostic also exposed an existing distinction in the
original initialization paths: legacy `CognitiveStore::open` creates the fresh
database through SQLite before protecting the main file. Under the observed
umask, a crash left the main file at mode `0600` but its WAL/SHM at `0644`.
The original descriptor-bound recovery correctly refused those sidecars,
because it requires private `0600` files. This slice does not weaken that check,
chmod a crashed source, or treat legacy fresh open as production recovery.

The process-crash tests first create and close an explicit test-only genesis,
then enter the same original `open_with_recovery` path used by production
composition. Its private generation exists before SQLite opens its sidecars.
Only then do the tests exercise actual request/event commits and process death.
A general production fresh-store provisioning or schema-upgrade service remains
outside this slice and must not be inferred from this test genesis fixture.

## Verification and remaining integration

The original owning-package tests are `objective_sender_model_tests.rs`,
`objective_sender_tests.rs` and, on Unix, `objective_sender_crash_tests.rs`.
They cover exact bytes and complete binding, duplicate and changed-route
retention, generation change, a second actual process, withheld/mismatched/
revoked acknowledgements, actual SQLite write-lock contention, future
cancellation, immutable observations, local cancellation, startup semantic
tampering, stale schema refusal, bounded private pagination and same-owner
ticket affinity.

The checked-append regressions use two actual original capabilities and
recovered tickets. A barrier forces both old-style prechecks to observe empty
history: the real generic API is the negative control and retains both
conflicting records, while checked appends retain one and reject the other.
An exact retry obtains one new checkpoint ACK without another event. The
acknowledged-snapshot regressions preserve the real committed-but-unacknowledged
row as a raw-read negative control, exercise checkpoint refusal and timeout,
require fresh ACK before returning recovery data, and test the original SQLite
write lock through the callback. They also check that recovery adds no sending
or cancellation permission. These are test descriptions, not execution results;
the prior source version's passing count does not qualify either new API.

The crash tests end a real child process without Rust cleanup after the
original request, observation or cancellation commit. A test-host checkpoint
file is synced outside the cognitive directory, then the parent uses the
original `open_with_recovery`, reads the retained bytes from this owner and
verifies that no sending permission can be granted. Test verifier/checkpoint
implementations are explicitly test-only and are not production authority or
external checkpoint qualification.

Run owning tests through the repository entry point:

```text
cd codex-rs
just test --locked -p codex-hepta-memory
```

Actual execution results, toolchain and source hashes belong in the associated
validation receipt. Adding these tests or running the independent schema
derivation alone does not establish that the Rust package has passed.

The original Agentd composition exposes
`AgentdConfig::original_objective_sender(checkpoint, deadline)` only from its
installed `AgentdProductionWriterHost`. It checks the original Agent/generation
and delegates to that host's same `Arc<ProductionDurableWriter>`, retaining the
original live verifier. An uninstalled host refuses; the method opens no store
and supplies no checkpoint. `objective_sender_host_tests.rs` adds the original
composition refusal, same-owner ticket-affinity and cross-package wire-digest
tests. The latter serializes the actual original `AuthBusObjectiveBody` through
Agentd's own payload function, covering Unicode and digest spelling, and keeps
the original empty-source refusal. These tests must run
in the original Agentd package and are not covered by the memory-only command.

Production composition still requires the real independent checkpoint
provider, the trusted adapter from the original Session owner port to this
capability, and the protected host upgrade/current-cut distribution path. None
may be replaced by a self-signed grant, an echo callback, a UI ledger or an
admission response with an invented publication sequence. This slice provides
the real original-owner persistence mechanism and keeps those remaining trust
requirements explicit.

The optional `ObjectiveSenderOrigin.original_notes_thread` is bounded audit
metadata, not an authority or Core-item proof. The original Notes producer
retains the raw App Server session/thread/turn/call tuple and callback digest in
the same `binding_json`, immutable record hash and independently acknowledged
cut before the first send. Missing values default to `None` and are omitted on
serialization, preserving legacy origin bytes/hash inputs. No table or ledger
is added and legacy rows are never repaired. `retained_owner_requests` returns
one complete physical read-only snapshot under the existing 1024-request / 32 MiB
limits and original record/event checks; full requests remain private host data.
Recovered data and tickets cannot regain a sending permission.

## Versioned original Desktop references

The independent Notes/Calculator candidate adds
`ObjectiveSenderOrigin.original_desktop_thread: Option<OriginalDesktopThreadReference>`.
The bounded reference contains `profile`, `tool`, `app_server_session_id`,
`thread_id`, `turn_id`, `call_id` and `callback_sha256`. The profile is exactly
`organ.desktop.thread-tool.v1`; only `hepta_notes_replace` and
`hepta_calculator_evaluate` are effect references. Session IDs are at most 256
bytes, thread/turn/call IDs at most 128 bytes, and the callback digest is a
nonzero original digest. Structural validation rejects a simultaneous
`original_notes_thread` reference.

The field defaults to `None` and is omitted when absent, preserving legacy
origin serialization and hash inputs. Existing Rust struct literals must
explicitly supply `original_desktop_thread: None` where they have no new
reference. This adds no SQL table, migration, second ledger or rewrite of old
rows. The existing Notes-only reference, catalog and thread retain their
original profile; a new six-tool Desktop thread has its own seed and source
compiler. Reference metadata is not a Root grant, human admission or proof that
Core actually made the call.

Agentd derives one original Run binding from the Agent, App Server session,
thread and turn, shared by both effect tools. Its call binding additionally
includes call ID and tool. The same original sender prevents a second request
for that Run, while the writer's already-prepared operation also fences a turn
whose source signing or sender acknowledgement was lost. A later application,
call ID or argument set cannot acquire another send opportunity. No unbounded
application-side history is added to substitute for this original ownership.

The owning callback runtime verifies its actual in-progress Core item and
original human authorization before preparation. For a later effect request in
an occupied turn it returns `requested_effect_performed: false`, the refused
`callback`, and the first request under `original_reference` and nested
`original_operation`. The first tool, target, destination, operation and typed
receipt remain identified as that first operation. Its success cannot be
attributed to the later application's callback.

The candidate's status lookup uses `retained_owner_requests` as one complete
physical read-only cut under the existing 1,024-request / 32 MiB limits, followed
by exact signed source, callback, policy, payload and original operation checks.
It is not a latest-sixteen-Core-turn heuristic or a new UI index. Missing
versioned references, ambiguous retained order or absent history remain
unknown. The original causal receipt and independent current application state
are separate observations. Reading a current Calculator result or Notes
revision does not establish an earlier effect, checkpoint acknowledgement or
new sending right.

`objective_sender_desktop_tests.rs` and `desktop_turn_writer_tests.rs` cover
the new origin and shared original ownership contracts. The Calculator golden
and retirement tests use explicit fixture authority plus the actual original
writer/target APIs; a retry of metadata retirement is derived from its durable
typed terminal, never a reconstructed effect permit. These tests do not qualify
real Root authority, a GUI effect or product restart. Source-specific executed
results, the unresolved earlier Memory-suite failure and the joint runtime's
remaining gates are recorded in
[the Desktop candidate handbook](../hepta-agentd/DESKTOP_ORGAN_CANDIDATE.md).

````

</details>
