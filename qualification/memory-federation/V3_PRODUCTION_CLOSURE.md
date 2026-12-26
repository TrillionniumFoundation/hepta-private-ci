# memory.federation source adaptation and qualification boundary

## Status and provenance

This source adaptation retains the reviewed intent of original head
`61520fbfd2246dcf07d5d60ebef721ca41f05129`, based on
`a126987b84737dbc2ee2592442a314117bddb4a2`, while composing with the current
canonical V2 product runtime. The historical bootstrap/materialization scripts
are source evidence. They are not execution prerequisites for this adaptation.

Four claims remain separate:

1. **Source integration:** the canonical V2 runtime, bounded host profile, and
   registered authenticated-wire candidate are present in the inspected tree.
2. **Normal execution evidence:** each command has an actual terminal outcome
   bound to its tested commit, tree, features, tools, environment, and artifacts.
3. **Independent acceptance:** a reviewer and selected-host operator accept the
   relevant evidence and remaining limitations.
4. **Activation or release:** the responsible authority explicitly selects the
   product and deployment.

This document is not an execution receipt. It does not set
`productExecutionProved`, independent acceptance, activation, or release.
Historical successful records and a nonempty list of commands cannot establish
those claims for a new source tree.

## Current qualification scope

The existing repository trust rules, native impact selector, required-check
fan-in, and timeout policy remain authoritative. The historical
`memory-federation-v3-bootstrap.yml`,
`memory-federation-v3-materialize.yml`, and permissive record finalizer are not
activated. No workflow or checker is relaxed to accept this adaptation.

The preserved strict qualification intent covers **six packages**, with
`--all-targets -- -D warnings` for every one:

- `codex-hepta-memory-federation-wire`;
- `codex-hepta-memory-federation`;
- `codex-hepta-memory`;
- `codex-hepta-agentd`;
- `codex-hepta-memory-extension`;
- `codex-app-server`.

This six-package requirement supersedes the early four-package review scope.
The Agentd all-target check also covers more targets than the historical
library-only strict invocation. Passing only the first four packages does not
complete this scope.

Normal native tests cover the first five packages above, including the Memory
Extension's existing final-use integration. A separate
`codex-hepta-memory-federation --features legacy-v1` test run checks the
quarantined compatibility surface. Agentd and App Server receive the preserved
composition check. Any test helper binaries must be built from the same frozen
source, with their actual artifact paths and digests recorded.

Cargo registration and Bazel lock update/check are prerequisites. The new Bazel
library, unit-test wrapper, and manual unit-test binary must be exercised in the
applicable build/test/lint gates; a successful target query is only graph
evidence. The native selector must recognize the new member in the exact tested
Git tree. Shared workspace-manifest changes continue to select the full
workspace through the existing conservative policy.

Every receipt records source-head and merge-head identities separately. A merge
tree that is byte-for-byte equal to a tested source tree can reuse precisely
bounded evidence; it must not be described as a second executed run. Failures,
timeouts, ignored tests, prerequisite repairs, and remaining native-platform
gates remain visible.

## Runtime limits and authority boundaries

The process-owned `MemoryFederationHostProfile` is selected during Agentd
composition and passed through the existing generation fence. Request payloads
do not select or widen it. The existing owner/admitted-peer limits, discovery,
attempt and revalidation concurrency limits, and total budget remain in force.

Discovery retains the current half-budget phase and reserves the other half for
admitted reads and authority checks. Each owner-discovery and final
owner/capability revalidation operation is additionally bounded by the earlier
of its phase's common monotonic deadline and its start time plus the configured
per-owner budget. That budget is 1 ms through 5 s and cannot exceed the total
budget. Queueing never resets the common deadline.

The same computed deadline is checked before polling and after the operation
returns. Discovery checks its deadline before accepting each result, and final
revalidation rejects results after the common deadline with one typed
`TimedOut` status for each original input. A ready result cannot be accepted
merely because Tokio polls it before its timer. These are cooperative async
limits; they do not forcibly interrupt synchronous work or detached I/O.

Canonical V2 reads retain their existing common deadline, bounded attempts,
single-attempt transport execution, cancellation checks, and post-I/O authority
validation. Final revalidation still groups by exact owner/capability and
preserves input cardinality. Multiple admitted capabilities may belong to one
owner; the adapted profile does not reintroduce historical constraints that
equate owner-layout count with capability-reader count.

The Memory Extension's existing all-or-nothing final-use guard applies to the
exact prepared payload. A stale binding rejects the prepared federated proposal
instead of silently replacing already-approved bytes.

Completeness remains tied to the owner's explicit `owner_exhausted`
observation from the same scoped read. Empty output alone is not proof of
exhaustion, and an under-limit result alone is not proof of completeness.
At-limit results and incomplete owner coverage retain the existing conservative
partial semantics. Aggregation truncation remains explicit.

## Legacy and wire boundaries

The original V1 observation API remains excluded from the default federation
surface and available only under the explicit `legacy-v1` feature. Its dedicated
normal compatibility run does not activate V1 product composition.

`codex-hepta-memory-federation-wire` supplies a registered canonical schema,
directional credential lifecycle, HMAC integrity, bounded in-memory replay and
attempt state, authenticated frontier contracts, and cancellation
acknowledgements. The current product adapter does not consume this wire
candidate. See
[`WIRE_V1.md`](../../docs/modules/memory.federation/WIRE_V1.md)
for its exact construction and verification boundaries.

Cross-host activation still requires a selected mutually authenticated
transport, identity/routing/key provisioning, durable trust/replay/attempt state
and recovery where required, two actual hosts, network fault and capacity
qualification, independent review, and operator acceptance. The local normal
fixtures and corrected revocation test do not establish partition, timeout,
restart recovery, or cross-host release readiness.
