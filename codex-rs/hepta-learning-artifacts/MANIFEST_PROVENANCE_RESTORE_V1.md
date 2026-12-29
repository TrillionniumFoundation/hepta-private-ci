# Retained manifest provenance restoration V1

This is an isolated source candidate extending the reviewed durable-Revoke port.
At overlay preparation it has no independent Git HEAD/tree or new native execution.
Later qualification must cite separate receipts for the exact resulting source.
The original 16-path candidate is unchanged. Validate this delta in the real
fixed workspace before making any execution or deployment claim.

## Exact scope

An artifact was already registered through the V2/V3 canonical commitment path,
but its `manifest-provenance-v1/<support_digest>.manifest` sidecar is absent.
The caller must still possess the original canonical V2 commitment body.
The old publication checkpoint stores digests and receipts, not that body;
`resume_publication` similarly requires an exact caller-provided snapshot.
If no original preimage remains, this API cannot reconstruct the missing relation.
An older V1 registration with `support_digest = dataset_digest` is not migrated.

## Two stages

`LearningArtifactOwnerService::prepare_restore_manifest_provenance_v1` takes an
independently retained expected signed CURRENT, artifact id, original canonical
body and trusted host time. It reads the actual current registry, finds the real
Register, and checks the exact support commitment, complete V1 projection and
canonical round trip. It writes no files. The opaque process-local plan retains
at most one 64 KiB storage envelope, its expected head, trust and preparation time.

`restore_manifest_provenance_v1` accepts that plan and trusted host time. It checks
the service clock and preparation time, live writer, durable/process drain,
pending publication/Revoke recovery, actual signed CURRENT and Register again.
The plan is not a credential and does not bypass any check after a restart.
Use a fresh prepare with the retained original bytes after process restart.

The only allowed write is creation of the exact original sidecar using the existing
create-only storage namespace. Exact existing bytes permit replay; partial, wrong
or nonregular files are never overwritten. The existing Unix privacy, single-link
and inode checks also apply. The restored file is read back, synced, and its directory
synced on supported platforms. CURRENT is rechecked before returning an observation.

## Failure and authority boundaries

CURRENT, registry events, publication checkpoints, source withdrawal frontiers,
writer leases and grants are unchanged. A receipt reports only one verified sidecar
and has `DENY_ALL` authority. It authenticates no source notice or dataset consent,
does not publish Revoke, and grants no FinalUse, activation, promotion or deletion.

Any other Register with missing or invalid provenance still makes the existing
global dataset-Revoke preparation fail closed, even if that Register is unrelated
to the requested dataset. Restoring one sidecar is not a completeness declaration.

There is no new transaction journal because no CURRENT successor is selected.
An interrupted write may leave an invalid immutable file: retries fail closed and
this API deliberately provides no repair/overwrite operation. A failed response
can also leave exact bytes already durable; re-prepare and exact replay are safe.
Pending ordinary publication or Revoke must be recovered first using their original
protocol; this API never clears those fences. The existing local writer/trusted-root
assumptions and platform fsync limits remain; no power-loss or Byzantine-host claim
is established by the added tests.

## Native control sources and acceptance

`owner_manifest_provenance_restore_tests.rs` adds real owner-store fixtures for a
missing namespace, a full lineage envelope larger than 16 KiB, exact retry/reopen,
wrong/trailing/oversized original bytes, unknown id, full projection mismatch, old V1,
clock rollback, process/durable drain, unchanged bad files, a stale successor head,
an unrelated missing Register, pending publication, expired writer and hard links.
They are test sources, not an execution receipt. Use the original scoped `just fix`
and `just fmt` workflow in the actual workspace, then freeze the resulting bytes
before one final scoped `just test` run; retain the exact command receipts.
