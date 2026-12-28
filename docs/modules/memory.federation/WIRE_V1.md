# memory.federation authenticated wire V1

This document records the transport-neutral candidate implemented by
`codex-rs/hepta-memory-federation-wire`. The crate is a Cargo workspace member and
has explicit Bazel library and unit-test targets. Registration provides build
coverage; it does not activate a network service. The current product adapter
remains in-process canonical V2.

This is an adapted source contract from original head
`61520fbfd2246dcf07d5d60ebef721ca41f05129`. Its original documentation and execution
claims remain historical evidence. Current execution requires a receipt bound
to the exact tested source and tree.

## 1. Registered schema and admission

The only admitted payload schema is
`hepta-memory-federation-authenticated-frame-v1`, registered through
`codex-hepta-wire` at wire version V2. Encoding is canonical, length-delimited,
versioned, and rejects unknown message tags, invalid booleans, trailing bytes,
invalid identities, empty/oversized frames, and non-canonical enum values.
The encoded-frame limit is 256 KiB and an encoded identity is limited to 1,024
bytes. Decoding yields an unverified frame. The consumer must then call `verify`
with its expected receiver, current observation time, credential registry, and
replay cache before using authenticated content.

The schema carries four message classes:

- scoped query;
- terminal response with an authenticated frontier witness;
- cancellation request;
- cancellation acknowledgement with a typed disposition.

Query, response, cancellation, and acknowledgement remain distinct message
classes. A cancellation acknowledgement is evidence that the peer observed the
request; it is not proof that an already-completed external effect was undone.

## 2. Peer identity and credential lifecycle

Authentication uses directional 256-bit peer credentials. Each credential binds
sender peer, receiver peer, key identity, strictly positive generation, effective
time, expiry, and secret key bytes. Enrollment, strict-generation rotation, and
revocation are explicit registry operations. A frame is rejected when the exact
directional credential is missing, not yet effective, expired, or revoked. Both
sealing and receiver verification require the whole frame interval to lie inside
that same credential's effective/expiry interval.

The registry has a configured capacity from 1 through 16,384 credential
generations. Retired generation identities remain present for anti-rollback
checks; rotation cannot discard them to make space. Capacity is checked before
mutation and exhaustion fails closed. Rotation and revocation immediately
zeroize retired MAC secrets, while the identity metadata remains. Enrollment,
secure key provisioning, durable storage, and recovery belong to the selected
host integration and are not supplied by this in-memory registry.

Production transport must additionally use mutually authenticated TLS, or an
independently reviewed equivalent secure channel, with the transport identity
bound to the same peer identities carried by the authenticated frame. The frame
MAC is not a substitute for endpoint routing, certificate validation, or secure
key distribution.

## 3. Frame integrity and replay resistance

`FederationNonceV1::generate` obtains a 256-bit nonce from the operating system;
production callers must use a fresh unpredictable nonce for each frame. The
explicit `from_bytes` constructor supports supplied bytes and deterministic
fixtures, so nonce entropy is not enforced merely by constructing the type.
Each sealed frame uses an HMAC-SHA-256
over the protocol domain, sender, receiver, key identity/generation, issue and
expiry times, nonce, and canonical message digest. Frame lifetime is capped at
five minutes and its entire interval must fit within the directional credential.
The resulting `VerifiedFederationFrameV1` has private fields and read-only
accessors; only successful verification constructs it. It records verification
at the supplied observation time. It does not grant continuing authority after
credential revocation, expiry, request cancellation, or generation changes.

The receiver admits a nonce exactly once under the directional credential. The
bounded replay cache removes only expired entries. When all slots contain
unexpired entries it fails closed rather than evicting an entry and reopening a
replay window. Replay storage is in-memory. Restart-surviving replay protection
requires a separately reviewed host persistence and recovery contract.

## 4. Authenticated frontier witness

A response includes owner peer, generation, monotone frontier, state digest,
parent witness digest, and observation time. The witness is covered by the frame
MAC, and a response's owner must equal its authenticated sender. A successor must
preserve owner identity, regress neither generation nor frontier, advance at
least one of those two components, preserve observation-clock monotonicity, and
bind the exact digest of its predecessor. A consumer retaining a prior witness
must call `require_successor_of`; frame verification alone does not retain or
compare the witness chain. This is stronger than the
current in-process SQLite row-count frontier and is the minimum remote rollback
witness for the candidate profile.

The selected remote store must still define how its state digest and generation
are derived from a durable committed cut. The protocol does not manufacture a
truthful store witness from an untrusted count.

## 5. Cancellation

Cancellation requests bind query identity, query digest, cancellation identity,
and typed reason. A peer replies with one of:

- `observed_before_terminal`;
- `terminal_already_observed`;
- `unknown_attempt`.

The transport-neutral attempt registry supplies bounded in-memory pending,
cancelled, and terminal states, with explicit unknown-attempt and conflicting
terminal/cancellation outcomes. It does not send network messages or persist
state. A host must authenticate and replay-check both requests and
acknowledgements, invoke the registry at the correct operation boundary, and
supply any required durable retention. A cancellation acknowledgement does not
prove an external effect was reversed or a non-cooperative operation was stopped.

## 6. Qualification boundary

Normal repository fixtures exercise canonical round-trip, field tamper, replay,
rotation, revocation before receiver verification, frontier rollback,
cancellation acknowledgement, clock/lifetime checks, and bounded-registry
exhaustion. Their actual execution and outcomes require a matching test receipt.
These are in-process fixtures, not a two-host partition or timeout harness. The
revocation fixture is named
`revocation_before_receiver_verification_rejects_a_previously_sealed_frame` to
state the operation it actually performs.

The following remain external release gates:

- two independently provisioned real hosts;
- mutually authenticated transport and certificate/key rotation;
- partition, timeout, replay, rollback, clock-skew, revoke-during-I/O, and overload
  tests over the selected network implementation;
- measured latency, capacity, backpressure, cancellation tail, recovery, and
  operator acceptance;
- canary, promotion, and release authority.

Until those gates pass, product documentation must say **authenticated wire
candidate**, not **production cross-host memory federation**.

### Recorded scoped execution

The [canonical execution dossier](../../../qualification/module-execution-dossiers/detail/memory.federation.md#9-recorded-scoped-execution)
records all 16 normal wire Bazel cases passing in one attempt at
`526e420820e41746a279c116a443fe9ebc8fd9b3`, with zero skips or retries.
Three wire targets also passed argument-comment lint. The exact tree and receipt
SHA-256 identify this in-process observation. Cross-host gates and final-composition
qualification remain open; the earlier full 288-target timeout remains failed.
