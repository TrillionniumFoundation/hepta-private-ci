# Notes durable owner

## Embedding and authority

The Linux `attach_production_notes_host` API assembles an original durable
writer and a Notes-only operation runtime. The primary target comes from the
Session's inherited private handoff; no placeholder HOS2 destination is
required. This is an explicit embedding API. It does not activate from
ordinary environment or CLI startup.

The caller supplies the independently authenticated current cut, original
writer lease and verifier, protected clock, external durable frontier, pinned
issuer keyring, current revocation head and authenticated issuer descriptor.
The existing [production composition guide](PRODUCTION_COMPOSITION.md)
defines these seven inputs and their responsibilities. A Session offer,
local database hash or registration ACK supplies none of this authority.

This entry also requires the independently protected `ObjectiveSenderCheckpoint`
and a positive deadline of at most five seconds. It checkpoints the live recovered
writer before publishing either handle, and returns the same original sender in
`AgentdProductionHostAttachment<C>` together with the actual Notes identity.

The factory retains the current verifier and checks protected time before
and after its callbacks. Recovery and publication retain the existing
independent spawn generation, sender/process binding, exact original writer
and mutation capability checks. Both runtime handles are assigned only
after all fallible validation succeeds.

The existing Root Notes startup remains a separate composition. Its
mandatory `ControlRequired`, protected checkpoints, current publication and
descriptor custody remain required. The embedding API does not certify
that deployment or replace those contracts.

## Recovery and receipt retirement

An unknown effect is observed through the already attached recovery lane.
Reconciliation never repeats the effect or invents a grant. Current
`ProductionNotesRecoveryTarget` validates the retained operation, original
target, payload and state; a new Session identity does not rewrite an old
operation.

The original writer persists a typed terminal observation before retiring
the application receipt. Retirement retains the current whole-owner
checkpoint, exact operation and receipt binding, live authority checks and
typed ACK. A reply for the hash of reformatted JSON cannot release the
receipt whose original bytes were retained. Retrying a lost retirement ACK
uses the same binding and accepts the application's matching
`already_released` response.

Read-only document observation includes `receipt_pending`. It describes
one observed state, not a grant or a promise that a later write will succeed.

## Bounded observation and explicit close

Host clones share a cursor across attached destinations. An all-destination
reconciliation pass rotates the first dispatcher so a permanently unknown
destination cannot always consume a limit of one. Fixed-destination
reconciliation remains restricted to its selected destination. The separate
previous-Notes and previous-calculator recovery lanes still run before the
dispatcher loop; this change makes no additional fairness guarantee for those lanes.

`AgentdProductionWriterHost::close(self)` drops its own dispatchers, grant
worker and read/mutation handles, then closes the original durable writer.
Other live host or writer clones cause refusal before their pool is closed.
The writer retains its ownership fences while awaiting the existing
`CognitiveStore::close`, including its checkpoint barrier and observation
pool. Callers must await completion; cancelling or dropping a close future
is not a close barrier.

A failed recovered-host construction or late factory validation awaits
closure of its uninstalled store. Published recovery or lease effects are
not rolled back. A later attempt still requires independently current
authority and recovery inputs.

## Controls and limits

The restored controls cover a sole actual Notes primary target, observation
fairness between two durable destinations across host clones, exact-byte
golden observation and retirement, refusal to close a shared writer, and
reopening an original outbox after killing its retained writer process.

The writer-process control uses a real SQLite store and an explicitly owned
subprocess. Its internal worker remains ignored for ordinary test discovery
and is launched explicitly by its parent. Qualification authorities and
application channels in these controls are fixtures, not production issuers
or native application proof. Current App/Session crash-owner controls retain
their own platform, fixture and ignored prerequisites.

No execution result is asserted by this guide. Default owning-package
Clippy, compiled selector discovery and the appropriate Linux/Unix controls
must run against the actual candidate. Existing composition failure,
current-cut, live authority, channel and typed retirement controls must
remain intact.
