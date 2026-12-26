# Publisher-bound dataset revocation candidate

This candidate extends the existing artifact owner and CURRENT reader. It does
not establish a new owner, bypass Register validation, publish a model, or claim
an executed native qualification. Its source base is private-ci
`a3246fc5f208441da844f5bafaddc2fd0cbc9c09`; fresh Rust 1.96 tests and the selected
Chain consumer test must identify the effective candidate bytes separately.

## The actual dataset relationship

Ordinary V2/V3 publication stores the full manifest commitment in V1
`support_digest`. The legacy `prepare_dataset_revocation` helper instead requires
support to be exactly the dataset digest. Those are different contracts. The
legacy API and its event/request domains retain their original meaning.

The original publisher now retains the complete canonical V2 manifest preimage
before recording RegistryDurable. The new `manifest-provenance-v1` namespace
holds at most 64 KiB per manifest. A reader verifies the complete commitment,
canonical encoding, every V1 projection field and the declared dataset list.
Historical identity checks use the manifest's creation time; they confer no
renewed admission or expiry permission. Missing legacy preimages cause an explicit
incomplete-provenance error, including for registrations thought to be unrelated.
There is no inferred dataset mapping or implicit repair of old stores.

The service preview reads that retained provenance through the original owner.
It reuses the existing Revoke preparation core, including its target bound,
producer/evaluator separation, exact event identities and atomic in-memory
preparation. The input registry and CURRENT remain unchanged during preview.

## Authority and domains

The service requires a notice for the exact dataset in its installed scoped
withdrawal frontier. For this new publication entry point,
`source_revocation_digest` means that notice's exact `event_digest`.
`evaluator_id` must equal the authenticated CURRENT head signer. The original
head trust and live writer lease apply; raw notice fields are not credentials.
Authentication and durable delivery of the source frontier remain host duties.

| Statement or record | Domain / namespace | Compatibility |
| --- | --- | --- |
| Full manifest commitment | `hepta.learning-artifacts.manifest.v2` | Exact original bytes |
| Writer authorization | `hepta.learning-artifacts.writer-lease.v1` | Unchanged signature statement |
| Registry head authorization | `hepta.learning-artifacts.current-head.v1` | Unchanged signature statement |
| Existing Revoke request and event | `hepta.dataset-revocation.request.v1`, `hepta.dataset-revocation.event.v1` | Unchanged request/event semantics |
| Manifest preimage file | `HEPTA-ARTIFACT-MANIFEST-PROVENANCE-V1` | New storage namespace |
| Durable Revoke intent | `hepta.learning-artifacts.dataset-revocation-publication.v1` | New digest binds request and signed head |
| Durable Revoke operation key | `hepta.learning-artifacts.dataset-revocation-operation.v1` | Owner-local operation ID is unique |
| Durable Revoke checkpoint | `HEPTA-ARTIFACT-DATASET-REVOCATION-CHECKPOINT-V1` | New four-phase record family |

The existing CURRENT signature commits the successor registry chain head.
Each original Revoke event's reason commits the operation, dataset, source notice
and evaluator, so the unchanged head signature covers those exact event bytes.
No new signature statement is substituted under an old domain. Checkpoint
digests and public receipt fields themselves are not signatures or authority.
Ed25519 remains classical cryptography; this path adds no post-quantum claim.

## One writer and four explicit commit phases

1. **Prepared:** the writer lease, source notice, evaluator, original predecessor,
   complete manifest preimages and exact signed successor have been checked.
   Only then is the new-family checkpoint persisted. A no-change preparation
   cannot create a self-looping CURRENT head.
2. **RegistryDurable:** the prepared registry is written with the original
   snapshot codec and directory sync. Recovery reopens the recorded snapshot;
   a receipt never substitutes for missing actual bytes.
3. **WitnessDurable:** the independent original witness is written, then the
   original signed CURRENT head record is published and rediscovered. An already
   published head is accepted only while reconciling its existing transaction.
4. **Acknowledged:** the actual registry, independent witness and CURRENT are
   checked. The new checkpoint records the owner-local acknowledgement. A terminal
   retry reads the same receipt and leaves a later legitimate CURRENT unchanged.

The new family does not reinterpret the old PayloadDurable phase or remove the
old final-Register check. Original ordinary and PFT writes are fenced while a
Revoke operation is pending. The original service combines both families when
rebuilding its startup recovery fence. The original CURRENT reader and historical
registry recovery also resolve new-family receipts; a successful Revoke must
produce a valid current view showing the old artifact revoked, not just a reader
error. A reader compiled without this family cannot claim upgraded compatibility.

## Failure model and cost

The candidate retains the owner's create-only final-file convention. A power loss
inside write/sync may leave a partial final file. Such a file fails exact recovery
and remains an Indeterminate/fail-closed condition; it is not silently replaced.
Tests that drop/reopen at named completed phases do not prove recovery from every
partial write or storage fault. A separately reviewed durable staging and
non-overwriting publication protocol is needed to strengthen that boundary.
Directory durability also retains the existing platform-specific owner profile.

Preparation scans every registration's original manifest. Its conservative read
bound is 4096 times 64 KiB (256 MiB), plus canonical registry and checkpoint reads;
the direct target cap remains 256. No authenticated provenance index or measured
large-registry latency is claimed. The new checkpoint scan caps four records per
possible head (16384 files), each bounded at 16 KiB; malformed or incomplete phase
chains fail closed. These costs belong to control-plane publication and must be
measured separately from model inference and weight-transfer throughput.

## What the controls establish, and what remains open

The private candidate contains controls for original publication/provenance,
actual CURRENT advancement, exact restart/replay, each completed commit boundary,
ordinary Register after Revoke, missing notice, and an incomplete recorded
snapshot. These are source test cases until a fresh original-target run records
the actual toolchain, input bytes and result. The separate Chain bridge control
must use the existing selected-source owner and show that its next read closes
after this real committed Revoke while preserving spent readback reservations.

This closes neither the source outbox acknowledgement nor durable distribution of
the withdrawal frontier. Restarting with an old frontier remains a separate
future-admission risk even when the previously registered artifact is durably
revoked. The host must provide an authenticated monotonic frontier. Physical
erasure, retraining without withdrawn data, truthful dataset declarations,
multi-owner notice delivery, effect-recipient final-use fencing and network-wide
model adoption remain separate obligations. Already returned model bytes are not
erased or forcibly unloaded by closing a selected-source session.


## Current integration of the retained source

The source proposal and qualification instructions above are retained as
historical documentation. They are not evidence that the current tree has run
those tests. The current source keeps the separate compatibility helper, the
complete-provenance publication suffix and the single-item revoke API.

The independent dataset batch uses its original four-phase records and the
original 256-target limit. It now retains the existing observation lock through
Service uncertainty, authenticates Current terminal dispositions before starting
a different transaction, and never reuses a Current publication operation ID.
The original public batch methods still require the installed withdrawal
frontier, signed successor and live writer. Existing retirement, closure and
split-preparation custody cannot be bypassed.

Strict settled readers validate the complete independent phase chain, recorded
registry and full manifest preimages, actual signed witness and same-file ACK
durability. This can repeat bounded provenance reads for historical ACKs; no
large-registry latency result is claimed. Portable readers retain their separate
contract. A missing recorded RegistryDurable snapshot stays missing and fails
recovery; the prepared registry never repairs it. Historical ACK replay does not
replace a newer CURRENT head.

The original eight provenance/recovery tests retain their assertions. The
existing single-item and suffix tests remain registered separately. Source
correspondence and lexical checks do not establish native execution success.
