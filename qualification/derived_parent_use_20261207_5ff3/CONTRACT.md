# Stage 6: explicit derived ParentUse contract

Status: design frozen before implementation; no passing Stage 6 claim yet.
Base: local ec3f10d88175a49a188636ab96d7dfb1f99fed02; remotely qualified Stage 5 head 90bde3c1b1813cdca4a3c552e38f3822fc8cd68d.

## Separate authority domains

1. Historical training is an original strict Neuron journal completion, its original source grant identities and the actual Artifact acknowledgement. It remains historical data when a lease expires. It grants no future use.
2. Derived ParentUse is a new operation issued by the original source authority. It grants one declared bounded use of one exact published CellHead as a numerical parent for one exact successor work digest. It does not disclose source text, grant Recall/Replay, ModelUpdate, Evaluation, adoption, FinalUse or payment.
3. Fresh ModelUpdate continues to use the existing strict new-batch journal and its independently issued lease. A ParentUse token cannot enter that API.
4. Artifact publication and ancestry remain governed by the real current Artifact owner and its own unmodified expiry/withdrawal rules. Source ParentUse cannot revive an expired manifest or writer.

## Actual existing authority

HostMemoryRecoveryScopeV1 and host_memory_recovery_binding_v1 currently freeze only exact self Replay operations. That existing lease is not widened. AuthorityLeaseBinding has principal_id, operation_class, destination_id, scope_sha256 and payload_sha256; a distinct ParentUse operation binds those fields under the original RegistryMemoryAuthorityV1 registry owner. The Memory recovery/Current authority still independently has to be live. Root/custody identity is pinned by its existing binding digest and external Current floor.

## Origin creation

An origin preview is privately constructed only while all original source Replay checks and strict completed-use checks pass and the published candidate is admitted by its original Artifact owner. It records exact source policy/revision/consumer/purpose/expiry, Memory revision and digest, citation digest, original Memory authority binding, exact completed use, artifact bytes/binding/cell/generation/producer, publication acknowledgement identity and full signed ancestor commitment. It contains no source text. Source origin fields may later be serialized as descriptive data; decoding them never reconstructs a live permission.

The explicit source administrator issues a fresh, separately named ParentUse lease from that preview. Its verifier must be the original source registry; principal, scope, origin, consumer and successor work must all match. The old Replay lease, Memory record, original journal, original source bindings and Artifact manifest are not rewritten. First issuance is conservative: no origin bootstrap after the original source or Artifact window has closed.

## Current use

The host holds its original Memory Current mutex, verifies its external floor and actual recovery lease, then acquires BEGIN IMMEDIATE on the original source database. It compares every original policy field with the sealed origin, requires the latest policy revision to be unchanged and nonrevoked, and revalidates exact current Memory revision/content/citations and Active/Verified state. Source expiry is historical metadata in this new derived-only profile; it remains a denial in all existing Replay/Recall APIs. Only the newly issued ParentUse lease supplies current rights.

Immediately before the bounded synchronous callback, the original ParentUse verifier consumes a fresh actual current token for the exact binding. Current/lease/clock checks are repeated at nested artifact entry and after callback. Actual Artifact CURRENT, payload, manifest, full ancestor closure and all dataset withdrawals are checked by the existing owner. The callback receives an uncloneable borrowed parent; no deserialized receipt can create this entry. All entered outcomes and all separate postchecks survive later refusal; a failed postcheck is not evidence that no work happened and does not authorize a retry.

Lock order: original Memory Current mutex, original SQL writer exclusion, short registry token verification (released before callback), Artifact existing writer/read fences. No issuer mutation or await is placed inside the synchronous consumer. ParentUse issuance occurs outside Memory locks, and later use always revalidates actual current source state.

## State machine

Absent -> OriginObserved (live Replay + strict completion + actual ACK)
OriginObserved -> ParentUseIssued (explicit original authority new lease)
ParentUseIssued -> CurrentBorrow (fresh same-owner token + exact source metadata + actual Artifact gates)
CurrentBorrow -> HistoricalOutcome (callback and every postcheck retained)
ParentUseIssued -> Expired (fresh lease end)
Any current state -> Refused (source policy revoked/changed, source revision/content/state changed, original owner unavailable/revoked, floor mismatch, ancestor withdrawal, Artifact expired/ineligible, exact work/consumer mismatch)

An old Replay expiry does not transition Absent to ParentUseIssued. New issuance never claims the old grant is still live. A new purpose does not remove a revocation. Registry append is not model election.

## Initial vertical slice and explicit remaining duties

The first slice crosses a real short original Replay and Memory time window, while the independently issued ParentUse lease, original Memory recovery authority, Artifact writer and manifest remain within their original valid windows. It uses a freshly created fixture and real source/store/registry/Artifact owners. It retains the original private Published value as historical data; full-process post-expiry publication restoration is a later obligation and must not be claimed from this warm slice. New issuer/manifest renewal and recovery-owner renewal are also later explicit contracts. No unlimited or 20-hour model authorization is implied.

The test must demonstrate that the original ordinary Replay path refuses after its original expiry, whereas the new exact derived-only path can enter; wrong work/consumer/registry, expired or revoked new lease, changed/revoked original policy and ancestor withdrawal must refuse before callbacks. Negative controls are labelled independent only when executed on a lineage that has not already been invalidated by another control. Metadata-only consumer tests do not establish model usefulness or cross-user permission.

## Trust and nonclaims

The same-user host administrator, actual original registry and separately retained floors are trusted exactly as in the existing owner profile. Coordinated rollback of every store/floor is outside this trust model. Issuer custody is host-declared, not remote attestation. There is no new cross-user enrollment, privacy theorem, globally unique foundation model, independent objective utility evaluator, proof-of-useful-work or reward settlement. ParentUse explicitly cannot stand in for the separate Evaluation-purpose API requested by Chain.
