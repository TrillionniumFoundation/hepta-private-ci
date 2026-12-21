# Root exact Notes admission

## Scope and recorded evidence

The operational contract below follows the current implementation. Dated test
counts, timings, failures and finish records describe only their named historical
source revisions. Their links pin the original branch snapshot; restoring this
document neither reruns those tests nor qualifies the current composed source,
native executable, deployment or recovery path.

This module lets the one canonical Root signer authorize each exact Notes
payload after trusted startup registers its actual Notes target. It does not
create another signer, counter, grant provider or consumer journal. It supplies
no session choice or path field over the client wire.

## Ownership and setup

`RootNotesGrantAdmission::from_registered_notes` is Root-only and non-serializable.
It retains the original `AuthorityLeaseRegistry`, complete registered writer,
canonical issuer proof and one exact Notes policy. Its registry verifier must
belong to the same original canonical owner. The service accepts it only when
its installed registered writer has the identical proof and binding.

Trusted startup must derive the Notes target from the real Session Reserved
capability and install the matching finite text schema. An arbitrary target
string or a payload digest is not proof of that provenance. The current service
attaches the target through its retained original Registry and registered writer;
this source-level wiring and the historical tests below do not themselves
qualify an actual Session/Host deployment.

## Per-request flow

1. Match the complete target destination and scope. Hash the domain, original
   writer proof and complete `FinalUseBinding` into the bounded effect lease ID.
2. Outside the joint dispatch lock, install only a previously absent exact
   revision1 lease with the original Registry CAS. The current path uses the
   same owner's non-waiting verifier and `try_put_lease`; busy admission refuses
   instead of joining a wait queue. Read back a concurrent winner through that
   same Registry. An absent pruned ID cannot be recreated.
3. Validate the complete retained record, original writer interval and bounded
   effect lifetime. Obtain fresh opaque writer and effect tokens.
4. Under the current issuer/writer/effect dispatch boundary, compare all three
   full lease records and the retained writer proof, then use the original issuer
   lock, key, head and shared sequence. The final expiry is capped by the issuer,
   writer and effect lease expiries. No caller-supplied lease snapshot replaces
   this same-owner check.

The installed Notes profile does not fall through to a Device policy on a
non-matching Notes request. Uncertain Registry/issuer I/O is never converted
into permission to sign. A known missing or changed writer record returns
`PermissionDenied`; uncertain storage retains its original error path.

## Target replacement and recovery boundary

The Root-only policy replacement uses the same original full issuer-state CAS.
Exactly one Notes slot for the registered subject must exist. Its predecessor
must match the entire expected policy. Every Objective and other policy retains
its original bytes and position, and the original signer/counter continues.
An already-installed exact successor still checks the post-I/O issuer and
writer deadlines.
Duplicate Notes slots fail closed without state change.

Old binding leases cannot authorize the successor target. Revoked effect or
writer leases cannot be reset, renewed or resurrected through this module.
Signer restart must reopen the retained original state and key. Cold writer
adoption, physical checkpoint material and actual Notes side-effect recovery
remain separate mandatory steps.

## Historical verification

The original record for frozen b6a22e155 reports that it passed 56 scoped tests without retry and one real Root test using
the original protected SSD clock, Registry and canonical issuer. The regression
checks Objective2 → Notes3/4 → exact policy CAS → Objective5 → new Notes6, with
all unrelated policy bytes preserved. It covers wrong predecessor, duplicate
slot, expiry, revoked writer/effect and no lease reset. Root verified key custody
against actual UID60001 and reopening the same retained signer.

The original negative Objective composition and the first positive 55/56 error
classification failure are preserved. Scoped fix and explicit range formatting
passed after semantics; no test was repeated after that finish phase. These are
component results, with synthetic Notes identity, not full Session/Host, native
deployment, physical Prepare/Commit or crash-recovery qualification.

See [original receipts and logs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2f35755fb403f9e39cd966cfbbbf0713bf2a7126/codex-rs/hepta-agentd/acceptance/2026-10-23-dynamic-notes-admission/README.md)
and [the Root client contract](ROOT_AUTHORITY_CLIENT.md).
