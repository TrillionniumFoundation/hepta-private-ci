# Publisher-bound dataset revocation

This publication path extends the existing artifact owner and its physical
CURRENT records. The owner, Register validation, source credentials and consumer
authority retain their existing roles. A revocation receipt records an owner-local
publication; it grants no selection, activation, source acknowledgement or
physical-erasure authority.

## The actual dataset relationship

Ordinary V2/V3 publication stores the full manifest commitment in V1
`support_digest`. The legacy free function `prepare_dataset_revocation` requires
support to equal the dataset digest. These are separate contracts; the legacy
request/event domains and exact-support meaning remain unchanged.

The original publisher retains the complete canonical V2 manifest preimage in
`manifest-provenance-v1` before RegistryDurable. Each complete envelope is bounded
at 64 KiB. Reading it verifies the commitment, canonical bytes, every V1 projection
field and the declared dataset list. Identity validation at the manifest's
creation time preserves its historical meaning without renewing admission or
expiry. Dataset preparation reads every registration's preimage, including
registrations that might be unrelated. A missing preimage is an explicit
`ManifestProvenanceMissing` error; dataset membership is never inferred from a
digest, file name or caller-proposed target list.

The owner API `prepare_published_dataset_revocation` uses those preimages to
select direct targets. It reuses the existing Revoke preparation core: canonical
target order, producer/evaluator separation, exact event identities, target and
record bounds, and atomic preparation on a private registry clone. Existing
ancestry rules make descendants of revoked artifacts ineligible. Preparation
does not persist a Revoke, checkpoint or CURRENT.

## Restoring an exact retained preimage

For an existing V2/V3 commitment whose sidecar is missing, the service exposes
`prepare_restore_manifest_provenance_v1` and `restore_manifest_provenance_v1`.
The caller supplies the original canonical V2 commitment body, its artifact ID,
the expected actual signed CURRENT and the trusted current time. A digest,
dataset list or storage envelope is not a replacement for those original bytes.

Preparation checks the complete commitment and projection. Application rechecks
the actual writer, trust, current head, monotonic time, settled withdrawals and
revocations, drain state and preparation/recovery guards, and holds the original
observation-exclusive fence. It creates only the exact missing sidecar, verifies
the original private FD and full bytes, and synchronizes the file and directory.
An exact existing sidecar is an idempotent resynchronization; a partial or different
file remains an error. This operation changes no registry event, CURRENT,
withdrawal frontier or grant. Other missing registrations still prevent global
dataset preparation.

## Service preview and publication

`LearningArtifactOwnerService::prepare_dataset_revocation` returns the successor
to be independently signed. It checks settled withdrawals, durable drain,
monotonic time, recovery and preparation fences and existing dataset work before
using the original owner's current registry and retained provenance. Preview
neither stages a checkpoint nor changes selection.

`LearningArtifactOwnerService::publish_dataset_revocation` accepts the request,
the signed successor and current time. It preserves those service guards, checks
the storage binding and acquires the original observation-exclusive guard. The
host requires the current live writer, exact adjacent predecessor and signed
successor, and an installed scoped notice for the exact dataset.
`source_revocation_digest` is that notice's exact `event_digest`; its issue time
must be valid for the operation. `evaluator_id` must be the authenticated head
signer. Direct target producers must match the original writer and differ from
the evaluator. Raw notice fields and public receipt fields are not credentials.

| Statement or record | Domain / namespace | Contract |
| --- | --- | --- |
| Full manifest commitment | `hepta.learning-artifacts.manifest.v2` | Original canonical bytes |
| Writer authorization | `hepta.learning-artifacts.writer-lease.v1` | Existing signature statement |
| Registry head authorization | `hepta.learning-artifacts.current-head.v1` | Existing signature statement |
| Revoke request and event | `hepta.dataset-revocation.request.v1`, `hepta.dataset-revocation.event.v1` | Existing exact request/event semantics |
| Manifest preimage envelope | `HEPTA-ARTIFACT-MANIFEST-PROVENANCE-V1` | Exact original preimage and projection |
| Dataset publication intent | `hepta.learning-artifacts.dataset-revocation-publication.v1` | Request plus signed successor |
| Dataset operation key | `hepta.learning-artifacts.dataset-revocation-operation.v1` | Owner-local operation ID |
| Dataset checkpoint | `HEPTA-ARTIFACT-DATASET-REVOCATION-CHECKPOINT-V1` in `dataset-revocations-v1` | Four-phase record family |
| Existing ordinary and single-Revoke journal | `transactions` | Original V1/V2 codecs and phase meanings |

The existing CURRENT signature commits the successor registry chain head. Each
Revoke reason commits the operation, dataset, source notice and evaluator through
the existing request digest. No new signature statement is substituted under an
old domain. Checkpoint digests remain local integrity bindings, and this path
adds no post-quantum claim.

## One writer and four explicit phases

1. **Prepared:** current writer, exact notice, evaluator, predecessor, complete
   manifest preimages and exact signed successor have been checked. The new-family
   checkpoint may then be persisted. A preparation with no appended Revoke is
   rejected instead of creating a self-looping CURRENT head.
2. **RegistryDurable:** the exact successor registry is written with the original
   snapshot codec and directory synchronization. Recovery reads and compares its
   actual bytes; a receipt cannot substitute for a missing snapshot.
3. **WitnessDurable:** the original independent witness and signed head record are
   persisted and actual CURRENT is rediscovered. An already-published head can be
   reconciled only as the operation's exact retained transaction.
4. **Acknowledged:** the registry, witness and signed head relationship are
   checked, and the owner-local ACK is persisted. An existing ACK is read and
   synchronized again before an exact retry returns its receipt.

The batch family does not reuse the ordinary PayloadDurable phase or relax the
ordinary final-Register check. An operation ID cannot simultaneously name ordinary
and dataset work. Startup combines unfinished ordinary and dataset operations;
more than one outstanding operation is rejected. Pending dataset work fences
ordinary/PFT publication and both scalar revocation entry points.

After a dataset ACK, the service recovers the registry from actual CURRENT. A
terminal retry can return its original receipt while a later legitimate CURRENT
is retained. It never replaces current service memory with the operation's older
historical registry. A failure during this final current recovery retains the
service's recovery fence and observation guard.

## Strict current readers and complete historical coverage

`ArtifactOwnerCurrentReaderV1::current_registry_view_with_revocation_proof`
checks original parent snapshots, signed heads and complete phase chains under
the observation fence, then checks that the resulting view still matches actual
CURRENT. It also performs the original ACK durability barriers. Existing
point-in-time and observed compatibility profiles retain their distinct contracts;
using one of those profiles is not a claim that this explicit strict proof ran.

The strict inspector accepts original V1 Register history and validates current
V2 single-Revoke chains without changing their codec. Dataset checkpoints are
validated separately against retained provenance and original
`withdrawal.CURRENT`. For each dataset checkpoint, the exact added Revoke suffix
is rederived from the recorded predecessor and request.

Coverage is checked in both directions. Every Revoke in the actual current
registry must have an exact complete `StateChange` explanation from a verified
V2 single-Revoke chain or a verified dataset chain. Duplicate explanations and
cross-family operation collisions are rejected. Event IDs alone are insufficient.
Consequently, deleting the entire dataset checkpoint family after a later
ordinary Register advances CURRENT cannot make the historical Revoke appear to
be an empty, valid history. The surviving registry still requires its original
explanation. Missing required records fail closed; the reader creates none.

Publication recovery may name its one exact pending operation while validating
that operation's recorded transition. The strict reader supplies no such pending
allowance and refuses unfinished work before returning a current view.

The independent original-file reader also recognizes dataset receipts and refuses
unsettled dataset work. That compatibility support does not turn historical
receipt lookup into the explicit strict current-proof profile. Consumers that
need current revocation proof must select the appropriate current-reader contract.

## Failure model, limits and consumer obligations

The owner retains create-only final records. A write or synchronization failure
can leave a partial file. Partial or conflicting retained files remain explicit
failures; recovery does not silently replace them. An uncertain publication or a
failure while reading its recovery state retains the service and observation
fences for the exact operation. Deterministic rejection before creating work does
not manufacture a successful acknowledgement.

Preparation scans every registered manifest, with a conservative bound of 4096
records times 64 KiB per preimage (256 MiB), plus registry and checkpoint reads.
The direct-target cap remains 256. The dataset scan admits at most four phase
records per bounded operation and validates complete ordered chains. These
control-plane bounds are not measured inference or transfer throughput.
Directory durability follows the existing platform-specific owner profile.

The source tests cover original provenance, preparation without publication,
actual CURRENT advancement, exact replay, retained phase boundaries, later
ordinary registration and missing/conflicting history. Their presence is not a
native execution result. Consumer integration must use the existing selected-source
owner and preserve its current-state checks and spent readback reservations.

The receipt does not acknowledge a source outbox, distribute withdrawals or erase
model bytes. Future admission depends on a separately authenticated monotonic
withdrawal frontier; see [withdrawal frontier retention](WITHDRAWAL_FRONTIER_RETENTION.md)
for explicit local enablement and strict reopen. Dataset truth, cross-owner notice
delivery, retraining, backup freshness, effect-recipient FinalUse fencing and
network-wide adoption remain their existing owners' responsibilities. Closing a
selected-source session does not erase or forcibly unload already-returned bytes.
