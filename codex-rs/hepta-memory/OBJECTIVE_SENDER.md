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

| File | Responsibility |
| --- | --- |
| `src/objective_sender.rs` | Original active-writer current-cut ACK, restricted capability on the same `Arc<ProductionDurableWriter>`, one local send transition, checked observation append, cancellation, shared post-commit checkpoint protocol and acknowledged recovery snapshots. |
| `src/objective_sender_model.rs` | Bounded structural projection of the original `AuthBusObjectiveIngress`, exact input bytes, complete transport origin and writer fence. |
| `src/objective_sender_store.rs` | Original SQLite transactions for atomic retention, immutable events and bounded private enumeration. |
| `src/objective_sender_integrity.rs` | Startup/recovery validation of raw bytes, metadata, original historical leases and the complete event chain. |
| `src/objective_sender_read.rs` | Original-owner enumeration, recovered handles and raw snapshots, with no send permission or independent checkpoint acknowledgement. |
| `migrations/0020_objective_sender.sql` | Two domain tables, original lease foreign keys, immutable rows, contiguous events and uniqueness constraints. |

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

The canonical SQLx chain retains 24 migrations with their original checksums.
Objective retention is `0020_objective_sender.sql`; the pre-boundary proof is
`0018_operation_pre_boundary_rejections.sql`; the insertion guard is
`0019_kernel_operation_destination_insert_guard.sql`; application retirement
ACK is `0021_application_retirement_ack.sql`; Notes fence exclusion is
`0022_notes_fence_exclusion.sql`; federation terminal-revision reserve is
`0023_federation_terminal_revision.sql`; immutable pre-boundary proof insertion
is `0024_pre_boundary_rejection_insert_guard.sql`. All 148 required schema objects remain
checked against the current oracle
`0fd70bcf8129fd7835f3c0cae94e3c6c472a5ac3545cc80a610bb42fca61ec06`.
The Evidence migration chain is independent.

The alternative ARM lineage with Objective at version 18 is not installed as
duplicate active migrations. The explicit open_with_legacy_transition entry
requires an independently authenticated Current and the exact retained
version/checksum/schema identity. Original prefixes 18-21 keep every original
ledger row while appending their retained reconciliation migrations and the
unchanged canonical migration 23, followed by migration 24. Historical
reconciled 22 and 23 require their exact authenticated retained images before
advancing. Reconciled 22 retains oracle
2b8f272f51d99825f6a2e87ec015215017851bb1c1199b54bbc6d44301ca64b1;
reconciled 23 retains oracle
4241310d3094a566044eb1a2f45ce17fa589663925d67b41b5d88f8010fff61f.
Completed 24 resumes only from its authenticated retained image. Missing
images, unknown lineages, Dirty and Publishing remain closed. Deployment
qualification still requires the original authority and host contract;
renumbering files or rewriting the migration ledger cannot supply it.

The original state capture includes all columns and exact TEXT/BLOB bytes of
both sender tables, and `verify_store` invokes the domain semantic audit. The
existing exact migration-ledger and schema-definition checks remain in force.

An old schema anchor is refused by the original recovery profile/schema check
before recovery opens source descriptors. Production `open_with_recovery`
does not migrate an old source; a caller must not fall back to legacy `open`
after this refusal. An authorized production upgrade and independently
authenticated new current cut remain an explicit host capability requirement.
The legacy cognitive record schema version stays at 1, as in the preceding
migration chain; the full 24-entry migration ledger and exact schema oracle
identify this layout.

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

## Retained Notes and Desktop references

The optional original_notes_thread and original_desktop_thread origin fields
retain bounded audit metadata in the original immutable binding, record hash
and independently acknowledged cut. Their absent values remain omitted, so
old serialized origins and hash inputs are not rewritten. Neither reference
grants authority or proves that Core executed a call.

The Desktop reference uses organ.desktop.thread-tool.v1 and admits only
hepta_notes_replace or hepta_calculator_evaluate. It binds the App Server
session, thread, turn, call, tool and nonzero callback digest. Session IDs are
bounded at 256 bytes; thread, turn and call IDs at 128 bytes. Simultaneous Notes
and Desktop references are rejected. The original target, operation, payload
and typed terminal receipt still determine which effect actually occurred.

The retained_owner_requests method supplies one complete physical read-only cut
under the existing 1,024-request and 32 MiB bounds. Recovered handles do not
regain send or cancellation permission. Missing references, ambiguous order
and absent causal history stay unknown; current application state is not an
earlier receipt or a new sending right.

The objective_sender_desktop_tests.rs and desktop_turn_writer_tests.rs modules
retain the versioned reference and shared original-turn ownership regressions,
including both application orders and a concurrent Notes/Calculator race.
Agentd callback, signing, human admission and actual product restart remain
separate composition and execution obligations. The preserved source documents
and earlier acceptance results are identified in
[SOURCE1130_HISTORY.md](SOURCE1130_HISTORY.md); they do not qualify this merge.
