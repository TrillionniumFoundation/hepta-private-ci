# Memory federation wire contracts

This workspace library restores the versioned frame, credential, replay and cancellation contracts from reviewed Rust donor `16d1daa65192b152b232d3536f0a87d1fea7b11f`. Registering the library activates its builds and tests; it does not start a transport or enable memory federation in a running service.

## Verification boundary

The registered codec provides deterministic V2 schema framing. Decoding only creates an unverified frame. A receiver must call `AuthenticatedFederationFrameV1::verify` with its independently selected peer identity, current credential registry, trusted observation time and retained replay cache before using the message. Verification checks the frame lifetime, direction, active key generation, HMAC-SHA256 and replay admission. The 32-byte content digests use the current `codex-hepta-types` SHA-256 implementation.

`VerifiedFederationFrameV1` is a public observation record. Its fields are not a sealed authority capability. Consumers must keep their own authorization and peer-to-owner binding at the use boundary; copying or constructing a record does not grant an effect, prove a frontier's source data, or preserve key validity after revocation. A production transport still needs mutually authenticated encryption, independent enrollment and routing, bounded I/O, and deployment qualification.

## Bounds and state ownership

The codec accepts at most 256 KiB per frame. Current stable identifiers are bounded to 128 bytes by `codex-hepta-types`; decoded IDs are also screened by the codec. Authenticated frame lifetime is at most five minutes. Replay and attempt registries have caller-selected capacities with a maximum of 16,384 entries and reject overflow while entries remain live. They are in-memory registries: their state does not survive a process restart. The host must persist the required state and provide an appropriate trusted time policy if its recovery contract requires those guarantees.

Credential enrollment and generation history have no total-capacity bound in this API. Old credentials remain retained for generation and revocation checks until the registry is dropped, and each credential instance zeroizes its own secret on drop. Hosts must bound enrollment and lifecycle externally. The query's requested result count must be positive; enforcing a product-specific maximum remains the consumer's responsibility.

## Qualification scope

The original ten tests exercise local codec round trips, payload authentication, replay rejection, key rotation and revocation, frontier linkage, cancellation ordering and capacity refusal. The misleading partition-test title and a constant `None` assertion were removed: the retained case tests revocation before receiver verification. These tests do not run a network, two separate hosts or a real network partition.

Use the repository's `just test -p codex-hepta-memory-federation-wire --locked --no-tests fail --retries 0` command for this library. Workspace source, dependency locks and the native CI result must be qualified together before integration is marked complete.
