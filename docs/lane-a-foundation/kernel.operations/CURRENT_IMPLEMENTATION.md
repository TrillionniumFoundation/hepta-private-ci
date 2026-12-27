# `kernel.operations` current implementation

## Current executable contract

The current candidate has three separate surfaces:

1. `OperationLedger` and `Outbox` in `codex-rs/hepta-operations` are deterministic bounded reference oracles.
2. `DurableOperationStore` in that crate is a standalone SQLite operation/outbox owner, with a separate destination transaction dedupe primitive. A product must explicitly compose this owner; it is not the Agentd default.
3. The integrated durable owner reuses the existing per-Agent CognitiveStore SQLite owner in `codex-rs/hepta-memory`; it does not create a second operation database or execution spine.

One logical operation selects exactly one persistence owner. There is no implicit conversion or dual-write bridge between `DurableOperationIntentV1` and the product path; migration must enter a canonical `OperationIntentV1` as an explicit new migration operation.

The reference and integrated-owner authority-free contract is `OperationIntentV1`. Its semantic digest binds operation id, subject id, destination id, exact payload digest, scope digest, policy generation and optional expected predecessor. Exact semantic replay is idempotent; reusing an operation id with changed semantics conflicts.

## Public symbols and source bindings

### Reference contract and oracle

- `OperationIntentV1`, `OperationKey`, `OperationState`, `OperationRecord`, `ReconciliationOutcome` and `ReferenceAuthorityWitness`: `codex-rs/hepta-operations/src/model.rs`;
- `OperationLedger`: `codex-rs/hepta-operations/src/ledger.rs`;
- `Outbox`: `codex-rs/hepta-operations/src/outbox.rs`.

### Standalone durable owner

- `DurableOperationStore`, `AuthorizedDispatch`: `codex-rs/hepta-operations/src/durable_store.rs`;
- `DurableOperationIntentV1`, `DispatchClaim`, `OperationBacklogMetrics`: `src/durable_model.rs`, with the public intent alias declared in `src/lib.rs`;
- `DurableDispatcher`: `src/dispatcher.rs`;
- `DestinationDedupeStore`, `DestinationApplyTransaction`: `src/destination_dedupe.rs`;
- source owner and destination dedupe schemas: `migrations/0001_durable_operations.sql` and `destination_migrations/0001_operation_dedupe.sql`.

`DurableOperationIntentV1` is a distinct type from the public reference
`OperationIntentV1`. Its digest binds scope, operation, predecessor, destination
and payload in its own domain; owner generation is a dispatch fence rather than
a substitute for semantic identity. The two intent types are not interchangeable.

### Durable integrated owner

- immutable operation schema: `codex-rs/hepta-memory/migrations/0011_kernel_operations.sql`;
- durable dispatch-claim schema: `codex-rs/hepta-memory/migrations/0012_kernel_operation_dispatch_claims.sql`;
- immutable destination terminal-proof schema: `codex-rs/hepta-memory/migrations/0017_kernel_operation_destination_terminal.sql`;
- full proof-identity no-reinsert guard: `codex-rs/hepta-memory/migrations/0025_kernel_operation_destination_insert_guard.sql`;
- atomic operation/event/outbox publication and journal recovery: `codex-rs/hepta-memory/src/local_lease_outbox.rs`;
- bounded durable claim lease/attempt/backoff/takeover: `codex-rs/hepta-memory/src/operation_claims.rs`;
- production writer and final-use dispatch: `codex-rs/hepta-memory/src/production_writer.rs`;
- destination-owned CognitiveStore apply/observer: `codex-rs/hepta-memory/src/production_cognitive_source_target.rs`;
- Agentd product host: `codex-rs/hepta-agentd/src/production_writer_host.rs`;
- Agentd daemon composition: `codex-rs/hepta-agentd/src/config.rs`, `runtime.rs`, and `state.rs`;
- second producer-owned canonical operation consumer: `codex-rs/hepta-automation/src/authorized_effect.rs` and `effect_dispatch_ledger.rs`.

## Durability and activation

### Standalone SQLite profile

`DurableOperationStore::prepare_intent` co-commits intent and source outbox in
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

These five standalone capabilities retain `host_composition_required` and no
named product caller in `CAPABILITY_EVIDENCE_V2.json`. The closed-world flat map
includes the same five declarations exactly once, alongside the seven existing
reference/integrated-owner capabilities. Both durable protocols remain in the
protocol registry.

### Integrated CognitiveStore profile

`ProductionDurableWriter::prepare_operation` commits the durable operation identity together with its local event/outbox identity under the CognitiveStore owner transaction. Migration `0011_kernel_operations.sql` installs the immutable operation ledger and migration `0012_kernel_operation_dispatch_claims.sql` installs durable per-operation dispatch claims.

The durable claim path has bounded attempts, lease expiry, renewal, retry eligibility/backoff and higher-generation takeover. A one-shot effect-entry transition is persisted before an external target is entered; once an effect may have crossed the boundary, restart/reopen uses reconciliation instead of blind redispatch.

SQLite is required to be WAL with `synchronous=FULL`. Source tests cover atomic rollback across operation/event/outbox fault cuts, deterministic `SQLITE_FULL`, reopen integrity and pre-mutation capacity rejection. These are source test identities; they are not target-host power-loss evidence.

`ProductionDispatchRequest` carries operation subject, destination, scope digest, policy generation, complete `OperationIntentV1` semantic digest, optional expected predecessor, exact payload digest and operation idempotency identity. `ProductionFinalUseOutboxDispatcher` consumes `kernel.authority` final-use authority immediately before target entry. The legacy direct dispatcher is crate-private and is not a product API.

The existing compatibility `dispatch_verified` implementation retains
`with_verified_use_async(...).await` across the target future, including
completion, cancellation and unwind. Managed production owners retain their
concrete sealed protected-entry path and its synchronous effect boundary;
source composition alone does not qualify a physical target. The async caller
remains explicitly registered in `CALLERS.toml` and
`KERNEL_AUTHORITY_BOUNDARIES.json`. A pre-entry authority error does not
permit an uncertain entered effect to be reclassified or resent.

`CognitiveSourceOutboxTarget` reconstructs `OperationIntentV1`, verifies its semantic digest, begins a destination-owned `BEGIN IMMEDIATE` transaction, and checks predecessor/CAS inside that transaction. Success commits an operation-bound `Applied` proof with the source row; a deterministic predecessor mismatch commits an operation-bound `NotApplied` proof. Migration `0017` binds each proof to destination, scope and operation and rejects updates and deletes. The observer first reads this proof. For compatibility with an existing source row, it can also return `Applied` after an exact match of owner, scope, kind, content, content digest and observation time. No proof and no matching source identity remains `Indeterminate`; conflicting semantics is `Quarantined`, and read errors remain `Unavailable`. Mere absence never proves `NotApplied`. Queue or transport acknowledgement never proves terminal success. Migration `0025_kernel_operation_destination_insert_guard.sql` additionally rejects reinsertion of an existing full proof identity. It is included in the embedded migration sequence; the schema oracle and ordered migration expectation include its additional trigger.

The destination row and terminal proof use the same actual write transaction.
Its transition-attempt owner is acknowledged only after the real commit or
rollback returns successfully. Cancellation or failed settlement retains the
store fence; it does not manufacture a terminal proof.

Current-main `automation.taskflow` is a second producer-owned `OperationIntentV1` / final-use consumer with its own durable effect-dispatch lineage. It is not folded into the CognitiveStore transaction and does not make `kernel.operations` the owner of Automation facts.

`AgentdProductionWriterHost` is final-use-only. Targets are attached with a `FinalUseAuthority`, and product dispatch requires either an externally supplied signed grant or an `AgentdFinalUseGrantProvider` that receives the exact derived `FinalUseBinding`. The Agentd lifecycle accepts `AgentdProductionOperationRuntimeConfig` through `AgentdConfig::with_production_operations(...)`. Runtime construction attaches that configuration to the already recovered writer owner and its live verifier, retaining the same store fence and writer generation. It retains the host in `AgentdState` and registers the bounded operation reconciler as a required `RuntimeTasks` task. Each pass calls `reauthorize_pending(256)` before `reconcile(256)`. Reauthorization discovers only internally proved pre-boundary rejections and requests a fresh independently supplied grant; an issuer refusal does not fabricate authority or erase the original proof. Unknown entered outcomes never enter that retry path. `reconcile` itself only observes terminal state, preserving the Notes/Calculator old-destination selectors and bounded fair progress. Daemon shutdown cancels and joins the task, and required-task failure remains visible. Default process-environment startup supplies no production-operation configuration and never synthesizes authority, signing keys or a grant source.

Source composition is implemented; activation remains false until the separately governed authority, host and qualification gates are satisfied.

## Target-only design

The architecture remains a cross-owner saga, not a distributed ACID transaction: source atomic prepare -> durable outbox/claim -> final-use-authorized destination entry -> destination-owned dedupe/CAS/apply -> independent terminal observation -> source settlement.

Before any additional registered effect destination is activated, that destination must supply its own destination-owned dedupe/apply transaction and trusted terminal observer. Long-lived append-only lease/event/outbox history still requires a separately versioned segment/checkpoint compaction protocol with anti-resurrection evidence.

Target-host physical power-loss/storage qualification, independent acceptance, operator acceptance, canary, promotion and release are outside repository source implementation and remain separately governed.

## Known limits and non-claims

The in-memory `OperationLedger` and `Outbox` remain deterministic reference oracles; they are not persistence or authority boundaries. Their 16,384-record ceilings are reference-model limits only.

The integrated CognitiveStore profile is separately bounded at 100,000 operation/outbox identities per lease/shard and 400,000 event rows. Append paths reject exhaustion before visible mutation. These ceilings are engineering bounds, not proof that the target profile meets latency or storage objectives.

The standalone profile has a 100,000 pending-identity bound, at most 16 dispatch attempts, a 256-claim batch limit and a 60,000 ms lease bound. Its host, destination pool, current authority and terminal observer remain explicit caller inputs; library tests do not establish product enrollment.

Ordinary integrated-owner admit/outcome mutation uses targeted row/current-state checks after CognitiveStore open has performed integrity verification. Full append-only chain verification remains on open/reopen/recovery/audit and terminal lifecycle boundaries rather than every ordinary mutation. Physical history compaction is not yet implemented; deleting hash-chain rows in place is forbidden because it would destroy reopen/audit lineage.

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
- predecessor mismatch -> destination-owned immutable `NotApplied` proof;
- final-use binding mismatch before target entry;
- lost acknowledgement -> indeterminate -> observer-only terminal reconciliation;
- concurrent dispatch exclusion and owner-generation handoff;
- tamper/corruption fail-closed reopening;
- Automation final-use provider-at-most-once and durable recovery;
- Agentd lifecycle composition and reconciler cancellation through `RuntimeTasks`;
- standalone intent/outbox atomicity, safe lease takeover and indeterminate recovery;
- destination-domain write and dedupe receipt commit/rollback together;
- standalone migration checksum rejection, terminal tombstones and no resurrection.

The integrated Memory changes require final-candidate verification of the async active-effect fence and the full-identity no-reinsert trigger. The required revocation boundary is zero target entries before admission, and `DispatchInProgress` while an admitted effect is still active. Terminal observation must preserve the exact-row compatibility path and must not infer rejection from absence. These requirements are not new pass receipts.

Exact-head and deterministic synthetic-merge execution receipts remain separate evidence and must be current for the final PR head.

## Integration prerequisites

Before source qualification can advance, the exact final candidate must pass the Lane A truth/native suite, package compilation/tests, strict lint, formatting, repository/document/readiness gates and deterministic synthetic-merge qualification.

Before product activation, the selected host must additionally provide an enrolled production authority/grant source, destination adapters for the activated effect set, operational retention/alert policy and target-host crash/power-loss/storage evidence.

Independent semantic acceptance, operator acceptance, canary, promotion and release remain false until their separately governed evidence exists.
