# Memory federation wire contracts

This crate supplies transport-neutral, authenticated memory federation messages,
canonical registered encoding, peer credentials, bounded replay protection, and
durable host and client admission. Its V2 product bridge implements the existing
memory federation transport contract. A product supplies peer routing, secure
credential storage, and a mutually authenticated secure channel.

## Authentication and admission

The registered codec uses a fixed schema and format version. Frame verification
checks shape, receiver, current directional credential, and HMAC before replay
admission. Verified frames have private fields and immutable accessors; decoded
frames and raw replay identities do not carry verified authority.

Host and client admission authenticate immutable frame bytes before allocating
staged recovery state. They persist the staged replay, attempt, cancellation, and
frontier changes before publishing an admitted operation or response. Failed
persistence cannot expose the staged state as committed.

The host uses separate admission and completion steps. An admitted query binds
the request, peer, credential generation, and response expiry ceiling. Completion
checks its current time and cancellation state. A cancellation acknowledgement is
authenticated and bound to its request and schema.

## Recovery and capacity

`DurableFederationStateV1` persists replay and attempt state through the
`FederationRecoveryStoreV1` contract. The in-memory implementation supports
process-local use. On Unix, `FileFederationRecoveryStoreV1` provides locked,
atomic file replacement with integrity and permission checks. A failure with an
indeterminate commit outcome poisons that store handle; recovery requires closing
it and opening a fresh handle against the durable file.

The client persists an outer snapshot containing pending requests, cancellations,
and peer frontiers together with its inner durable state. Reopening validates
their consistency before accepting a response.

Credential history is bounded at 4,096 keys in total and 64 keys per directional
peer pair. Replay storage admits at most 16,384 live records and 1,024 records per
credential. Attempt storage is bounded at 16,384 records. Admission performs
bounded expiration cleanup without evicting live replay or attempt records.

## V2 product transport

The product packet binds the canonical V2 query or response body, authenticated
frame, and preconfigured transport context. The adapter checks deadlines before
exchange, after receive, and after persistence. It releases the client mutex
before transport I/O. An exchange with no known terminal outcome remains
explicitly indeterminate, so callers can use the durable cancellation and recovery
interfaces to reconcile it.

`FederationWireTransportV2` is a pluggable adapter; applications provide its
exchange implementation and clock. The crate does not start a network service.

## Validation and local capacity probe

Run the workspace test recipe from `codex-rs`:

```sh
just test --locked --offline -p codex-hepta-memory-federation-wire --retries 0
```

The suite includes ordinary host/client round trips, durable reopen and real
process restart coverage, cancellation, frontier consistency, persistence
atomicity, codec bounds, credential limits, and the V2 transport adapter.

`memory_federation_capacity_probe` measures local replay and recovery operations
for 16 peers and 16,384 records. Its output describes the host on which it ran;
it is not a network throughput measurement or a production service objective.
