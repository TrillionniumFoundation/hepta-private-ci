# Retained manifest provenance restoration V1

Ordinary V2/V3 publication saves the exact canonical manifest body in
`manifest-provenance-v1/<support_digest>.manifest` before making its registry
snapshot durable. The existing V1 compatibility projection and manifest digest
remain byte compatible. Dataset revocation preview reads every registered
manifest's exact provenance to identify the directly affected artifacts.

## Restoring a missing sidecar

The caller supplies the retained original canonical V2 manifest bytes. Call
`LearningArtifactOwnerService::prepare_restore_manifest_provenance_v1` with the
expected signed CURRENT, artifact id, original bytes and trusted host time.
Preparation verifies the current registry, exact commitment, full V1 projection
and canonical round trip. Its opaque plan contains one bounded 64 KiB envelope.

Call `restore_manifest_provenance_v1` with that plan and current trusted time.
Restoration rechecks the live writer, service and preparation clocks, drain,
withdrawal durability, pending publication/revocation and original preparation
fences, CURRENT and the target Register. It holds the original observation lock
while creating and rereading the immutable sidecar. Exact existing bytes support
idempotent replay. Corrupt, partial or nonregular files fail validation and are
never replaced. On Unix, the existing file checks also reject multiple hard
links and verify permissions and inode identity. Durability follows the original
platform synchronization support. A fresh preparation after restart checks the
retained original bytes against that process's actual current state.

## Stored evidence and failure behavior

The receipt reports the observed sidecar with `DENY_ALL` authority. CURRENT,
registry events, withdrawal frontiers and grants are unchanged. Other missing
or invalid registered manifests still prevent complete dataset revocation
preview, including registrations unrelated to the requested dataset.

An interrupted create can leave an invalid immutable sidecar. Retrying retains
that failure. Exact bytes already made durable can instead be reconciled by an
exact retry. The original publication and single-artifact revocation recovery
protocols keep their existing journals and fences.

The API requires original bytes: a commitment alone is insufficient, and a V1
registration whose support digest directly denotes a dataset is not converted.
This source increment provides provenance, restoration and side-effect-free
dataset preview; atomic publication of a multi-artifact dataset revocation is
integrated separately with the existing current-reader and recovery protocols.
