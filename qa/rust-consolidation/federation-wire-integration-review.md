# Federation wire integration map

Base: `70a3e2e0e2b420f356541ddfc3d54b96a0debd62`. The source inventory is
`39e80cf473ca7e84528ef4437e8b66288bf0d466`; the ordinary donor is
`a9d6327fa7f6d7a60a984bd3563ee92de5088e7f`.

## Observed state and conflicts

The inventory contains 39 unrooted entries: 38 source/test files and one rescue
capacity probe. The current crate roots only attempt, codec, credential, protocol
and replay implementations. Every Rust file in this crate matches the donor at
the audit base; only README text differs. The missing interfaces are therefore
already missing in that donor tree, rather than evidence of a successful
integration followed by lost source.

`federation-wire-integration-map.json` lists every affected path, public
declaration, test name, existing root export and required interface. Static
reachability is not a runtime or product qualification result.

| Group | Unique retained behavior | Missing seam / compatibility decision |
| --- | --- | --- |
| Recovery and indexes | Canonical bounded durable replay/attempt snapshots, clock and owner restoration checks, bounded shared maintenance | Add typed replay identity and serde dependencies; retain all semantic snapshot checks |
| Host | MAC before state staging, replay plus pending intent before work, terminal persistence before response, current inbound credential before completion | Add opaque authentication-before-replay token; keep original `verify` API as a wrapper over the same checks |
| Client | Correlated pending requests, cancellation identity, frontier chain, atomic failed-store retry and restart | Restore typed replay/immutable frame accessors and register actual duplex/recovery tests |
| Unix file store | Exclusive original inode, bounded same-directory atomic replacement, fsync, poison after indeterminate rename | Register under Unix only; exercise the original process-restart and failure-point regressions |
| Product packet/bridge/transport | Canonical existing V2 body, channel context binding, original request horizon, typed `FederationTransportV2`, no lock held over exchange | Declare the existing memory-federation dependency; execute that trait through the real bridge fixture, with separate deployment qualification |
| Replay indexes | Per-credential partitions, bounded expiry work, cloneable staged transactions and monotonic observation | Preserve `ReplayAdmissionV1` and the old constructor's full-expiry cleanup; expose bounded behavior through `with_limits` |
| Credential incoming tests | Compact generation floor and removal of retired secrets | Incompatible with existing V1 capacity/revoke contracts; use an explicitly versioned registry, never overwrite the old tests |
| Rescue probe | Architecture-capacity cleanup qualification | Retain its source; an intentional executable target and native run are needed before calling it active |

The credential conflict is concrete. Existing V1 tests require a repeated revoke
to succeed, old generations to remain as zeroed metadata, and rotation at full
entry capacity to fail without changing the current key. The incoming tests
require a strict revoke error on repetition, a separate idempotent operation,
one compact directional generation floor, and successful in-place rotation at
full key capacity. Preserving both requires an explicit version boundary.

The active replay `admit` method takes `ReplayAdmissionV1`; the donor index tests
call a seven-argument form that does not exist. Adapt only those call sites to
the retained argument type, preserving all original values and assertions.

## Delivery stages

1. Supply the compatible authentication/replay primitives; activate recovery,
   host, client and Unix file-store paths with their original regression suites.
   Preserve root credential behavior and all existing protocol/codec tests.
2. Activate the product bridge and use its implementation of the existing V2
   transport trait through correlated query/response, expiry, cancellation,
   tamper and failed-persistence paths. A fixture context key does not qualify an
   installed network transport or grant production authority.
3. Implement and test a separate compact credential version, then expose an
   explicit host/client construction path while retaining V1 compatibility.
4. Wire the rescue capacity probe only after its actual dependencies and target
   are present; report its measured result separately from protocol tests.

No hepta-memory capacity path, app-server source or HIA branch is part of this
increment. Local Rust execution is unavailable; root owns native tests, Clippy,
formatting and Cargo/Bazel lock validation. Registration alone closes no product
verification claim.

## Stage one implementation

The first source increment activates 25 of the 38 introduced source paths:
recovery, host, client, Unix file store and replay-index regressions. The literal
module graph now includes 35 Rust paths, including all ten prior active paths.
The 12 product paths, compact-credential tests and rescue probe remain explicitly
pending in this stage.

The original `AuthenticatedFederationFrameV1::verify` signature remains intact.
Its full shape, receiver, current directional credential, frame interval and MAC
checks now produce a crate-private, move-only token borrowing the original
immutable frame. Consuming that token admits exactly its original nonce and
observation into a staged replay owner. The durable host/client implementations
can consequently check authentication before staging and atomically install
replay plus attempt state only after the recovery store acknowledges its write.
No unauthenticated caller can construct the intermediate token.

`ReplayCacheV1::new` retains global capacity and full expired-entry reclamation.
`with_limits` selects explicit per-credential capacity and at most 64 indexed
expiry removals per admission. Both reject backwards observations and retain
all live nonce fences. Bounded maintenance and cloneable transaction state are
used by the existing host/client methods. The original replay identity function
is byte-identical, so sender, receiver, key, generation and nonce remain encoded
with the existing lengths, domain and digest bytes.

All existing active tests remain unchanged. The donor index test calls now use
the retained `ReplayAdmissionV1` argument; their original values and assertions
are preserved. Two added regressions check legacy full cleanup past a 64-row
backlog and partition exhaustion without eviction or loss of another
credential's capacity. Original real-process file-store recovery, MAC-before-
staging, failed-store retry, cancellation, frontier chain and current-key
completion tests are registered and ready for native execution.

The manifest and the exact existing package's Cargo.lock dependency list add
only already-present serde/serde_json dependencies. No package version changes.
Native lock regeneration and Bazel validation are still required; no local lock
generator was available. Local checks cover the 35 literal module paths,
balanced Rust delimiters, original replay function equality, JSON parsing and
diff whitespace. They do not substitute for compilation.

Required native gates:

```text
just bazel-lock-update
cd codex-rs
just test -p codex-hepta-memory-federation-wire
just fix -p codex-hepta-memory-federation-wire
just fmt
```

## Stage two implementation

The 12 original product source/test paths are now explicitly registered. Their
25 public exports preserve the donor's typed packet, channel context verifier,
host/client bridge and `FederationWireTransportV2` APIs. The only new dependency
is the existing `codex-hepta-memory-federation` crate; its manifest depends only
on types, so this introduces no dependency on hepta-memory or a cycle. Cargo.lock
records that existing package edge, with native lock validation still pending.

The transport implements the current `FederationTransportV2` interface without
changing the canonical execution engine. All original product body, atomicity,
clock-horizon, packet-corruption and contention tests remain in place. Two added
tests pass the actual client/host packet bridge through the existing
`execute_once` engine: current post-I/O authority yields deny-all evidence,
post-I/O revocation clears the items, and a changed lease epoch is rejected
after the completed exchange. The engine still performs its original preflight
and post-I/O authority checks; the wire adapter does not replace them.

These tests use explicit fixture channel keys, authority observations and stop
source. They demonstrate the production interfaces' composition, not an
installed secure channel or live authority service. Target-host/TLS deployment
qualification remains outside this source-test claim.

Local static checks now cover 48 literal Rust paths, including 37 introduced
paths and the new engine tests. All referenced memory-federation imports resolve
to current public exports; the manifests, lock package edge and audit JSON
parse. Native execution, Clippy, formatting and Bazel remain pending. Compact
credential semantics and the rescue executable remain separate unfinished
stages; neither is concealed by this module registration.

## Stage three A: explicit compact credential owner

`CompactPeerCredentialRegistryV2` now carries the donor's compact contract:
one current credential per directional key, a non-evictable revoked-generation
floor, in-place strictly increasing rotation, strict revoke and a separately
named idempotent revoke operation. Retiring the current value invokes the
existing credential's zeroizing destructor. Unknown or lower generations never
become current, and capacity failure preserves all existing trust records.

The donor incoming tests are registered under this explicit V2 owner. Only the
import alias and the current public `InvalidCapacity(usize)` error shape are
adapted; their rotation, retained-floor, secret-removal, capacity and strict-
revoke assertions remain. Existing V1 source bodies and its complete test file
are unchanged, including its idempotent revoke and full-capacity rotation
refusal. Both contracts are now independently representable.

This stage does not yet select V2 inside the wire host/client. An explicit
constructor path is the next increment; there is no automatic V1 conversion,
secret reconstruction or replacement of the caller's trust owner. Durable
enrollment and authorized restart provisioning remain host responsibilities,
as for the existing V1 registry. Native execution remains pending.

## Stage three B: select compact ownership through the real host/client

`FederationWireHostV1::open_compact_v2` and
`FederationWireClientV1::open_compact_v2` now explicitly consume the compact
registry. A closed private enum retains the selected owner; its lookup contract
returns only that owner's exact current directional credential. The original
`open` constructors and public frame `verify` signatures are unchanged. No
external authentication implementation or implicit trust-history conversion is
introduced. Frame validation, MAC input and verification, durable replay/attempt
staging, store acknowledgement, expiry and terminal-current-authority checks
continue through the same implementations.

The new duplex test fills both compact owners to directional capacity, admits
a generation-one request, rotates the inbound owner and verifies that both old
completion and old frame admission fail without changing the recovery snapshot.
It then rotates the client, rejects its obsolete selector without altering
durable intent, selects generation two and completes a new correlated request.
The old pending query is still cancellable under the current credential and its
exact cancellation acknowledgement is consumed by the client. Repeated compact
revocation remains strict. A separate test drives the original client constructor
through full-capacity rotation refusal, proves that the prior credential still
authenticates a query, and retains the original idempotent revoke behavior.

All 38 introduced source/test paths now have literal module reachability; there
are 52 literal Rust paths including original code and new tests. This is not a
compilation or deployment result. Native tests and Clippy remain pending; the
local executor has no Rust/just toolchain. The retained capacity executable is
still a separate unfinished target-wiring increment. Authorized credential
restart provisioning and the selected secure transport remain host duties.

## Stage four: restore the capacity executable to an intentional target

The retained `rollup-rescue/src/bin/memory_federation_capacity_probe.rs` is moved
with Git history to `src/bin/memory_federation_capacity_probe.rs` and explicitly
registered as the `memory_federation_capacity_probe` Cargo binary. This location
also belongs to the existing Bazel macro's `src/**/*.rs` inputs; its binary list
comes from Cargo metadata. No shared Bazel rule or dependency is changed.

The two missing `ReplayCacheV1::admit_key` calls now pass the existing
`ReplayAdmissionV1` record with identical peer/key/generation/nonce, expiry and
observation values. Constants and metrics definitions are byte-identical, as is
the entire cleanup, durable-capacity, cancellation, snapshot and restore tail.
All original capacity refusal and bounded-cleanup checks remain.

Native target compilation and actual measurement are pending. The executable
continues to label its durations as diagnostics, not release thresholds, and
requires external real-transport/two-host qualification. It produces no
credentials and confers no new deployment authority. The remaining gates are:

```text
# Repository root
just bazel-lock-update
bazel build //codex-rs/hepta-memory-federation-wire:memory_federation_capacity_probe

# codex-rs
just test -p codex-hepta-memory-federation-wire
cargo run --locked -p codex-hepta-memory-federation-wire --bin memory_federation_capacity_probe -- /tmp/federation-capacity.json
just fix -p codex-hepta-memory-federation-wire
just fmt
```

The local executor cannot run these gates because it has no Rust/just/Bazel
toolchain. Static verification confirms the declared target path, all imported
wire API exports, preserved measurement/check bodies, balanced delimiters and
valid TOML/JSON. These checks do not replace native execution.
