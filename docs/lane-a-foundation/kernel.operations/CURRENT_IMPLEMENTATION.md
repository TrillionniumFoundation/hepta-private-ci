# Kernel operations: product, reference and standalone qualification domains

Three interfaces remain explicit. The reference ledger/outbox is an
in-process model. The standalone SQLite implementation is exposed under
`codex_hepta_operations::standalone_sqlite_qualification`, with its own
`StandaloneSqliteOperationStore`, intent and dispatcher. Product operations
use the original Memory production writer and canonical operation intent.
The standalone store is not aliased to the product writer, and its local
success is not an Agentd product-completion receipt.

The reusable `DestinationDedupeStore` remains a destination-side transaction
component. It does not create a second source owner or replace the original
dispatch/final-use authority. Product replay, same-writer fences, unknown
outcomes and exact destination terminal evidence remain governed by the
current product path.

Agentd's retained standalone-host original cases have the explicit
`qualification-standalone-operations` feature and namespace. Default-feature
tests do not cover those seven cases. The two parent host prototypes were not
registered as a product ingress merely because their source files existed;
the reviewed qualification registration does not create a production alias.

The Current account below retains bounded reconciliation and the distinction
between a reference observer, durable local state and an authorized external
effect. Journal absence alone is not a proof of no effect. A typed destination
terminal, independent current authority and the actual guarded mutation path
cannot be replaced by historical status text, a snapshot digest or a
standalone fixture.

The Source appendix preserves all original implementation statements,
fault/recovery constraints and commands. Its old root-level durable-store
names are historical API spellings. Earlier capability-map totals, test counts
and status observations retain their original scope and do not declare the
current merged runtime qualified or fully activated.

## Bound implementation files

- [codex-rs/hepta-operations/src/lib.rs](../../../codex-rs/hepta-operations/src/lib.rs)
- [codex-rs/hepta-memory/src/production_writer.rs](../../../codex-rs/hepta-memory/src/production_writer.rs)
- [codex-rs/hepta-agentd/src/lib.rs](../../../codex-rs/hepta-agentd/src/lib.rs)
- [codex-rs/hepta-agentd/Cargo.toml](../../../codex-rs/hepta-agentd/Cargo.toml)

## How to read the retained parent documents

The current-interface guide above records the resolved routing and compatibility boundaries. The following Current parent text is retained verbatim, followed by the entire Source16d document in a historical text fence. Original dates, commit identities, migration numbers, test outputs and proposed steps remain attached to their original parent scope. They do not override the guide above or establish a new qualification, activation or execution.

Current parent: `beaa1060ea8ec2b69f2f17cc8b028a7c46c1fcf5`; Source parent: `16d1daa65192b152b232d3536f0a87d1fea7b11f`.

## Retained Current document

<!-- retained-current-bytes sha256:d34a7edb30bbb2992701e0ad080c144248b1d49ee87bffd45bd40e74a6c820ca begin -->

# `kernel.operations` current implementation

## Current executable contract

The current candidate has three deliberately separated roles across two persistence surfaces:

1. `OperationLedger` and `Outbox` in `codex-rs/hepta-operations` are deterministic bounded in-memory reference oracles.
2. `standalone_sqlite_qualification::StandaloneSqliteOperationStore` in the same crate is a standalone durability/fault-matrix qualification owner. It is not an Agentd product owner.
3. The product durable owner reuses the existing per-Agent CognitiveStore SQLite owner in `codex-rs/hepta-memory` through `ProductionDurableWriter`.

One logical operation selects exactly one persistence owner. There is no implicit conversion or dual-write bridge between `standalone_sqlite_qualification::StandaloneSqliteOperationIntentV1` and the product path; migration must enter a canonical `OperationIntentV1` as an explicit new migration operation.

The canonical authority-free contract is `OperationIntentV1`. Its semantic digest binds operation id, subject id, destination id, exact payload digest, scope digest, policy generation and optional expected predecessor. Exact semantic replay is idempotent; reusing an operation id with changed semantics conflicts.

## Public symbols and source bindings

### Reference contract and oracle

- `OperationIntentV1`, `OperationKey`, `OperationState`, `OperationRecord`, `ReconciliationOutcome` and `ReferenceAuthorityWitness`: `codex-rs/hepta-operations/src/model.rs`;
- `OperationLedger`: `codex-rs/hepta-operations/src/ledger.rs`;
- `Outbox`: `codex-rs/hepta-operations/src/outbox.rs`.

### Standalone durable qualification owner

- `standalone_sqlite_qualification::StandaloneSqliteOperationStore` and `StandaloneAuthorizedDispatch`, including the fenced source outbox and synchronous effect-entry qualification: `codex-rs/hepta-operations/src/durable_store.rs`;
- `standalone_sqlite_qualification::StandaloneSqliteOperationIntentV1`, `DispatchClaim` and `OperationBacklogMetrics`: `codex-rs/hepta-operations/src/durable_model.rs`;
- `standalone_sqlite_qualification::StandaloneSqliteDispatcher`: `codex-rs/hepta-operations/src/dispatcher.rs`;
- repository SQLite-shim composition: `codex-rs/hepta-operations/src/sqlite.rs`;
- `DestinationDedupeStore` and `DestinationApplyTransaction`: `codex-rs/hepta-operations/src/destination_dedupe.rs`;
- source owner and destination dedupe schemas: `codex-rs/hepta-operations/migrations/0001_durable_operations.sql` and `codex-rs/hepta-operations/destination_migrations/0001_operation_dedupe.sql`.

This surface exists for recovery, migration and fault qualification. Product Agentd callers do not write it. The standalone intent binds scope, operation, predecessor, destination and payload in its own semantic domain. Its owner generation is a dispatch fence; it does not replace that identity or make the standalone intent interchangeable with the canonical product `OperationIntentV1`.

### Durable integrated product owner

- immutable operation schema: `codex-rs/hepta-memory/migrations/0011_kernel_operations.sql`;
- durable dispatch-claim schema: `codex-rs/hepta-memory/migrations/0012_kernel_operation_dispatch_claims.sql`;
- immutable destination terminal-proof schema: `codex-rs/hepta-memory/migrations/0017_kernel_operation_destination_terminal.sql`;
- atomic operation/event/outbox publication and journal recovery: `codex-rs/hepta-memory/src/local_lease_outbox.rs`;
- bounded durable claim lease/attempt/backoff/takeover: `codex-rs/hepta-memory/src/operation_claims.rs`;
- production writer and final-use dispatch: `codex-rs/hepta-memory/src/production_writer.rs`;
- destination-owned CognitiveStore apply/observer: `codex-rs/hepta-memory/src/production_cognitive_source_target.rs`;
- Agentd product host: `codex-rs/hepta-agentd/src/production_writer_host.rs`;
- Agentd daemon composition: `codex-rs/hepta-agentd/src/config.rs`, `runtime.rs`, and `state.rs`;
- second producer-owned canonical operation consumer: `codex-rs/hepta-automation/src/authorized_effect.rs` and `effect_dispatch_ledger.rs`.

## Durability and activation

### Standalone SQLite qualification profile

`standalone_sqlite_qualification::StandaloneSqliteOperationStore::prepare_intent` co-commits intent and source outbox in
one `BEGIN IMMEDIATE` transaction. Claims are leased and generation-fenced.
`execute_authorized` uses `with_verified_effect` to retain an active effect
fence across the bounded synchronous effect. An unknown outcome remains
indeterminate; only proof of no dispatch permits requeue. Terminal reconciliation
uses independent destination evidence. Pruning creates immutable tombstones so
an operation identity cannot be resurrected.

`DestinationDedupeStore::from_migrated_pool` accepts a destination-owned pool
whose schema the caller has already migrated. `begin_apply` retains one
transaction in which the destination writes its own domain mutation;
`commit_applied` commits that mutation and the immutable dedupe receipt together.
Missing terminal evidence is not evidence that no effect occurred.

These five standalone qualification capabilities retain `host_composition_required` and no
named product caller in `CAPABILITY_EVIDENCE_V2.json`. The closed-world flat map
includes the same five declarations exactly once, alongside the seven existing
reference/integrated-owner capabilities. Both durable protocols remain in the
protocol registry.

### Integrated CognitiveStore profile

`ProductionDurableWriter::prepare_operation` commits the durable operation identity together with its local event/outbox identity under the CognitiveStore owner transaction. Migration `0011_kernel_operations.sql` installs the immutable operation ledger and migration `0012_kernel_operation_dispatch_claims.sql` installs durable per-operation dispatch claims.

The durable claim path has bounded attempts, lease expiry, renewal, retry eligibility/backoff and higher-generation takeover. A one-shot effect-entry transition is persisted before an external target is entered; once an effect may have crossed the boundary, restart/reopen uses reconciliation instead of blind redispatch.

SQLite is required to be WAL with `synchronous=FULL`. Source tests cover atomic rollback across operation/event/outbox fault cuts, deterministic `SQLITE_FULL`, reopen integrity and pre-mutation capacity rejection. These are source test identities; they are not target-host power-loss evidence.

`ProductionDispatchRequest` carries operation subject, destination, scope digest, policy generation, complete `OperationIntentV1` semantic digest, optional expected predecessor, exact payload digest and operation idempotency identity. `ProductionFinalUseOutboxDispatcher` checks `kernel.authority` final-use authority before target entry. The integrated source uses `with_verified_use_async(...).await` so the existing active-effect fence covers the target future through completion or cancellation. The async caller registration is included in `CALLERS.toml` and `KERNEL_AUTHORITY_BOUNDARIES.json`. Source composition does not establish runtime qualification; execution evidence must be bound to the final candidate. The legacy direct dispatcher is crate-private and is not a product API.

`CognitiveSourceOutboxTarget` reconstructs `OperationIntentV1`, verifies its semantic digest, begins a destination-owned `BEGIN IMMEDIATE` transaction, and checks predecessor/CAS inside that transaction. Success commits an operation-bound `Applied` proof with the source row; a deterministic predecessor mismatch commits an operation-bound `NotApplied` proof. Migration `0017` binds each proof to destination, scope and operation and rejects updates and deletes. The observer first reads this proof. For compatibility with an existing source row, it can also return `Applied` after an exact match of owner, scope, kind, content, content digest and observation time. No proof and no matching source identity remains `Indeterminate`; conflicting semantics is `Quarantined`, and read errors remain `Unavailable`. Mere absence never proves `NotApplied`. Queue or transport acknowledgement never proves terminal success. Migration `0019_kernel_operation_destination_insert_guard.sql` additionally rejects reinsertion of an existing full proof identity. It is included in the embedded migration sequence; the schema oracle and ordered migration expectation include its additional trigger.

Current-main `automation.taskflow` is a second producer-owned `OperationIntentV1` / final-use consumer with its own durable effect-dispatch lineage. It is not folded into the CognitiveStore transaction and does not make `kernel.operations` the owner of Automation facts.

`AgentdProductionWriterHost` is final-use-only. Targets are attached with a `FinalUseAuthority`, and product dispatch requires either an externally supplied signed grant or an `AgentdFinalUseGrantProvider` that receives the exact derived `FinalUseBinding`. The Agentd lifecycle accepts this host through `AgentdConfig::with_production_operations(...)`; when explicitly supplied, runtime construction requires an available CognitiveStore, retains the recovered host in `AgentdState`, and registers the `production-operation-reconciler` as a required `RuntimeTasks` task with daemon cancellation. Runtime construction attaches the explicit configuration to the already recovered writer and live verifier, retaining the same store fence and writer generation. Shutdown cancels and joins the task; required-task failure remains visible. The same required task drives two independent bounded loops: `reauthorize_pending(256)` renews eligible rejected operations, while `reconcile(256)` observes terminal results. A blocked grant-provider call does not serialize the observer behind renewal; cancellation or an error drops the sibling waiter, with no detached recovery task. Reauthorization requires the existing durable pre-boundary rejection proof and a fresh independently supplied grant; it does not resend an unknown external outcome. `reconcile` itself only observes terminal state. Default process-environment startup supplies no production-operation configuration and never synthesizes authority, signing keys or a grant source.

Source composition is implemented; activation remains false until the separately governed authority, host and qualification gates are satisfied.

## Target-only design

The architecture remains a cross-owner saga, not a distributed ACID transaction: source atomic prepare -> durable outbox/claim -> final-use-authorized destination entry -> destination-owned dedupe/CAS/apply -> independent terminal observation -> source settlement.

Before any additional registered effect destination is activated, that destination must supply its own destination-owned dedupe/apply transaction and trusted terminal observer. Long-lived append-only lease/event/outbox history still requires a separately versioned segment/checkpoint compaction protocol with anti-resurrection evidence.

Target-host physical power-loss/storage qualification, independent acceptance, operator acceptance, canary, promotion and release are outside repository source implementation and remain separately governed.

## Known limits and non-claims

The in-memory `OperationLedger` and `Outbox` remain deterministic reference oracles; they are not persistence or authority boundaries. Their 16,384-record ceilings are reference-model limits only.

The durable profile is separately bounded at 100,000 operation/outbox identities per lease/shard and 400,000 event rows. Append paths reject exhaustion before visible mutation. These ceilings are engineering bounds, not proof that the target profile meets latency or storage objectives.

The standalone qualification profile separately permits at most 100,000 pending identities, 16 dispatch attempts, 256 claims per batch and a 60,000 ms lease. Its host, destination pool, current authority and terminal observer remain explicit caller inputs; library tests do not establish product enrollment.

Ordinary admit/outcome mutation uses targeted row/current-state checks after CognitiveStore open has performed integrity verification. Full append-only chain verification remains on open/reopen/recovery/audit and terminal lifecycle boundaries rather than every ordinary mutation. Physical history compaction is not yet implemented; deleting hash-chain rows in place is forbidden because it would destroy reopen/audit lineage.

WAL + `synchronous=FULL`, process-kill/reopen, deterministic `SQLITE_FULL` and corruption tests are repository evidence only. They do not establish behavior for a selected filesystem, storage controller, power-failure domain or hardware host.

Compensation is a new authorized operation. Rollback never rewrites an observed external effect into a fictitious success or failure.

## Verification

Current source test identities cover the retained boundaries below. They are not execution receipts:

- exact `OperationIntentV1` semantic binding and drift rejection;
- operation/event/outbox atomic rollback across every injected prepare cut;
- capacity rejection before mutation;
- deterministic `SQLITE_FULL` rollback and clean reopen;
- durable claim attempt/expiry/renewal/takeover semantics;
- destination semantic-digest reconstruction;
- predecessor mismatch -> destination-owned `NotApplied` proof;
- final-use binding mismatch before target entry;
- lost acknowledgement -> indeterminate -> observer-only terminal reconciliation;
- concurrent dispatch exclusion and owner-generation handoff;
- tamper/corruption fail-closed reopening;
- Automation final-use provider-at-most-once and durable recovery;
- Agentd lifecycle composition and reconciler cancellation through `RuntimeTasks`;
- standalone intent/outbox atomicity, lease takeover and indeterminate recovery;
- destination-domain writes and dedupe receipts committed or rolled back together;
- standalone migration checksum rejection, terminal tombstones and no resurrection.

The integrated Memory changes require final-candidate verification of the async active-effect fence and the full-identity no-reinsert trigger. The required revocation boundary is zero target entries before admission, and `DispatchInProgress` while an admitted effect is still active. Terminal observation must preserve the exact-row compatibility path and must not infer rejection from absence. These requirements are not new pass receipts.

Exact-head and deterministic synthetic-merge execution receipts remain separate evidence and must be current for the final PR head.

## Integration prerequisites

Before source qualification can advance, the exact final candidate must pass the Lane A truth/native suite, package compilation/tests, strict lint, formatting, repository/document/readiness gates and deterministic synthetic-merge qualification.

Before product activation, the selected host must additionally provide an enrolled production authority/grant source, destination adapters for the activated effect set, operational retention/alert policy and target-host crash/power-loss/storage evidence.

Independent semantic acceptance, operator acceptance, canary, promotion and release remain false until their separately governed evidence exists.

<!-- retained-current-bytes end -->

## Source16d historical document (verbatim)

The full Source text below preserves its original claims and procedures for comparison. Its APIs and commands must be interpreted using the explicit routes in the guide above.

<details>
<summary>Open the complete Source16d parent document</summary>

<!-- retained-source-bytes sha256:557635699d6144dc8b12de42910e6c0dd82ab46eb75bcad6aebb834d25db5df7 -->

```text
# `kernel.operations` current implementation

## Current executable contract

The product truth matrix records two deliberately separate surfaces:

1. `OperationLedger` and `Outbox` in `codex-rs/hepta-operations` are deterministic bounded reference oracles.
2. The production-shaped durable owner reuses the existing per-Agent CognitiveStore SQLite owner in `codex-rs/hepta-memory`; it does not create a second operation database or execution spine.

The canonical authority-free contract is `OperationIntentV1`. Its semantic digest binds operation id, subject id, destination id, exact payload digest, scope digest, policy generation and optional expected predecessor. Exact semantic replay is idempotent; reusing an operation id with changed semantics conflicts.

The checkout also exports a standalone `DurableOperationStore`,
`DurableDispatcher`, `DestinationDedupeStore` and the distinct
`DurableOperationIntentV1` alias from `codex-rs/hepta-operations`. Its five-entry
`CAPABILITY_EVIDENCE_V2.json` is an independently checked source evidence layer.
It retains its own SQLite transactional durability and host-composition-required
activation state. It is outside the 42-entry product coverage and does not
replace the integrated CognitiveStore owner or obtain product qualification.
The protocol registry preserves both durable surfaces with distinct owner and
scope fields. Neither source surface establishes selected-host execution.

## Public symbols and source bindings

### Reference contract and oracle

- `OperationIntentV1`, `OperationKey`, `OperationState`, `OperationRecord`, `ReconciliationOutcome` and `ReferenceAuthorityWitness`: `codex-rs/hepta-operations/src/model.rs`;
- `OperationLedger`: `codex-rs/hepta-operations/src/ledger.rs`;
- `Outbox`: `codex-rs/hepta-operations/src/outbox.rs`.

### Durable integrated owner

- immutable operation schema: `codex-rs/hepta-memory/migrations/0011_kernel_operations.sql`;
- durable dispatch-claim schema: `codex-rs/hepta-memory/migrations/0012_kernel_operation_dispatch_claims.sql`;
- atomic operation/event/outbox publication and journal recovery: `codex-rs/hepta-memory/src/local_lease_outbox.rs`;
- bounded durable claim lease/attempt/backoff/takeover: `codex-rs/hepta-memory/src/operation_claims.rs`;
- production writer and final-use dispatch: `codex-rs/hepta-memory/src/production_writer.rs`;
- destination-owned CognitiveStore apply/observer: `codex-rs/hepta-memory/src/production_cognitive_source_target.rs`;
- Agentd product host: `codex-rs/hepta-agentd/src/production_writer_host.rs`;
- Agentd daemon composition: `codex-rs/hepta-agentd/src/config.rs`, `runtime.rs`, and `state.rs`;
- second producer-owned canonical operation consumer: `codex-rs/hepta-automation/src/authorized_effect.rs` and `effect_dispatch_ledger.rs`.

### Standalone source evidence

The standalone owner's bindings remain in
`codex-rs/hepta-operations/src/durable_store.rs`, `durable_dispatch.rs`,
`dispatcher.rs` and `destination_dedupe.rs`, with their separate migrations and
source test identities. Its final-use entry uses the current
`durable_dispatch.rs` transaction boundary. Evidence for this owner and for the
integrated owner is validated separately and cannot be substituted across them.

## Durability and activation

`ProductionDurableWriter::prepare_operation` commits the durable operation identity together with its local event/outbox identity under the CognitiveStore owner transaction. Migration `0011_kernel_operations.sql` installs the immutable operation ledger and migration `0012_kernel_operation_dispatch_claims.sql` installs durable per-operation dispatch claims.

The durable claim path has bounded attempts, lease expiry, renewal, retry eligibility/backoff and higher-generation takeover. A one-shot effect-entry transition is persisted before an external target is entered; once an effect may have crossed the boundary, restart/reopen uses reconciliation instead of blind redispatch.

SQLite is required to be WAL with `synchronous=FULL`. Source tests cover atomic rollback across operation/event/outbox fault cuts, deterministic `SQLITE_FULL`, reopen integrity and pre-mutation capacity rejection. These are source test identities; they are not target-host power-loss evidence.

`ProductionDispatchRequest` carries operation subject, destination, scope digest, policy generation, complete `OperationIntentV1` semantic digest, optional expected predecessor, exact payload digest and operation idempotency identity. `ProductionFinalUseOutboxDispatcher` consumes `kernel.authority` final-use authority immediately before target entry. The legacy direct dispatcher is crate-private and is not a product API.

`CognitiveSourceOutboxTarget` reconstructs `OperationIntentV1`, verifies its semantic digest, begins a destination-owned `BEGIN IMMEDIATE` transaction, checks predecessor/CAS inside that transaction, and returns deterministic `NotApplied` for a mismatch. Queue or transport acknowledgement never proves terminal success. Lost acknowledgement is reconciled through the destination-owned observer without redispatch.

Current-main `automation.taskflow` is a second producer-owned `OperationIntentV1` / final-use consumer with its own durable effect-dispatch lineage. It is not folded into the CognitiveStore transaction and does not make `kernel.operations` the owner of Automation facts.

`AgentdProductionWriterHost` is final-use-only. Targets are attached with a `FinalUseAuthority`, and product dispatch requires either an externally supplied signed grant or an `AgentdFinalUseGrantProvider` that receives the exact derived `FinalUseBinding`. The Agentd lifecycle accepts this host through `AgentdConfig::with_production_operations(...)`; when explicitly supplied, runtime construction requires an available CognitiveStore, retains the verified host in `AgentdState`, starts an immediate-then-periodic observer-only reconciler, and cancels that task with the daemon lifetime. Default process-environment startup supplies no production-operation configuration and never synthesizes authority, signing keys or a grant source.

Source composition is implemented; activation remains false until the separately governed authority, host and qualification gates are satisfied.

## Target-only design

The architecture remains a cross-owner saga, not a distributed ACID transaction: source atomic prepare -> durable outbox/claim -> final-use-authorized destination entry -> destination-owned dedupe/CAS/apply -> independent terminal observation -> source settlement.

Before any additional registered effect destination is activated, that destination must supply its own destination-owned dedupe/apply transaction and trusted terminal observer. Long-lived append-only lease/event/outbox history still requires a separately versioned segment/checkpoint compaction protocol with anti-resurrection evidence.

Target-host physical power-loss/storage qualification, independent acceptance, operator acceptance, canary, promotion and release are outside repository source implementation and remain separately governed.

## Known limits and non-claims

The in-memory `OperationLedger` and `Outbox` remain deterministic reference oracles; they are not persistence or authority boundaries. Their 16,384-record ceilings are reference-model limits only.

The durable profile is separately bounded at 100,000 operation/outbox identities per lease/shard and 400,000 event rows. Append paths reject exhaustion before visible mutation. These ceilings are engineering bounds, not proof that the target profile meets latency or storage objectives.

Ordinary admit/outcome mutation uses targeted row/current-state checks after CognitiveStore open has performed integrity verification. Full append-only chain verification remains on open/reopen/recovery/audit and terminal lifecycle boundaries rather than every ordinary mutation. Physical history compaction is not yet implemented; deleting hash-chain rows in place is forbidden because it would destroy reopen/audit lineage.

WAL + `synchronous=FULL`, process-kill/reopen, deterministic `SQLITE_FULL` and corruption tests are repository evidence only. They do not establish behavior for a selected filesystem, storage controller, power-failure domain or hardware host.

Compensation is a new authorized operation. Rollback never rewrites an observed external effect into a fictitious success or failure.

## Verification

Current source test identities cover:

- exact `OperationIntentV1` semantic binding and drift rejection;
- operation/event/outbox atomic rollback across every injected prepare cut;
- capacity rejection before mutation;
- deterministic `SQLITE_FULL` rollback and clean reopen;
- durable claim attempt/expiry/renewal/takeover semantics;
- destination semantic-digest reconstruction;
- predecessor mismatch -> deterministic `NotApplied`;
- final-use binding mismatch before target entry;
- lost acknowledgement -> indeterminate -> observer-only terminal reconciliation;
- concurrent dispatch exclusion and owner-generation handoff;
- tamper/corruption fail-closed reopening;
- Automation final-use provider-at-most-once and durable recovery;
- Agentd lifecycle composition and reconciler cancellation.

Exact-head and deterministic synthetic-merge execution receipts remain separate evidence and must be current for the final PR head.

## Integration prerequisites

Before source qualification can advance, the exact final candidate must pass the Lane A truth/native suite, package compilation/tests, strict lint, formatting, repository/document/readiness gates and deterministic synthetic-merge qualification.

Before product activation, the selected host must additionally provide an enrolled production authority/grant source, destination adapters for the activated effect set, operational retention/alert policy and target-host crash/power-loss/storage evidence.

Independent semantic acceptance, operator acceptance, canary, promotion and release remain false until their separately governed evidence exists.

```

</details>
