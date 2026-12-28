# Memory federation wire contracts

This workspace library restores the versioned frame, credential, replay and cancellation contracts from reviewed Rust donor `16d1daa65192b152b232d3536f0a87d1fea7b11f`. Registering the library activates its builds and tests; it does not start a transport or enable memory federation in a running service.

## Verification boundary

The registered codec provides deterministic V2 schema framing. Decoding only creates an unverified frame. A receiver must call `AuthenticatedFederationFrameV1::verify` with its independently selected peer identity, current credential registry, trusted observation time and retained replay cache before using the message. Verification checks the frame lifetime, direction, active key generation, HMAC-SHA256 and replay admission. The 32-byte content digests use the current `codex-hepta-types` SHA-256 implementation.

`VerifiedFederationFrameV1` is a read-only verification result with private fields and public accessors. It records verification at the supplied observation time. Consumers retain their own authorization and peer-to-owner binding at the use boundary and recheck current credential, request and generation state before use. Cloning the result grants no effect authority and does not extend key validity after revocation. A production transport also requires mutually authenticated encryption, independent enrollment and routing, bounded I/O, and deployment qualification.

## Bounds and state ownership

The codec accepts at most 256 KiB per frame. Current stable identifiers are bounded to 128 bytes by `codex-hepta-types`; decoded IDs are also screened by the codec. Authenticated frame lifetime is at most five minutes. Replay and attempt registries have caller-selected capacities with a maximum of 16,384 entries and reject overflow while entries remain live. They are in-memory registries: their state does not survive a process restart. The host must persist the required state and provide an appropriate trusted time policy if its recovery contract requires those guarantees.

The credential registry has a caller-selected capacity of 1 to 16,384 entries, including retained generation history. Enrollment and rotation refuse when that capacity is exhausted; live or retired identities are never evicted to admit new trust. Rotation requires a strictly newer directional key generation and retains older identity metadata for generation and revocation checks. Rotation and revocation immediately zeroize the retired credential secrets, and each credential instance also zeroizes its secret on drop. Enrollment policy and durable restart recovery remain the host's responsibility. The query's requested result count must be positive; enforcing a product-specific maximum remains the consumer's responsibility.

## Qualification scope

The regression tests cover local codec round trips, payload authentication, replay rejection, directional key enrollment and rotation, revocation, retained generation history, frontier linkage, cancellation ordering and capacity refusal. The revocation case checks revocation before receiver verification. These are local library tests; distributed transport and network partition behavior require separate integration qualification.

Use the repository's `just test -p codex-hepta-memory-federation-wire --locked --no-tests fail --retries 0` command for this library. Workspace source, dependency locks and the native CI result must be qualified together before integration is marked complete.
