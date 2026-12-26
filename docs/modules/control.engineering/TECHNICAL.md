# control.engineering technical development guide

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0

**Module:** `control.engineering`

**Owner:** `developer-productivity`

**Deputy:** `architecture`

**Lifecycle:** `target`

**Source status:** `existing_bound`

**Bootstrap work package:** `ECP-1-ENGINEERING-CONTROL-PLANE`

This stable document is the implementation guide for `control.engineering`. Normative identity, ownership, contract, data-authority and delivery facts remain in the canonical JSON registries. This guide explains how those facts are implemented and operated. Documentation readiness is not source implementation, activation, operator acceptance, promotion or release.

## 1. Identity, mission and ownership

Coordinate work envelopes and integration decisions without runtime authority or self-merge.

The primary owner `developer-productivity` controls changes inside the declared target roots and is accountable for correctness, backward compatibility, test evidence and rollback. The deputy `architecture` independently reviews public contracts, authority checks, persistence, migrations, concurrency, resource limits and activation behavior. A work package may narrow this scope but may not widen it. Cross-owner changes require an explicit co-owner or a separate integration package.

Plane `engineering`, kind `orchestrator`, state model `stateful_projection` and architecture role `engineering_control` define placement. The module may optimize locally, but cannot claim global optimality or absorb another module's durable facts.

The concrete Python owner, SQLite v10 schema, authenticated public API, CLI,
resource limits, failure recovery and behavioral verification are documented in
[IMPLEMENTATION.md](IMPLEMENTATION.md). The candidate isolation contract is in
[SANDBOX_SECURITY.md](SANDBOX_SECURITY.md). These implementation companions replace
historical package-local maturity/closure assertion registries.

The v10 owner persists worker-capacity reservations across orchestration generations,
recomputes complete source/base/queue/owner context before accepting integration
observations, validates the exact schema object set before opening current state and
exposes startup reconciliation through the named product composition. Repository CI
also runs a bounded target-host profile on the same exact-source and deterministic
base-merge strong-sandbox lanes. These are source and execution mechanisms; they do
not convert fixture identities or measurements into independent acceptance.

## 2. Source binding and implementation status

Declared exclusive target roots:

- `tools/hepta-engineering-control`

Existing declared roots at this exact source snapshot:

- `tools/hepta-engineering-control`

Non-authoritative implementation evidence roots:

None.

Declared roots not yet present:

None.

`existing_bound` is a source-location fact. The declared roots above are materialized in the bounded V8 source candidate and are covered by the dedicated closed-world inventory, focused tests, all-target compilation, strict lint and exact-head qualification. This status does not activate `control.engineering`, create a production caller, grant runtime or effect authority, issue independent acceptance, select or promote a candidate, or authorize release. Any later source move updates `MODULES.json`, `SOURCE_BINDINGS.json` and this guide in one candidate.

### HIA migration delivery ledger

The nine `HIA-DELIVERY-*` entries in `WORK_PACKAGES.json` comprise one ownership review and eight coordinated migration deliveries. All remain planned with `sourceMutationAllowed=false` and empty `allowedWritePaths`. Exact current maintenance assignments remain in the existing `MODULES.json`, `PATH_OWNERSHIP.json` and `CARGO_BINDINGS.json`; this prose is navigation, not a second ownership registry. Existing ECP/SELF write scopes, all forty canonical modules and every persistent fact writer remain unchanged.

The bounded V8 engineering-control source and execution claims above apply only to `tools/hepta-engineering-control`. They do not qualify additional build, host, presentation, schema, transport or test-support packages. Each delivery must separately establish runtime behavior, build/generation tooling and retained external dependencies, with frozen original oracles, actual consumers, installation/recovery closure and measured supported targets before retiring an old-language duty.

| Planned delivery | Exact member roots | Current boundary |
|---|---|---|
| `HIA-DELIVERY-INSTALL-PROVENANCE` | `codex-rs/install-context`; `codex-rs/utils/build-identity` | Install-context runtime maintenance and build-identity engineering package maintenance are explicitly registered; execution qualification remains pending. |
| `HIA-DELIVERY-SCHEMA-TOOLS` | `codex-rs/app-server-protocol-noop-macros`; `codex-rs/codex-backend-openapi-models` | Maintenance is registered; language migration and execution qualification remain pending. |
| `HIA-DELIVERY-QUALIFICATION-TOOLS` | `codex-rs/app-server/tests/common`; `codex-rs/cloud-tasks-mock-client`; `codex-rs/core/tests/common`; `codex-rs/exec-server/tests/support`; `codex-rs/mcp-server/tests/common`; `codex-rs/test-binary-support`; `codex-rs/utils/cargo-bin` | Owner-specific fixtures retain their runtime/UI maintenance; the shared executable-dispatch and Cargo/Bazel locator packages have explicit engineering maintenance only. |
| `HIA-DELIVERY-HOST-UTILITIES` | `codex-rs/async-utils`; `codex-rs/file-watcher`; `codex-rs/process-hardening`; `codex-rs/uds`; `codex-rs/utils/cache`; `codex-rs/utils/path-uri`; `codex-rs/utils/pty`; `codex-rs/utils/rustls-provider`; `codex-rs/utils/sleep-inhibitor`; `codex-rs/utils/string` | Listed assignments are maintenance only. The unused readiness build member is retired as described below; it is not a completed HIA migration. |
| `HIA-DELIVERY-NETWORK-UTILITIES` | `codex-rs/http-client`; `codex-rs/websocket-client` | Maintenance is registered; language migration and execution qualification remain pending. |
| `HIA-DELIVERY-OBSERVABILITY` | `codex-rs/diagnostics`; `codex-rs/otel` | Maintenance is registered; language migration and execution qualification remain pending. |
| `HIA-DELIVERY-TEXT-PRESENTATION` | `codex-rs/ansi-escape`; `codex-rs/collaboration-mode-templates`; `codex-rs/terminal-detection`; `codex-rs/utils/elapsed`; `codex-rs/utils/fuzzy-match`; `codex-rs/utils/sandbox-summary`; `codex-rs/utils/template` | Maintenance is registered; language migration and execution qualification remain pending. |
| `HIA-DELIVERY-REPRESENTATION-UTILITIES` | `codex-rs/utils/redacted-string`; `codex-rs/utils/yaml` | Maintenance is registered; language migration and execution qualification remain pending. |

The backend model generator input, version and reproducible recipe remain open. Any unassigned host or qualification partition requires an explicit maintenance decision; a package name, dependency, source alias or HIA link role is insufficient. Shared helpers preserve each caller's content, state and effect boundary. Original test inventory, parent/child custody, deadlines and frozen oracle provenance remain mandatory. The original engineering source-closure verifier still covers its bounded V8 root and is not widened by this ledger.

### Shared build and qualification package maintenance

`CARGO_BINDINGS.json` explicitly assigns the three packages below to `control.engineering` for maintenance. This package assignment is separate from the exclusive target-root and write-envelope registries: `MODULES.json` and `PATH_OWNERSHIP.json` still declare only `tools/hepta-engineering-control` for this module. The existing install and qualification deliveries remain planned, `sourceMutationAllowed=false` and `allowedWritePaths=[]`. Future source edits require a separately bounded, reviewed envelope; this registration neither supplies one nor reuses the old bounded V8 source/execution receipt.

| Package | Actual caller and responsibility | Boundary to preserve |
|---|---|---|
| `codex-rs/utils/build-identity` | The CLI build dependency is called by `codex-rs/cli/build.rs` to validate explicit build inputs and emit `CODEX_BUILD_SOURCE_IDENTITY`. The `hepta --version` command reports that compiled value through `HEPTA_VERSION` in `cli/src/main_impl.rs`; ordinary `codex` retains its existing version behavior. | The helper validates SHA syntax and explicit clean/dirty markers; it does not read Git or independently prove checkout cleanliness. Keep unbound local builds and the separate release/package source admission. |
| `codex-rs/test-binary-support` | Core and Exec Server integration-test constructors select helper dispatch or retain a temporary home and arg0 alias guard for their test process. | Preserve setup before test threads, environment restoration, exact helper dispatch, owned temporary resources and existing target limits. Runtime maintainers review caller semantics; test support gains no production writer or execution authority. |
| `codex-rs/utils/cargo-bin` | Integration tests and shared test-support crates resolve executable/resource paths in Cargo and Bazel. The Bazel Wine runner and Exec Server foreign-OS adapter also use this locator. | Preserve declared runfile requirements, rejection of undeclared Bazel fallback, absolute executable/resource behavior and caller-owned process cleanup. Ordinary dependency declarations in protocol/test-support crates do not turn their test-only use into production qualification. |

The former `codex-utils-readiness` build member is retired. Its actual product use was the Core ghost-snapshot/tool-call gate: ancestor [`862b2122ee970fd3e124f0957f16fe9fd275fedc`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/862b2122ee970fd3e124f0957f16fe9fd275fedc) removed the final dependency, `TurnContext` field and dispatch wait. The complete repository reference scan and normalized local Cargo dependency graph establish no remaining in-repository consumer; they do not claim knowledge of external repositories. The current tool concurrency policy is unchanged.

The three library files and all nine original behavioral tests remain recoverable from [`ef048f5b995fbc68d5bae2fe737b559828be0378`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ef048f5b995fbc68d5bae2fe737b559828be0378/codex-rs/utils/readiness). NDU, Intuition and Prompt frozen original manifests, dependency locks and oracle inputs retain their original bytes. Removing an unused workspace member and its build target does not create a HIA implementation, extend the engineering write namespace, transfer persistent writer authority or satisfy product runtime qualification. Any reintroduction needs an explicit consumer and maintenance assignment.

## 3. Boundary, responsibilities and non-goals

Direct dependencies:

- `kernel.evidence`

Authoritative write domains:

- `work_assignment_projection`
- `integration_decision`

Explicitly denied capabilities:

- `runtime_capability_issuance`
- `self_merge`

The module accepts only registered, bounded, versioned inputs. It rejects unknown critical fields and treats missing authority, stale revisions, scope mismatch and digest mismatch as hard failures. It never directly writes another owner's store. Cross-owner mutation follows local transaction, durable intent, outbox, destination deduplication, acknowledgement and fenced reconciliation.

Non-goals include becoming a general state store, bypassing the Codex execution spine, interpreting model prose as authority, minting an authority consumed by the same component, or converting qualification evidence into deployment authority. A façade may sequence modules but may not own their facts.

## 4. Internal architecture and component decomposition

The bounded components are:

- `authenticated source-envelope admission`
- `resource-aware engineering orchestrator`
- `cross-generation worker-capacity reservation owner`
- `work-envelope scheduler`
- `path-lease arbiter`
- `candidate change-set generator`
- `strong sandbox execution coordinator`
- `evaluator-owned mutation-testing gate`
- `integration evidence/seal engine`
- `distributed-fence / external-audit / key-custody admission`
- `repository product caller and startup reconciler`
- `bounded target-host qualification profiler`
- `audit projection`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

### Multiscale DecisionCell integration target

Sequence the existing work packages for cell contracts, real Laya profiling, retrieval-organ adaptation, credit and structural qualification. A new cell is an instance, not an extra global plan, crate or CI lane. Keep ordinary owner-authorized documentation/source edits separate from runtime adoption and candidate self-promotion.

Sequence circuit contract, deterministic runtime adapter, real cell/organ composition, bounded feedback and policy learning through existing packages. Rename/extract only after callers and compatibility justify it. See the
[Neural Circuit execution contract](../automation.taskflow/TECHNICAL.md#41-neural-circuit-target-and-legacy-boundary).

Required targeted tests: affected-owner impact selection, no-change candidate, immutable evaluator boundary and structural migration evidence.

The shared contract and record design are in
[DecisionCell mechanics](../../learning/NEURAL_BIOMIMICRY_SPEC.md);
[organ composition](../../cns/TECHNICAL.md) defines the stable outer boundary.
This target does not change the current native implementation, source status or
product/activation evidence recorded below. No existing wire version is redefined.

### Shared-experience and isolated-Agent integration target

Coordinate independent workspace leases and base-bound artifacts/patches without allowing Agents to edit peer working trees. Prioritize useful task/experience diversity, not record volume. Implement shared experience through existing work packages and affected tests, not a parallel learning control plane.

The target [HNMF contract](../../hnmf/TECHNICAL.md) and
[migration sequence](../../hnmf/MIGRATION.md#7a-shared-experience-delivery-through-existing-owners)
retain current source, wire and capability states.

## 5. Contracts, ports and compatibility

Produced contracts:

- `DomainRead::integration_decisionV1`
- `DomainRead::work_assignment_projectionV1`

Consumed contracts:

- `DomainRead::qualification_evidenceV1`
- `ModulePort::kernel.evidence::control.engineering`
- `TopologyProposalV1`

Critical protocol schemas:

- `TopologyProposalV1`

Every producer validates output before publication and binds semantic fields into the declared digest scope. Every consumer validates version, bounds, producer identity, scope and digest before use. Compatibility is additive only where registered; unknown critical fields are rejected. Contract identifiers, meaning and authority interpretation cannot change in place.

Rust types and canonical JSON represent identical semantics. Tests cover round trips, maximum bounds, missing fields, unknown fields, invalid enums, canonical ordering and digest stability. Error mapping preserves rejected, unavailable, timed out, indeterminate, quarantined and terminally failed outcomes.

## 6. Data authority, persistence and migrations

Owned authoritative or rebuildable domains:

- `integration_decision`
- `work_assignment_projection`

Read-only data dependencies:

- `qualification_evidence`

For every owned domain, this module is the only authoritative writer. Mutations are revision- or generation-bound, idempotent for identical semantics and conflicting for a reused identity with different content. Records bind source identity, schema revision, logical sequence and lineage sufficient for correction, deletion and revocation.

Migrations are deterministic and checksum-bound. Store open verifies required schema objects and integrity constraints before reads or writes. Migration failure leaves a recoverable predecessor. Rollback across a schema boundary restores compatible state with the binary.

Projection domains rebuild from declared sources and publish complete generations atomically. Projections never become sources of truth. Retention and deletion preserve lineage and prevent resurrection through indexes, caches, artifacts or backup restore.

## 7. Runtime, concurrency and transaction model

The [current native implementation](../../../qualification/module-execution-dossiers/detail/control.engineering.md#8-current-native-implementation) identifies the actual state owner, in-memory versus persistent surfaces, and lock/transaction boundary. Use that implementation scope when composing the module; target state-machine operations are identified in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/control.engineering.md).

[Shared concurrency and transaction requirements](../README.md#shared-concurrency-and-transactions) apply at the corresponding owner boundary.

## 8. Failure semantics, recovery and rollback

Use the error/recovery path linked by the [current native implementation](../../../qualification/module-execution-dossiers/detail/control.engineering.md#8-current-native-implementation) and the module-specific fault cases in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/control.engineering.md). A source library or fixture cannot stand in for an unimplemented durable recovery or external reconciler.

[Shared failure, recovery and rollback requirements](../README.md#shared-failure-and-recovery) remain mandatory.

## 9. Security, privacy and threat controls

Owned threat entries:

- `self_review_or_self_merge`

The posture is least authority, bounded input, typed contracts, digest binding and independent evidence. Sensitive values are redacted or represented by digests at evidence boundaries. Credentials never enter general logs, learning datasets, prompt factors or cross-module receipts. Authority is operation-bound, final-payload-bound, short-lived and revocation-aware.

Negative tests cover denied capabilities, cross-owner writes, stale or revoked grants, replay with payload drift, unknown fields, oversize input, scope escape, untrusted instruction escalation and secret/provider leakage. Security review is mandatory for new effect boundaries, persistence, network, model invocation or authority semantics.

## 10. Performance, capacity and hot-path policy

The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/control.engineering.md) specifies the resource-aware algorithm and qualification ceilings. Current native enforcement belongs to `control_engineering_v2`: candidate count/file/diff bounds in `candidate.py`; <=8 host-wide POSIX sandbox concurrency (process-local fallback on non-POSIX fixtures) and <=2 infrastructure-only retries in `sandbox_control.py`; worker/CI/reviewer capacity in `orchestration.py`; cross-generation worker-capacity reservation at the atomic claim boundary in `worker_lifecycle.py`; and mutation-test cardinality in `mutation_testing.py`. `qualification_profile.py` measures store-open, planning, claim, heartbeat, recovery, SQLite-lock, WAL, audit, backup/restore, disk-full rollback and sandbox costs on one exact host profile. Measurements are observations, not universal budgets or acceptance. Multi-host capacity and failover require the separately authenticated distributed-fence boundary.

[Shared performance and capacity requirements](../README.md#shared-performance-and-capacity) define the measurement/overload obligations for a selected host.

## 11. Observability and operations

Run the control_engineering_v2 CLI and SQLite v10 owner documented in IMPLEMENTATION.md. Keep one connection per execution thread; writers serialize with BEGIN IMMEDIATE. Strong candidate isolation requires a successful Bubblewrap probe. WAL capacity, backup, external audit anchoring, retention and availability are operational responsibilities, not properties of the in-file hash chain.

Current operating and state-format references:

- [docs/modules/control.engineering/IMPLEMENTATION.md](IMPLEMENTATION.md).
- [docs/modules/control.engineering/SANDBOX_SECURITY.md](SANDBOX_SECURITY.md).
- [docs/modules/control.engineering/OPERATIONS.md](OPERATIONS.md).

[Shared observability and operations requirements](../README.md#shared-observability-and-operations) specify safe events and alert classes; concrete deployment thresholds require the selected host profile.

## 12. Verification and qualification

Current focused test sources (source references, not pass receipts):

- [tools/hepta-engineering-control/test_orchestration.py](../../../tools/hepta-engineering-control/test_orchestration.py) — signed completion/source admission and multidimensional scheduling.
- [tools/hepta-engineering-control/test_worker_lifecycle.py](../../../tools/hepta-engineering-control/test_worker_lifecycle.py) — durable claim/heartbeat/requeue/result/independent-completion lifecycle.
- [tools/hepta-engineering-control/test_product_runtime.py](../../../tools/hepta-engineering-control/test_product_runtime.py) — named product writer composition.
- [tools/hepta-engineering-control/test_candidate_changeset.py](../../../tools/hepta-engineering-control/test_candidate_changeset.py) and [test_candidate_policy.py](../../../tools/hepta-engineering-control/test_candidate_policy.py) — atomic multi-file/rename grammar and immutable oracle paths.
- [tools/hepta-engineering-control/test_sandbox_control.py](../../../tools/hepta-engineering-control/test_sandbox_control.py) and [test_mutation_testing.py](../../../tools/hepta-engineering-control/test_mutation_testing.py) — sandbox concurrency/retry and mutant-kill gates.
- [tools/hepta-engineering-control/test_external_controls.py](../../../tools/hepta-engineering-control/test_external_controls.py) — distributed fence, external audit anchor and HSM/KMS custody contracts.
- [tools/hepta-engineering-control/test_product_gate.py](../../../tools/hepta-engineering-control/test_product_gate.py) — named repository product caller.
- [tools/hepta-engineering-control/test_control_engineering_v2.py](../../../tools/hepta-engineering-control/test_control_engineering_v2.py) and the consolidated hardening/seal suites — durable store and evidence boundaries.

From `tools/hepta-engineering-control`, run `python3 -m unittest test_control_engineering_v2`. The command is a test invocation, not a stored result. Inspect the exact-candidate output for passes, failures and skips. The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/control.engineering.md) separately labels target acceptance designs.

[Shared verification and qualification requirements](../README.md#shared-verification-and-qualification) retain the source/merge, failure, compilation and independent-evidence obligations.

## 13. Implementation sequence and work packages

Applicable work packages:

- `DOC-0-CANONICAL-DOCUMENT-CONSOLIDATION`
- `DOC-1-V8-SEMANTIC-UPGRADE`
- `DOC-2-DEFAULT-BRANCH-SELECTION`
- `DOC-3A-SOURCE-BINDING-RECONCILIATION`
- `DOC-3B-MODULE-TECHNICAL-DOCUMENTS`
- `DOC-3C-MODULE-DOC-CLOSED-WORLD`
- `DOC-REGISTRY-CLOSED-WORLD`
- `ECP-1-ENGINEERING-CONTROL-PLANE`
- `SELF-1-CODE-CANDIDATE-PIPELINE`

The bootstrap package is `ECP-1-ENGINEERING-CONTROL-PLANE`. Development, activation and evidence predecessor graphs are distinct and all are enforced. Contract-first work may run in parallel only with non-overlapping write paths and frozen semantics. Each PR records its bounded contracts, domains, denied authorities, resources, rollback and stop conditions. A coordinator-issued envelope is required only at the coordination boundary that consumes it; it is not additional permission for ordinary authorized repository work.

Source implementation completes only when the declared target root exists, public surfaces match registries, tests pass and exact-head plus merge-candidate evidence is current. Later planned packages may remain without invalidating documentation closure.

## 14. Activation, compatibility and retirement

Activation composes a named product caller through registered ports and verifies authority, configuration, resource and failure behavior. Shadow and qualification callers are not production callers. Source-complete modules remain inactive until activation predecessors and evidence gates pass.

Compatibility adapters are temporary. Retirement requires all named callers migrated, no old-path use, oracle parity where required, rehearsed rollback and independent acceptance. Retirement preserves historical evidence and durable-record interpretability.

## 15. Definition of module completion

Documentation completion requires this guide, exact registry references and closed-world validation. Source completion requires code in the declared root and candidate tests. Composition requires a named caller. Qualification requires current exact-candidate evidence. Acceptance, selection, promotion and release are separate externally governed states.

For `control.engineering`, this document grants no runtime, production, model, provider, tool, network, filesystem, secret, Matrix, fleet, acceptance, promotion or release authority.

### Work-package execution envelopes

#### `DOC-0-CANONICAL-DOCUMENT-CONSOLIDATION`

- State: `source_implemented`; priority: `0`; parallel class: `serial_governance`.
- Owner/deputy: `developer-productivity` / `architecture`.
- Allowed write paths:
- `README.md`
- `docs/**`
- `scripts/hepta-docs.py`
- `.github/workflows/hepta-development-docs.yml`
- Development predecessors:
None.
- Activation predecessors:
None.
- Required deliverables:
- `single_human_development_document`
- `canonical_machine_registries`
- `legacy_inventory_zero`
- `generated_status_exact`
- `read_only_ci`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

#### `DOC-1-V8-SEMANTIC-UPGRADE`

- State: `source_implemented`; priority: `0`; parallel class: `serial_governance`.
- Owner/deputy: `developer-productivity` / `architecture`.
- Allowed write paths:
- `README.md`
- `docs/**`
- `scripts/hepta-docs.py`
- `.github/workflows/hepta-development-docs.yml`
- Development predecessors:
- `DOC-0-CANONICAL-DOCUMENT-CONSOLIDATION`
- Activation predecessors:
- `DOC-0-CANONICAL-DOCUMENT-CONSOLIDATION`
- Required deliverables:
- `v8_single_commit_on_observed_default_base`
- `forty_module_registry`
- `ndu_prompt_learning_registries`
- `legacy_removal_count_at_least_139`
- `all_authority_flags_false`
- `exact_head_docs_verifier_pass`
- `merge_candidate_docs_verifier_pass`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

#### `DOC-2-DEFAULT-BRANCH-SELECTION`

- State: `blocked_external`; priority: `0`; parallel class: `serial_governance`.
- Owner/deputy: `developer-productivity` / `architecture`.
- Allowed write paths:
None.
- Development predecessors:
- `DOC-1-V8-SEMANTIC-UPGRADE`
- `DOC-3C-MODULE-DOC-CLOSED-WORLD`
- Activation predecessors:
- `DOC-1-V8-SEMANTIC-UPGRADE`
- `DOC-3C-MODULE-DOC-CLOSED-WORLD`
- Required deliverables:
- `exact_head_docs_verifier_pass`
- `merge_candidate_docs_verifier_pass`
- `independent_review`
- `canonical_selection`
- `default_branch_contains_only_v8_document_set`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

#### `DOC-3A-SOURCE-BINDING-RECONCILIATION`

- State: `source_implemented`; priority: `0`; parallel class: `serial_governance`.
- Owner/deputy: `developer-productivity` / `architecture`.
- Allowed write paths:
- `docs/modules/MODULES.json`
- `docs/modules/SOURCE_BINDINGS.json`
- `docs/delivery/**`
- `docs/governance/DOCUMENT_SYSTEM.json`
- Development predecessors:
- `DOC-1-V8-SEMANTIC-UPGRADE`
- Activation predecessors:
- `DOC-1-V8-SEMANTIC-UPGRADE`
- Required deliverables:
- `forty_module_source_classification`
- `existing_root_reconciliation`
- `target_root_missing_state`
- `bootstrap_package_binding`
- `browser_source_conflict_reclassified`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

#### `DOC-3B-MODULE-TECHNICAL-DOCUMENTS`

- State: `source_implemented`; priority: `0`; parallel class: `serial_governance`.
- Owner/deputy: `developer-productivity` / `architecture`.
- Allowed write paths:
- `README.md`
- `docs/DEVELOPMENT.md`
- `docs/modules/**`
- Development predecessors:
- `DOC-3A-SOURCE-BINDING-RECONCILIATION`
- Activation predecessors:
- `DOC-3A-SOURCE-BINDING-RECONCILIATION`
- Required deliverables:
- `forty_stable_module_guides`
- `module_specific_contract_inventory`
- `module_specific_data_inventory`
- `module_specific_failure_and_test_model`
- `no_versioned_module_plan_files`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

#### `DOC-3C-MODULE-DOC-CLOSED-WORLD`

- State: `source_implemented`; priority: `0`; parallel class: `serial_governance`.
- Owner/deputy: `developer-productivity` / `architecture`.
- Allowed write paths:
- `docs/**`
- `scripts/hepta-docs.py`
- `scripts/hepta-module-docs.py`
- `.github/workflows/hepta-development-docs.yml`
- Development predecessors:
- `DOC-3B-MODULE-TECHNICAL-DOCUMENTS`
- Activation predecessors:
- `DOC-3B-MODULE-TECHNICAL-DOCUMENTS`
- Required deliverables:
- `module_document_index`
- `module_source_binding_index`
- `closed_world_module_validator`
- `canonical_path_closure`
- `exact_head_and_merge_candidate_validation`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

#### `DOC-REGISTRY-CLOSED-WORLD`

- State: `source_implemented`; priority: `2`; parallel class: `contract_coordinated`.
- Owner/deputy: `developer-productivity` / `architecture`.
- Allowed write paths:
- `docs/**`
- Development predecessors:
- `DOC-1-V8-SEMANTIC-UPGRADE`
- `DOC-0-CANONICAL-DOCUMENT-CONSOLIDATION`
- Activation predecessors:
- `DOC-1-V8-SEMANTIC-UPGRADE`
- `DOC-0-CANONICAL-DOCUMENT-CONSOLIDATION`
- Required deliverables:
- `exact_source_identity`
- `static_verification`
- `focused_tests`
- `clean_worktree`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

#### `ECP-1-ENGINEERING-CONTROL-PLANE`

- State: `source_implemented`; priority: `2`; parallel class: `independent_engineering_tooling`.
- Owner/deputy: `developer-productivity` / `architecture`.
- Allowed write paths:
- `tools/hepta-engineering-control/**`
- Development predecessors:
- `DOC-3C-MODULE-DOC-CLOSED-WORLD`
- `DOC-3D-ADAPTIVE-ALGORITHM-DOC-CLOSED-WORLD`
- Activation predecessors:
- `DOC-2-DEFAULT-BRANCH-SELECTION`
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

#### `SELF-1-CODE-CANDIDATE-PIPELINE`

- State: `planned`; priority: `4`; parallel class: `independent_engineering_tooling`.
- Owner/deputy: `developer-productivity` / `architecture`.
- Allowed write paths:
- `tools/hepta-engineering-control/**`
- `qa/self-iteration/**`
- Development predecessors:
- `ECP-1-ENGINEERING-CONTROL-PLANE`
- `LONG-3-UNLEARNING-NON-RESURRECTION`
- `ART-2-NEXT-SNAPSHOT-RELOAD-ROLLBACK`
- Activation predecessors:
- `ECP-1-ENGINEERING-CONTROL-PLANE`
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
- `patch_and_test_generation`
- `bounded_work_envelope`
- `independent_review_required`
- `no_self_merge`
- `rollback_plan`
- Stop conditions:
- `authority_violation`
- `base_drift`
- `claim_evidence_mismatch`
- `cross_owner_write`
- `unbounded_resource_or_retry`

<!-- BEGIN GENERATED EXACT REGISTRY PROJECTION -->
### Exact closed-world registry projection

This generated projection binds `control.engineering` to the current canonical contract, protocol, data, delivery and threat registries. The registries remain authoritative; this block is a digest-checked documentation projection.

**Produced contracts:**
- `DomainRead::integration_decisionV1`
- `DomainRead::work_assignment_projectionV1`
- `GoldenFixtureManifestV1`
- `IterationEnvelopeV1`

**Consumed contracts:**
- `CandidateEvaluationReceiptV1`
- `DomainRead::qualification_evidenceV1`
- `IndependentDecisionReceiptV1`
- `IterationCandidateV1`
- `ModulePort::kernel.evidence::control.engineering`
- `PlasticityProposalV1`
- `TopologyProposalV1`

**Typed protocols:**
- `CandidateEvaluationReceiptV1`
- `GoldenFixtureManifestV1`
- `IndependentDecisionReceiptV1`
- `IterationCandidateV1`
- `IterationEnvelopeV1`
- `PlasticityProposalV1`
- `TopologyProposalV1`

**Owned data domains:**
- `golden_fixture_manifest_v1`
- `integration_decision`
- `iteration_envelope_v1`
- `work_assignment_projection`

**Read data domains:**
- `candidate_evaluation_receipt_v1`
- `independent_decision_receipt_v1`
- `iteration_candidate_v1`
- `plasticity_proposal_v1`
- `qualification_evidence`
- `topology_proposal_v1`

**Work packages:**
- `DOC-0-CANONICAL-DOCUMENT-CONSOLIDATION`
- `DOC-1-V8-SEMANTIC-UPGRADE`
- `DOC-2-DEFAULT-BRANCH-SELECTION`
- `DOC-3A-SOURCE-BINDING-RECONCILIATION`
- `DOC-3B-MODULE-TECHNICAL-DOCUMENTS`
- `DOC-3C-MODULE-DOC-CLOSED-WORLD`
- `DOC-3D-ADAPTIVE-ALGORITHM-DOC-CLOSED-WORLD`
- `DOC-REGISTRY-CLOSED-WORLD`
- `ECP-1-ENGINEERING-CONTROL-PLANE`
- `SELF-1-CODE-CANDIDATE-PIPELINE`

**Owned threats:**
- `self_review_or_self_merge`

<!-- END GENERATED EXACT REGISTRY PROJECTION -->

## 16. V8.2 pre-coding implementation-readiness overlay

The canonical readiness overlay binds `control.engineering` to primary lane `LANE-G-ENGINEERING`. The following implementation-level specifications are mandatory alongside Sections 1–15:

- [`RDY-SRC`](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)
- [`RDY-PAR`](../../readiness/PARALLEL_DEVELOPMENT.md)
- [`RDY-SI`](../../readiness/SELF_ITERATION_EXECUTION.md)
- [`RDY-ASM`](../../readiness/EXTERNAL_SYSTEM_ASSIMILATION.md)

Owned readiness protocols:

- `AssimilationProposalV1`
- `BranchPurposeManifestV1`
- `IntegrationCheckpointV1`
- `MutationGrammarManifestV1`
- `ParallelLaneEnvelopeV1`
- `SandboxExecutionReceiptV1`

Consumed readiness protocols:

- `AssimilationQualificationReceiptV1`
- `CandidateLineageV1`
- `CanonicalSourceReceiptV1`
- `CapabilityBoundaryV1`
- `EvaluatorIndependenceReceiptV1`
- `ExternalSystemManifestV1`
- `MigrationPlanV1`
- `RollbackPointV1`
- `ServiceGraphV1`

Ordinary authorized coding identifies the Git baseline, relevant contracts, owned paths, mandatory fixtures, deterministic fallback and rollback. A runtime coordinator admitting an envelope still verifies its current `CanonicalSourceReceiptV1`, frozen contract/readiness digest, expiry and zero authority delta; manually issuing an envelope is not a separate permission gate for ordinary repository work. This overlay does not change activation, acceptance, selection, promotion or release.

### Readiness implementation work packages

The following additional work packages are source-planning envelopes introduced by the readiness overlay; they do not imply implementation or activation:

- `ASM-1-DISCOVERY-MANIFEST`
- `ASM-2-DEBIAN-BRIDGE-SANDBOX`
- `DOC-3E-PRECODING-READINESS-CLOSED-WORLD`

## 17. Source implementation receipt

The bootstrap source-location obligation for `control.engineering` is implemented by work package `ECP-1-ENGINEERING-CONTROL-PLANE` in:

- `tools/hepta-engineering-control`

The source candidate is checked by `.github/workflows/hepta-consolidated-source.yml`, including closed-world inventory, package tests, all-target compilation, strict Clippy and clean tracked state. This receipt is source implementation evidence only. It grants no runtime, production-writer, model-provider, external-effect, independent-acceptance, selection, promotion, merge or release authority.
