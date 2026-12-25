# objective.compiler: implementation design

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

Parent: `docs/modules/objective.compiler/TECHNICAL.md`. Lane: `LANE-D-OBJECTIVE-VALUE`.
Status: source candidate and authenticated Agentd product-source composition implemented; exact-head/synthetic-merge qualification, named target-host observation, independent acceptance and activation remain separate. Common requirements: `../EXECUTION_SEMANTICS.md`, `../TECHNICAL.md`, `docs/readiness/OBJECTIVE_COMPILER_EXECUTION.md` and `docs/contracts/OBJECTIVE_ERRORS.json`.

## 1. Source and work envelope

Root: `codex-rs/hepta-objective`. Packages: `OBJ-0-OBJECTIVE-CONTRACTS`, `OBJ-1-OBJECTIVE-COMPILER`. Exact operation-to-symbol and test mappings are in `docs/modules/objective.compiler/IMPLEMENTATION_MAP.json`.

This candidate changes no authority or effect ownership. The compiler remains stateless for domain facts. The named caller is Agentd `ObjectiveRuntimeHost::submit`: a signed AuthBus objective is authenticated against current trust before the owner-local admission context is constructed; `compile_and_publish_objective_run_v1` then appends the immutable admission binding, canonical objective semantic bytes and `RunStartSnapshotV1` to the destination-owned `DurableRunStartJournal` before a non-abstain run reaches `AgentRunCoordinator`. Exact replay is idempotent; same-run semantic drift conflicts; restart recovery revalidates retained authentication against current trust.

## 2. Native operations and contract details

The implemented path is:

```text
decode_source_envelope_json_v1(bytes)
ObjectiveSourceEnvelopeV1::validate_structure()
canonical_objective_intent_digest_v1(envelope)
admit_objective_v1(envelope, profile, authenticated_context)
compile_admitted_objective_v1(admitted)
  -> compiler::compile(native_envelope)
     -> scalar_adapter::scalar_conflict(...)
        -> check_feasibility_v1(grammar, atoms, deterministic_budget)
```

Admission validates source authentication, principal scope, schema, normalization, profile, source and intent digests before mapping every losslessly representable field. Unknown or unrepresentable semantics fail closed. The opaque `AdmittedObjectiveV1` type prevents ordinary downstream code from entering the compiler with a caller-constructed legacy envelope; the old raw compiler surface is available only behind the explicit `qualification-legacy-compile` Cargo feature. The admission receipt and compiler output carry no effect authority.

`abstain` is intrinsic and confirmation-free. A request cannot forbid or confirmation-gate it. An empty caller legal-action set is valid and produces `ExplicitAbstain`. The compiled action ceiling is 128 including abstain: at most 127 caller actions when abstain is implicit, or 128 when the caller supplies the valid intrinsic action explicitly.

## 3. State, identity and publication

The compiler owns no durable store. Its pure output binds request, principal, source, schema, selected profile, hard constraints, legal actions, success and terminal predicates, evidence requirements, resource/risk policy and native semantic digest. `encode_objective_function_v1` separately materializes the registered canonical JSON contract and protocol-wire digest. The Agentd product-source path publishes both identities through the destination-owned durable run-start v2 journal together with ingress authentication and `RunStartSnapshotV1`. The journal syncs each framed append before in-memory publication, uses exact run identity for idempotent replay, rejects native or protocol semantic reuse as conflict and supports bounded recovery; legacy v1 records are read-compatible but fail closed at Agentd final use. The deployed host and its external anti-rollback/backup policy remain activation concerns.

A typed hard conflict produces `ObjectiveConflictReceiptV1`. `CompileDisposition::ExplicitAbstain` is a successful non-error outcome in which abstain is the sole legal action. Stable error meanings are generated from `docs/contracts/OBJECTIVE_ERRORS.json`; Markdown or Rust code may not locally redefine a code.

## 4. Deterministic algorithm and complexity

Decode and normalize bounded fields, authenticate source, map registered units/IDs and stable-sort all sets. Source V1 maps only losslessly representable scalar `eq/lte/gte` hard semantics into the native scalar compatibility IR; strict/set operators fail closed. The direct typed feasibility API is richer and supports finite-enum intersection, positive action implications and immutable identities. Infeasible hard atoms use deterministic deletion filtering and return an inclusion-minimal conflict set.

Normalization and canonical sorting are `O(n log n)`. A feasibility oracle has profile cost `C(n)`. Inclusion-minimal conflict extraction performs at most `n+1` oracle calls and `O(n C(n))` work. These paths have separate CPU, wall-clock and metric budgets. Exhaustion preserves every original hard constraint and returns unavailable.

## 5. Capacity and performance profile

Pilot bounds are 256 KiB raw input, **246 source constraints + 10 generated resource/risk constraints = 256 native hard constraints**, **128 aggregate success/terminal/evidence predicates**, 64 soft dimensions, 127 caller legal actions without explicit abstain, 128 source/compiled actions when abstain is explicit, and 257 conflict-oracle calls. No network or synchronous central RPC occurs in the deterministic compiler path.

Latency claims require a named host, compiler, build profile, input class and exact source. `scripts/hepta-objective-target-measure.py` plus `docs/readiness/OBJECTIVE_TARGET_HOST_MEASUREMENT.md` provide an exact-source release-mode recorder with separate ordinary authenticated-admission and maximum-conflict p50/p95/p99 measurements. The harness is source-implemented; no target-host result is claimed until it is run on the selected host profile. A normal successful compile measurement cannot be reused as a conflict-extraction measurement.

## 6. Concrete verification cases

- `OBJ-DETAIL-01`: disjoint scalar intervals produce an inclusion-minimal conflict and remove irrelevant atoms.
- `OBJ-DETAIL-02`: equivalent reordered inputs produce identical semantic digests.
- `OBJ-DETAIL-03`: unsupported language or oracle exhaustion never weakens the legal set.
- `OBJ-DETAIL-04`: principal network prohibition dominates task text.
- `OBJ-DETAIL-05`: intrinsic abstain cannot be forbidden or confirmation-gated.
- `OBJ-DETAIL-06`: 127 caller actions plus implicit abstain compile to 128; 128 without abstain reject.
- `OBJ-DETAIL-07`: source, schema, profile, normalization or intent digest mismatch fails before native compile.
- `OBJ-DETAIL-08`: 247 source constraints reject before native expansion; success+terminal+evidence aggregate above 128 rejects.
- `OBJ-DETAIL-09`: signed objective ingress is authenticated against current AuthBus trust before admission context construction; restart reconciliation revalidates retained authentication.
- `OBJ-DETAIL-10`: `OBJ-E007` retry is variant-specific rather than code-family-wide.
- `OBJ-DETAIL-11`: canonical `ObjectiveFunctionV1` round-trips exact bytes and its protocol digest is distinct from the native semantic digest.
- `OBJ-DETAIL-12`: partial tail recovers only to the last complete frame; acknowledgement loss replays idempotently; same-run protocol drift conflicts.
- `OBJ-DETAIL-13`: generation/fence drift and legacy records without canonical protocol identity fail closed before runtime admission.
- `OBJ-DETAIL-14`: recovered signed authentication is rechecked against owner trust; revocation and key-epoch rotation reject the retained record.

Native test files and symbols are registered in the implementation map. A green fixture proves only the tested source boundary; it is not a production-caller or efficacy receipt.

## 7. Integration, rollback and capability ceiling

Compile before adaptive selection. NDU and Control consume the frozen objective but cannot mutate its hard constraints, observer requirements or legal effects. Rollback reuses a prior objective only when request/principal compatibility and current revocation checks pass; otherwise it starts a newly authorized run or abstains.

The candidate issues no model/provider/tool/effect/secret/fleet/acceptance/promotion/release authority. It does add a bounded runtime-objective **source composition** in Agentd, but deployed product activation, current-host trust/store qualification, independent review and exact-head/synthetic-merge workflow success remain separately governed.

## 8. Current native implementation

- **Implemented entrypoints:** `admit_objective_v1` / `compile_admitted_objective_v1` / `admit_and_compile_objective_v1` in [codex-rs/hepta-objective/src/objective_admission.rs](../../../codex-rs/hepta-objective/src/objective_admission.rs); `check_feasibility_v1` in [codex-rs/hepta-objective/src/feasibility.rs](../../../codex-rs/hepta-objective/src/feasibility.rs); product caller `ObjectiveRuntimeHost::submit` in [codex-rs/hepta-agentd/src/objective_runtime.rs](../../../codex-rs/hepta-agentd/src/objective_runtime.rs); canonical protocol projection `encode_objective_function_v1` in [codex-rs/hepta-objective/src/objective_function_v1.rs](../../../codex-rs/hepta-objective/src/objective_function_v1.rs); durable publication `compile_and_publish_objective_run_v1` in [codex-rs/hepta-intelligence/src/objective_run.rs](../../../codex-rs/hepta-intelligence/src/objective_run.rs).
- **State and recovery:** The compiler remains stateless. Agentd authenticates signed ingress against current AuthBus trust, and the destination-owned `DurableRunStartJournal` persists ingress authentication, admission binding, owner-native semantic bytes/digest, canonical `ObjectiveFunctionV1` bytes/protocol digest, runtime body binding and `RunStartSnapshotV1`; exact replay is idempotent, native/protocol drift conflicts, incomplete unacknowledged tail recovery is bounded, acknowledgement-loss replay is idempotent, generation/fence drift fails closed, and retained authentication is revalidated before runtime rehydration.
- **Source tests:** [codex-rs/hepta-objective/src/objective_admission_tests.rs](../../../codex-rs/hepta-objective/src/objective_admission_tests.rs), [codex-rs/hepta-objective/src/feasibility_exhaustive_tests.rs](../../../codex-rs/hepta-objective/src/feasibility_exhaustive_tests.rs), [codex-rs/hepta-learning-ledger/src/run_start_tests.rs](../../../codex-rs/hepta-learning-ledger/src/run_start_tests.rs), [codex-rs/hepta-intelligence/src/objective_run_tests.rs](../../../codex-rs/hepta-intelligence/src/objective_run_tests.rs), [codex-rs/hepta-agentd/src/objective_runtime_tests.rs](../../../codex-rs/hepta-agentd/src/objective_runtime_tests.rs). These are source identities; pass/fail remains exact-candidate workflow evidence.
- **Implementation and operating references:** [docs/readiness/OBJECTIVE_COMPILER_EXECUTION.md](../../../docs/readiness/OBJECTIVE_COMPILER_EXECUTION.md), [docs/modules/objective.compiler/IMPLEMENTATION_MAP.json](../../../docs/modules/objective.compiler/IMPLEMENTATION_MAP.json).
- **Remaining work:** obtain current exact-head and deterministic synthetic-merge green receipts for the canonical branch; run ordinary and maximum-conflict measurements on the selected target-host profile; qualify crash/restart/backpressure and deployed trust/store ownership there; retain independent semantic acceptance and activation/release as external gates.

## 9. Explicit checkpointed owner composition

Sections 1–8 retain the existing authenticated/default journal composition.
The additive checkpointed path is selected explicitly; it does not replace
`ObjectiveRuntimeHost`, the default `run_start` namespace, retained historical
readers, Initial Root, or the current canonical/finite/circuit owners.

The source-composed path is:

```text
CheckpointedObjectiveRuntimeHost::open
-> State/profile-bound owned child root
-> independent typed checkpoint owner
-> frozen ValidatedAdmissionProfileV1

CheckpointedObjectiveRuntimeHost::submit
-> current signed AuthBus authentication
-> fresh owner-observed admission context
-> checkpointed_objective_run::compile_and_publish_validated_objective_run_v1
-> compile_authoritative_objective_v1
-> ProofBearingObjectiveCompileV1
-> encode_proof_bearing_objective_function_v1
-> checkpointed_run_start durable RunStart V3 or conflict V2
-> external checkpoint acknowledgement
-> typed stored-publication validation and current admission
-> explicit abstain or the checkpointed runtime entry
```

A compiled compatibility result nests the unchanged admission receipt and an
optional eight-field execution binding. The binding comes from the same
admitted durable record and runtime observation. It does not grant context,
provider, tool or effect authority, and the client does not reconstruct it.

### Storage and historical-read boundary

The host owns the literal child directory
`checkpointed-objective-run-start-v1`. It binds the actual State identity and
profile, retains home/parent/root directory identities, checks them again at
submit and reconcile, and rejects a default `journal.bin` at this boundary.
The checkpoint has a separate typed domain and compare-and-swap frontier.
Changing a profile is not permission to reset a checkpoint or replay consumed
message identities.

The writer lease covers rotation and compaction. Compaction can retain
authenticated index summaries after expired full payloads are retired. Those
summaries cannot reconstruct the complete RunStart record required by default
objective history or Initial Root. No new file, active segment or summary may
stand in for a retained original descriptor, prefix and frame coordinate.
The default history continues to preserve records independently of present-day
expiry or revocation.

### Proof, time and replay compatibility

The frozen admission proof contains its domain and five exact digests.
RunStart V3 and conflict V2 bind that historical proof in the same durable
transaction. Recovery preserves old byte versions and does not manufacture a
compiler capability or a current grant from integrity bytes.

The shared typed publication validator consumes the stored compiled result
after publication. It checks native and protocol bytes/digests, protocol
revision, disposition, source/profile/compiler/admitted-source identities and
fresh admission. The six original changed-identity mutations and eight
assertions remain associated with this real host boundary. It does not run a
second hard-feasibility solve or publish a replacement record.

Default public raw/authenticated protocol encoders keep their exact-millisecond
precision rejection and the existing runtime keeps its ceiling conversion.
The proof-bearing projection and the explicit checkpointed entry share a
conservative millisecond floor. Default scalar conflict extraction also keeps
its original full-set deletion order and genuine published-receipt replay.
The new deterministic API is not substituted into old default receipts.

The default canonical owner and a checkpointed typed canonical composition are
distinct contracts. A compatibility runtime projection alone does not connect
the current canonical/finite/circuit/current-objective owners. Such a
composition must supply its dedicated typed provenance and authenticated
provider inputs, preserve the original cutoff, and retain current final-use
checks; a runner alone is not an installed provider.

### Original qualification scope

Existing default package tests remain whole-package commands. The
`qualification-legacy-compile` feature and ignored measurement cases remain
explicit, separate selections. The original lifecycle, cross-process writer,
non-regular-file platform branches, rollback/checkpoint and recovery oracles
are retained; inventory is not a runtime pass receipt.

The exact-candidate recorder keeps source-head and synthetic-merge observations
separate. The resource recorder retains complete Cargo/binaries metadata and
invokes the original just/nextest path with one exact ignored sample. Reported
resource usage includes that declared runner overhead. Source review and these
documentation changes do not supply host measurement, independent acceptance,
activation or release evidence.
