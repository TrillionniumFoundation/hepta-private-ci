# runtime.supervisor technical development guide

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0

**Module:** `runtime.supervisor`

**Owner:** `runtime-control`

**Deputy:** `fleet-runtime`

**Lifecycle:** `existing`

**Source status:** `existing_bound`

**Bootstrap work package:** `P0.7A-RUNTIME-BOOTSTRAP`

This stable document is the implementation guide for `runtime.supervisor`. Normative identity, ownership, contract, data-authority and delivery facts remain in the canonical JSON registries. This guide explains how those facts are implemented and operated. Documentation readiness is not source implementation, activation, operator acceptance, promotion or release.

## 1. Identity, mission and ownership

Own process and agent lifecycle state while remaining unable to invoke models, tools or secrets.

The primary owner `runtime-control` controls changes inside the declared target roots and is accountable for correctness, backward compatibility, test evidence and rollback. The deputy `fleet-runtime` independently reviews public contracts, authority checks, persistence, migrations, concurrency, resource limits and activation behavior. A work package may narrow this scope but may not widen it. Cross-owner changes require an explicit co-owner or a separate integration package.

Plane `control`, kind `daemon`, state model `stateful` and architecture role `execution_plant` define placement. The module may optimize locally, but cannot claim global optimality or absorb another module's durable facts.

## 2. Source binding and implementation status

Declared exclusive target roots:

- `codex-rs/hepta-supervisor`

Existing declared roots at this exact source snapshot:

- `codex-rs/hepta-supervisor`

Non-authoritative implementation evidence roots:

- `codex-rs/hepta-supervisor`

Declared roots not yet present:

None.

`existing_bound` is a source-location fact: the declared roots exist. The source and test references below identify what can be inspected and invoked; only exact-candidate execution receipts establish that the checks passed. This status does not establish runtime composition, operator acceptance, selection, promotion or release. Any source move updates `MODULES.json`, `SOURCE_BINDINGS.json` and this guide together.

### Native source and scope

The registered primary source is [codex-rs/hepta-supervisor/src/supervisor.rs](../../../codex-rs/hepta-supervisor/src/supervisor.rs); observed identifiers include `Supervisor`, `start`, `drain`, `stop`, `kill`, `restart`. This is a source navigation binding, not proof that every target operation or production consumer exists. Read the [current native implementation](../../../qualification/module-execution-dossiers/detail/runtime.supervisor.md#8-current-native-implementation) alongside the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/runtime.supervisor.md) for the implemented subset and remaining product work.

## 3. Boundary, responsibilities and non-goals

Direct dependencies:

- `kernel.authority`
- `kernel.operations`

Native implementation coupling additionally uses `runtime.fleet` for the immutable release catalog and lifecycle/release-state CAS, `runtime.agentd`'s local control protocol for exact readiness/drain acknowledgement, and the H7 signed-artifact types from the memory qualification boundary. These are implementation dependencies, not transferred data authority: the supervisor remains the release-selection/lifecycle owner and does not become a memory, model, tool, or secret owner.

Authoritative write domains:

- `fleet_registry`
- `agent_lifecycle`
- `runtime_instance_projection`
- `release_selection`

Explicitly denied capabilities:

- `model_call`
- `tool_execution`
- `secret_read`

The module accepts only registered, bounded, versioned inputs. It rejects unknown critical fields and treats missing authority, stale revisions, scope mismatch and digest mismatch as hard failures. It never directly writes another owner's store. Cross-owner mutation follows local transaction, durable intent, outbox, destination deduplication, acknowledgement and fenced reconciliation.

Non-goals include becoming a general state store, bypassing the Codex execution spine, interpreting model prose as authority, minting an authority consumed by the same component, or converting qualification evidence into deployment authority. A façade may sequence modules but may not own their facts.

## 4. Internal architecture and component decomposition

The bounded components are:

- `bootstrap and configuration loader`
- `supervision loop`
- `durable state projection`
- `readiness and shutdown controller`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

### Multiscale DecisionCell integration target

Apply existing lifecycle and writer-handoff mechanisms to model/organ replacement. A stopped future does not transfer checkpoint ownership. Publish the affected coherent bundle only after required drain/migration checks; unrelated organs need not restart. Retired identities retain fences and old receipts remain interpretable.

Retire circuits only after admission stops and children/effects are classified. Preserve recorded choices and operation identity across policy changes, state migration and fresh-generation rollback. See the
[Neural Circuit execution contract](../automation.taskflow/TECHNICAL.md#41-neural-circuit-target-and-legacy-boundary).

Required targeted tests: crash at every handoff, old-writer rejection, compatible state transform, revoked rollback and shared-base retirement.

The shared contract and record design are in
[DecisionCell mechanics](../../learning/NEURAL_BIOMIMICRY_SPEC.md);
[organ composition](../../cns/TECHNICAL.md) defines the stable outer boundary.
This target does not change the current native implementation, source status or
product/activation evidence recorded below. No existing wire version is redefined.

## 5. Contracts, ports and compatibility

Produced contracts:

- `DomainRead::agent_lifecycleV1`
- `DomainRead::fleet_registryV1`
- `DomainRead::release_selectionV1`
- `DomainRead::runtime_instance_projectionV1`
- `ModulePort::runtime.supervisor::runtime.agentd`
- `ModulePort::runtime.supervisor::runtime.fleet`

Consumed contracts:

- `DomainRead::authority_leaseV1`
- `DomainRead::capability_revocationV1`
- `DomainRead::cross_owner_outboxV1`
- `DomainRead::operation_ledgerV1`
- `ModulePort::kernel.authority::runtime.supervisor`
- `ModulePort::kernel.operations::runtime.supervisor`
- `OutboxReceiptV1`
- `ReconciliationReceiptV1`

Critical protocol schemas:

None.

Every producer validates output before publication and binds semantic fields into the declared digest scope. Every consumer validates version, bounds, producer identity, scope and digest before use. Compatibility is additive only where registered; unknown critical fields are rejected. Contract identifiers, meaning and authority interpretation cannot change in place.

Rust types and canonical JSON represent identical semantics. Tests cover round trips, maximum bounds, missing fields, unknown fields, invalid enums, canonical ordering and digest stability. Error mapping preserves rejected, unavailable, timed out, indeterminate, quarantined and terminally failed outcomes.

## 6. Data authority, persistence and migrations

Owned authoritative or rebuildable domains:

- `agent_lifecycle`
- `fleet_registry`
- `release_selection`
- `runtime_instance_projection`

Read-only data dependencies:

- `authority_lease`
- `capability_revocation`
- `cross_owner_outbox`
- `operation_ledger`

For every owned domain, this module is the only authoritative writer. Mutations are revision- or generation-bound, idempotent for identical semantics and conflicting for a reused identity with different content. Records bind source identity, schema revision, logical sequence and lineage sufficient for correction, deletion and revocation.

Migrations are deterministic and checksum-bound. Store open verifies required schema objects and integrity constraints before reads or writes. Migration failure leaves a recoverable predecessor. Rollback across a schema boundary restores compatible state with the binary.

Projection domains rebuild from declared sources and publish complete generations atomically. Projections never become sources of truth. Retention and deletion preserve lineage and prevent resurrection through indexes, caches, artifacts or backup restore.

## 7. Runtime, concurrency and transaction model

The current supervisor serializes one Agent mutation at the owner lock, generation-fences every managed process, and persists crash-relevant state below the Agent run root: the exact process lease, bounded automatic-restart budget, unified release transaction and, for externally authorized transitions, a signed intent.

The release transaction is the durable execution journal for both local and signed transitions. Before drain it records source/target release identities, immutable manifest and agentd/matrixd program digests, the exact per-Agent allow/revoke admission-frontier digest, a deterministic compatibility-binding digest over the source/target pair, expected Fleet release-state generation, lifecycle generation, rollback predecessor and optional production grant/authority epoch. Phase is fsynced before each process boundary. A production daemon configured with the external grant/H7 verifier rejects unsigned Upgrade/Rollback RPCs.

Agent drain uses an exact Agentd `Drain` RPC acknowledgement. Agentd closes new App Server admission first and waits for RPC handlers that already crossed the admission gate, so a late `thread/queue/reconcile` handler cannot publish new durable work after drain has been declared terminal. It then requires the running assistant-turn count to reach zero and checks the durable Automation/TaskFlow owner for unclassified `leased`, `claimed`, `admitted` or `running` work. Durable `uncertain`/`indeterminate` effects remain classified unknown for restart reconciliation and are never relabelled as success or failure merely to drain. A supervisord crash after durable Draining replays the idempotent typed request. If the optional automation store is unavailable, graceful drain fails closed and the supervisor may only advance through its bounded timeout/stop escalation.

[Shared concurrency and transaction requirements](../README.md#shared-concurrency-and-transactions) apply at the corresponding owner boundary.

## 8. Failure semantics, recovery and rollback

Use the error/recovery path linked by the [current native implementation](../../../qualification/module-execution-dossiers/detail/runtime.supervisor.md#8-current-native-implementation) and the module-specific fault cases in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/runtime.supervisor.md). A source library or fixture cannot stand in for an unimplemented durable recovery or external reconciler.

Unexpected Agent exits use a durable bounded restart window with exponential backoff and a fixed attempt ceiling. A process whose lease publication fails remains tracked and hard-kill quarantined until exit is observed; a failed first cleanup signal cannot discard the only process handle.

Rollback and automatic rollback are fresh admissions. Immediately before process start the supervisor re-resolves the release through Fleet, so revoked or no-longer-allowed releases fail closed, then compares current manifest/program digests and the complete allow/revoke admission frontier against the durable transaction. A changed policy frontier is not silently accepted because the predecessor was valid earlier.

Ambiguous signed transitions become `recovery_required`. Supervisord remains reachable for read-only transaction/status queries and the signed recovery ceremony, but reports not-ready and rejects ordinary mutation of that Agent except emergency kill. Recovery may become `committed` or `rolled_back` only when an independently signed decision binds the grant, intent digest, transaction digest, observed immutable release bytes, current lifecycle generation and current daemon authority epoch; the current Fleet admission frontier is revalidated once more before terminalization.

[Shared failure, recovery and rollback requirements](../README.md#shared-failure-and-recovery) remain mandatory.

## 9. Security, privacy and threat controls

Owned threat entries:

- `stale_generation_callback`

The posture is least authority, bounded input, typed contracts, digest binding and independent evidence. Sensitive values are redacted or represented by digests at evidence boundaries. Credentials never enter general logs, learning datasets, prompt factors or cross-module receipts. Authority is operation-bound, final-payload-bound, short-lived and revocation-aware.

Negative tests cover denied capabilities, cross-owner writes, stale or revoked grants, replay with payload drift, unknown fields, oversize input, scope escape, untrusted instruction escalation and secret/provider leakage. Security review is mandatory for new effect boundaries, persistence, network, model invocation or authority semantics.

## 10. Performance, capacity and hot-path policy

The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/runtime.supervisor.md) specifies this module's algorithm, pilot ceilings and capacity fixtures. Those target ceilings are not measurements and must not be reported as enforcement of an unimplemented API. Current native limits belong to [codex-rs/hepta-supervisor/src/supervisor.rs](../../../codex-rs/hepta-supervisor/src/supervisor.rs) and the linked implementation components.

Owner-record reads retain the global Fleet validation boundary. Fleet may reuse only pure manifest decoding for an exact match of freshly read source bytes; current filesystem permissions, canonical workspace bindings, lifecycle/release state and peer isolation are still validated. The 256-instance fault-wave and global-lock test remains in [supervisor_hol_qualification.rs](../../../codex-rs/hepta-supervisor/tests/supervisor_hol_qualification.rs) with its existing instance count, assertions and deadline. Candidate execution receipts, rather than this navigation note, establish its measured result.

[Shared performance and capacity requirements](../README.md#shared-performance-and-capacity) define the measurement/overload obligations for a selected host.

## 11. Observability and operations

Build hepta-supervisord from codex-hepta-supervisor; its native CLI requires --fleet-root with an absolute path. Grant and H7 verifier options are complete trust tuples, not request-supplied switches. The signer binaries require the production-authority build feature; lifecycle startup alone never enrolls effect authority.

Supplying the complete external grant/H7 verifier tuple selects the production release-authority posture: ordinary owner-local `Upgrade` and `Rollback` compatibility RPCs are rejected and release changes must use signed variants. Fleet owns the immutable release catalog plus per-Agent allow/revoke markers. The supervisor snapshots their bounded aggregate admission frontier into every registered source/target transaction and rejects any frontier drift at final start/rollback/recovery use. The deterministic compatibility-binding digest proves the exact source/target pair and policy cut used by this transaction; it is not by itself an independent semantic-compatibility approval. External selection/compatibility policy, signer rotation and deployment remain separately governed evidence.

The named `hepta-supervisor-production-caller` binary and
`execute_production_caller` adapter are available only with the explicit
`production-authority` feature. They forward an independently issued signed
request to the existing daemon boundary without selecting a release or issuing
a grant. The Unix qualification CLI can additionally publish classified lock
snapshots through `--qualification-lock-metrics`; its normal entrypoint and
the daemon's single serialization mutex remain unchanged. These source
adapters do not establish deployed caller/writer composition or acceptance.
See [the current adapter and measurement boundary](RECOVERY_AND_QUALIFICATION.md#9-current-repository-adapters-and-lock-observations).

Current operating and state-format references:

- [codex-rs/hepta-supervisor/src/main.rs](../../../codex-rs/hepta-supervisor/src/main.rs).
- [codex-rs/hepta-supervisor/EXTERNAL_AUTHORITY_SIGNER.md](../../../codex-rs/hepta-supervisor/EXTERNAL_AUTHORITY_SIGNER.md).
- [docs/readiness/LANE_B_NATIVE_HOST.md](../../readiness/LANE_B_NATIVE_HOST.md).

[Shared observability and operations requirements](../README.md#shared-observability-and-operations) specify safe events and alert classes; concrete deployment thresholds require the selected host profile.

## 12. Verification and qualification

Current focused test sources (source references, not pass receipts):

- [codex-rs/hepta-supervisor/src/supervisor_tests.rs](../../../codex-rs/hepta-supervisor/src/supervisor_tests.rs) — lifecycle fencing, typed drain, bounded restart/recovery, release-transaction crash cuts, upgrade/rollback, revocation and signed recovery.
- [codex-rs/hepta-supervisor/src/unix_tests.rs](../../../codex-rs/hepta-supervisor/src/unix_tests.rs) — exact process identity, readiness gates and generation-fenced Agentd drain acknowledgement.
- [codex-rs/hepta-supervisor/src/release_transaction.rs](../../../codex-rs/hepta-supervisor/src/release_transaction.rs) — durable transition integrity, phase recovery, admission-frontier and compatibility-binding digest checks.
- [codex-rs/hepta-supervisor/src/signed_authority.rs](../../../codex-rs/hepta-supervisor/src/signed_authority.rs) — production grant and independently signed recovery-decision contracts.
- [codex-rs/hepta-supervisor/src/daemon_platform_tests.rs](../../../codex-rs/hepta-supervisor/src/daemon_platform_tests.rs); named case: `unsupported_host_rejects_daemon_before_accessing_fleet_state`.
- [codex-rs/hepta-supervisor/src/signed_intent_publish_tests.rs](../../../codex-rs/hepta-supervisor/src/signed_intent_publish_tests.rs); named case: `cross_directory_publish_rejects_without_changing_either_file`.
- [codex-rs/hepta-agentd/src/runtime_tests.rs](../../../codex-rs/hepta-agentd/src/runtime_tests.rs) — App Server readiness/drain semantics and admission closure.

The feature-specific normal tests are
`just test -p codex-hepta-supervisor --features qualification,production-authority --lib --test authority_distribution --test production_caller --test qualification_256 --retries 0`.
The named caller binary must be built from the same source and feature set.
Lane B preserves the default library gate and adds this feature-specific
coverage. This command does not execute the historical target-host plan driver.

In `codex-rs`, run `just test -p codex-hepta-supervisor` and `just test -p codex-hepta-agentd`. Commands are invocations, not stored pass receipts. Exact-head and deterministic synthetic-merge workflows remain authoritative for the candidate.

[Shared verification and qualification requirements](../README.md#shared-verification-and-qualification) retain the source/merge, failure, compilation and independent-evidence obligations.

## 13. Implementation sequence and work packages

Applicable work packages:

- `P0.7A-RUNTIME-BOOTSTRAP`
- `P0.8B-READINESS`
- `P0.8C-RESOURCE-BUDGETS`

The bootstrap package is `P0.7A-RUNTIME-BOOTSTRAP`. Development, activation and evidence predecessor graphs are distinct and all are enforced. Contract-first work may run in parallel only with non-overlapping write paths and frozen semantics. Each PR records its bounded contracts, domains, denied authorities, resources, rollback and stop conditions. A coordinator-issued envelope is required only at the coordination boundary that consumes it; it is not additional permission for ordinary authorized repository work.

Source implementation completes only when the declared target root exists, public surfaces match registries, tests pass and exact-head plus merge-candidate evidence is current. Later planned packages may remain without invalidating documentation closure.

## 14. Activation, compatibility and retirement

Activation composes a named product caller through registered ports and verifies authority, configuration, resource and failure behavior. Shadow and qualification callers are not production callers. Source-complete modules remain inactive until activation predecessors and evidence gates pass.

Compatibility adapters are temporary. Retirement requires all named callers migrated, no old-path use, oracle parity where required, rehearsed rollback and independent acceptance. Retirement preserves historical evidence and durable-record interpretability.

## 15. Definition of module completion

Documentation completion requires this guide, exact registry references and closed-world validation. Source completion requires code in the declared root and candidate tests. Composition requires a named caller. Qualification requires current exact-candidate evidence. Acceptance, selection, promotion and release are separate externally governed states.

For `runtime.supervisor`, this document grants no runtime, production, model, provider, tool, network, filesystem, secret, Matrix, fleet, acceptance, promotion or release authority.

### Work-package execution envelopes

#### `P0.7A-RUNTIME-BOOTSTRAP`

- State: `source_implemented_execution_pending`; priority: `1`; parallel class: `independent_source_preparation`.
- Owner/deputy: `runtime-control` / `fleet-runtime`.
- Allowed write paths:
- `codex-rs/hepta-supervisor/**`
- Development predecessors:
- `DOC-1-V8-SEMANTIC-UPGRADE`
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

#### `P0.8B-READINESS`

- State: `source_implemented_execution_pending`; priority: `1`; parallel class: `contract_coordinated`.
- Owner/deputy: `runtime-control` / `fleet-runtime`.
- Allowed write paths:
- `codex-rs/hepta-supervisor/**`
- `codex-rs/hepta-agentd/**`
- Development predecessors:
- `P0.8A-AST-RATCHET`
- `P0.7A-RUNTIME-BOOTSTRAP`
- Activation predecessors:
- `P0.8A-AST-RATCHET`
- `P0.7A-RUNTIME-BOOTSTRAP`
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

#### `P0.8C-RESOURCE-BUDGETS`

- State: `source_implemented_execution_pending`; priority: `1`; parallel class: `contract_coordinated`.
- Owner/deputy: `runtime-control` / `fleet-runtime`.
- Allowed write paths:
- `codex-rs/hepta-supervisor/**`
- `qa/performance/**`
- Development predecessors:
- `P0.8B-READINESS`
- `P0.7A-RUNTIME-BOOTSTRAP`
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

The canonical readiness overlay binds `runtime.supervisor` to primary lane `LANE-B-RUNTIME`. The following implementation-level specifications are mandatory alongside Sections 1–15:

- [`RDY-SRC`](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)
- [`RDY-PAR`](../../readiness/PARALLEL_DEVELOPMENT.md)
- [`RDY-EMB`](../../readiness/EMBODIED_RUNTIME_EXECUTION.md)
- [`RDY-ASM`](../../readiness/EXTERNAL_SYSTEM_ASSIMILATION.md)

Owned readiness protocols:

- None.

Consumed readiness protocols:

- `ActuatorReconciliationReceiptV1`
- `AssimilationProposalV1`
- `AssimilationQualificationReceiptV1`
- `BranchPurposeManifestV1`
- `CanonicalSourceReceiptV1`
- `EmergencyStopReceiptV1`
- `ExternalSystemManifestV1`
- `IntegrationCheckpointV1`
- `RealTimeLoopProfileV1`
- `RollbackPointV1`
- `SensorCalibrationManifestV1`
- `ServiceGraphV1`

Ordinary authorized coding identifies the Git baseline, relevant contracts, owned paths, mandatory fixtures, deterministic fallback and rollback. A runtime coordinator admitting an envelope still verifies its current `CanonicalSourceReceiptV1`, frozen contract/readiness digest, expiry and zero authority delta; manually issuing an envelope is not a separate permission gate for ordinary repository work. This overlay does not change activation, acceptance, selection, promotion or release.

### Readiness implementation work packages

The following additional work packages are source-planning envelopes introduced by the readiness overlay; they do not imply implementation or activation:

- `ASM-1-DISCOVERY-MANIFEST`
- `ASM-2-DEBIAN-BRIDGE-SANDBOX`
- `EMB-2-REFLEX-MOTOR-ACTUATION`

## 17. Source implementation receipt

This receipt records repository source bindings for the current documentation candidate. It is navigation evidence only; it does not claim product composition, deployment, or external effect authority.

| Operation | Native symbol | Source path | Tests |
|---|---|---|---|
| `start_instance` | `pub fn start(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs` |
| `observe_health` | `pub fn tick(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs`, `unix_tests.rs` |
| `drain` | `pub fn drain(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs`, `unix_tests.rs` |
| `stop_instance` | `pub fn stop(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs` |
| `kill_instance` | `pub fn kill(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs` |
| `restart_instance` | `pub fn restart(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs` |
| `load_next` | `pub fn upgrade(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs`, `release_transaction.rs`, `signed_authority.rs` |
| `rollback_release` | `pub fn rollback(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs` |
| `signed_upgrade` | `pub fn apply_production_grant(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/signed_authority.rs`, `release_transaction.rs` |
| `signed_rollback` | `pub fn apply_production_grant(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/signed_authority.rs`, `release_transaction.rs` |
| `reconcile_signed_intent` | `pub fn resolve_production_recovery(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/signed_authority.rs`, `release_transaction.rs` |
| `forward_signed_request` | `pub async fn execute_production_caller(` | `codex-rs/hepta-supervisor/src/production_caller.rs` | `codex-rs/hepta-supervisor/tests/production_caller.rs` |
| `observe_daemon_lock_latency` | `pub async fn run_supervisord_qualification(` | `codex-rs/hepta-supervisor/src/daemon.rs` | `codex-rs/hepta-supervisor/tests/qualification_256.rs`, `src/lock_metrics.rs` |
| `read_bounded_roster` | `pub async fn roster(` | `codex-rs/hepta-supervisor/src/daemon_client.rs` | `src/daemon_client_roster.rs`, `src/daemon_roster.rs`, `src/daemon_roster_codec.rs` |

- `sourceBase` in the implementation map is historical provenance. The exact source-head or deterministic merge candidate is derived from Git by Lane B verification and is never hard-coded into a self-referential candidate file. The final repository-controlled implementation observation is separately pinned in `IMPLEMENTATION_MAP.json.observedAtHead`; verification accepts it only while every declared `observedSourcePaths` path is unchanged at the candidate head.
- The daemon product never executes unsigned `Upgrade` or `Rollback`; those wire variants are compatibility rejection surfaces. Ordinary `Supervisor::upgrade/rollback` remain library-level qualification/fault-injection APIs.
- Consumer callsites and durable owner stores remain an explicit follow-up when not listed above.
- Production implementation, runtime composition, independent acceptance, activation, and release remain false until their separate evidence gates pass.

The bounded roster transport and narrow read-only empty-owner admissions are
specified in [sections 10 and 11 of the recovery runbook](RECOVERY_AND_QUALIFICATION.md#10-bounded-roster-transport).
Their normal fixtures do not replace target-host deployment evidence.

## 18. Source16d consolidation and current routes

The Current complete Fleet validation, bounded roster observation, cache decoding and existing production-authority callers remain intact. Two incoming mechanisms are registered through the actual Supervisor crate rather than being inferred from a same-named test.

| Actual path | Preserved mechanism |
|---|---|
| `codex-rs/hepta-supervisor/src/precreated.rs` and its public lib exports | Precreated-process startup retains its real descriptor transfer, process ownership and original deadline. A startup observation does not mint Agentd identity or new authority. |
| `writer_handoff.rs` and `writer_handoff_lock.rs` | The handoff file lock is acquired before use, retains acquiring-process ownership and preserves the original fork-child close-only behavior. |
| Fleet roster and point status | Separate observations can sample different health. Current stable-identity checks retain the fixed identity fields, require complete equality when health is unchanged and require a changed digest when health changes. |

The incoming guide's R6 records and dated qualification claims remain historical evidence for their stated source. They are not results for the final consolidation commit. Current validation and actual native/platform qualification requirements remain separate from this source navigation.

### Retained incoming parent guide

The following fenced text is the complete guide from Source commit
`16d1daa65192b152b232d3536f0a87d1fea7b11f`, at `docs/modules/runtime.supervisor/TECHNICAL.md`.
Its original UTF-8 bytes have SHA-256 `9612a4dc6c5b11cd172b3c28b175a73ca45c204ce830d33e2e4066c1046fa04b`. The fence marks an
unaltered historical parent, including its original status, branch names and
commands; the current route decisions above govern the consolidated code.

~~~~~markdown
# runtime.supervisor technical development guide

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0

**Module:** `runtime.supervisor`

**Owner:** `runtime-control`

**Deputy:** `fleet-runtime`

**Lifecycle:** `existing`

**Source status:** `existing_bound`

**Bootstrap work package:** `P0.7A-RUNTIME-BOOTSTRAP`

This stable document is the implementation guide for `runtime.supervisor`. Normative identity, ownership, contract, data-authority and delivery facts remain in the canonical JSON registries. This guide explains how those facts are implemented and operated. Documentation readiness is not source implementation, activation, operator acceptance, promotion or release.

## 1. Identity, mission and ownership

Own process and agent lifecycle state while remaining unable to invoke models, tools or secrets.

The primary owner `runtime-control` controls changes inside the declared target roots and is accountable for correctness, backward compatibility, test evidence and rollback. The deputy `fleet-runtime` independently reviews public contracts, authority checks, persistence, migrations, concurrency, resource limits and activation behavior. A work package may narrow this scope but may not widen it. Cross-owner changes require an explicit co-owner or a separate integration package.

Plane `control`, kind `daemon`, state model `stateful` and architecture role `execution_plant` define placement. The module may optimize locally, but cannot claim global optimality or absorb another module's durable facts.

## 2. Source binding and implementation status

Declared exclusive target roots:

- `codex-rs/hepta-supervisor`

Existing declared roots at this exact source snapshot:

- `codex-rs/hepta-supervisor`

Non-authoritative implementation evidence roots:

- `codex-rs/hepta-supervisor`

Declared roots not yet present:

None.

`existing_bound` is a source-location fact: the declared roots exist. The source and test references below identify what can be inspected and invoked; only exact-candidate execution receipts establish that the checks passed. This status does not establish runtime composition, operator acceptance, selection, promotion or release. Any source move updates `MODULES.json`, `SOURCE_BINDINGS.json` and this guide together.

### Native source and scope

The registered primary source is [codex-rs/hepta-supervisor/src/supervisor.rs](../../../codex-rs/hepta-supervisor/src/supervisor.rs); observed identifiers include `Supervisor`, `start`, `drain`, `stop`, `kill`, `restart`. This is a source navigation binding, not proof that every target operation or production consumer exists. Read the [current native implementation](../../../qualification/module-execution-dossiers/detail/runtime.supervisor.md#8-current-native-implementation) alongside the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/runtime.supervisor.md) for the implemented subset and remaining product work.

## 3. Boundary, responsibilities and non-goals

Direct dependencies:

- `kernel.authority`
- `kernel.operations`

Native implementation coupling additionally uses `runtime.fleet` for the immutable release catalog and lifecycle/release-state CAS, `runtime.agentd`'s local control protocol for exact readiness/drain acknowledgement, and the H7 signed-artifact types from the memory qualification boundary. These are implementation dependencies, not transferred data authority: the supervisor remains the release-selection/lifecycle owner and does not become a memory, model, tool, or secret owner.

Authoritative write domains:

- `fleet_registry`
- `agent_lifecycle`
- `runtime_instance_projection`
- `release_selection`

Explicitly denied capabilities:

- `model_call`
- `tool_execution`
- `secret_read`

The module accepts only registered, bounded, versioned inputs. It rejects unknown critical fields and treats missing authority, stale revisions, scope mismatch and digest mismatch as hard failures. It never directly writes another owner's store. Cross-owner mutation follows local transaction, durable intent, outbox, destination deduplication, acknowledgement and fenced reconciliation.

Non-goals include becoming a general state store, bypassing the Codex execution spine, interpreting model prose as authority, minting an authority consumed by the same component, or converting qualification evidence into deployment authority. A façade may sequence modules but may not own their facts.

## 4. Internal architecture and component decomposition

The bounded components are:

- `bootstrap and configuration loader`
- `supervision loop`
- `durable state projection`
- `readiness and shutdown controller`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

### Multiscale DecisionCell integration target

Apply existing lifecycle and writer-handoff mechanisms to model/organ replacement. A stopped future does not transfer checkpoint ownership. Publish the affected coherent bundle only after required drain/migration checks; unrelated organs need not restart. Retired identities retain fences and old receipts remain interpretable.

Retire circuits only after admission stops and children/effects are classified. Preserve recorded choices and operation identity across policy changes, state migration and fresh-generation rollback. See the
[Neural Circuit execution contract](../automation.taskflow/TECHNICAL.md#41-neural-circuit-target-and-legacy-boundary).

Required targeted tests: crash at every handoff, old-writer rejection, compatible state transform, revoked rollback and shared-base retirement.

The shared contract and record design are in
[DecisionCell mechanics](../../learning/NEURAL_BIOMIMICRY_SPEC.md);
[organ composition](../../cns/TECHNICAL.md) defines the stable outer boundary.
This target does not change the current native implementation, source status or
product/activation evidence recorded below. No existing wire version is redefined.

## 5. Contracts, ports and compatibility

Produced contracts:

- `DomainRead::agent_lifecycleV1`
- `DomainRead::fleet_registryV1`
- `DomainRead::release_selectionV1`
- `DomainRead::runtime_instance_projectionV1`
- `ModulePort::runtime.supervisor::runtime.agentd`
- `ModulePort::runtime.supervisor::runtime.fleet`

Consumed contracts:

- `DomainRead::authority_leaseV1`
- `DomainRead::capability_revocationV1`
- `DomainRead::cross_owner_outboxV1`
- `DomainRead::operation_ledgerV1`
- `ModulePort::kernel.authority::runtime.supervisor`
- `ModulePort::kernel.operations::runtime.supervisor`
- `OutboxReceiptV1`
- `ReconciliationReceiptV1`

Critical protocol schemas:

None.

Every producer validates output before publication and binds semantic fields into the declared digest scope. Every consumer validates version, bounds, producer identity, scope and digest before use. Compatibility is additive only where registered; unknown critical fields are rejected. Contract identifiers, meaning and authority interpretation cannot change in place.

Rust types and canonical JSON represent identical semantics. Tests cover round trips, maximum bounds, missing fields, unknown fields, invalid enums, canonical ordering and digest stability. Error mapping preserves rejected, unavailable, timed out, indeterminate, quarantined and terminally failed outcomes.

## 6. Data authority, persistence and migrations

Owned authoritative or rebuildable domains:

- `agent_lifecycle`
- `fleet_registry`
- `release_selection`
- `runtime_instance_projection`

Read-only data dependencies:

- `authority_lease`
- `capability_revocation`
- `cross_owner_outbox`
- `operation_ledger`

For every owned domain, this module is the only authoritative writer. Mutations are revision- or generation-bound, idempotent for identical semantics and conflicting for a reused identity with different content. Records bind source identity, schema revision, logical sequence and lineage sufficient for correction, deletion and revocation.

Migrations are deterministic and checksum-bound. Store open verifies required schema objects and integrity constraints before reads or writes. Migration failure leaves a recoverable predecessor. Rollback across a schema boundary restores compatible state with the binary.

Projection domains rebuild from declared sources and publish complete generations atomically. Projections never become sources of truth. Retention and deletion preserve lineage and prevent resurrection through indexes, caches, artifacts or backup restore.

## 7. Runtime, concurrency and transaction model

The current supervisor serializes one Agent mutation at the owner lock, generation-fences every managed process, and persists crash-relevant state below the Agent run root: the exact process lease, bounded automatic-restart budget, unified release transaction and, for externally authorized transitions, a signed intent.

The release transaction is the durable execution journal for both local and signed transitions. Before drain it records source/target release identities, immutable manifest and agentd/matrixd program digests, the exact per-Agent allow/revoke admission-frontier digest, a deterministic compatibility-binding digest over the source/target pair, expected Fleet release-state generation, lifecycle generation, rollback predecessor and optional production grant/authority epoch. Phase is fsynced before each process boundary. A production daemon configured with the external grant/H7 verifier rejects unsigned Upgrade/Rollback RPCs.

Agent drain uses an exact Agentd `Drain` RPC acknowledgement. Agentd closes new App Server admission first and waits for RPC handlers that already crossed the admission gate, so a late `thread/queue/reconcile` handler cannot publish new durable work after drain has been declared terminal. It then requires the running assistant-turn count to reach zero and checks the durable Automation/TaskFlow owner for unclassified `leased`, `claimed`, `admitted` or `running` work. Durable `uncertain`/`indeterminate` effects remain classified unknown for restart reconciliation and are never relabelled as success or failure merely to drain. A supervisord crash after durable Draining replays the idempotent typed request. If the optional automation store is unavailable, graceful drain fails closed and the supervisor may only advance through its bounded timeout/stop escalation.

[Shared concurrency and transaction requirements](../README.md#shared-concurrency-and-transactions) apply at the corresponding owner boundary.

## 8. Failure semantics, recovery and rollback

Use the error/recovery path linked by the [current native implementation](../../../qualification/module-execution-dossiers/detail/runtime.supervisor.md#8-current-native-implementation) and the module-specific fault cases in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/runtime.supervisor.md). A source library or fixture cannot stand in for an unimplemented durable recovery or external reconciler.

Unexpected Agent exits use a durable bounded restart window with exponential backoff and a fixed attempt ceiling. A process whose lease publication fails remains tracked and hard-kill quarantined until exit is observed; a failed first cleanup signal cannot discard the only process handle.

Rollback and automatic rollback are fresh admissions. Immediately before process start the supervisor re-resolves the release through Fleet, so revoked or no-longer-allowed releases fail closed, then compares current manifest/program digests and the complete allow/revoke admission frontier against the durable transaction. A changed policy frontier is not silently accepted because the predecessor was valid earlier.

Ambiguous signed transitions become `recovery_required`. Supervisord remains reachable for read-only transaction/status queries and the signed recovery ceremony, but reports not-ready and rejects ordinary mutation of that Agent except emergency kill. Recovery may become `committed` or `rolled_back` only when an independently signed decision binds the grant, intent digest, transaction digest, observed immutable release bytes, current lifecycle generation and current daemon authority epoch; the current Fleet admission frontier is revalidated once more before terminalization.

[Shared failure, recovery and rollback requirements](../README.md#shared-failure-and-recovery) remain mandatory.

## 9. Security, privacy and threat controls

Owned threat entries:

- `stale_generation_callback`

The posture is least authority, bounded input, typed contracts, digest binding and independent evidence. Sensitive values are redacted or represented by digests at evidence boundaries. Credentials never enter general logs, learning datasets, prompt factors or cross-module receipts. Authority is operation-bound, final-payload-bound, short-lived and revocation-aware.

Negative tests cover denied capabilities, cross-owner writes, stale or revoked grants, replay with payload drift, unknown fields, oversize input, scope escape, untrusted instruction escalation and secret/provider leakage. Security review is mandatory for new effect boundaries, persistence, network, model invocation or authority semantics.

## 10. Performance, capacity and hot-path policy

The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/runtime.supervisor.md) specifies this module's algorithm, pilot ceilings and capacity fixtures. Those target ceilings are not measurements and must not be reported as enforcement of an unimplemented API. Current native limits belong to [codex-rs/hepta-supervisor/src/supervisor.rs](../../../codex-rs/hepta-supervisor/src/supervisor.rs) and the linked implementation components.

[Shared performance and capacity requirements](../README.md#shared-performance-and-capacity) define the measurement/overload obligations for a selected host.

## 11. Observability and operations

Build hepta-supervisord from codex-hepta-supervisor; its native CLI requires --fleet-root with an absolute path. Grant and H7 verifier options are complete trust tuples, not request-supplied switches. The signer binaries require the production-authority build feature; lifecycle startup alone never enrolls effect authority.

Supplying the complete external grant/H7 verifier tuple selects the production release-authority posture: ordinary owner-local `Upgrade` and `Rollback` compatibility RPCs are rejected and release changes must use signed variants. Fleet owns the immutable release catalog plus per-Agent allow/revoke markers. The supervisor snapshots their bounded aggregate admission frontier into every registered source/target transaction and rejects any frontier drift at final start/rollback/recovery use. The deterministic compatibility-binding digest proves the exact source/target pair and policy cut used by this transaction; it is not by itself an independent semantic-compatibility approval. External selection/compatibility policy, signer rotation and deployment remain separately governed evidence.

Current operating and state-format references:

- [codex-rs/hepta-supervisor/src/main.rs](../../../codex-rs/hepta-supervisor/src/main.rs).
- [codex-rs/hepta-supervisor/EXTERNAL_AUTHORITY_SIGNER.md](../../../codex-rs/hepta-supervisor/EXTERNAL_AUTHORITY_SIGNER.md).
- [docs/readiness/LANE_B_NATIVE_HOST.md](../../readiness/LANE_B_NATIVE_HOST.md).

[Shared observability and operations requirements](../README.md#shared-observability-and-operations) specify safe events and alert classes; concrete deployment thresholds require the selected host profile.

## 12. Verification and qualification

Current focused test sources (source references, not pass receipts):

- [codex-rs/hepta-supervisor/src/supervisor_tests.rs](../../../codex-rs/hepta-supervisor/src/supervisor_tests.rs) — lifecycle fencing, typed drain, bounded restart/recovery, release-transaction crash cuts, upgrade/rollback, revocation and signed recovery.
- [codex-rs/hepta-supervisor/src/unix_tests.rs](../../../codex-rs/hepta-supervisor/src/unix_tests.rs) — exact process identity, readiness gates and generation-fenced Agentd drain acknowledgement.
- [codex-rs/hepta-supervisor/src/release_transaction.rs](../../../codex-rs/hepta-supervisor/src/release_transaction.rs) — durable transition integrity, phase recovery, admission-frontier and compatibility-binding digest checks.
- [codex-rs/hepta-supervisor/src/signed_authority.rs](../../../codex-rs/hepta-supervisor/src/signed_authority.rs) — production grant and independently signed recovery-decision contracts.
- [codex-rs/hepta-supervisor/src/daemon_platform_tests.rs](../../../codex-rs/hepta-supervisor/src/daemon_platform_tests.rs); named case: `unsupported_host_rejects_daemon_before_accessing_fleet_state`.
- [codex-rs/hepta-supervisor/src/signed_intent_publish_tests.rs](../../../codex-rs/hepta-supervisor/src/signed_intent_publish_tests.rs); named case: `cross_directory_publish_rejects_without_changing_either_file`.
- [codex-rs/hepta-agentd/src/runtime_tests.rs](../../../codex-rs/hepta-agentd/src/runtime_tests.rs) — App Server readiness/drain semantics and admission closure.

In `codex-rs`, run `just test -p codex-hepta-supervisor` and `just test -p codex-hepta-agentd`. Commands are invocations, not stored pass receipts. Exact-head and deterministic synthetic-merge workflows remain authoritative for the candidate.

[Shared verification and qualification requirements](../README.md#shared-verification-and-qualification) retain the source/merge, failure, compilation and independent-evidence obligations.

## 13. Implementation sequence and work packages

Applicable work packages:

- `P0.7A-RUNTIME-BOOTSTRAP`
- `P0.8B-READINESS`
- `P0.8C-RESOURCE-BUDGETS`

The bootstrap package is `P0.7A-RUNTIME-BOOTSTRAP`. Development, activation and evidence predecessor graphs are distinct and all are enforced. Contract-first work may run in parallel only with non-overlapping write paths and frozen semantics. Each PR records its bounded contracts, domains, denied authorities, resources, rollback and stop conditions. A coordinator-issued envelope is required only at the coordination boundary that consumes it; it is not additional permission for ordinary authorized repository work.

Source implementation completes only when the declared target root exists, public surfaces match registries, tests pass and exact-head plus merge-candidate evidence is current. Later planned packages may remain without invalidating documentation closure.

## 14. Activation, compatibility and retirement

Activation composes a named product caller through registered ports and verifies authority, configuration, resource and failure behavior. Shadow and qualification callers are not production callers. Source-complete modules remain inactive until activation predecessors and evidence gates pass.

Compatibility adapters are temporary. Retirement requires all named callers migrated, no old-path use, oracle parity where required, rehearsed rollback and independent acceptance. Retirement preserves historical evidence and durable-record interpretability.

## 15. Definition of module completion

Documentation completion requires this guide, exact registry references and closed-world validation. Source completion requires code in the declared root and candidate tests. Composition requires a named caller. Qualification requires current exact-candidate evidence. Acceptance, selection, promotion and release are separate externally governed states.

For `runtime.supervisor`, this document grants no runtime, production, model, provider, tool, network, filesystem, secret, Matrix, fleet, acceptance, promotion or release authority.

### Work-package execution envelopes

#### `P0.7A-RUNTIME-BOOTSTRAP`

- State: `source_implemented_execution_pending`; priority: `1`; parallel class: `independent_source_preparation`.
- Owner/deputy: `runtime-control` / `fleet-runtime`.
- Allowed write paths:
- `codex-rs/hepta-supervisor/**`
- Development predecessors:
- `DOC-1-V8-SEMANTIC-UPGRADE`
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

#### `P0.8B-READINESS`

- State: `source_implemented_execution_pending`; priority: `1`; parallel class: `contract_coordinated`.
- Owner/deputy: `runtime-control` / `fleet-runtime`.
- Allowed write paths:
- `codex-rs/hepta-supervisor/**`
- `codex-rs/hepta-agentd/**`
- Development predecessors:
- `P0.8A-AST-RATCHET`
- `P0.7A-RUNTIME-BOOTSTRAP`
- Activation predecessors:
- `P0.8A-AST-RATCHET`
- `P0.7A-RUNTIME-BOOTSTRAP`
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

#### `P0.8C-RESOURCE-BUDGETS`

- State: `source_implemented_execution_pending`; priority: `1`; parallel class: `contract_coordinated`.
- Owner/deputy: `runtime-control` / `fleet-runtime`.
- Allowed write paths:
- `codex-rs/hepta-supervisor/**`
- `qa/performance/**`
- Development predecessors:
- `P0.8B-READINESS`
- `P0.7A-RUNTIME-BOOTSTRAP`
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

The canonical readiness overlay binds `runtime.supervisor` to primary lane `LANE-B-RUNTIME`. The following implementation-level specifications are mandatory alongside Sections 1–15:

- [`RDY-SRC`](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)
- [`RDY-PAR`](../../readiness/PARALLEL_DEVELOPMENT.md)
- [`RDY-EMB`](../../readiness/EMBODIED_RUNTIME_EXECUTION.md)
- [`RDY-ASM`](../../readiness/EXTERNAL_SYSTEM_ASSIMILATION.md)

Owned readiness protocols:

- None.

Consumed readiness protocols:

- `ActuatorReconciliationReceiptV1`
- `AssimilationProposalV1`
- `AssimilationQualificationReceiptV1`
- `BranchPurposeManifestV1`
- `CanonicalSourceReceiptV1`
- `EmergencyStopReceiptV1`
- `ExternalSystemManifestV1`
- `IntegrationCheckpointV1`
- `RealTimeLoopProfileV1`
- `RollbackPointV1`
- `SensorCalibrationManifestV1`
- `ServiceGraphV1`

Ordinary authorized coding identifies the Git baseline, relevant contracts, owned paths, mandatory fixtures, deterministic fallback and rollback. A runtime coordinator admitting an envelope still verifies its current `CanonicalSourceReceiptV1`, frozen contract/readiness digest, expiry and zero authority delta; manually issuing an envelope is not a separate permission gate for ordinary repository work. This overlay does not change activation, acceptance, selection, promotion or release.

### Readiness implementation work packages

The following additional work packages are source-planning envelopes introduced by the readiness overlay; they do not imply implementation or activation:

- `ASM-1-DISCOVERY-MANIFEST`
- `ASM-2-DEBIAN-BRIDGE-SANDBOX`
- `EMB-2-REFLEX-MOTOR-ACTUATION`

## 17. Source implementation receipt

This receipt records repository source bindings for the current documentation candidate. It is navigation evidence only; it does not claim product composition, deployment, or external effect authority.

| Operation | Native symbol | Source path | Tests |
|---|---|---|---|
| `start_instance` | `pub fn start(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs` |
| `observe_health` | `pub fn tick(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs`, `unix_tests.rs` |
| `drain` | `pub fn drain(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs`, `unix_tests.rs` |
| `stop_instance` | `pub fn stop(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs` |
| `kill_instance` | `pub fn kill(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs` |
| `restart_instance` | `pub fn restart(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs` |
| `load_next` | `pub fn upgrade(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs`, `release_transaction.rs`, `signed_authority.rs` |
| `rollback_release` | `pub fn rollback(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/supervisor_tests.rs` |
| `signed_upgrade` | `pub fn apply_production_grant(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/signed_authority.rs`, `release_transaction.rs` |
| `signed_rollback` | `pub fn apply_production_grant(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/signed_authority.rs`, `release_transaction.rs` |
| `reconcile_signed_intent` | `pub fn resolve_production_recovery(` | `codex-rs/hepta-supervisor/src/supervisor.rs` | `codex-rs/hepta-supervisor/src/signed_authority.rs`, `release_transaction.rs` |

- `sourceBase` in the implementation map is historical provenance. The exact source-head or deterministic merge candidate is derived from Git by Lane B verification and is never hard-coded into a self-referential candidate file. The final repository-controlled implementation observation is separately pinned in `IMPLEMENTATION_MAP.json.observedAtHead`; verification accepts it only while every declared `observedSourcePaths` path is unchanged at the candidate head.
- The daemon product never executes unsigned `Upgrade` or `Rollback`; those wire variants are compatibility rejection surfaces. Ordinary `Supervisor::upgrade/rollback` remain library-level qualification/fault-injection APIs.
- Consumer callsites and durable owner stores remain an explicit follow-up when not listed above.
- Production implementation, runtime composition, independent acceptance, activation, and release remain false until their separate evidence gates pass.

### Precreated native children and terminal capability transfer

The Linux `PrecreatedProcessDriver` consumes the original Supervisor's real
`Starting` record and `SpawnSpec`. It does not write another Registry, generate
an Agent identity, fork a replacement or grant a native kernel role. Each of
its at most two actual children is bound to the original parent, held pidfd,
process birth and exact executable/argv before the protected channel is used.
An attempted delivery consumes that child even when its acknowledgement is
unknown. The original health probe, PIDFD kill/reap and Registry lifecycle
remain in use; a successful handoff does not mark Agentd healthy.

`PrecreatedChild::with_startup_descriptor` optionally retains exactly one
already-created startup FD for that child. After the child acknowledges the
exact original `SpawnSpec` hash, `spawn` invokes the same pinned channel's
consuming `send_one_descriptor`. The recipient selects
`receive_precreated_spawn_with_descriptor`, which retains the original parent
and command checks and requires this terminal transfer; it cannot fall back
to the descriptor-free handshake. The original descriptor-free API remains
available for its existing callers.

The terminal wire is one `0xa7` byte with exactly one `SCM_RIGHTS` descriptor,
followed by EOF. Both operations retain the existing peer pidfd and deadline.
Extra bytes/rights, ancillary truncation, missing EOF, owner exit or timeout
close all received rights and the channel. The safe `rustix` ancillary API
preserves the contracts crate's `forbid(unsafe_code)` boundary. There is no
reconnect, authority request, second issuance or new delivery ledger.

This permits a native Root to create its real late-handoff datagram pair after
the kernel has precreated its children, then transfer that pair endpoint
through the already verified original parent channel. The received descriptor
is still only an existing capability: the original Agentd Root-handoff
validator must verify its socket type, actual Root creator, sealed bootstrap
and held Root lifetime. It must then use the same original Config/Registry,
writer, lease, checkpoint and FinalUse owners. The finite HOS2 entry, actual
guest execution and original 8 MiB ELF / 16 MiB load limits remain separate
gates; these transport and real-child regressions do not qualify those gates.

### 2026-11-05 candidate: writer-handoff lock lifetime

The candidate takes only the four writer-handoff files from fixed R6 source
`eac9ca08f2414c619a5058868ebbedf683b18685`. The journal's private File becomes a
`LockedHandoffFile` guard before fallible create/recovery I/O. Its destructor
explicitly unlocks in the acquiring process, so a passive duplicated descriptor
does not retain a departed logical owner's lock, including after recovery errors.

A fork child shares the inherited open-file description and must only close its
copied descriptor. The acquiring PID suppresses explicit unlock in that child;
it is not durable writer identity or authority. Independently opened contenders,
the domain writer's durable generation fence and the exact acknowledged minimum
remain required. The journal format, phase transitions, unknown-effect refusal,
receipt digest, bounded recovery, tail repair and poisoning rules are unchanged.

| Regression boundary | Required native observation |
| --- | --- |
| Owner drop with passive duplicate | Independent recovery stays Busy while the owner lives, then succeeds after owner drop even while the duplicate remains open. |
| Failed recovery with passive duplicate | Missing-header recovery releases only its acquired lock, and an independently opened successor can lock the file. |
| Actual Unix fork-copy drop | The child exits after dropping its copied guard; the parent observes that exact child and verifies its own lock remains held until parent drop. |
| Broader supervisor regression | Existing handoff and full supervisor cases run on the recorded candidate with terminal receipts. |

The fork fixture retains its fixed two-second observation/cleanup window. If that
window expires, missing terminal observation remains failed/unknown; the fixture's
deadline checks can prevent further cleanup attempts, so a clean child exit must
not be inferred. The source transplant does not change runtime process deadlines,
Root handoff, signed admission, R4/R5 app-server behavior or production defaults.

Native RED/GREEN and full-suite results are recorded separately under their actual
execution commit/tree, command, terminal status and raw artifacts. This source
addendum does not assert an execution result, transfer historical execution evidence
or change
production implementation, product execution, activation or release claims.

The sourceReviewAddendum reviewedPostimages entries retain the bytes inspected
during the pre-format review and its historical integration base. They are not
final candidate or execution hashes; current source-object observations and
execution receipts are bound separately.
~~~~~
