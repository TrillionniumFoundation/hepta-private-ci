# objective.compiler technical development guide

<!-- BEGIN GENERATED OBJECTIVE.COMPILER STATUS -->
## Generated source-state status

This block is generated from `docs/modules/objective.compiler/CURRENT_STATE.json`. The manifest contains static source and policy facts only. Exact source-head, synthetic-merge and target-host observations are never hand-maintained here; they are emitted by the receipt-bound evidence projection named below.

- Manifest SHA-256: `8aa306955e08ed3fa1eeea04b50940ab8995e8c03ec65bec92c52df9daddf299`
- Core: `source_complete`
- Product composition: `default_authenticated_and_explicit_checkpointed_host_source_composed_not_activated`
- Semantic hardening: `default_compatibility_preserved_checkpointed_source_pending_exact_candidate_receipts`
- Qualification evidence policy: `dynamic_receipt_projection_required`
- Independent acceptance: `external_receipt_required`
- Canary/promotion/rollback: `source_policy_not_activated`
- Dynamic projection schema: `hepta.objective-evidence-projection.v2`
- Dynamic projection producer: `scripts/hepta-objective-evidence-project.py`
- Manual dynamic pass fields: `forbidden`

| Source claim | Value |
| --- | --- |
| `productionImplementation` | `false` |
| `accepted` | `false` |
| `activated` | `false` |
| `released` | `false` |

### Dynamic claims projected only from artifacts

- `sourceHeadQualification`
- `syntheticMergeQualification`
- `targetHostMeasurement`

### Required repository checks

- `Hepta objective admission qualification`
- `Hepta objective product composition / source-head`
- `Hepta objective product composition / synthetic-merge`
- `Hepta Lane D semantic conformance`
- `objective.compiler current-state projection`
- `Agentd objective product E2E`
- `strict objective clippy`
- `objective release guard`

### External evidence gates

- selected deployment target-host measurement and resource-policy acceptance
- independent semantic and security review
- operator acceptance
- canary observation
- promotion approval
- rollback authority validation
- release authority approval

<!-- END GENERATED OBJECTIVE.COMPILER STATUS -->

**Plan:** `HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN` v8.0.0

**Module:** `objective.compiler`

**Owner:** `intelligence-platform`

**Deputy:** `kernel-contracts`

**Lifecycle:** `target`

**Source status:** `existing_bound`

**Bootstrap work package:** `OBJ-0-OBJECTIVE-CONTRACTS`

This stable document is the implementation guide for `objective.compiler`. Normative identity, ownership, contract, data-authority and delivery facts remain in the canonical JSON registries. This guide explains how those facts are implemented and operated. Documentation readiness is not source implementation, activation, operator acceptance, promotion or release.

## 1. Identity, mission and ownership

Freeze each request into an immutable objective revision with explicit success predicates and hard constraints.

The primary owner `intelligence-platform` controls changes inside the declared target roots and is accountable for correctness, backward compatibility, test evidence and rollback. The deputy `kernel-contracts` independently reviews public contracts, authority checks, persistence, migrations, concurrency, resource limits and activation behavior. A work package may narrow this scope but may not widen it. Cross-owner changes require an explicit co-owner or a separate integration package.

Plane `domain`, kind `compiler`, state model `stateless` and architecture role `objective_compiler` define placement. The module may optimize locally, but cannot claim global optimality or absorb another module's durable facts.

## 2. Source binding and implementation status

Declared exclusive target roots:

- `codex-rs/hepta-objective`

Existing declared roots at this exact source snapshot:

- `codex-rs/hepta-objective`

Non-authoritative implementation evidence roots:

None.

Declared roots not yet present:

None.

`existing_bound` is a source-location fact. The declared roots above identify the source candidate. Dedicated closed-world inventory, focused tests, all-target compilation, strict lint and exact-head qualification remain required evidence surfaces; this source-location statement is not their execution receipt. This status does not activate `objective.compiler`, create a production caller, grant runtime or effect authority, issue independent acceptance, select or promote a candidate, or authorize release. Any later source move updates `MODULES.json`, `SOURCE_BINDINGS.json` and this guide in one candidate.

## 3. Boundary, responsibilities and non-goals

Direct dependencies:

- `platform.types`
- `cognitive.read`

Authoritative write domains:

None.

Explicitly denied capabilities:

- `runtime_objective_rewrite`
- `hard_constraint_mutation`

The module accepts only registered, bounded, versioned inputs. It rejects unknown critical fields and treats missing authority, stale revisions, scope mismatch and digest mismatch as hard failures. It never directly writes another owner's store. Cross-owner mutation follows local transaction, durable intent, outbox, destination deduplication, acknowledgement and fenced reconciliation.

Non-goals include becoming a general state store, bypassing the Codex execution spine, interpreting model prose as authority, minting an authority consumed by the same component, or converting qualification evidence into deployment authority. A façade may sequence modules but may not own their facts.

## 4. Internal architecture and component decomposition

The bounded components are:

- `input normalizer`
- `constraint validator`
- `deterministic compiler`
- `digest and receipt emitter`

Ingress validates identity, version, size, scope and revision before domain logic. The deterministic core receives typed values and is testable without network, filesystem or process-global state unless the module owns that boundary. State-bearing components use one transaction boundary per logical mutation. Publication occurs only after invariants and lineage checks pass.

Adapters translate one registered contract, verify final payload and grant immediately before the boundary, invoke one downstream capability, and map the observed terminal outcome. Queue acceptance or handler completion is never inferred as external success. Component interfaces support deterministic fixtures and fault injection.

Configuration is immutable for one process generation. Changes affecting authority, schema, compatibility, model identity, objective semantics or resource policy create a new revision or generation. Hidden mutable singletons, unbounded queues and implicit store fallback are prohibited.

### Multiscale DecisionCell integration target

Keep one immutable external task objective and legal action boundary for a cooperating organ and its cells. Local preferences, predicted confidence or trainable critics may change allocation, not redefine success. Joint action/parameter controls consume the declared inference/training/evaluation budget.

Required targeted tests: local reward goal drift, unsupported action classes, shared budget double charging and immutable objective revisions.

The shared contract and record design are in
[DecisionCell mechanics](../../learning/NEURAL_BIOMIMICRY_SPEC.md);
[organ composition](../../cns/TECHNICAL.md) defines the stable outer boundary.
This target does not change the current native implementation, source status or
product/activation evidence recorded below. No existing wire version is redefined.

## 5. Contracts, ports and compatibility

Produced contracts:

- `ModulePort::objective.compiler::intelligence.control`
- `ObjectiveFunctionV1`
- `RunStartSnapshotV1`

Consumed contracts:

- `ModulePort::cognitive.read::objective.compiler`
- `ModulePort::platform.types::objective.compiler`

Critical protocol schemas:

- `ObjectiveFunctionV1`
- `RunStartSnapshotV1`

Every producer validates output before publication and binds semantic fields into the declared digest scope. Every consumer validates version, bounds, producer identity, scope and digest before use. Compatibility is additive only where registered; unknown critical fields are rejected. Contract identifiers, meaning and authority interpretation cannot change in place.

`ObjectiveFunction` has two deliberately separate identities. `ObjectiveFunction::semantic_digest` is the compact owner-native compiler identity used by `RunStartSnapshotV1.objectiveDigest`; `encode_objective_function_v1` materializes the registered canonical JSON `ObjectiveFunctionV1` and computes a separate protocol-wire digest. The durable run-start v2 record binds both byte strings and both digests, and Agentd refuses legacy records without canonical protocol identity at final use. Tests cover exact canonical round trips, unknown/non-canonical JSON, native/protocol digest separation, maximum bounds and durable revalidation. Error mapping preserves rejected, unavailable, timed out, indeterminate, quarantined and terminally failed outcomes.

## 6. Data authority, persistence and migrations

Owned authoritative or rebuildable domains:

None.

Read-only data dependencies:

None.

For every owned domain, this module is the only authoritative writer. Mutations are revision- or generation-bound, idempotent for identical semantics and conflicting for a reused identity with different content. Records bind source identity, schema revision, logical sequence and lineage sufficient for correction, deletion and revocation.

Migrations are deterministic and checksum-bound. Store open verifies required schema objects and integrity constraints before reads or writes. Migration failure leaves a recoverable predecessor. Rollback across a schema boundary restores compatible state with the binary.

Projection domains rebuild from declared sources and publish complete generations atomically. Projections never become sources of truth. Retention and deletion preserve lineage and prevent resurrection through indexes, caches, artifacts or backup restore.

## 7. Runtime, concurrency and transaction model

The [current native implementation](../../../qualification/module-execution-dossiers/detail/objective.compiler.md#8-current-native-implementation) identifies the actual state owner, in-memory versus persistent surfaces, and lock/transaction boundary. Use that implementation scope when composing the module; target state-machine operations are identified in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/objective.compiler.md).

[Shared concurrency and transaction requirements](../README.md#shared-concurrency-and-transactions) apply at the corresponding owner boundary.

## 8. Failure semantics, recovery and rollback

Use the error/recovery path linked by the [current native implementation](../../../qualification/module-execution-dossiers/detail/objective.compiler.md#8-current-native-implementation) and the module-specific fault cases in the [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/objective.compiler.md). A source library or fixture cannot stand in for an unimplemented durable recovery or external reconciler.

[Shared failure, recovery and rollback requirements](../README.md#shared-failure-and-recovery) remain mandatory.

## 9. Security, privacy and threat controls

Owned threat entries:

- `objective_substitution`
- `success_predicate_downgrade`

The posture is least authority, bounded input, typed contracts, digest binding and independent evidence. Sensitive values are redacted or represented by digests at evidence boundaries. Credentials never enter general logs, learning datasets, prompt factors or cross-module receipts. Authority is operation-bound, final-payload-bound, short-lived and revocation-aware.

Negative tests cover denied capabilities, cross-owner writes, stale or revoked grants, replay with payload drift, unknown fields, oversize input, scope escape, untrusted instruction escalation and secret/provider leakage. Security review is mandatory for new effect boundaries, persistence, network, model invocation or authority semantics.

## 10. Performance, capacity and hot-path policy

The [module-specific implementation design](../../../qualification/module-execution-dossiers/detail/objective.compiler.md) specifies this module's algorithm, admission-safe aggregate ceilings and capacity fixtures. The exact Source-V1-to-native support boundary is recorded in [`SEMANTIC_SUPPORT.md`](SEMANTIC_SUPPORT.md); syntactically accepted source operators that lack a lossless native representation are deterministic rejections, not implemented compiler semantics. Target ceilings are not measured latency. Current native limits belong to [codex-rs/hepta-objective/src/objective_admission.rs](../../../codex-rs/hepta-objective/src/objective_admission.rs), [source_envelope_validation.rs](../../../codex-rs/hepta-objective/src/source_envelope_validation.rs) and the linked implementation components. The executable named-host procedure is [OBJECTIVE_TARGET_HOST_MEASUREMENT.md](../../readiness/OBJECTIVE_TARGET_HOST_MEASUREMENT.md) with recorder `scripts/hepta-objective-target-measure.py`; ordinary admission/compile and maximum-conflict extraction are measured separately.

[Shared performance and capacity requirements](../README.md#shared-performance-and-capacity) define the measurement/overload obligations for a selected host.

## 11. Observability and operations

Stateless compiler/admission library with a named product-source composition in Agentd. `ObjectiveRuntimeHost::submit` authenticates the signed structured request against current AuthBus trust, derives the owner-local admission context/profile/generation/fence, and calls `compile_and_publish_objective_run_v1`; the destination-owned `DurableRunStartJournal` synchronously persists the admission binding, objective semantic bytes and `RunStartSnapshotV1` before a non-abstain run reaches `AgentRunCoordinator`; initial journal creation also synchronizes the containing directory on Unix, while non-Unix directory-entry durability remains a selected-host qualification obligation. Restart recovery replays the journal and revalidates retained signatures against current trust. The compiler still owns no daemon or private objective database. This is source composition, not deployment activation. Unsupported language, resource exhaustion and infeasibility remain different outcomes; changing goal semantics requires a new authorized revision.

Current operating and state-format references:

- [docs/readiness/OBJECTIVE_COMPILER_EXECUTION.md](../../readiness/OBJECTIVE_COMPILER_EXECUTION.md).

[Shared observability and operations requirements](../README.md#shared-observability-and-operations) specify safe events and alert classes; concrete deployment thresholds require the selected host profile.

## 12. Verification and qualification

Current focused test sources (source references, not pass receipts):

- [codex-rs/hepta-objective/src/compiler_tests.rs](../../../codex-rs/hepta-objective/src/compiler_tests.rs); named case: `compilation_is_permutation_invariant`.
- [codex-rs/hepta-objective/src/feasibility_exhaustive_tests.rs](../../../codex-rs/hepta-objective/src/feasibility_exhaustive_tests.rs); named case: `all_three_action_graphs_match_truth_table_and_have_minimal_conflicts`.
- [codex-rs/hepta-agentd/src/objective_runtime_tests.rs](../../../codex-rs/hepta-agentd/src/objective_runtime_tests.rs); signed ingress, replay frontier, explicit revoked/stale owner-trust recovery rejection, generation/fence rejection and runtime handoff.
- [codex-rs/hepta-learning-ledger/src/run_start_tests.rs](../../../codex-rs/hepta-learning-ledger/src/run_start_tests.rs); durable append, exact replay, canonical protocol-digest validation, partial-tail recovery, acknowledgement-loss replay and semantic/protocol drift conflict.

In `codex-rs`, run `just test -p codex-hepta-objective`, plus the focused `codex-hepta-learning-ledger` run-start, `codex-hepta-intelligence` objective-run and `codex-hepta-agentd` objective-runtime tests. `.github/workflows/hepta-objective-admission.yml` executes those owner/caller checks, the exact-source verifier and measurement-recorder self-test. `.github/workflows/hepta-lane-d-semantic-conformance.yml` supplies cross-platform Lane-D package checks; the consolidated source workflow also carries `codex-hepta-objective` in this candidate. These commands/workflows are invocations and exact-candidate evidence surfaces, not permanent pass receipts.

[Shared verification and qualification requirements](../README.md#shared-verification-and-qualification) retain the source/merge, failure, compilation and independent-evidence obligations.

## 13. Implementation sequence and work packages

Applicable work packages:

- `OBJ-0-OBJECTIVE-CONTRACTS`
- `OBJ-1-OBJECTIVE-COMPILER`

The bootstrap package is `OBJ-0-OBJECTIVE-CONTRACTS`. Development, activation and evidence predecessor graphs are distinct and all are enforced. Contract-first work may run in parallel only with non-overlapping write paths and frozen semantics. Each PR records its bounded contracts, domains, denied authorities, resources, rollback and stop conditions. A coordinator-issued envelope is required only at the coordination boundary that consumes it; it is not additional permission for ordinary authorized repository work.

Source implementation completes only when the declared target root exists, public surfaces match registries, tests pass and exact-head plus merge-candidate evidence is current. Later planned packages may remain without invalidating documentation closure.

## 14. Activation, compatibility and retirement

Source composition now names Agentd's signed objective ingress and durable run-start owner path. Activation remains separate: the deployed Agentd identity, current AuthBus trust distribution, selected store/host profile, crash/restart/backpressure behavior and target-host performance receipts must be qualified before activation. Shadow/qualification callers and source-composed fixtures are not deployment evidence.

Compatibility adapters are temporary. Retirement requires all named callers migrated, no old-path use, oracle parity where required, rehearsed rollback and independent acceptance. Retirement preserves historical evidence and durable-record interpretability.

## 15. Definition of module completion

Documentation completion requires this guide, exact registry references and closed-world validation. Source completion requires code in the declared root and candidate tests. Composition requires a named caller. Qualification requires current exact-candidate evidence. Acceptance, selection, promotion and release are separate externally governed states.

For `objective.compiler`, this document grants no runtime, production, model, provider, tool, network, filesystem, secret, Matrix, fleet, acceptance, promotion or release authority.

### Work-package execution envelopes

#### `OBJ-0-OBJECTIVE-CONTRACTS`

- State: `source_implemented`; priority: `1`; parallel class: `contract_first_parallel`.
- Owner/deputy: `intelligence-platform` / `kernel-contracts`.
- Allowed write paths:
- `codex-rs/hepta-objective/**`
- `codex-rs/hepta-types/**`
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

#### `OBJ-1-OBJECTIVE-COMPILER`

- State: `source_implemented`; priority: `1`; parallel class: `contract_coordinated`.
- Owner/deputy: `intelligence-platform` / `kernel-contracts`.
- Allowed write paths:
- `codex-rs/hepta-objective/**`
- Development predecessors:
- `OBJ-0-OBJECTIVE-CONTRACTS`
- `MEM-0-TYPES`
- Activation predecessors:
- `P0.7B-B4-CALLSITE-PROOF`
- `OBJ-0-OBJECTIVE-CONTRACTS`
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

The canonical readiness overlay binds `objective.compiler` to primary lane `LANE-D-OBJECTIVE-VALUE`. The following implementation-level specifications are mandatory alongside Sections 1–15:

- [`RDY-SRC`](../../readiness/SOURCE_BASELINE_AND_BRANCH_POLICY.md)
- [`RDY-PAR`](../../readiness/PARALLEL_DEVELOPMENT.md)
- [`RDY-OBJ`](../../readiness/OBJECTIVE_COMPILER_EXECUTION.md)
- [`RDY-NDU`](../../readiness/NDU_SYSTEM_EXECUTION.md)

Owned readiness protocols:

- `ObjectiveCompileReceiptV1`
- `ObjectiveConflictReceiptV1`
- `ObjectiveConstraintSetV1`
- `ObjectiveSourceEnvelopeV1`

Consumed readiness protocols:

- `ParallelLaneEnvelopeV1`

Ordinary authorized coding identifies the Git baseline, relevant contracts, owned paths, mandatory fixtures, deterministic fallback and rollback. A runtime coordinator admitting an envelope still verifies its current `CanonicalSourceReceiptV1`, frozen contract/readiness digest, expiry and zero authority delta; manually issuing an envelope is not a separate permission gate for ordinary repository work. This overlay does not change activation, acceptance, selection, promotion or release.

## 17. Source implementation evidence requirements

The bootstrap source-location obligation for `objective.compiler` is implemented by work package `OBJ-0-OBJECTIVE-CONTRACTS` in:

- `codex-rs/hepta-objective`

The existing source workflows declare closed-world inventory, package tests, all-target compilation, lint and clean tracked-state checks. This section records the source location and required evidence. It is not a pass receipt. Results must name the actual source commit and tree, selected scope, tool versions and completed commands. Source review alone grants no runtime, effect, independent-acceptance, activation, merge, promotion or release authority.

### RunStart rotation writer fence

The explicitly configured checkpointed owner uses the separate
`codex_hepta_learning_ledger::checkpointed_run_start` namespace. Its directory writer lease remains held while an active journal is closed, renamed, recreated or compacted. The original same-process and cross-process competing-writer cases remain part of that component's test scope. The cross-process child must select its actual, uniquely named test and report one executed test; zero-match completion is not evidence.

The store validates compacted summary counts and lengths before allocation and keeps the acknowledged checkpoint, sequence and chain bound through recovery. A temporary path may be removed after a failed append only when this writer created that temporary file. A create-new collision does not authorize deleting another owner's file.

These rules describe the explicit store. They do not change the default
`run_start` journal or its retained-reader interfaces. Source cases and local filesystem observations do not establish target-host acceptance.

## Admission-proof persistence and recovery contract

### Explicit namespace and owned storage

The default `DurableRunStartJournal`, existing ObjectiveStart route, objective-history readers, retained file descriptors and Initial Root remain on their current interfaces. Enabling checkpointed storage requires the new paired profile/checkpoint configuration and the explicit checkpointed route. The host uses the literal child directory `checkpointed-objective-run-start-v1`, binds the actual State identity and selected profile, and retains the canonical home, parent and root directory identities. It rejects replacement of those directories and refuses an existing default `journal.bin` at this boundary.

The checkpoint owner uses its own typed domain and current compare-and-swap frontier. A Rust namespace by itself is not storage separation: neither an arbitrary supplied path nor a default store is accepted as this owned root. A different profile must not reset a checkpoint, discard consumed messages or rewrite historical proof bytes. Such a change requires an independently authorized, anti-rollback-preserving owner migration; the source recovery path does not perform one.

The segmented store can retire expired full payloads while retaining authenticated sequence, digest, deadline, generation and fence summaries. That summary is not a complete historical RunStart record. It cannot supply the profile/objective/hard-constraint/conflict values required by current history, recreate an original initial request, or replace a retained O_RDONLY descriptor and its original prefix/frame coordinates. Default history does not erase records merely because they are now expired or revoked.

### Proof-bearing compile and durable publication

`ValidatedAdmissionProfileV1` owns the validated immutable profile. The explicit authoritative admission returns a non-cloneable proof-bearing compile result. Downstream code receives neither a public raw admitted-source constructor nor publication authority reconstructed from matching digests.

`ObjectiveAdmissionProofV1::canonical_bytes()` exports the frozen domain
`hepta.objective.admission-proof.v1` followed by five 32-byte digests: source envelope, profile, authenticated context, compiler contract and admitted source. These are 194 integrity bytes. The proof digest hashes exactly those bytes. Export does not repeat admission, solve feasibility, publish a record, or turn evidence into an effect capability.

The explicit intelligence facade persists those exact bytes and their digest in the checkpointed RunStart transaction. The ledger integrity wrapper has private bytes and rejects unknown versions, zero identities, wrong length, trailing bytes and digest drift. It is not the opaque compiler capability. Run record V3 and conflict record V2 add the proof digest and canonical bytes immediately after the admitted-source digest; the existing frame chain, external checkpoint and publication acknowledgement bind the added 226 bytes. Enclosing profile and admitted-source identities must agree.

Older records remain inspectable without silently manufacturing a proof or changing their original encoding. New proof-bearing append requires the proof. Runtime admission also rechecks current profile/compiler contract, live trust, deadline, generation and fence. Exact retries use the original durable proof and receipt; a later clock is not permission to recompute historical authentication evidence. Compacted payloads are not reconstructed from an index.

The current source-composed checkpointed host calls the shared typed publication validator after durable publication and before runtime entry. It verifies the stored native bytes/digest, canonical protocol bytes/digest/revision, disposition and proof binding, repeats current admission checks, and consumes the existing compiled result without another hard-feasibility solve. The six original changed-identity variants and eight original assertions remain attached to that production validation boundary. This does not by itself prove that every independent canonical/finite/circuit owner path uses the same integration.

### Deadline and replay compatibility

The existing public raw and authenticated `encode_objective_function_v1` compatibility paths continue to reject deadlines that are not exact milliseconds. The default runtime keeps its current ceiling conversion. The new proof-bearing projection and explicit checkpointed runtime entry instead use the same conservative millisecond floor. For a deadline of 1,000,001 microseconds, the explicit projection is 1,000 milliseconds; the old encoder still returns its precision error. No new mode may gain the default 1,001-millisecond interval through a transient record projection.

Default scalar conflict extraction retains its original full-set linear deletion order and published-receipt replay behavior. Two independently contradictory axes can have different inclusion-minimal cores: the explicit deterministic API's choice is not substituted into an old default receipt. Replay validates an actually issued compatible receipt; an arbitrary stored digest cannot choose the result.

The proof-bearing compiler contract names the conservative Q32 confidence conversion. Current context revalidation must match the stored contract and profile while retaining the original proof. Predecessor proofs may remain inert for inspection; recovery and retry do not upgrade or overwrite them.

### Explicit runtime and protocol binding

The additive checkpointed protocol payload nests the unchanged
`ObjectiveRunAdmission` under `admission` and carries an optional
`ObjectiveRunExecutionBinding` under `execution`. The binding's eight fields are request digest, objective digest, body digest, artifact-set digest, authority epoch, generation, fence digest and deadline milliseconds. All come from the same actually admitted record and coordinator observation, not from client reconstruction.

The old admission fields, optional frozen-credit preview, old request variants and old client entrypoints remain unchanged. The explicit compatibility ingress rejects mixed frozen-credit claims and conflicting owner configuration. Canonical composition requires its dedicated typed preparation path and separately configured owner inputs; a transient default-record projection does not establish that integration. Its new route does not inherit an unrelated Circuit transport-deadline exception. An unavailable or rejected runtime result remains distinct from successful execution.

Current process spawn identity and lifecycle generation are also distinct. The ordinary Starting N to Running N+1 transition does not permit substituting spawn N for a live publication's generation and durable fence. Context attachment, current run revision, trust and the shorter remaining deadline are checked at their existing final-use boundaries.

## Explicit qualification and evidence scope

The default package command remains `just test -p codex-hepta-objective`.
Conditional legacy API cases require the existing explicit
`qualification-legacy-compile` feature; ignored measurements are not counted as selected default tests. Whole-package execution keeps automatic targets and derives its actual count from the completed report.

The measurement recorder builds outside sampling through the current just/nextest entry, preserves complete Cargo and binaries metadata and verifies the selected package, target and executable. The sampled invocation reuses those exact metadata files and requires one real named PASS plus one unambiguous one-test summary. It rejects zero-match success. CPU, RSS, page faults and context switches include the stated nextest runner overhead and are not labelled numerically equivalent to the historical direct-binary sample.

The static current-state manifest has no dynamic pass fields. Source-head, deterministic synthetic-merge and selected-host outcomes are projected only from observed receipts and unchanged retained logs. The exact workflow preserves its original platform, 90-minute job limit and 1,800-second per-command limit while binding the existing integration ref or explicit immutable manual input. Tool supply does not replace the repository test runner.

A configured source path, accepted source review, generated documentation, old test result or temporary compatibility projection is not a deployment, activation, independent acceptance or release receipt.
