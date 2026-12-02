# Native terminal-permutation program owner and qualification interface

Status: DESIGN_ONLY; no implementation, model execution or artifact publication is authorized or reported by this document. It is the runtime companion to the mathematical contract at private commit 36c0cd1ff92bcc31b4d54dba393f5cd4bb17bafc, qualification/wsp_analytic_terminal_permutation_20261202/DESIGN.md, SHA256 3df1a489d17f2fb938829f8196b743ac8eb3cc87d560ecf06291751c1e67be48. All old 08/f4 source and evidence remain frozen.

## 1. Closed structural program

Mathematical profile:

    hepta.joint-renewal.normalized-terminal-permutation-guard.v1

New owner profile (proposed):

    hepta.terminal-permutation.program-owner.v1

This program holds the original 4324 network words, physical tables, decoder and entire original container unchanged. It may exchange only the already computed terminal score words at indices 4 and 5. The decision uses the actual native EncodedPrediction.bank[7] and existing NormalizedLaw::endpoint. This is a decoder-structure change, with zero neural-parameter edits. It is not a TensorPatch, a 4373 extension, a fresh B head or a pure parameter-only repair.

The complete rule is the peer mathematical contract: finite baseline scores; current legal mask; ascending-index strict-greater argmax; return the entire baseline array if its winner is not 4/5, if the two terminal values are numerically equal, or if a valid normalized band does not strictly establish the opposite direction. Otherwise move the two original words without arithmetic on them. Signed-zero-only differences therefore KEEP. No caller-provided code, hidden vector, scores, action, posterior, bounds, graph, masks, threshold, PASS flag or arbitrary operator parameters enter the handler.

The baseline winner may be computed once and passed as an internal typed value. The runtime must independently ensure it was derived from the same score words/mask. This is not a wire-level action input. The normalized-law object is constructed once per admitted model, where source semantics permit; the state-dependent history enclosure remains checked at each eligible terminal state. No unqualified cache changes the theorem or cost claim.

## 2. Concrete source layout and reuse

The implementation would start in a new isolated branch from the qualified f4 owner source, never modify the archived 08 or f4 working trees.

Proposed files in TrillionniumFoundation/hepta-runtime:

| File | Responsibility |
| --- | --- |
| src/mcp/weight_semantic/terminal_permutation.rs | Closed score-word transformation, typed diagnostic decision, structural arithmetic identity and pure boundary tests. |
| src/mcp/weight_semantic/policy.rs | A private Candidate/Evaluator::TerminalPermutation arm, same original encoder, existing full normalized Delta evaluator, and typed research audit retention. Existing network/gauge arms retain their algorithms. |
| src/mcp/weight_terminal_permutation.rs | Strict request DTOs; profile/source identity; bounded creator/guard orchestration and research-only export. |
| src/mcp/weight_artifact_program.rs | Separate private structural-program artifact schema, publication owner, reader and nonserializable capability. Child of existing weight_artifact solely to reuse descriptor/lock/publication helpers. |
| examples/weight-terminal-permutation-research.rs | Explicit runtime-config qualification entry, creator/guard identities, one-world audit and fixed pooled guard; no service startup or active pointer. |
| sibling focused tests and a source map | Decoder boundaries, full-policy refusal/acceptance, owner/cancellation and registration checks. |

The actual existing fs helpers are private_directory, verify_private_directory, lock_store, create_private, rename_exclusive and unchanged under weight_artifact, with rea_files bounded descriptor reads and parse_unique_json. A child module may reuse those primitives; it must not reuse generic TensorPatch manifests or enlarge their limits.

A new private mathematical admission entry accepts only the original checkpoint and the compiled program kind. Program before/after parameter vectors may be equal for diagnostics, but the structural kind remains explicit and is never routed through generic patch derivation. Raw-law comparison of this normalized-only arm must reject explicitly. The old raw/gauge/network tools retain their own admitted variants.

Current policy::nodes already obtains one baseline encode_prediction per state and can share it with the new arm. Add a separate typed audit variant rather than coercing the new record into confidence_gauge::AuditRow. replay_gauge must still return only its original type. No duplicated encoder, hidden-state reconstruction from archived NumPy, teacher_posterior or second sigmoid is needed for the candidate.

The exact compiled implementation digest must bind the new controller/operator/owner, shared lib.rs/policy.rs/b49.rs/policy_interval.rs/policy_normalized.rs, parsing/descriptor/effect-fence dependencies and closed manifest serializer. Extending shared source changes its source hash, even if previous arms remain algorithmically identical; the historical binary's qualification is not transferred to the new binary.

## 3. Structural artifact, immutable model and restoration

Proposed store: state_dir/weight-program-artifacts-v1. Schema: hepta.weight.structural-program.v1. Artifact IDs: wsp1_ followed by a domain-separated SHA256 over canonical manifest fields excluding artifact_id.

Each artifact owns a byte-for-byte copy of the authenticated original model and a strict manifest. Two compiled program kinds are admitted:

- BaselineDecoderV1: exactly the original decoder.
- NormalizedTerminalPermutationV1: exactly the closed rule above, with the baseline artifact ID as its restoration target.

The candidate and baseline artifacts contain identical complete model bytes. Separate immutable artifacts deliberately avoid hardlink assumptions and avoid manufacturing a nonempty tensor patch. Their identities differ because their program semantics differ. A pair receipt binds both IDs; it does not create a serving model pointer.

A manifest binds schema/ID, creator profile and implementation, compiled program kind and operator implementation, original workspace source identity, complete model SHA256 and byte length, checkpoint JSON digest, unchanged network/table/decoder digests, baseline or restoration identity, numerical admission version, normalized-law profile, State/public semantics, action-index/tie contract and zero changed neural words. The creator derives every constant from compiled code.

The scientific cohort and observed cost are not mutable program parameters. Their identities belong in separate qualification receipts so artifact identity has no cycle through an evaluation result. No caller can supply a destination, arbitrary manifest, program bytes, posterior calibration, source root or replacement model payload.

Both model and manifest are read back completely. The owner re-derives IDs, validates fixed constants and compiled kinds, verifies the original full-container bytes and all protected words, and verifies the candidate's restoration link. A reader returns a private PinnedStructuralProgram capability; only this owner constructs it. The guard can read exactly the verified artifact directory through this capability, not the whole runtime state directory.

Program restoration means returning to the authenticated BaselineDecoderV1 artifact and verifying its exact model/program binding. Reapplying the adaptive candidate transform is not the inverse: it always interprets original baseline scores and is not specified as an arbitrary-score involution. Restoration is also not truncation of 4373 words and not an inverse tensor delta.

No active production pointer changes. Receipts use program_restoration_artifact_verified, original_model_bytes_preserved and production_activation_supported=false; they must not say a serving model rolled back merely because the baseline artifact exists. Any future session-mode restoration, post-activation monitoring or crash compensation must be explicitly implemented and qualified, not inferred.

## 4. Publication and ownership protocol

Two MCP tools are proposed:

1. weight_terminal_permutation_program_create: authenticates an allowed original workspace base plus exact checkpoint JSON and creates/verifies the baseline/candidate program pair. It performs zero model forwards. Exact idempotent retry verifies both complete final artifacts and returns the same IDs.
2. weight_terminal_permutation_guard: accepts the candidate_program_artifact_id, derives the baseline restoration artifact from its verified manifest, and accepts the original source binding and 1..128 public schedules, the fixed quality contract, a declared one-time cost and minimum gain. Plan mode is read-only. Qualification/roundtrip mode verifies the immutable candidate and its baseline restoration artifact around the complete normalized evaluation. It cannot accept arbitrary program kinds or mutate weights.

The strict initial DTOs are proposed as follows; every schema denies unknown fields and duplicate JSON keys:

    CreateParams {
        profile, expected_implementation_sha256,
        base_path, expected_base_sha256,
        checkpoint_json, expected_checkpoint_sha256
    }

    GuardParams {
        operation: Plan | Roundtrip,
        profile, expected_implementation_sha256,
        candidate_program_artifact_id,
        base_path, expected_base_sha256,
        checkpoint_json, expected_checkpoint_sha256,
        worlds: Vec<World { public_json, expected_public_sha256 }>,
        declared_edit_cost, minimum_gain
    }

The guard derives the baseline target solely from the authenticated candidate manifest; no caller-selected restoration path or arbitrary pair ID is accepted. A BaselineDecoderV1 artifact cannot be supplied as the candidate kind. A creator receipt may expose a derived pair digest for evidence, but that digest is not a source capability.

The guard's operator is fixed, so no candidate JSON or weight-radius override is needed. Report parameter displacement zero as a structural fact, never as unchanged policy. The old 4324/4373 handler request schemas remain independent.

Reuse the established retained effect-owner pattern. One admission spans any new program publication and final verification; a dropped caller does not abandon admitted publication or its final receipt. Registration must include schema/tool inventory, weight tool visibility, effect-owner classification/fence tests, resource admission, example/package allowlist and source projection. Historical REA rows/claims remain unchanged.

Conservative store bounds are independently fixed at 128 artifact directories and 512 MiB including pending stages, at most 3 MiB per model and 64 KiB per manifest. A new pair reserves two entries/complete bytes before publication. Generic Standard1024 and typed4324 patch budgets are untouched.

For each artifact: confine/open/authenticate the source descriptor; create/verify the private store and exclusive lock; verify any existing deterministic final ID; create-new 0600 files in a private 0700 pending directory; fsync model/manifest/stage; recheck complete source identity; rename without replacement; fsync parent; re-open and verify complete bytes and ID. Ordinary cleanup removes only this operation's known unpublished stage.

Publishing the baseline and candidate as two separate immutable artifacts can leave a valid baseline-only prefix if the second publication fails. The receipt must preserve that prefix; the retry may reuse it after full verification. No active model has switched. Unknown pending stages remain quota-counted evidence. This design makes no untested multi-object atomicity or process-crash reconciliation claim.

## 5. Exported native observations and quality

A research row derives from one actual native encoder call and contains:

- Canonical State key and SHA256, State fields and legal mask.
- Baseline H49/head words when requested for comparison with old08; baseline six score words and final six score words.
- Raw bank[7] word; optional normalized endpoint lower/upper words, present exactly when the lazy gate ran.
- Baseline/final action, numeric terminal-equality flag, KEEP reason or certified direction.
- Indicator counts for baseline body, added body/head/sigmoid, cheap predicate, normalized interval gate, swap and decoder passes.
- Original terminal words and their final positions, exact unchanged 0..3 verification.

No band is fabricated for a nonterminal early return. Admitted band ambiguity is KEEP; a failed numerical/profile/history check is an error. All nonfinite scores are errors. Each row is keyed by semantic State, not batch position.

For independent recurrence auditing, a separate research-only graph export may include the actual source-bound normalized branch interval endpoints, successor keys and fee words already constructed by policy::nodes. It adds no model input or forward. Independent exact-binary-rational recomposition can check Delta/gap propagation and byte invariants without silently row-normalizing the old raw graph. Such an audit is independent arithmetic over native certified branches, not an independent proof of the stored physical law.

The main native gate retains full all-state normalized gross noninferiority, fixed pooled gain and the declared-cost threshold. It separately counts negative/unresolved states, all STOP/continuation differences (required zero), terminal changes, undecided terminal bands and exact model/score invariants. Restricted-family optimality is asserted only if its full-graph decisive-band premise actually passes. Otherwise the outward uncertainty-gap bound may be reported without claiming optimum.

There is no universal raw-law guarantee from the normalized sign rule. The initial scientific run is normalized-only. A future raw-law claim would need its own admitted premise and independent gate; it is not silently enabled by the old raw evaluator.

The new 128-world result cannot be reconstructed from old08 research rows alone because those rows omitted bank[7]. Existing old hidden-word mismatch against NumPy remains recorded. Compare new baseline words/actions against frozen old08 native rows without replacing expectations; word parity, action parity, value qualification and structural invariants are separate verdicts.

## 6. NDU operation and value accounting

The main transformation adds zero body evaluations, neural heads or sigmoids relative to the same native base. It adds control/interval/move work. The cheap predicate may run 1..7 times along a completed trajectory; the eligible terminal interval gate runs at most once; swaps at most once. Setup/admission and qualification work are separate.

Use the peer decomposition C_setup/amortization + k_check E[N_decisions] + k_band P(gate) + k_swap P(swap). No numeric price or benchmark result is introduced. The separate typed NDU design at qualification/wsp_ndu_typed_adapter_20261202/DESIGN.md binds actual profiles and observed costs, with Unpriced as the default when absent.

A declared_edit_cost=0 semantic run is an explicitly gross/declared-cost qualification, not measured net NDU. Zero-gross states with positive incremental work still violate all-state net noninferiority. The frozen complete cohort must be pooled as declared; no cherry-picking of positive roots or importing old gauge gain into this new program.

## 7. Proposed bounded implementation and actual qualification sequence

This is a reviewable proposal, not an execution grant.

### Source and synthetic controls

Freeze the isolated implementation, shared-source pins, compiler/flags, exact executable and FP/libm environment before running the scientific checkpoint. Existing f4 CI may complete independently.

Use concrete controls for numeric terminal equality and signed zero; terminal/STOP and terminal/continuation ties; earliest legal index; both strict certified directions; ambiguous and exactly-half band endpoints; disabled terminal/schema rejection; nonfinite/admission/history failures; unmodified first four score words; and no lazy interval call after STOP/continuation.

Full-graph fixtures must derive their expected direction through the actual admitted law. Do not assume a nominal bias yields exactly zero confidence or an intended rounded tie. Include zero-gain refusal at a fixed positive minimum and a fixed excessive-cost refusal, plus the normal positive cases. A test-only pure operator fixture is not an actual checkpoint result.

Owner controls cover model/manifest/source tamper, self-reported versus re-derived ID, foreign capability, private modes/nlink, quota/pending count, no replacement, idempotent prefix/reuse, caller cancellation and baseline restoration after successful evaluation, refusal and ordinary evaluation error.

### Actual fixed development cohort

Candidate formula is frozen once. Use exactly the original 128 public schedules and original4324 checkpoint already pinned in the 08/owner packets; no new training, solver, fresh512 or final1024.

Proposed sequential budget:

| Stage | Maximum new native requests | Purpose |
| --- | ---: | --- |
| Program create and exact reuse | 2 | Zero-forward native ownership of unchanged original bytes and two compiled control modes. |
| One-world actual audits | 128 | Full native State rows and new bank/band/gate evidence; each world once. |
| Pooled normalized program guard/restoration | 1 | Complete 128-world current-native Delta gate and one candidate/baseline artifact pair. |

Total maximum 131 native requests; no raw plan and no repeated candidate search. Audit and main guard use one original encoder per state in their respective traversals. Existing limits remain 20,000 states/world, 131,072 aggregate states, 1..128 worlds, 16 KiB/public JSON, 1 MiB checkpoint JSON, 3 MiB research request and 30-second cooperative native deadline. The known cohort previously had 59,256 states; any mismatch is an explicit coverage finding, not a silent filter.

A proposed external driver uses one unique state directory, sequential invocations, one CPU quota of 100%, 2 GiB memory, an aggregate admission wall budget of 300 seconds and no automatic retries after a scientific request begins. Bind exact per-child and output limits in the final executable protocol before launch; output exhaustion preserves a failed prefix. The aggregate budget is a cap, not a request to consume it. Compilation and owner-only filesystem controls are recorded separately from native scientific CPU.

Independent artifact/row/recurrence auditing adds zero forwards. A decoder-only restoration check may reuse the exact same native encoded records only if labeled as such; it must not be described as an additional complete model forward. At minimum, restoration verifies baseline compiled mode, complete model bytes and exact original baseline score/action records. A later production switch remains outside this research.

The full128 run is justified by the new analytic direction access and new lazy gate, which old08 did not export. Once the stated candidate/coverage/quality/restoration risks are sufficiently resolved, do not repeat the 128 merely for another package, CI binary or receipt.

## 8. Acceptance and residual claims

Acceptance requires complete source/binary binding; correct native ownership; full State coverage; unchanged complete model; exact score-word multiset/0..3 invariants; zero STOP/continuation changes; all-state normalized gross NI; strict frozen pooled declared-cost gain; and verified baseline program restoration. Numerical errors, partial coverage, source drift and infrastructure faults are explicit failures.

A negative or zero pooled result remains valid evidence; it does not permit threshold or candidate changes without a new protocol. No successful experiment is claimed by this design. Independent cost calibration, actual utility-profile resolution, active production-owner integration, full first-passage/reset or Call/Put task contracts, and improvements to continuation choices remain separate obligations.
