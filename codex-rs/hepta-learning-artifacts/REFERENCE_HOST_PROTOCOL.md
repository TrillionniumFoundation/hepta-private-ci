# Authenticated in-process learning-artifact host

This crate supplies `LearningArtifactReferenceHostV1` and its optional
`ObservedLearningArtifactReferenceHostV1` metrics wrapper. Both are **in-process
library APIs** over `LearningArtifactOwnerService`. This source does not supply
a `hepta-learning-artifactd` executable, a network listener, or a deployed host.
The bootstrap `listen_address` is validated loopback metadata for an embedding
application; parsing it does not bind a socket. Repository tests of the service
do not prove CLI, listener, target-host, activation or release qualification.

## Owner and durability boundary

The authenticated host always opens `LearningArtifactOwnerService::open_durable`.
It requires the current `DirectoryDurabilityProfileV1::UnixDirectorySync`
mechanism, a private owner root, and the existing sole-writer fence. An unsupported
platform returns an error. This describes the compiled file/directory sync
mechanism; it does not qualify a filesystem, storage stack or power-loss model.

The existing `open` API retains its platform compatibility behavior for roots
that have never enabled durable lifecycle. If a withdrawal floor or drain marker
already exists, `open` must follow that same durable lifecycle or reject. Switching
entry points or reopening the process cannot discard an existing local floor,
drain or writer fence. An existing damaged, foreign or incomplete control record
is not treated as a new store.

The filesystem adapter assumes deployment-protected ancestor directories and
trusted adapter implementations. It rejects observed symlinks and invalid final
file types, uses bounded reads, and synchronizes the exact validated file handle
on replay. It does not establish resistance to a hostile same-UID process racing
all path components. Ownership identity, permissions outside the private root,
storage qualification and independently retained rollback floors are deployment
inputs, not properties inferred from these records.

## Bootstrap and trusted time

`ArtifactOwnerBootstrapV1::load` reads bounded configuration, authorization,
signer, lease, current-head and withdrawal inputs. It rejects duplicate or unknown
keys, blank/comment lines, CRLF, invalid schemas and unsupported configured values.
Key/value order is not significant. Numeric fields are parsed as bounded unsigned
types; the key/value protocol does not claim a unique numeric spelling.

Trust, writer leases, required current-head anchors and withdrawal frontiers must
be independently supplied by the embedding host. Configuration does not mint a
signer or infer a restart anchor from local state. Published roots loaded through
the bootstrap parser require a separately supplied current-head anchor.

The default reference host anchors an elapsed-time clock at the embedding host's
trusted bootstrap time. `open_with_clock` accepts an independently progressing
`ArtifactOwnerClockV1`. The `now` argument to `handle` is also a trusted host sample;
it must never come from a wire request. The host accounts for elapsed waiting time,
combines it with its own clock and retains a nondecreasing observed time. Current
grants and the live service are rechecked after journal I/O and owner/keyring lock
acquisition, immediately before executing the relevant owner command.

The fresh sample defines the dispatch boundary into the synchronous owner API.
The current publication API still carries that trusted sample through its internal
file reads and durable phases; this port does not introduce a progressing clock
inside every phase or claim a fresh expiry check at an ACK after arbitrary
mid-operation I/O delay. Existing monotonic-time and PFT semantics are preserved.

## Signed requests and current authorization

`SignedArtifactOwnerRequestV1` signs the generation, request/client IDs, action,
issued/expiry times, nonce and payload length/digest. The nonce equals the request
ID. Its canonical encoding has ten LF-terminated lines and lowercase hex; decode
must reproduce the identical bytes. Payloads are bounded to 1 MiB, request lifetime
to 120 seconds, and future issue-time tolerance to five seconds. The configured
maximum encoded request size is enforced as a separate limit.

Issue-time tolerance does not activate a future grant: the actual host time must
be within the current grant's validity interval and before revocation. Each new
command requires the **current keyring generation and action grant**. Reloading a
new generation immediately removes old write authority. An exact reload of the
already installed generation/digest is an idempotent no-op; a rollback or same
generation with different contents is rejected.

An old or expired request can only retrieve an already existing exact terminal
record under current `Status` permission, the current same client key, current
grant validity and an exact request digest/client/action match. Removal,
revocation, key rotation or loss of that read permission closes this route. A
missing result never falls through to preparation or execution. Historical keys
are not retained as continuing write authority.

## Commands and publication identity

The actions are `health`, `ready`, `status`, `metrics`, `publish`,
`recover_publish`, `install_withdrawal_frontier`, `reload_authz`, `backup` and
`shutdown`. Publish and withdrawal-snapshot command decoders have closed field
sets and bounded lists. Complete payload length/hash and signed head fields are
validated again by the current business owner.

This bounded host command carries ordinary publication bytes. The existing
ordinary/PFT service APIs retain their separate payload budgets, complete PFT
descriptor and shard checks, immutable mode contracts, signer policy, monotonic
time and historical ACK validation. The smaller command envelope does not replace
or relax those APIs.

For a new host publication, command `now` equals the signed request's `issued_at`
and determines the immutable admission identity. A freshly authorized recovery
request retains the original command/admission time while the service uses the
fresh host clock for current owner checks. Recovery must match the already fenced
operation and complete request identity. When a host reply was lost after ACK,
the recovery command can only read that exact historical ACK; an absent checkpoint
does not authorize a new operation.

## Terminal journal and replay

One host command mutex covers authorization, journal preparation, execution,
terminal result and audit closure. Concurrent identical requests therefore cannot
both execute a generic control command. Direct journal users must provide the same
serialization; a `Prepared` record by itself is not an execution lock.

V2 terminal records bind request/client/action identity, occurrence time, typed
success/error and shutdown fields, response length/digest, response bytes and a
record checksum. Audit records derive from the exact terminal record. Replay
validates and synchronizes the existing prepared/result files and synchronizes
or creates only the terminal's deterministic audit. A failure between result and
audit can close without executing the command again. Merely visible bytes after a
sync error are insufficient. Corrupt/truncated records are never overwritten.

The historical V1 result format omitted response integrity and is rejected rather
than silently promoted to V2 evidence. These checksums detect local corruption;
they are not signatures, independent attestations or permission to execute.
Shutdown behavior comes from the typed terminal field, never response substrings.

## Drain, withdrawal and recovery

The authenticated `shutdown` command calls `begin_drain_durable` before accepting
the stop. New publication admission closes before the control write. Any uncertain
floor/drain write leaves admission fenced. There is no online clear/resume API.

When an operation is pending, the host remains `Draining`, reports that operation
and permits only its explicitly authorized exact recovery. General publication
continues to reject during drain. Successful recovery cannot set the phase back
to `Ready`. `shutdown_requested` becomes actionable only once the durable stop and
all pending/uncertain owner work have closed; `mark_stopped` checks those same
facts. The writer fence remains held until the embedding host drops the owner.

The existing process-local `begin_shutdown`/`begin_drain` APIs do not assert
persistence. Separate `acknowledged_publication_receipt` and
`acknowledged_pft_publication_receipt` APIs remain read-only, including after drain
or source/lease expiry. They cannot resume an operation or renew authority.

Durable withdrawal installation accepts only a same-scope exact prefix extension.
The supplied authenticated frontier is retained in memory before attempting its
local floor write. An uncertain persistence result cannot restore an older
frontier or report readiness/drain completion. Cold reopening through either
service entry point rejects a supplied frontier behind an existing durable floor.

## Backup, restore and observations

`backup_owner_root_v1` borrows the actual durable service, which excludes mutation
while retaining its writer fence. The authenticated host additionally retains its
command/journal mutex. A new backup's copied files are validated before publishing
its completion marker. Every record length and the aggregate byte count are
bounded with checked arithmetic.

V2 backup manifests, completion records and receipts bind a source-owner identity
digest derived from the canonical source root, registry, withdrawal scope and
storage binding. Reusing a backup ID is accepted only for that same owner identity;
two owners sharing a backup directory cannot receive each other's snapshot. The
digest records source identity and grants no authority.

Restore targets an empty private root. Before copying any snapshot member, it
persists a restore intent and the retained verified manifest. It holds the same
OS writer fence used by ordinary owners through copying, whole-copy verification
and completion publication. A second manifest path read cannot substitute a
different restored set while retaining the original receipt.

Both ordinary and durable owner entry points reject incomplete, truncated,
mismatched or legacy unbound restore controls, including a copy interrupted before
its withdrawal-floor files arrived. The completion record binds the exact
manifest, source identity, member count and checked byte total. Each cold open
requires the original append-only withdrawal-floor records and any original
durable drain marker to remain byte-identical; legitimate later floor additions
remain possible. Mutable publication checkpoints may advance after restoration.
A lost response after a fully durable completion can be reconciled by these same
records. A later backup excludes the previous restore's control metadata and
creates its own new binding.
Opening a restored root still requires independent trust, writer lease, head and
withdrawal inputs. A whole-root rollback can roll back its local markers too, so
external stop/withdrawal/authority floors remain independent obligations.

Readiness derives from current service status at a freshly sampled host time,
including writer/signer expiry, drain and recovery. Status records, counters,
latency histograms and byte accounting are operational observations. Their
presence is not target-host qualification or product/release authority.
