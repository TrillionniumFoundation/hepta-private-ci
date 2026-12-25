# HOS2: live owner, reauthorization and retirement contracts

The product writer is the public
`codex_hepta_memory::MemoryProductionDurableWriter`.
The cognitive-store crate's durable facade is exposed at its public root as
`DurableCognitiveStore`; its private `durable` implementation module is not
an external import path. The root in-memory `CognitiveStore` is a distinct
type. Historical Source import examples do not collapse these interfaces.

Current `awaiting_authorization` keeps bounded owner-local cursor progress.
It scans at most the requested number of identities and applies the original
proof, current fence, attempt and backoff filters. An empty batch does not
prove the entire backlog is empty. The original ordered SQL policy remains
explicitly named `awaiting_authorization_source16d_v1`; it is not substituted
into existing Current reconcilers. Both return unprivileged original outbox
receipts and still require a fresh grant from the original issuer.

The original Source read order is also exposed through
`retained_hos2_terminal_source16d_v1` and
`next_hos2_delivery_sequence_source16d_v1`. These observe original rows; they
do not mint dispatch or retirement authority. Current counterparts retain
their own live-owner checks. A native `NotSeen` observation does not prove
non-entry, authorize another send, or turn an unknown effect into
`NotApplied`.

Retirement remains on the Current `retire_hos2_through` path. The live writer
builds the private permit from the complete durable prefix. For a managed
owner, the original physical SQLite barrier remains held through the matching
independent Current ACK and native entry. The real rollback must finish before
the result is returned, and uncertain cancellation/settlement keeps the owner
fenced. Source historical prose about a synchronous callback does not remove
this managed-owner protocol.

The normal migration chain ends at 24. The ordinary814 Replay migration numbered
23 is appended as Current 24; its insert-guard migration numbered 24 corresponds
to Current 23 through explicit lineage recognition. The completed original
Current 1..23 chain remains unchanged; no migration 25 is introduced. Source's original pre-boundary and
insert-guard numbers remain exact historical lineage identities, handled by
the finite recognition/transition implementation; they are not replacement
slots in the current chain. No old description or checksum is rewritten.
A protocol conflict remains an observation of the local recorded outcome,
not proof that an external effect was undone.

Both complete parent documents and their original ACK, conflict, recovery,
retry-budget and native-fixture descriptions are retained below. Their prior
test results do not certify a new physical HOS2 or recovered-device run.

## Guarded recovery publication and replay lineage

The explicit `CognitiveStore::open_with_recovery_guarded` route takes
`CognitiveRecoveryPublication`. The Agentd host route is
`AgentdProductionWriterHost::open_with_recovery_guarded`; it reaches the
physical Memory store through the cognitive-store crate's
`DurableCognitiveStore` re-export. This facade is not the cognitive-store
crate's separate root in-memory model.

Recovery publication requires the original live publication owner, an
independently issued grant for the exact candidate and a fresh FinalUse claim.
The verified effect boundary encloses publication and containing-directory
durability. Recovery, a retained pathname, an earlier grant, or an observed
receipt alone cannot publish the recovered database. Failure or uncertain
publication remains fenced; the managed HOS2 ACK and native-entry barriers
described above still apply.

The explicit Replay capability preserves its own effect, scope and target
profile. Unsupported managed targets are rejected before nonce consumption;
the capability does not create a default protected-entry permission. Current
grant/read/revoke and source-lifetime checks remain in force. Reauthorization
uses the original bounded attempt and backoff policy; an empty bounded scan
does not prove that the complete backlog is empty. Cancellation must settle the
original transaction and owner fence before another attempt can proceed.

## Bound implementation files

- [codex-rs/hepta-memory/src/lib.rs](src/lib.rs)
- [codex-rs/hepta-memory/src/production_reauthorization.rs](src/production_reauthorization.rs)
- [codex-rs/hepta-memory/src/production_hos2_owner.rs](src/production_hos2_owner.rs)
- [codex-rs/hepta-memory/src/cognitive_legacy_lineage.rs](src/cognitive_legacy_lineage.rs)
- [codex-rs/hepta-cognitive-store/src/lib.rs](../hepta-cognitive-store/src/lib.rs)

## How to read the retained parent documents

The current-interface guide above records the resolved routing and compatibility boundaries. The following Current parent text is retained in full with recorded layout normalization, followed by the entire Source16d document in a historical text fence. Original dates, commit identities, migration numbers, test outputs and proposed steps remain attached to their original parent scope. They do not override the guide above or establish a new qualification, activation or execution.

Current parent: `beaa1060ea8ec2b69f2f17cc8b028a7c46c1fcf5`; Source parent: `16d1daa65192b152b232d3536f0a87d1fea7b11f`.

Layout normalization only aligns the original Markdown tables and JSON examples with the repository formatter. All original prose, example values, controls and order are retained; the Source appendix remains exact original bytes.

## Retained Current document

<!-- retained-current-source sha256:4307273c280812f3d9cf37698bb139892cdf69e71aa05e1c3c44c7343492c1a6 begin -->

# Production outbox to HOS2

The owner API is `hepta-memory::ProductionDurableWriter`, backed by that
package's physical `CognitiveStore`. The `hepta-cognitive-store` crate publicly
re-exports this writer and exposes the physical store as `DurableCognitiveStore`.
Its `durable` module is private; its root `CognitiveStore` is a separate
in-memory qualification model. The owner remains the original writer and its
`LocalLeaseOutbox` in the already recovered database.

The mechanisms described here follow the integrated Memory source; each
validation receipt identifies its exact candidate. Agentd attachment, live
verifier, FinalUse authority, external grant provider and native transport
require separate host review and execution qualification. Process-bound control
files and sealed bootstrap discovery values do not authorize native operations.
The original inert qualification workflow is retained under
`qualification/main-consolidation/hos2-beb4/retained-workflow/`.

## Durable identity and admission

The production K is the existing `OperationIntentV1.operation_id`; its
`scope_digest` remains a semantic constraint. It is not the separate
`DurableOperationStore` model's `(scope_id, operation_id)` identifier.

`Hos2InstallBudgetV1` is canonical JSON in the original immutable outbox. It
contains the entire D `(boot_id, cap_space_id, sequence)`, exact management
slot/generation, expected resource revision and CPU budget in nanoseconds.
Sequence JSON uses 16 lowercase hexadecimal digits to preserve unsigned u64
identity through SQLite. The original operation/event/outbox transaction binds
this payload before target entry. A unique index on that existing outbox and a
typed admission check reject a second K for the same D. Original outbox replay
still requires the same K, topic, payload and owner fence.

Admission runs inside the original `BEGIN IMMEDIATE` transaction. The first D
in a namespace must be sequence 1. A subsequent admission must be exactly the
previous admitted sequence plus 1, and the predecessor must already have a
complete matching native terminal receipt in the original source event chain.
The same predecessor condition is checked again in the dispatch and internal
reauthorization transactions. Two simultaneous admissions cannot plan different
K values for one D. A queued, proven pre-boundary, unknown, or merely rolled-back
predecessor cannot unlock the next D. An independent namespace starts its own
sequence. `expected_predecessor_sha256` is the existing destination CAS field;
it is not used as an operation-order dependency.

Migration `0018_operation_pre_boundary_rejections.sql` adds the immutable proof
table and the expression index over original outbox boot, space and hexadecimal
sequence fields. All 22 canonical migrations remain byte-for-byte unchanged;
the insertion guard is 0019, Objective retention is 0020, retirement ACK is 0021
and Notes fence exclusion is 0022. All 147 required schema objects are checked
against oracle
`2b8f272f51d99825f6a2e87ec015215017851bb1c1199b54bbc6d44301ca64b1`.
The historical integrated source
`3115ed9925eecf9556f9933e95e13d63c4e3c83c` used Objective retention at version 18
and this pre-boundary proof at version 19: 19 migrations and 146 required schema
objects, with oracle
`671f11ffb2885d55c549a33a7aeead91f5ba0daf0301026d9ee7790825e314cb`.
This is retained source provenance, not a current candidate or execution pin.

The alternative ARM numbering is not a second active canonical chain. The
explicit `CognitiveStore::open_with_legacy_transition` source implementation
already verifies the independently authenticated Current, retained live
authority and separate process/lease bindings, and the exact approved original
18-through-21 ledger/schema identity. It uses descriptor-bound copies, keeps
the original migration records and data, and retains the completed image before
its Dirty -> Publishing -> Current acknowledgement. The approved completed
`Reconciled22` lineage is recognized separately by `cognitive_legacy_lineage.rs`;
ordinary opening rejects unfinished original prefixes. Unknown or mismatched
Current, missing images and uncertain acknowledgement remain closed. This
implementation requires exact-candidate native and host qualification; its
presence is not a new pass receipt, and rewriting checksums cannot replace it.
This does not create an automatic production upgrade bypass: the original
exact-cut recovery entry refuses a store whose schema/migration lineage differs
from its authenticated current cut. Existing deployments must use their
authorized schema-transition procedure before admitting the new runtime;
recovery never falls back to ordinary writable `CognitiveStore::open`.

## FinalUse and effects

The adapter implements `FinalUseProductionOutboxTarget`. Its concrete protected
entry is selected before a managed writer claims an operation; an unsupported
adapter cannot substitute an arbitrary dispatch future. The original FinalUse
asynchronous guard spans the actual effect future, including the bounded
synchronous HOS2 native call. Managed entry retains the original SQLite barrier
and exact Current acknowledgement through target entry. Cancellation, revocation
and uncertain SQL settlement preserve the original fences. No parallel issuer,
writer or dispatcher is introduced.

The real kernel continues to validate the process image, slot/generation and
original CPU owner grant. It holds only D and the native request binding. It
does not accept K, a Hepta journal, a self-signed grant or a host-generated
claim of device success.

## Unknown and observation

The original source becomes `Indeterminate` before target entry. Lost replies,
uncorrelated replies, timeouts and process death remain indeterminate. Recovery
uses only `QueryDelivery` for that same D. `NotSeen`, `Reserved`, `Retired` or
`HistoryLost` never proves that a source-unknown effect was not applied.
They do not authorize a resend, another K with that D, or a retirement claim.
Only a correlated terminal response can settle the original source outcome.

The HOS2 target serializes the full immutable request together with the original
native observation. An applied result must have a nonzero stable object,
the requested previous revision, the immediately succeeding revision, and a
valid consumed CPU time within the reported period. A native terminal rejection
must carry an allowed saved status from the original history owner. A global
ioctl error alone is insufficient because it may not have reserved D.

A successful InstallBudget acknowledgement is compared with QueryDelivery on
all four shared values: previous revision, new revision, effective time and
consumed CPU time. Only QueryDelivery contains the stable object ID; the
InstallBudget acknowledgement and current bootstrap page do not. Neither reply
contains the complete request's cap or payload digest. Query-only recovery
therefore requires the source's unique immutable D-to-request binding and
exclusive use of that native namespace by the original writer. The wire alone
does not prove payload identity.

Observation validates the complete canonical request against the retained
history domain before querying: boot and accessible namespace, fixed-profile
management slot/generation, period and budget ceiling. It deliberately permits
the recovery image to query its retained manager-history namespace. It does
not require that namespace to equal the recovery image's install namespace.
A changed boot or inaccessible history remains unavailable and unknown.
Known management-binding or ceiling contradictions are handled as local intent
disable records both at direct dispatch and at recovery observation; they are
not generic errors that a later query can turn into an older Applied result.

An explicit InstallBudget Conflict status cannot be repaired by querying D:
the kernel can reject different request bytes while retaining an older Applied
result for that D. The adapter returns a typed contradiction without issuing
that query. A correlated but invalid success acknowledgement, or disagreement
between a valid acknowledgement and its history observation, is also recorded
as a contradiction. The original target binds this evidence to K and the
complete immutable D/request. The evidence has private fields and no
deserializer; an arbitrary reason string cannot take this path.

The original reconciliation `BEGIN IMMEDIATE` transaction validates that
binding and the current Indeterminate owner/fence, then uses the existing
`rolled_back` event kind to disable the local intent. This does not undo an
external effect or prove native NotApplied. It uses no new event kind, table,
unique constraint or journal, so an earlier `reconcile_still_indeterminate`
event does not occupy its slot. Observer discovery excludes the disabled
intent. The same transaction gate rejects a later terminal append, including
an observation obtained before the conflict was persisted. Such an intent
cannot unlock the next D or enter the durable retirement prefix.

The existing retained cross-process writer lock also owns an in-process HOS2
use gate shared by every clone of that writer. Dispatch holds it from before
claiming through the synchronous effect and original SQLite outcome append.
The actual observer takes the same gate before discovery and holds it through
settlement; a busy batch returns zero and retries at the existing bounded
recovery cadence. It cannot query an older Applied receipt while a live
dispatch is handing a contradictory result to the original journal. This is
in addition to managed entry's original SQLite barrier and FinalUse guard.
The separately qualified native adapter must honor the bounded, nonblocking
entry contract.

Cancellation or unwinding inside that use, or failure to persist an observed
contradiction, stops HOS2 dispatch and observation by that still-live owner.
The stop remains shared across writer clones even when database access later
recovers. Claim expiry does not clear it. A normally returned unknown native
observation still uses the original observer-only recovery path; it grants no
retry. This local interruption latch is neither a durable record nor a source
of authority or proof.

There remains a boundary between receiving the contradiction and durably
recording it if the entire process is lost. Independently authenticated owner
recovery cannot reconstruct the lost payload correlation from QueryDelivery's
payload-free history alone. The gate and marker do not remove the exclusive
namespace and immutable binding prerequisites. A contradictory namespace
requires an explicit original owner recovery decision; it is not silently
made usable by discarding D.

That complete evidence is appended by the original reconciliation transaction,
under the existing owner/fence and event hash chain. Public `apply`, `reject`,
or generic reconciliation enum values cannot write a HOS2 terminal event, even
if the caller supplies a string shaped like a receipt. Other destinations keep
their existing behavior. The explicitly attached native target remains a
trusted adapter; the public trait is not a signature verifier for arbitrary
external implementations claiming to be a native device.

## Definite rejection before native entry

The original writer alone can create the non-serializable
`PreBoundaryRejected` value, in the `final_use.claim` or the
`with_verified_use_async` error branch before the concrete adapter callback
was invoked. Known non-entry first settles the original SQLite barrier; an
unknown or cancelled settlement supplies no rejection proof.
An append-only proof in the same database binds the original operation,
payload, dispatch event, entered/settled claim heads, authority epochs and
rejected nonce. The old event remains `Indeterminate`; it is never rewritten
or rolled back to `Queued`.

Awaiting authorization is a derived owner state: the current claim is exactly
the settled head named by a valid proof, the original event remains unchanged,
and the current owner/epoch/fence still matches. A fresh external signed grant
can consume this proof by appending a new claim, retaining the same K and D.
The original attempt bound and backoff still apply. A new claim head consumes
the proof. Crash after that consumption, any effect entry without a new proof,
a terminal/reconciliation event, or owner-fence drift remains fail closed.
No reason string, timeout, NotSeen response or caller-supplied flag can create
this state. Existing generic unknown operations retain their one-shot fence.

The public dispatch entry tries this narrow path before its ordinary Queued
receipt check only for a current, non-inherited HOS2 receipt. The proof
transaction additionally joins the exact original operation, admission event
and outbox identities, topic, canonical payload and digest before consuming
the proof. A missing or raced proof returns to the unchanged Queued-only gate;
it never generally admits Indeterminate receipts.

Proof insertion and claim settlement share one `BEGIN IMMEDIATE` commit. It
compares the original outbox, semantic and request digests, original
`Indeterminate` dispatch event, exact entered claim, source authority grant,
authority and owner epochs, generation, and fence. Any intervening terminal or
reconciliation event prevents insertion or later reuse. A new claim appends
from exactly that settled head and requires a nonce absent from all rejected
grants for this K. It retains the original 64-attempt maximum and existing
backoff; it does not extend those limits.

The Agentd reconciliation loop must first ask its existing host for eligible
proofs. Only then may its attached grant provider receive the original
`FinalUseBinding`. Issuer refusal preserves the pending proof; expired or
revoked grants never self-renew. The existing dispatcher consumes a fresh
external grant while the observer queries unknown operations. Older-fence
proofs authorize no retry and suppress no successor observation. Host
cancellation and response bounds require their own Agentd review and tests;
Memory APIs alone do not qualify that loop.

| Original source and claim                                        | Permitted next action                                                     |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------- |
| Queued, original valid claim                                     | Original dispatch with external FinalUse                                  |
| Indeterminate, exact settled pre-boundary proof, backoff elapsed | Same K/D with a fresh external grant                                      |
| Indeterminate, proof consumed by a new Claimed or Entered head   | Query the same D; no resend                                               |
| Indeterminate, no proof, NotSeen/Reserved/Retired/HistoryLost    | Remain unknown; query/reconcile only                                      |
| RolledBack after typed protocol contradiction                    | Local intent disabled; no observer settlement, next D or retirement proof |
| Complete original native terminal event                          | Next D may be admitted; eligible for contiguous retirement                |
| Changed owner epoch, generation, or fence                        | No proof reuse; existing successor recovery rules apply                   |

An exhausted attempt budget or an explicitly cancelled planned operation does
not burn a kernel sequence or silently rebind D to another K. Such a namespace
requires an explicit owner recovery decision; the adapter invents no no-op,
cancellation opcode, or evidence of non-entry.

## Durable retirement

`retire_hos2_through` starts from the live original writer. In its original
database transaction it reads every D from 1 through the requested frontier,
verifies each immutable operation/outbox binding and complete terminal event,
and rejects gaps, unknown outcomes, foreign namespaces or invalid receipts.
The scan retains the existing bounded outbox capacity. A digest of those
original operation IDs and event hashes is provenance, not a new signature.

Only this path constructs the non-serializable
`Hos2RetirementPermit`. A caller cannot provide a boolean, receipt string or
frontier digest to construct it. After all SQLite awaits, the writer checks the
original live authority verifier again immediately before the synchronous
target call; a writer without that retained verifier is refused. The original
SQLite barrier remains held through complete prefix validation, managed Current
acknowledgement and the synchronous metadata call. The returned frontier and
next sequence must satisfy the original request. Explicit rollback has its own
settlement acknowledgement, followed by a final live check. Cancelled or unknown
settlement fences writes; later independent readback may establish evidence but
cannot reopen that generation's effect gate.

The adapter must independently hold the kernel's original `history.ack`
capability for the exact boot and namespace. A manager's observation slot gains
no acknowledgement authority from the source permit.

There is no second acknowledgement ledger or mutable source cursor. If the
kernel retires the prefix but its reply is lost, reopening the same original
source can rebuild the same durable prefix and repeat `RetireThrough`. The
kernel's original operation permits the same or a lower frontier and returns
its current frontier and next sequence. The adapter accepts only a returned
frontier at least as large as requested and a strictly larger next sequence.
If native history is already retired while the original source remains
unknown, no source permit can be produced.

## Source and validation map

| Implementation                                               | Responsibility                                                                                        |
| ------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------- |
| `production_hos2.rs`                                         | Canonical K/D payload and synchronous existing-target adapter                                         |
| `local_hos2_ordering.rs`                                     | Original admission/dispatch ordering and continuous source prefix                                     |
| `production_hos2_terminal.rs`                                | Complete correlated native terminal evidence                                                          |
| `production_hos2_conflict.rs`                                | Typed original-request contradiction; local intent disable only                                       |
| `production_hos2_owner.rs`                                   | Original terminal append and private retirement permit                                                |
| `production_hos2_execution.rs`                               | Live dispatch/observer exclusion inside the existing retained writer owner                            |
| `operation_pre_boundary.rs`, `production_reauthorization.rs` | Original claim-chain proof, CAS, and bounded discovery                                                |
| `hepta-agentd/src/production_writer_host.rs`, `runtime.rs`   | Issuer and recovery-loop composition; qualified separately from Memory                                |
| `hepta-agentd/src/hos2_device.rs`                            | Linux file, bootstrap, ioctl and history capability transport; requires separate native qualification |

`production_hos2_tests.rs` uses the real SQLite owner and original FinalUse
nonce store. `production_hos2_ordering_tests.rs` exercises concurrent admission,
forged terminal strings, durable terminal-prefix retirement, and lost native
acknowledgements. `production_hos2_process_tests.rs` kills the actual test
process before and after proof persistence, after fresh Claim/Enter, and after
the device's persisted effect. Both the claim-rejection and entry-rejection
branches are covered by these source fixtures. The separate Agentd suite's
`hepta-agentd/src/production_hos2_host_tests.rs` is intended to exercise its real
recovery loop with an external test issuer and check that unknown operations
are observed without resending. Memory package execution does not qualify those
Agentd tests.

`production_hos2_conflict_tests.rs` reproduces an older D receipt with a
different cap, runs the actual public observer while the contradictory
dispatch is held, records the conflict after an existing StillIndeterminate
event, reopens the real source database, and rejects stale terminal evidence,
successor admission and retirement. It aborts that held task and separately
fails the actual SQLite conflict append, checking that the still-live shared
owner never queries the older receipt even after database access recovers.
It pauses the original live verifier at a deterministic pre-entry rendezvous,
revokes it, and checks that the device receives no retirement call. The fixture
does not exhaust the writer pool while retirement deliberately holds its barrier.
The separate Agentd suite's `hepta-agentd/src/hos2_device_tests.rs` exercises
its adapter and bounded frame decoder against scripted replies: Conflict
followed by old Applied,
all four shared acknowledgement fields, malformed success and a lost reply.
It also checks known ceiling/slot refusals before ioctl, recovery observation
of the original manager namespace, and changed-boot history unavailability.
Those transport fixtures are not native kernel executions.

Run complete owning suites through the original recipes:

```sh
cd codex-rs
just test --locked -p codex-hepta-memory
just test --locked -p codex-hepta-cognitive-store
just test --locked -p codex-hepta-agentd
```

Each actual validation run must record its exact source, tool and dependency
inputs, command status, complete logs and changed postimages. The Memory owner
suite, cognitive-store facade and Agentd composition are separate scopes.
Commands listed here are instructions, not execution receipts. A passing run on
one generated worktree does not qualify another source HEAD, and repository
formatting or lock generation does not substitute for the original native gates.

## Native qualification boundary

G1-d's current three-process C qualification profile and its `G1DQUAL1` history
tag do not prove Hepta SQLite durability. Production attachment must run the
real recovered writer and externally supplied grant provider in the trusted
process composition. Its discovery page is the existing 192-byte HOS2BOOT v2
page: manager/recovery have distinct D namespaces, the workload has no control
slots, and only the recovery holder has the original history acknowledgement
capability. QueryAbi and process identifiers are discovery, not authority.

The disk-backed destination fixtures and current C profile do not establish a
real recovered Hepta process executing against the native device. The Linux
adapter still needs that source-bound guest qualification, including the
externally supplied grant provider and independently authenticated recovery cut.
Callers must supply an observed resource revision when planning a budget; this
adapter does not invent current device state. No default Agentd configuration,
login path, device manager, workload sandbox or mobile deployment is enabled by
these changes. Returning a native result, copying the C qualification tag or
constructing a local receipt does not satisfy production durability.

<!-- retained-current-source end -->

## Source16d historical document (verbatim)

The full Source text below preserves its original claims and procedures for comparison. Its APIs and commands must be interpreted using the explicit routes in the guide above.

<details>
<summary>Open the complete Source16d parent document</summary>

<!-- retained-source-bytes sha256:049262865e2610f6c34e35dd0094af543f0cecdb20d9c31244a0041d160479ff -->

````text
# Production outbox to HOS2

The canonical product API is `hepta-cognitive-store::durable`; that module
re-exports the existing `hepta-memory::ProductionDurableWriter` and physical
`CognitiveStore`. The owner remains that writer and its `LocalLeaseOutbox` in
the already recovered database. Agentd receives its live production verifier,
FinalUse authority and grant provider from the existing host composition. The
HOS2 adapter receives a process-bound control file and the sealed bootstrap
discovery values. None of those discovery values authorizes a native operation.

## Durable identity and admission

The production K is the existing `OperationIntentV1.operation_id`; its
`scope_digest` remains a semantic constraint. It is not the separate
`DurableOperationStore` model's `(scope_id, operation_id)` identifier.

`Hos2InstallBudgetV1` is canonical JSON in the original immutable outbox. It
contains the entire D `(boot_id, cap_space_id, sequence)`, exact management
slot/generation, expected resource revision and CPU budget in nanoseconds.
Sequence JSON uses 16 lowercase hexadecimal digits to preserve unsigned u64
identity through SQLite. The original operation/event/outbox transaction binds
this payload before target entry. A unique index on that existing outbox and a
typed admission check reject a second K for the same D. Original outbox replay
still requires the same K, topic, payload and owner fence.

Admission runs inside the original `BEGIN IMMEDIATE` transaction. The first D
in a namespace must be sequence 1. A subsequent admission must be exactly the
previous admitted sequence plus 1, and the predecessor must already have a
complete matching native terminal receipt in the original source event chain.
The same predecessor condition is checked again in the dispatch and internal
reauthorization transactions. Two simultaneous admissions cannot plan different
K values for one D. A queued, proven pre-boundary, unknown, or merely rolled-back
predecessor cannot unlock the next D. An independent namespace starts its own
sequence. `expected_predecessor_sha256` is the existing destination CAS field;
it is not used as an operation-order dependency.

Migration `0016_operation_pre_boundary_rejections.sql` adds the immutable proof
table and an expression index over the original outbox's boot, space and
hexadecimal sequence fields. Original migrations 0001 through 0015 are not
rewritten. Migration `0020_pre_boundary_rejection_insert_guard.sql` adds a
trigger that rejects proof identity collisions before SQLite can replace an
existing proof. Earlier migration bytes, existing proof rows and foreign-key
edges do not change. The compiled schema oracle binds the guard definition,
and the owner fixture verifies an existing witness survives the upgrade.
This does not create an automatic production upgrade bypass: the original
exact-cut recovery entry refuses a store whose schema/migration lineage differs
from its authenticated current cut. Existing deployments must use their
authorized schema-transition procedure before admitting the new runtime;
recovery never falls back to ordinary writable `CognitiveStore::open`.

## FinalUse and effects

The adapter implements the existing `FinalUseProductionOutboxTarget`.
`dispatch` performs the bounded native call synchronously before constructing
its returned future, inside the original FinalUse consumer-entry closure. A
revocation ordered after that entry does not retroactively cancel the admitted
synchronous effect. No background task, issuer, writer or dispatcher is added.

The real kernel continues to validate the process image, slot/generation and
original CPU owner grant. It holds only D and the native request binding. It
does not accept K, a Hepta journal, a self-signed grant or a host-generated
claim of device success.

## Unknown and observation

The original source becomes `Indeterminate` before target entry. Lost replies,
uncorrelated replies, timeouts and process death remain indeterminate. Recovery
uses only `QueryDelivery` for that same D. `NotSeen`, `Reserved`, `Retired` or
`HistoryLost` never proves that a source-unknown effect was not applied.
They do not authorize a resend, another K with that D, or a retirement claim.
Only a correlated terminal response can settle the original source outcome.

The HOS2 target serializes the full immutable request together with the original
native observation. An applied result must have a nonzero stable object,
the requested previous revision, the immediately succeeding revision, and a
valid consumed CPU time within the reported period. A native terminal rejection
must carry an allowed saved status from the original history owner. A global
ioctl error alone is insufficient because it may not have reserved D.

A successful InstallBudget acknowledgement is compared with QueryDelivery on
all four shared values: previous revision, new revision, effective time and
consumed CPU time. Only QueryDelivery contains the stable object ID; the
InstallBudget acknowledgement and current bootstrap page do not. Neither reply
contains the complete request's cap or payload digest. Query-only recovery
therefore requires the source's unique immutable D-to-request binding and
exclusive use of that native namespace by the original writer. The wire alone
does not prove payload identity.

Observation validates the complete canonical request against the retained
history domain before querying: boot and accessible namespace, fixed-profile
management slot/generation, period and budget ceiling. It deliberately permits
the recovery image to query its retained manager-history namespace. It does
not require that namespace to equal the recovery image's install namespace.
A changed boot or inaccessible history remains unavailable and unknown.
Known management-binding or ceiling contradictions are handled as local intent
disable records both at direct dispatch and at recovery observation; they are
not generic errors that a later query can turn into an older Applied result.

An explicit InstallBudget Conflict status cannot be repaired by querying D:
the kernel can reject different request bytes while retaining an older Applied
result for that D. The adapter returns a typed contradiction without issuing
that query. A correlated but invalid success acknowledgement, or disagreement
between a valid acknowledgement and its history observation, is also recorded
as a contradiction. The original target binds this evidence to K and the
complete immutable D/request. The evidence has private fields and no
deserializer; an arbitrary reason string cannot take this path.

The original reconciliation `BEGIN IMMEDIATE` transaction validates that
binding and the current Indeterminate owner/fence, then uses the existing
`rolled_back` event kind to disable the local intent. This does not undo an
external effect or prove native NotApplied. It uses no new event kind, table,
unique constraint or journal, so an earlier `reconcile_still_indeterminate`
event does not occupy its slot. Observer discovery excludes the disabled
intent. The same transaction gate rejects a later terminal append, including
an observation obtained before the conflict was persisted. Such an intent
cannot unlock the next D or enter the durable retirement prefix.

The existing retained cross-process writer lock also owns an in-process HOS2
use gate shared by every clone of that writer. Dispatch holds it from before
claiming through the synchronous effect and original SQLite outcome append.
The actual observer takes the same gate before discovery and holds it through
settlement; a busy batch returns zero and retries at the existing bounded
recovery cadence. It cannot query an older Applied receipt while a live
dispatch is handing a contradictory result to the original journal. This is
not a claim that a SQL transaction or issuer lock spans the native ioctl.

Cancellation or unwinding inside that use, or failure to persist an observed
contradiction, stops HOS2 dispatch and observation by that still-live owner.
The stop remains shared across writer clones even when database access later
recovers. Claim expiry does not clear it. A normally returned unknown native
observation still uses the original observer-only recovery path; it grants no
retry. This local interruption latch is neither a durable record nor a source
of authority or proof.

There remains a boundary between receiving the contradiction and durably
recording it if the entire process is lost. Independently authenticated owner
recovery cannot reconstruct the lost payload correlation from QueryDelivery's
payload-free history alone. The gate and marker do not remove the exclusive
namespace and immutable binding prerequisites. A contradictory namespace
requires an explicit original owner recovery decision; it is not silently
made usable by discarding D.

That complete evidence is appended by the original reconciliation transaction,
under the existing owner/fence and event hash chain. Public `apply`, `reject`,
or generic reconciliation enum values cannot write a HOS2 terminal event, even
if the caller supplies a string shaped like a receipt. Other destinations keep
their existing behavior. The explicitly attached native target remains a
trusted adapter; the public trait is not a signature verifier for arbitrary
external implementations claiming to be a native device.

## Definite rejection before native entry

The original writer alone can create the non-serializable
`PreBoundaryRejected` value, when `final_use.claim` or `with_verified_use`
refuses entry, or when the synchronous target `enter` returns a proven
admission refusal before InstallBudget. Policy admission can perform ReadUsage;
it cannot install or queue an effect. The latter path returns
`ConsumerEntryRejected` only after persisting the original proof. A device
error after InstallBudget has entered remains `Indeterminate` instead.
An append-only proof in the same database binds the original operation,
payload, dispatch event, entered/settled claim heads, authority epochs and
rejected nonce. The old event remains `Indeterminate`; it is never rewritten
or rolled back to `Queued`.

Awaiting authorization is a derived owner state: the current claim is exactly
the settled head named by a valid proof, the original event remains unchanged,
and the current owner/epoch/fence still matches. A fresh external signed grant
can consume this proof by appending a new claim, retaining the same K and D.
The original attempt bound and backoff still apply. A new claim head consumes
the proof. Crash after that consumption, any effect entry without a new proof,
a terminal/reconciliation event, or owner-fence drift remains fail closed.
No reason string, timeout, NotSeen response or caller-supplied flag can create
this state. Existing generic unknown operations retain their one-shot fence.

The policy-enabled HOS2 target checks its retained proposal after every grant
await, on the same synchronous call stack before InstallBudget. This uses the
original FinalUse entry linearization; it does not claim to hold the revocation
mutex during native I/O. No new claim table, authority or terminal format exists.

The public dispatch entry tries this narrow path before its ordinary Queued
receipt check only for a current, non-inherited HOS2 receipt. The proof
transaction additionally joins the exact original operation, admission event
and outbox identities, topic, canonical payload and digest before consuming
the proof. A missing or raced proof returns to the unchanged Queued-only gate;
it never generally admits Indeterminate receipts.

Proof insertion and claim settlement share one `BEGIN IMMEDIATE` commit. It
compares the original outbox, semantic and request digests, original
`Indeterminate` dispatch event, exact entered claim, source authority grant,
authority and owner epochs, generation, and fence. Any intervening terminal or
reconciliation event prevents insertion or later reuse. A new claim appends
from exactly that settled head and requires a nonce absent from all rejected
grants for this K. It retains the original 64-attempt maximum and existing
backoff; it does not extend those limits.

The actual Agentd production reconciliation loop first asks the existing host
for eligible proofs. Only then does the already attached grant provider receive
the original `FinalUseBinding`. Issuer refusal preserves the pending proof.
An expired or revoked grant is never self-renewed. The same existing dispatcher
consumes a fresh externally signed grant; no retry dispatcher is added. The
separate observer then queries source-unknown operations. A proof from an older
fence does not authorize retry and does not suppress successor observation.
Shutdown cancellation is checked before requesting a new grant.

| Original source and claim | Permitted next action |
| --- | --- |
| Queued, original valid claim | Original dispatch with external FinalUse |
| Indeterminate, exact settled pre-boundary proof, backoff elapsed | Same K/D with a fresh external grant |
| Indeterminate, proof consumed by a new Claimed or Entered head | Query the same D; no resend |
| Indeterminate, no proof, NotSeen/Reserved/Retired/HistoryLost | Remain unknown; query/reconcile only |
| RolledBack after typed protocol contradiction | Local intent disabled; no observer settlement, next D or retirement proof |
| Complete original native terminal event | Next D may be admitted; eligible for contiguous retirement |
| Changed owner epoch, generation, or fence | No proof reuse; existing successor recovery rules apply |

An exhausted attempt budget or an explicitly cancelled planned operation does
not burn a kernel sequence or silently rebind D to another K. Such a namespace
requires an explicit owner recovery decision; the adapter invents no no-op,
cancellation opcode, or evidence of non-entry.

## Durable retirement

`retire_hos2_through` starts from the live original writer. In its original
database transaction it reads every D from 1 through the requested frontier,
verifies each immutable operation/outbox binding and complete terminal event,
and rejects gaps, unknown outcomes, foreign namespaces or invalid receipts.
The scan retains the existing bounded outbox capacity. A digest of those
original operation IDs and event hashes is provenance, not a new signature.

Only this path constructs the borrowed, non-serializable
`Hos2RetirementPermit`. A caller cannot provide a boolean, receipt string or
frontier digest to construct it. After all SQLite awaits, the writer checks the
original live authority verifier again immediately before the synchronous
target call; a writer without that retained verifier is refused. This is an
authorization observation at that check, not a retained issuer or SQLite lock
across the ioctl. Later revocation still follows the original authority's
entry semantics. The adapter must independently hold the kernel's
original `history.ack` capability for that exact boot and namespace; a manager's
observation slot does not acquire acknowledgement authority from the permit.

There is no second acknowledgement ledger or mutable source cursor. If the
kernel retires the prefix but its reply is lost, reopening the same original
source can rebuild the same durable prefix and repeat `RetireThrough`. The
kernel's original operation permits the same or a lower frontier and returns
its current frontier and next sequence. The adapter accepts only a returned
frontier at least as large as requested and a strictly larger next sequence.
If native history is already retired while the original source remains
unknown, no source permit can be produced.

## Source and validation map

| Implementation | Responsibility |
| --- | --- |
| `production_hos2.rs` | Canonical K/D payload and synchronous existing-target adapter |
| `local_hos2_ordering.rs` | Original admission/dispatch ordering and continuous source prefix |
| `production_hos2_terminal.rs` | Complete correlated native terminal evidence |
| `production_hos2_conflict.rs` | Typed original-request contradiction; local intent disable only |
| `production_hos2_owner.rs` | Original terminal append and private retirement permit |
| `production_hos2_execution.rs` | Live dispatch/observer exclusion inside the existing retained writer owner |
| `operation_pre_boundary.rs`, `production_reauthorization.rs` | Original claim-chain proof, CAS, and bounded discovery |
| `hepta-agentd/src/production_writer_host.rs`, `runtime.rs` | Actual attached issuer and recovery-loop composition |
| `hepta-agentd/src/hos2_device.rs` | Explicit Linux HOS2 file, bootstrap, ioctl and history capability transport |

`production_hos2_tests.rs` uses the real SQLite owner and original FinalUse
nonce store. `production_hos2_ordering_tests.rs` exercises concurrent admission,
forged terminal strings, durable terminal-prefix retirement, and lost native
acknowledgements. `production_hos2_process_tests.rs` kills the actual test
process before and after proof persistence, after fresh Claim/Enter, and after
the device's persisted effect. Both the claim-rejection and entry-rejection
branches are covered. `hepta-agentd/src/production_hos2_host_tests.rs` invokes
the actual production recovery loop with an explicit external test issuer and
checks that unknown operations are observed without resending.

`production_hos2_conflict_tests.rs` reproduces an older D receipt with a
different cap, runs the actual public observer while the contradictory
dispatch is held, records the conflict after an existing StillIndeterminate
event, reopens the real source database, and rejects stale terminal evidence,
successor admission and retirement. It aborts that held task and separately
fails the actual SQLite conflict append, checking that the still-live shared
owner never queries the older receipt even after database access recovers.
It also exhausts the real SQLite pool
after a successful authority check, revokes the original verifier during that
await, and verifies that the device receives no retirement call.
`hepta-agentd/src/hos2_device_tests.rs` runs the actual adapter and bounded frame
decoder against explicit scripted replies: Conflict followed by old Applied,
all four shared acknowledgement fields, malformed success and a lost reply.
It also checks known ceiling/slot refusals before ioctl, recovery observation
of the original manager namespace, and changed-boot history unavailability.
Those transport fixtures are not native kernel executions.

Run complete owning suites through the original recipes:

```sh
cd codex-rs
just test --locked -p codex-hepta-memory
just test --locked -p codex-hepta-cognitive-store
just test --locked -p codex-hepta-agentd
```

The proposal workflow runs the repository-pinned formatter, real Cargo
resolution, these suites, scoped Clippy fixes, and the original Bazel lock
generator. It retains exact source identity, every command status, complete
logs, differences and all changed postimages. This is generation evidence for
review. Generated changes must be committed and pass the original CI gates;
running tests on a generated worktree does not mark its input HEAD as qualified.

## Native qualification boundary

G1-d's current three-process C qualification profile and its `G1DQUAL1` history
tag do not prove Hepta SQLite durability. Production attachment must run the
real recovered writer and externally supplied grant provider in the trusted
process composition. Its discovery page is the existing 192-byte HOS2BOOT v2
page: manager/recovery have distinct D namespaces, the workload has no control
slots, and only the recovery holder has the original history acknowledgement
capability. QueryAbi and process identifiers are discovery, not authority.

The disk-backed destination fixtures and current C profile do not establish a
real recovered Hepta process executing against the native device. The Linux
adapter still needs that source-bound guest qualification, including the
externally supplied grant provider and independently authenticated recovery cut.
Callers must supply an observed resource revision when planning a budget; this
adapter does not invent current device state. No default Agentd configuration,
login path, device manager, workload sandbox or mobile deployment is enabled by
these changes. Returning a native result, copying the C qualification tag or
constructing a local receipt does not satisfy production durability.

````

</details>
