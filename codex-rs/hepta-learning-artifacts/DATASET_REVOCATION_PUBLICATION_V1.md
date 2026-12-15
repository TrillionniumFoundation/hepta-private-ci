# Publisher-bound dataset revocation candidate

This candidate extends the existing artifact owner and CURRENT reader. It does
not establish a new owner, bypass Register validation, publish a model, or claim
an executed native qualification. The original donor is private-ci
`1bce98a6658fda4be816f29649c84c1b386a988e`, integrated with the existing Rust
owner's durable drain and withdrawal floor. Both new service entry points use
the same withdrawal-durability fence as ordinary publication. Fresh Rust 1.96
tests and the selected Chain consumer test must identify the effective candidate
bytes separately.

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
the withdrawal frontier. The existing local floor rejects a shorter or forked
startup frontier while that floor remains intact; an uncertain floor update
blocks revocation preview and publication until exact reconciliation. Restoring
the entire store still needs an independent floor. The host must provide an
authenticated monotonic frontier. Physical
erasure, retraining without withdrawn data, truthful dataset declarations,
multi-owner notice delivery, effect-recipient final-use fencing and network-wide
model adoption remain separate obligations. Already returned model bytes are not
erased or forcibly unloaded by closing a selected-source session.
