# ui.control technical development guide

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0

**Module:** `ui.control`

**Owner:** `ui-platform`

**Deputy:** `accessibility`

**Lifecycle:** `target`

**Source status:** `existing_bound`

**Bootstrap work package:** `UI-V5`

This stable document is the implementation guide for `ui.control`. Normative identity, ownership, contract, data-authority and delivery facts remain in the canonical JSON registries. This guide explains how those facts are implemented and operated. Documentation readiness is not source implementation, activation, operator acceptance, promotion or release.

## 1. Identity, mission and ownership

Present runtime state and requests without issuing authority or directly writing stores.

The primary owner `ui-platform` controls changes inside the declared target roots and is accountable for correctness, backward compatibility, test evidence and rollback. The deputy `accessibility` independently reviews public contracts, authority checks, persistence, migrations, concurrency, resource limits and activation behavior. A work package may narrow this scope but may not widen it. Cross-owner changes require an explicit co-owner or a separate integration package.

Plane `presentation`, kind `web`, state model `stateless` and architecture role `presentation` define placement. The module may optimize locally, but cannot claim global optimality or absorb another module's durable facts.

## 2. Source binding and implementation status

Declared exclusive target roots:

- `apps/hepta-control-ui`

Existing declared roots at this exact source snapshot:

- `apps/hepta-control-ui`

Non-authoritative implementation evidence roots:

None.

Declared roots not yet present:

None.

`existing_bound` is a source-location fact. The declared roots above are materialized in the bounded V8 source candidate and are covered by the dedicated closed-world inventory, focused tests, all-target compilation, strict lint and exact-head qualification. This status does not activate `ui.control`, create a production caller, grant runtime or effect authority, issue independent acceptance, select or promote a candidate, or authorize release. Any later source move updates `MODULES.json`, `SOURCE_BINDINGS.json` and this guide in one candidate.

## 3. Boundary, responsibilities and non-goals

Direct dependencies:

- `runtime.agentd`

Authoritative write domains:

None.

Explicitly denied capabilities:

- `authority_issuance`
- `direct_store_write`

The module accepts only registered, bounded, versioned inputs. It rejects unknown critical fields and treats missing authority, stale revisions, scope mismatch and digest mismatch as hard failures. It never directly writes another owner's store. Cross-owner mutation follows local transaction, durable intent, outbox, destination deduplication, acknowledgement and fenced reconciliation.

Non-goals include becoming a general state store, bypassing the Codex execution spine, interpreting model prose as authority, minting an authority consumed by the same component, or converting qualification evidence into deployment authority. A façade may sequence modules but may not own their facts.

## 4. Internal architecture and component decomposition

Prioritize one live read-only task through authenticated Agentd ingress and
original terminal observations. Shared Rust/web/native presentation may reuse
view state and resources, but fixture messages, preview rendering and draft
intents do not establish a live connection. Expose unavailable owner state
explicitly and qualify cancel/restart behavior before enabling mutations.

The bounded components are:

- `generated protocol client`
- `state projection`
- `interaction controller`
- `accessibility and error recovery`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

## 5. Contracts, ports and compatibility

Produced contracts:

None.

Consumed contracts:

- `DomainRead::runtime_health_observationV1`
- `ModulePort::runtime.agentd::ui.control`

Critical protocol schemas:

None.

Every producer validates output before publication and binds semantic fields into the declared digest scope. Every consumer validates version, bounds, producer identity, scope and digest before use. Compatibility is additive only where registered; unknown critical fields are rejected. Contract identifiers, meaning and authority interpretation cannot change in place.

Rust types and canonical JSON represent identical semantics. Tests cover round trips, maximum bounds, missing fields, unknown fields, invalid enums, canonical ordering and digest stability. Error mapping preserves rejected, unavailable, timed out, indeterminate, quarantined and terminally failed outcomes.

## 6. Data authority, persistence and migrations

Owned authoritative or rebuildable domains:

None.

Read-only data dependencies:

- `runtime_health_observation`

For every owned domain, this module is the only authoritative writer. Mutations are revision- or generation-bound, idempotent for identical semantics and conflicting for a reused identity with different content. Records bind source identity, schema revision, logical sequence and lineage sufficient for correction, deletion and revocation.

Migrations are deterministic and checksum-bound. Store open verifies required schema objects and integrity constraints before reads or writes. Migration failure leaves a recoverable predecessor. Rollback across a schema boundary restores compatible state with the binary.

Projection domains rebuild from declared sources and publish complete generations atomically. Projections never become sources of truth. Retention and deletion preserve lineage and prevent resurrection through indexes, caches, artifacts or backup restore.

## 7. Runtime, concurrency and transaction model

The [current native implementation](../../../qualification/module-execution-dossiers/detail/ui.control.md#8-current-native-implementation) identifies the actual state owner, in-memory versus persistent surfaces, and lock/transaction boundary. Use that implementation scope when composing the module; target state-machine operations are identified in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/ui.control.md).

[Shared concurrency and transaction requirements](../README.md#shared-concurrency-and-transactions) apply at the corresponding owner boundary.

## 8. Failure semantics, recovery and rollback

Use the error/recovery path linked by the [current native implementation](../../../qualification/module-execution-dossiers/detail/ui.control.md#8-current-native-implementation) and the module-specific fault cases in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/ui.control.md). A source library or fixture cannot stand in for an unimplemented durable recovery or external reconciler.

[Shared failure, recovery and rollback requirements](../README.md#shared-failure-and-recovery) remain mandatory.

## 9. Security, privacy and threat controls

Owned threat entries:

None.

The posture is least authority, bounded input, typed contracts, digest binding and independent evidence. Sensitive values are redacted or represented by digests at evidence boundaries. Credentials never enter general logs, learning datasets, prompt factors or cross-module receipts. Authority is operation-bound, final-payload-bound, short-lived and revocation-aware.

Negative tests cover denied capabilities, cross-owner writes, stale or revoked grants, replay with payload drift, unknown fields, oversize input, scope escape, untrusted instruction escalation and secret/provider leakage. Security review is mandatory for new effect boundaries, persistence, network, model invocation or authority semantics.

## 10. Performance, capacity and hot-path policy

The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/ui.control.md) specifies this module's algorithm, pilot ceilings and capacity fixtures. Those target ceilings are not measurements and must not be reported as enforcement of an unimplemented API. Current native limits belong to [apps/hepta-control-ui/src/control.js](../../../apps/hepta-control-ui/src/control.js) and the linked implementation components.

[Shared performance and capacity requirements](../README.md#shared-performance-and-capacity) define the measurement/overload obligations for a selected host.

## 11. Observability and operations

The presentation/client boundary includes the retained JavaScript contracts,
the authenticated Rust/web application and the Robrix-derived Rust/Makepad
renderer. It does not issue authority. Connect an authenticated versioned owner,
preserve request IDs over reconnect and visibly distinguish stale, pending and
indeterminate states. Browser packaging, real owner integration and accessibility
acceptance must match the selected host deployment.

Current operating and state-format references:

- [apps/hepta-control-ui/README.md](../../../apps/hepta-control-ui/README.md).
- [docs/modules/ui.control/IMPLEMENTATION_MAP.json](IMPLEMENTATION_MAP.json).

[Shared observability and operations requirements](../README.md#shared-observability-and-operations) specify safe events and alert classes; concrete deployment thresholds require the selected host profile.

## 12. Verification and qualification

Current focused test sources (source references, not pass receipts):

- [apps/hepta-control-ui/test/control.test.js](../../../apps/hepta-control-ui/test/control.test.js); named case: `runtime projection exposes only registered safe fields`.
- [apps/hepta-control-ui/test/runtime-client.test.js](../../../apps/hepta-control-ui/test/runtime-client.test.js); named case: `submits and reconciles a generation-bound stop request`.

From the repository root, run `node --test apps/hepta-control-ui/test/control.test.js apps/hepta-control-ui/test/runtime-client.test.js`. The command is a test invocation, not a stored result. Inspect the exact-candidate output for passes, failures and skips. The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/ui.control.md) separately labels target acceptance designs.

[Shared verification and qualification requirements](../README.md#shared-verification-and-qualification) retain the source/merge, failure, compilation and independent-evidence obligations.

## 13. Implementation sequence and work packages

Applicable work packages:

- `UI-V5`

The bootstrap package is `UI-V5`. Development, activation and evidence predecessor graphs are distinct and all are enforced. Contract-first work may run in parallel only with non-overlapping write paths and frozen semantics. Each PR records its bounded contracts, domains, denied authorities, resources, rollback and stop conditions. A coordinator-issued envelope is required only at the coordination boundary that consumes it; it is not additional permission for ordinary authorized repository work.

Source implementation completes only when the declared target root exists, public surfaces match registries, tests pass and exact-head plus merge-candidate evidence is current. Later planned packages may remain without invalidating documentation closure.

## 14. Activation, compatibility and retirement

Activation composes a named product caller through registered ports and verifies authority, configuration, resource and failure behavior. Shadow and qualification callers are not production callers. Source-complete modules remain inactive until activation predecessors and evidence gates pass.

Compatibility adapters are temporary. Retirement requires all named callers migrated, no old-path use, oracle parity where required, rehearsed rollback and independent acceptance. Retirement preserves historical evidence and durable-record interpretability.

## 15. Definition of module completion

Documentation completion requires this guide, exact registry references and closed-world validation. Source completion requires code in the declared root and candidate tests. Composition requires a named caller. Qualification requires current exact-candidate evidence. Acceptance, selection, promotion and release are separate externally governed states.

For `ui.control`, this document grants no runtime, production, model, provider, tool, network, filesystem, secret, Matrix, fleet, acceptance, promotion or release authority.

### Work-package execution envelopes

#### `UI-V5`

- State: `source_implemented_execution_pending`; priority: `2`; parallel class: `independent_source_preparation`.
- Owner/deputy: `ui-platform` / `accessibility`.
- Allowed write paths:
- `apps/hepta-control-ui/**`
- `apps/hepta-native/**`
- Development predecessors:
- `DOC-1-V8-SEMANTIC-UPGRADE`
- Activation predecessors:
- `P0.8B-READINESS`
- Required deliverables:
- `exact_source_identity`
- `source_inventory`
- `static_verification`
- `focused_tests`
- `package_tests`
- `all_target_check`
- `strict_lint`
- `clean_worktree`
- `exact_head_execution`
- `merge_candidate_execution`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

## 16. V8.2 pre-coding implementation-readiness overlay

The canonical readiness overlay binds `ui.control` to primary lane `LANE-B-RUNTIME`. The following implementation-level specifications are mandatory alongside Sections 1–15:

- [`RDY-SRC`](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)
- [`RDY-PAR`](../../readiness/PARALLEL_DEVELOPMENT.md)
- [`RDY-EMB`](../../readiness/EMBODIED_RUNTIME_EXECUTION.md)

Owned readiness protocols:

- None.

Consumed readiness protocols:

- None.

Ordinary authorized coding identifies the Git baseline, relevant contracts, owned paths, mandatory fixtures, deterministic fallback and rollback. A runtime coordinator admitting an envelope still verifies its current `CanonicalSourceReceiptV1`, frozen contract/readiness digest, expiry and zero authority delta; manually issuing an envelope is not a separate permission gate for ordinary repository work. This overlay does not change activation, acceptance, selection, promotion or release.

## 17. Source implementation receipt

The bootstrap source-location obligation for `ui.control` is implemented by work package `UI-V5` in:

- `apps/hepta-control-ui`

The source candidate is checked by `.github/workflows/hepta-consolidated-source.yml`, including closed-world inventory, package tests, all-target compilation, strict Clippy and clean tracked state. This receipt is source implementation evidence only. It grants no runtime, production-writer, model-provider, external-effect, independent-acceptance, selection, promotion, merge or release authority.

## 18. Reviewed Robrix source restoration boundary

The original UI source commit
`85c03628f108290a02ae1ee48a6b5711352cbc38` is a source-retention input. Its
212 changed paths and original parent edge are reviewed separately from any
new qualification run. The current compatibility core, authenticated-session
ticket, shared chat transport, DOM application and canonical registry identities
remain authoritative for their existing routes.

The additional `rust/robrix-ui` renderer uses a separate `robrix_chat`
presentation namespace. Optional gateway asset serving and owner-status reads
do not implement the DOM application's authenticated session or mutation APIs,
nor provide a production owner, signer or FinalUse proof. The existing
no-bundle read-only root response is retained for current release consumers.

Old workflow triggers and old browser/SDK results are not current qualification.
Dependency resolution on current pins, generated-source closure, explicit CI
selection, compilation and current source/merge acceptance remain pending.
The source-reading and native path/blob proofs do not change the module's
activation, authority, promotion or release status.

## 19. Additive Rust presentation and gateway composition

The standalone `apps/hepta-control-ui/rust` workspace retains all three members:
`core`, `web` and `robrix-ui`. The current core/web controller, authenticated
transport, recovery, tests and dependency versions remain in place. The
JavaScript module-port adapter still accepts only injected `readRuntime` and
`submitProposal` methods; it is not a physical-effect executor or an attached
production owner.

The Robrix renderer and exact SDK packaging are described in
[MAIN_INTEGRATION.md](../../../apps/hepta-control-ui/MAIN_INTEGRATION.md).
Stable host tooling uses Rust 1.99.0. WASM packaging independently retains the
pinned `nightly-2026-10-02` compiler, reviewed SDK transformations, lock and
resource hashes. `PORT_SOURCE.json` records a historical source import and does
not identify the current baseline or qualify this composition.

From `apps/hepta-control-ui`, `npm test` runs all existing JavaScript contract
tests. `npm run test:rust` uses the repository `just test` entry with the explicit
UI manifest and configuration, the current 60-second case budget and zero
retries. `npm run build` creates the source-bound WASM artifact;
`npm run test:tooling` and `npm run test:python` check the associated tools.
The old dedicated UI workflow remains archived. Any explicitly selected new
source/merge execution and actual browser suite must retain the original network,
font, input, cancellation, screenshot and artifact identity checks. These commands and source references are not pass receipts.

Gateway integration preserves the legacy no-bundle HTML shell when compatible
runtime state exists. An explicitly selected verified bundle takes precedence;
missing or invalid selected artifacts fail closed. With a valid bundle and
missing legacy state, the runtime endpoints return their actual unavailable
response instead of creating SQL databases, keys or an owner.

The separate `hepta.owner-lease-observation.v1` endpoint returns token-free
generation/disposition observations and fixed sanitized failures. A weak async
adapter must be supplied by an already-owning layer. A timed-out inspection
retains its single-flight permit until the underlying scan finishes; the response
deadline does not cancel SQL or prove owner shutdown. Host/Origin checks form a
loopback browser boundary and do not authenticate a user.

The Console reads only on explicit refresh and clears observations across
navigation, background and epoch changes. Unsigned generations remain lossless
through raw HTTP bytes and Rust serde. Local drafts, fixture transcripts and
NotAttached observations never establish live chat or current authority.
Production principal/signing/Agentd dispatch, actual attached-owner composition,
physical IME/accessibility and installed/native product qualification remain
distinct work. The default unattached bundle keeps send and mutation controls disabled. An
optional host-installed Objective port can forward only its already-authorized,
exactly bound original request; it does not grant authority in the renderer.

The qualified shared-chat public types retain their identity, and the existing
`robrix_chat` namespace remains an alias for the same renderer model. Owned
browser and desktop staging preserve both shared source inputs and their
relative paths. `npm run test:robrix:rust` remains available for the original
graphics-free package selection; the all-target entry is additive. None of these
source changes or historical section 18 observations is a new pass receipt.

## 18. Source16d consolidation and current routes

The Current workspace, authenticated session, web compatibility path and installed Objective owner remain intact. The incoming native composition borrows the caller's existing workspace; it neither creates a replacement draft owner nor grants send authority.

| Actual native boundary | Preserved behavior |
|---|---|
| `NativeChatComposition` in `apps/hepta-control-ui/rust/robrix-ui/src/native_presentation/mod.rs` | A stable borrowed workspace, bounded observations and explicit host callbacks. Default send/interrupt/Notes operations refuse when the original host is unavailable. |
| `original_chat_controls_enabled` and `poll_original_chat` | Original chat callbacks are selected only when the room has no installed Current Objective owner. Installing an Objective preserves its own send owner. |
| `OwnedComposition::exit` | The close flag is set first; the existing Objective owner is closed and the original composition's exit callback is invoked once. |
| Native resource manifests and workflow | The source inventory and actual resource/license checks remain distinct from rendering or execution qualification. The restored Source workflow is distinct from an older retired branch-only workflow. |

Original IME, accessibility, draft/history, approval and cleanup contracts are retained with their original tests. Historical toolchain or branch names in the full incoming guide below identify that parent; the actual workflow and lock files control current execution. UI availability, observed runtime health and local drafts do not confer effect authority.

### Retained incoming parent guide

The following fenced text is the complete guide from Source commit
`16d1daa65192b152b232d3536f0a87d1fea7b11f`, at `docs/modules/ui.control/TECHNICAL.md`.
Its original UTF-8 bytes have SHA-256 `eecdcdbd9d226886953650634e95c50813951739c19959e47bb2bcc489704273`. The fence marks an
unaltered historical parent, including its original status, branch names and
commands; the current route decisions above govern the consolidated code.

~~~~~markdown
# ui.control technical development guide

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0

**Module:** `ui.control`

**Owner:** `ui-platform`

**Deputy:** `accessibility`

**Lifecycle:** `target`

**Source status:** `existing_bound`

**Bootstrap work package:** `UI-V5`

This stable document is the implementation guide for `ui.control`. Normative identity, ownership, contract, data-authority and delivery facts remain in the canonical JSON registries. This guide explains how those facts are implemented and operated. Documentation readiness is not source implementation, activation, operator acceptance, promotion or release.

## 1. Identity, mission and ownership

Present runtime state and requests without issuing authority or directly writing stores.

The primary owner `ui-platform` controls changes inside the declared target roots and is accountable for correctness, backward compatibility, test evidence and rollback. The deputy `accessibility` independently reviews public contracts, authority checks, persistence, migrations, concurrency, resource limits and activation behavior. A work package may narrow this scope but may not widen it. Cross-owner changes require an explicit co-owner or a separate integration package.

Plane `presentation`, kind `web`, state model `stateless` and architecture role `presentation` define placement. The module may optimize locally, but cannot claim global optimality or absorb another module's durable facts.

## 2. Source binding and implementation status

Declared exclusive target roots:

- `apps/hepta-control-ui`

Existing declared roots at this exact source snapshot:

- `apps/hepta-control-ui`

Non-authoritative implementation evidence roots:

None.

Declared roots not yet present:

None.

`existing_bound` is a source-location fact: the declared roots above are present.
The dedicated closed-world inventory, focused tests, all-target compilation and
strict lint remain verification entrypoints. Their presence does not establish
that a selected tree passed them. Each result must identify the exact commit and
tree, feature selection, lockfile, command and execution receipt. This status
does not activate `ui.control`, create a production caller, grant runtime or
effect authority, issue independent acceptance, select or promote a candidate,
or authorize release. Any later source move updates `MODULES.json`,
`SOURCE_BINDINGS.json` and this guide in one candidate.

## 3. Boundary, responsibilities and non-goals

Direct dependencies:

- `runtime.agentd`

Authoritative write domains:

None.

Explicitly denied capabilities:

- `authority_issuance`
- `direct_store_write`

The module accepts only registered, bounded, versioned inputs. It rejects unknown critical fields and treats missing authority, stale revisions, scope mismatch and digest mismatch as hard failures. It never directly writes another owner's store. Cross-owner mutation follows local transaction, durable intent, outbox, destination deduplication, acknowledgement and fenced reconciliation.

Non-goals include becoming a general state store, bypassing the Codex execution spine, interpreting model prose as authority, minting an authority consumed by the same component, or converting qualification evidence into deployment authority. A façade may sequence modules but may not own their facts.

## 4. Internal architecture and component decomposition

The bounded components are:

- `generated protocol client`
- `state projection`
- `interaction controller`
- `accessibility and error recovery`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

## 5. Contracts, ports and compatibility

Produced contracts:

None.

Consumed contracts:

- `DomainRead::runtime_health_observationV1`
- `ModulePort::runtime.agentd::ui.control`

Critical protocol schemas:

None.

Every producer validates output before publication and binds semantic fields into the declared digest scope. Every consumer validates version, bounds, producer identity, scope and digest before use. Compatibility is additive only where registered; unknown critical fields are rejected. Contract identifiers, meaning and authority interpretation cannot change in place.

Rust types and canonical JSON represent identical semantics. Tests cover round trips, maximum bounds, missing fields, unknown fields, invalid enums, canonical ordering and digest stability. Error mapping preserves rejected, unavailable, timed out, indeterminate, quarantined and terminally failed outcomes.

## 6. Data authority, persistence and migrations

Owned authoritative or rebuildable domains:

None.

Read-only data dependencies:

- `runtime_health_observation`

For every owned domain, this module is the only authoritative writer. Mutations are revision- or generation-bound, idempotent for identical semantics and conflicting for a reused identity with different content. Records bind source identity, schema revision, logical sequence and lineage sufficient for correction, deletion and revocation.

Migrations are deterministic and checksum-bound. Store open verifies required schema objects and integrity constraints before reads or writes. Migration failure leaves a recoverable predecessor. Rollback across a schema boundary restores compatible state with the binary.

Projection domains rebuild from declared sources and publish complete generations atomically. Projections never become sources of truth. Retention and deletion preserve lineage and prevent resurrection through indexes, caches, artifacts or backup restore.

## 7. Runtime, concurrency and transaction model

The [current native implementation](../../../qualification/module-execution-dossiers/detail/ui.control.md#8-current-native-implementation) identifies the actual state owner, in-memory versus persistent surfaces, and lock/transaction boundary. Use that implementation scope when composing the module; target state-machine operations are identified in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/ui.control.md).

[Shared concurrency and transaction requirements](../README.md#shared-concurrency-and-transactions) apply at the corresponding owner boundary.

## 8. Failure semantics, recovery and rollback

Use the error/recovery path linked by the [current native implementation](../../../qualification/module-execution-dossiers/detail/ui.control.md#8-current-native-implementation) and the module-specific fault cases in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/ui.control.md). A source library or fixture cannot stand in for an unimplemented durable recovery or external reconciler.

[Shared failure, recovery and rollback requirements](../README.md#shared-failure-and-recovery) remain mandatory.

## 9. Security, privacy and threat controls

Owned threat entries:

None.

The posture is least authority, bounded input, typed contracts, digest binding and independent evidence. Sensitive values are redacted or represented by digests at evidence boundaries. Credentials never enter general logs, learning datasets, prompt factors or cross-module receipts. Authority is operation-bound, final-payload-bound, short-lived and revocation-aware.

Negative tests cover denied capabilities, cross-owner writes, stale or revoked grants, replay with payload drift, unknown fields, oversize input, scope escape, untrusted instruction escalation and secret/provider leakage. Security review is mandatory for new effect boundaries, persistence, network, model invocation or authority semantics.

## 10. Performance, capacity and hot-path policy

The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/ui.control.md)
specifies this module's algorithm, pilot ceilings and capacity fixtures. Those
target ceilings are not measurements and must not be reported as enforcement of
an unimplemented API.

Current product limits are owned by the Rust implementation:
[ChatWorkspace](../../../apps/hepta-control-ui/rust/core/src/chat.rs) bounds local
draft state, and the [native composition](../../../apps/hepta-control-ui/rust/robrix-ui/src/native_presentation/mod.rs)
bounds the presentation port. The [original Root/Agentd text contract](../../../codex-rs/hepta-agentd/NATIVE_TEXT_SESSION.md)
describes the separate signed-input, recovery and history bounds. The retained
[control.js](../../../apps/hepta-control-ui/src/control.js) limits apply to the
legacy JavaScript compatibility oracle.

[Shared performance and capacity requirements](../README.md#shared-performance-and-capacity) define the measurement/overload obligations for a selected host.

## 11. Observability and operations

The product presentation and bounded client state are Rust/Makepad. Generated
JavaScript loads the verified WASM artifact and transports platform input and
resources. The retained JavaScript protocol fixtures are compatibility test
oracles, with no authority or product entry. Connect an authenticated versioned
owner through its registered port; preserve request identities and visibly
distinguish stale, pending and indeterminate states. Browser packaging, real owner
integration and accessibility acceptance must match the selected host deployment.

Current operating and state-format references:

- [apps/hepta-control-ui/README.md](../../../apps/hepta-control-ui/README.md).
- [Original native composition](../../../apps/hepta-control-ui/rust/robrix-ui/NATIVE_COMPOSITION.md): caller-owned workspace, default-unavailable chat ports, original editor and IME routing.
- [Original Root/Agentd text session](../../../codex-rs/hepta-agentd/NATIVE_TEXT_SESSION.md): existing authenticated session, trusted startup and same-thread recovery. The standalone preview does not provide these deployment inputs.
- [docs/modules/ui.control/IMPLEMENTATION_MAP.json](IMPLEMENTATION_MAP.json).

[Shared observability and operations requirements](../README.md#shared-observability-and-operations) specify safe events and alert classes; concrete deployment thresholds require the selected host profile.

## 12. Verification and qualification

Retained JavaScript compatibility oracle tests (source references, not product
execution receipts):

- [apps/hepta-control-ui/test/control.test.js](../../../apps/hepta-control-ui/test/control.test.js); named case: `runtime projection exposes only registered safe fields`.
- [apps/hepta-control-ui/test/runtime-client.test.js](../../../apps/hepta-control-ui/test/runtime-client.test.js); named case: `submits and reconciles a generation-bound stop request`.

From the repository root, run `node --test apps/hepta-control-ui/test/control.test.js apps/hepta-control-ui/test/runtime-client.test.js`. The command is a test invocation, not a stored result. Inspect the exact-candidate output for passes, failures and skips. The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/ui.control.md) separately labels target acceptance designs.

The current Rust product source map, build entrypoints and real browser checks
are listed in [MAIN_INTEGRATION.md](../../../apps/hepta-control-ui/MAIN_INTEGRATION.md).
The dedicated `.github/workflows/ui-product-foundation.yml` rebuilds the exact PR
source and its separately identified merge with the current base. It runs the
shared Rust tests and actual Makepad renderer, then the real gateway and browser
status/cancellation checks. Font transport diagnostics cannot replace Rust
adoption, natural glyph use or screenshot verification. The legacy JavaScript
operation mappings do not establish an attached product owner.

[Shared verification and qualification requirements](../README.md#shared-verification-and-qualification) retain the source/merge, failure, compilation and independent-evidence obligations.

## 13. Implementation sequence and work packages

Applicable work packages:

- `UI-V5`

The bootstrap package is `UI-V5`. Development, activation and evidence predecessor graphs are distinct and all are enforced. Contract-first work may run in parallel only with non-overlapping write paths and frozen semantics. Each PR records its bounded contracts, domains, denied authorities, resources, rollback and stop conditions. A coordinator-issued envelope is required only at the coordination boundary that consumes it; it is not additional permission for ordinary authorized repository work.

Source implementation completes only when the declared target root exists, public surfaces match registries, tests pass and exact-head plus merge-candidate evidence is current. Later planned packages may remain without invalidating documentation closure.

## 14. Activation, compatibility and retirement

Activation composes a named product caller through registered ports and verifies authority, configuration, resource and failure behavior. Shadow and qualification callers are not production callers. Source-complete modules remain inactive until activation predecessors and evidence gates pass.

Compatibility adapters are temporary. Retirement requires all named callers migrated, no old-path use, oracle parity where required, rehearsed rollback and independent acceptance. Retirement preserves historical evidence and durable-record interpretability.

## 15. Definition of module completion

Documentation completion requires this guide, exact registry references and closed-world validation. Source completion requires code in the declared root and candidate tests. Composition requires a named caller. Qualification requires current exact-candidate evidence. Acceptance, selection, promotion and release are separate externally governed states.

For `ui.control`, this document grants no runtime, production, model, provider, tool, network, filesystem, secret, Matrix, fleet, acceptance, promotion or release authority.

### Work-package execution envelopes

#### `UI-V5`

- State: `source_implemented_execution_pending`; priority: `2`; parallel class: `independent_source_preparation`.
- Owner/deputy: `ui-platform` / `accessibility`.
- Allowed write paths:
- `apps/hepta-control-ui/**`
- `apps/hepta-native/**`
- Development predecessors:
- `DOC-1-V8-SEMANTIC-UPGRADE`
- Activation predecessors:
- `P0.8B-READINESS`
- Required deliverables:
- `exact_source_identity`
- `source_inventory`
- `static_verification`
- `focused_tests`
- `package_tests`
- `all_target_check`
- `strict_lint`
- `clean_worktree`
- `exact_head_execution`
- `merge_candidate_execution`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

## 16. V8.2 pre-coding implementation-readiness overlay

The canonical readiness overlay binds `ui.control` to primary lane `LANE-B-RUNTIME`. The following implementation-level specifications are mandatory alongside Sections 1–15:

- [`RDY-SRC`](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)
- [`RDY-PAR`](../../readiness/PARALLEL_DEVELOPMENT.md)
- [`RDY-EMB`](../../readiness/EMBODIED_RUNTIME_EXECUTION.md)

Owned readiness protocols:

- None.

Consumed readiness protocols:

- None.

Ordinary authorized coding identifies the Git baseline, relevant contracts, owned paths, mandatory fixtures, deterministic fallback and rollback. A runtime coordinator admitting an envelope still verifies its current `CanonicalSourceReceiptV1`, frozen contract/readiness digest, expiry and zero authority delta; manually issuing an envelope is not a separate permission gate for ordinary repository work. This overlay does not change activation, acceptance, selection, promotion or release.

## 17. Source implementation receipt

The bootstrap source-location obligation for `ui.control` is implemented by work package `UI-V5` in:

- `apps/hepta-control-ui`

The source candidate is checked by `.github/workflows/hepta-consolidated-source.yml`, including closed-world inventory, package tests, all-target compilation, strict Clippy and clean tracked state. This receipt is source implementation evidence only. It grants no runtime, production-writer, model-provider, external-effect, independent-acceptance, selection, promotion, merge or release authority.

## Selective Rust product foundation (2026-10-05)

The owning standalone workspace is now `apps/hepta-control-ui/rust`, with
explicit Rust1.95.0 UI tooling. The gateway follows the canonical backend
`rust-toolchain.toml` pin, now Rust1.96.0 for Rama0.3 compatibility (Rust1.95.0 at
the 2026-10-19 main import base); the
historical port record describes its older backend pin. The shared
Makepad renderer, typed bounded core, exact lock, SDK transformations, resource
provenance and actual-host regressions are selectively imported; see the module
README, `MAIN_INTEGRATION.md` and historical `PORT_SOURCE.json` for source
identities and the selected dependency boundary. The internal Rust DOM
compatibility member remains only to preserve the locked workspace graph.

The additive product-entry candidate replaces gateway `GET /` with the verified
Rust bundle. See the module README's completion ledger and developer commands.
The old schema-v5 read adapter is preserved; no verified production initializer
for that legacy layout is present. A bundle-enabled degraded entry can report
actual NotAttached and legacy 503 without manufacturing databases or credentials.

The modern owner-status endpoint is a separate versioned, token-free observation:
generation/disposition only, with fixed sanitized failures. It does not reuse
legacy schema5 labels for CognitiveStore model schema1. Its weak async adapter
must be composed by an already-owning higher layer; no new Agentd dependency,
store reopen or authority acquisition is added to the gateway. A response deadline
does not cancel a still-running owner scan, and an active read may temporarily
retain the owner until completion. Single-flight admission bounds that work.

The Rust Console performs bounded reads only on explicit refresh and clears them
on navigation/background/epoch changes. Numeric generations stay lossless through
raw HTTP bytes and Rust serde. Host/Origin validation is a loopback browser boundary,
not user authentication. The user sees a point-in-time observation, never writable
or current-authority status. Chat principal/signing/Agentd dispatch, actual attached
owner composition, native-host closure and installed-package qualification remain
separate work. Send and Console mutation controls stay disabled. New gateway/status
source needs its own execution and pixels; no foundation or historical receipt is
rewritten or transferred as its proof.

## Native external-workspace composition

The original Makepad App can borrow an external caller's single `ChatWorkspace`
through `NativeChatComposition`. The host retains its transport, authentication,
signer, event generation fences and recovery; no runtime or owner is constructed
by the renderer. Native Send and Stop use original widget actions and room-bound
capability checks after the sole IME router. Default composition methods refuse
both operations. The original editor restores its SDK selection and undo history
when a complete edit is rejected, and discards checkpoints on room/epoch changes.
See `apps/hepta-control-ui/rust/robrix-ui/NATIVE_COMPOSITION.md` for resource,
lifecycle and acceptance requirements. Native pixels, physical input and AT-SPI
results require execution against the selected source; API presence is not an
installed-product acceptance claim.
~~~~~
