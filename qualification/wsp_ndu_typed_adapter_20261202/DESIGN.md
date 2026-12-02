# Native WSP → NDU typed planning adapter

Status: DESIGN_ONLY. This document proposes a bounded, read-only comparison of an unchanged model and one qualified research candidate. It creates no runtime registration, native replay, calibration, deployed utility profile, selected writer, or active-model authority. The frozen 08 science and f4 neutral-owner qualification are unchanged.

## 1. Existing source and the precise integration boundary

All private source references below are pinned to TrillionniumFoundation/hepta-private-ci commit ca038cae022d5371b6ee0a44c333d221d03c002c.

| Existing file | Git blob | What is actually provided |
| --- | --- | --- |
| codex-rs/hepta-control-plane/src/planner_ndu.rs | 9ed0897a941bed8b1a688a7733271c9644bf40f9 | canonical_ndu_planning_policy_digest; evaluate_prepared_plan_with_ndu checks objective, body generation, exact prepared-candidate coverage and snapshot owner coverage, runs the NDU V2 evaluator, then seals an authority-free plan. |
| codex-rs/hepta-control-plane/src/planner_context.rs | 8526bf8b9afcd46c25c66fe173d341c222212999 | A real request-local observed-context composition pattern. Its count/bytes objective is specific to completed cognitive reads and must not be reused as a model-quality or cost profile. |
| codex-rs/hepta-ndu/src/owner.rs | b178fa45920c465d038d57569c4f6556a2dabc84 | NduAuthenticatedOwnerV1 freezes a policy for its lifetime; evaluate is read-only. Durable mutations separately consume FinalUseAuthority grants. Source existence is not evidence of deployed authenticated owner/caller selection. |
| codex-rs/hepta-ndu/src/model.rs | aa09d1b00bd62f484f95a464f1523edb009fa9a2 | Actual ContributionSet, UtilityContribution, UtilityProfile, ScalarizationProfile, EvaluationPolicyV1 and NduEvaluationReceiptV2 types. |
| codex-rs/hepta-ndu/src/evaluator.rs | 072b84f7abd0cd4276092b0afd24af22a49f4032 | Mandatory candidate named abstain; complete axes and required organs; canonical profile/policy digests; hard feasibility before Pareto/scalarization. Registry/normalization digest fields are not themselves a content resolver. |
| codex-rs/hepta-ndu/src/scoring.rs | f47a251bdfc46bf2294bc18049c73b322f47808c | Pareto comparison and registered nonnegative Q32 weights summing exactly to one; scalarized recommendations remain advisory. |
| codex-rs/hepta-ndu/src/fixed.rs | eb6b1fe339c7ebdfc2d647cebebd899e7a0a507a | NDU multiplication uses signed Q32 round-to-nearest, ties-to-even. |
| codex-rs/hepta-types/src/fixed.rs | 3c2674dce405fd20f254f5f1816654aae99d7c13 | FixedQ32 raw i64 storage. Its compatibility checked_mul/div use toward-zero, a different arithmetic profile. |

The documented established product chain is runtime.agentd cognitive_context → control plan_observed_context → evaluate_prepared_plan_with_ndu → NDU V2 evaluator, under read-only/deny-all authority. Authenticated production NDU owner/caller composition is explicitly not established by that chain.

In public HeptaRuntime f4ff8a2fd4f601ea71c9a9c9ccb43615642f3594, src/mcp/weight_smallhcsn_ndu.rs (Git blob 4feca42552af6e19fcada46acbb116884507bf3c) is a different, conditional finite-law solver. It accepts declared utility costs and an unverified calibration commitment, uses protocol reservation units, and reports calibration_truth_verified=false and production_eligible=false. It supplies useful binding/budget patterns but is not the profile-bound owner composition above.

## 2. Minimal proposed source change

The public runtime exports a versioned, bounded evidence record from its existing completed research guard. It must not import the private NDU implementation or duplicate the evaluator.

Proposed public file: src/mcp/weight_ndu_evidence.rs. Its only initial responsibility is canonical evidence serialization and binding. Export happens after the semantic result and immutable artifact receipts exist; it does not evaluate or select a deployed model. The semantic program identity remains explicit: original typed4324, appended4373 gauge, and a future terminal-permutation program are different profiles.

Proposed private files:

- codex-rs/hepta-control-plane/src/wsp_evidence.rs: bounded parser plus verification against a host-owned immutable evidence source; exact binary/source/container/result bindings; no forward.
- codex-rs/hepta-control-plane/src/planner_weight.rs: typed observations → complete ContributionSet → existing evaluate_prepared_plan_with_ndu.
- Focused sibling test modules for parser/binding/rounding/coverage controls, added only with a later authorized implementation.

No new production endpoint is presumed. The host importer remains a distinct integration obligation. The existing cognitive-context endpoint and its count/bytes UtilityProfile must not be repurposed to price WSP. This first profile has at most two candidates and the existing evaluator limits remain unchanged.

Suggested private Rust interfaces (proposed, not compiled):

    pub struct VerifiedWspEvidence { /* private fields; no Deserialize */ }
    pub struct ResolvedWeightUtilityContext { /* private fields; no Deserialize */ }
    pub struct VerifiedWeightCostObservations { /* private fields; no Deserialize */ }

    pub fn verify_weight_evidence(
        source: &dyn ImmutableResearchEvidenceSource,
        expected: &ExpectedWeightEvidenceBinding,
    ) -> Result<VerifiedWspEvidence, WspEvidenceError>;

    pub fn plan_weight_comparison(
        evidence: &VerifiedWspEvidence,
        context: &ResolvedWeightUtilityContext,
        costs: &VerifiedWeightCostObservations,
        snapshot: &GlobalStateSnapshotV1,
        prepared: &PreparedPlanInputV1,
        now_micros: u64,
    ) -> Result<WeightNduComparison, WeightNduError>;

The three opaque objects can only be constructed by their verifying owner boundary. Caller JSON contains requested identifiers; possession of a hash string or a deserialized public struct is not observation authority. The trait is a proposed host-local read capability, not an arbitrary path/network capability and not an existing deployed interface.

## 3. Evidence contract

Proposed export schema: hepta.weight.ndu-evidence.v1. The output contains no private tensor bytes. It commits:

1. Semantic profile, implementation digest, complete source commit, executable SHA256, host/FP environment binding, original model digest and full-container digest, candidate artifact digest, exact inverse digest when applicable, and immutable result digest.
2. Objective and experiment contract: transition-law identity, normalization-law identity, cohort member/order digest, legal-mask contract, state-key contract, seed/source lineage, full-world coverage or explicitly smaller scope.
3. Gross quality interval with exact f64 endpoint words; complete status and per-state/per-world claims; incumbent and candidate action-trace digests; current-native versus historical-word parity kept separate.
4. Accounting basis and identifiers for any costs already subtracted by the semantic handler. A declared edit scalar is a declaration, not an inferred measurement or per-inference price. The current declared value zero cannot fill absent cost observations.
5. Candidate set identity and whether the candidate is a tensor edit, append-only container extension, or structural program. A zero-weight structural program must not masquerade as a TensorPatch.
6. Raw physical observations with units, observation scope and provenance, separate from utility prices. Historical wall/CPU time is not automatically inference latency or utility.

The verifier reads complete pinned files through an owner-scoped immutable source and checks bounds before allocation, all content digests, source/executable/FP pins, result status, candidate coverage and accounting tags. It rejects mismatched model-vs-full-container identities, partial cohorts represented as full cohorts, and claimed implementation identity without a source-bound binary receipt. Verified file identity is evidence integrity, not proof that arbitrary caller content is a true scientific observation.

The artifact importer must admit only specifically qualified handler profiles and their exact result schema. It must not reinterpret generic artifact-store behavior_evaluated=false as the outer guard's behavior status, nor upgrade a generic artifact receipt into semantic evidence.

## 4. Resolve actual utility semantics before pricing

ResolvedWeightUtilityContext contains the actual UtilityProfile, EvaluationPolicyV1 and optional ScalarizationProfile plus the complete registered axis and normalization records, verified content digests, host observation scope and generation. The resolver checks that registry names/directions/units and normalization rules agree with the profile; a merely nonzero digest is insufficient.

The existing canonical_ndu_planning_policy_digest freezes the complete profile/policy/scalarization before candidate preparation. The adapter then requires the prepared digest, snapshot objective, body generation, owner set and expiry to match. It calls the existing evaluator rather than accepting a claimed NDU result.

No deployed profile or cost-to-quality ratio is currently pinned by this research. Missing registry contents, normalization contents, required organs or calibration produces an explicit incomplete/unpriced result, not a new profile invented by the adapter.

Cost state is tagged:

- Unpriced: no verified utility conversion. Preserve the gross certificate and symbolic frontier; do not emit a profile-bound net recommendation.
- DeclaredScenario: user/configuration-declared assumptions, visibly conditional and never calibration_truth_verified.
- CalibratedInterval: owner-observed physical interval plus a resolved pricing/normalization rule, scope and uncertainty.
- ProvenZeroUnderRegisteredPricing: a verified registered zero utility coefficient. This does not assert zero physical work or waive resource ceilings.

Separate inference overhead, dispatch/comparison overhead, one-time edit/search/validation expense and amortization. Every term has a stable accounting ID and basis; reject duplicate IDs and overlaps with already-subtracted terms. Baseline/common work cancels only when the registered comparison basis and matched evidence justify it. Physical resource reservations remain absolute when required; never fill baseline resources with zero merely because a utility difference is relative.

## 5. Candidate and organ composition

The first adapter admits exactly abstain (retain the current qualified base) and one research candidate. Abstain is not a new model, a skipped required organ, or a numerically manufactured zero for unknown baseline utility.

The model-quality owner contributes verified semantic utility; a cost/resource observer contributes actual cost/resource information. The resolved profile determines real organ IDs and required axes. WSP does not mint a cost-owner observation. All required organs contribute to each prepared candidate, with exact source support digests, objective and generation. Incomplete coverage stops before NDU evaluation.

The support digest domain-separates the verified evidence, utility normalization, cost basis, observer scope, quantization profile and candidate-set digest. Only host-authenticated observations can enter the snapshot. Existing evaluate_prepared_plan_with_ndu verifies structural owner/candidate coverage but its public input structs do not independently authenticate arbitrary external callers.

For the initial adapter, each economic axis has one designated observation owner, or a separately specified exact Sum decomposition with nonoverlapping accounting IDs. Unsupported cross-organ transformations fail explicitly. Do not infer general monotonic propagation through RequireEqual or invent missing owner values. A future broader aggregator profile needs its own interval propagation proof.

## 6. Conservative f64 → Q32 boundary

FixedQ32 stores an i64 scaled by 2^32. The importer reconstructs finite f64 values as exact signed binary rationals. For an admitted interval [L,U], it computes floor(2^32 L) and ceil(2^32 U), checks i64 bounds, and constructs FixedQ32::from_raw. Decimal formatting and a host f64 multiply followed by a cast are not the conversion algorithm.

The semantic interval may represent a difference. Applying nonlinear normalization or clipping to a difference generally does not equal the difference of normalized absolute values. The minimal profile therefore admits either:

- a registered affine relative-utility comparison with all required range/offset/cancellation conditions certified; or
- verified absolute incumbent and candidate bands, normalized separately by an admitted monotone rule.

Unsupported clipping, nonlinear transforms, missing absolute values or range crossings return UnsupportedNormalization. No silent linearization is allowed.

NDU uncertainty axes are recorded metadata; the current evaluator does not automatically turn a center plus uncertainty into robust interval Pareto comparisons. Therefore the adapter submits conservative values explicitly: candidate lower/baseline upper for maximize axes, candidate upper/baseline lower for minimize axes. Risk/resource ceilings receive conservative upper values. The full outward interval and quantization error remain bound in support evidence.

All existing axis/organ constraints and tolerances still apply. A point recommendation cannot be called robust if another required owner supplied an uncertified center. For two candidates, monotone nonnegative registered scalarization preserves the candidate-versus-baseline conservative order. Ties and incomparable Pareto outcomes remain slow-path results.

NDU's scalarization calls mul_q32_ties_even; FixedQ32::checked_mul uses toward-zero and must not substitute for it. The adapter records both the external directed-conversion profile and the evaluator's arithmetic profile. Any statement about unquantized real utility additionally needs an exact rational scalar bound including multiplication rounding; a Q32 recommendation alone is a statement about the registered Q32 objective.

For the existing 08 full128 normalized gross band only, exact conversion gives:

| Endpoint | f64 word | Directed Q32 raw |
| --- | --- | --- |
| lower 0.004184915088795463 | 3f71243397162c6a | floor = 17974073 |
| upper 0.00418491508885117 | 3f7124339717274c | ceil = 17974074 |
| threshold 2^-20 | 3eb0000000000000 | exact = 4096 |

This illustrates the required quantization. It does not supply a utility normalization, a price, or a new candidate result. A future terminal-permutation profile must use its own qualified evidence rather than inherit this gain.

## 7. Result and authority boundary

Proposed receipt schema: hepta.weight.ndu-binding-receipt.v1. It binds evidence, profile/policy/registry/normalization/scalarization digests, accounting IDs and observer scope, conservative conversion evidence, exact prepared candidates, actual NduEvaluationReceiptV2 and planning receipt digests, and separate gross/aggregate-net/all-state-net claims.

Results distinguish EvidenceInvalid, ContextIncomplete, Unpriced, ConditionalAggregateFrontier, ProfileBoundAdvisory, ParetoIncomparable and Rejected. A valid gross semantic PASS can coexist with Unpriced or a rejected economic comparison. A finite two-candidate advisory is not a global optimum over all weight vectors.

The old full-gauge cohort has 125 zero-gross roots. A strictly positive incremental cost on those trajectories invalidates all-state net noninferiority; it does not by itself invalidate positive aggregate NDU under a fixed distribution. The prior conditional frontier remains G_L - kappa E[N] - c > tau with 1 <= E[N] <= 7, hence sufficient kappa < (G_L - tau - c)/7 for that old profile. No measured lambda has been supplied. The new score-swap profile has a different operation count and must bind its own accounting.

No NDU recommendation authorizes active-model selection, artifact file mutation, training, trading, publication or production rollback. Existing native owner candidate/inverse construction remains a research artifact operation. Production activation, monitoring, rollback after activation and crash recovery require the actual selected host/owner and separate final-use grants; this adapter does not create them.

## 8. Minimal implementation qualification proposal

No tests or execution in this section have run. A later isolated implementation can use historical immutable evidence and synthetic DTOs without rerunning the 128 native worlds.

Required controls are tied to concrete remaining risks:

1. Wrong model/full-container/source/binary/FP/result/cohort binding; changed scientific profile; truncated evidence; absent owner trust boundary.
2. Nonzero profile digest with missing or mismatching registry/normalization content; generation/expiry drift; candidate/required-organ gaps; mandatory abstain omitted or infeasible.
3. Missing inference price despite declared edit cost zero; declared-scenario receipt presented as calibration; unsupported zero price; cost double count; relative utility confused with absolute resource feasibility.
4. Exact signed f64 rational conversion at zero, signed zero, subnormal, negative bounds, Q32 half/integer boundaries and overflow; NDU ties-even versus compatibility toward-zero counterexample.
5. Center-plus-radius incorrectly treated as robust; nonlinear normalization of delta; clipping boundary; required uncertainty axis missing.
6. Two-candidate positive aggregate scenario, a zero-gross-root positive-cost failure, Pareto incomparability and scalarization tie. Assert the actual NDU disposition and preserved no-effect authority.

Implementation source, exact unit scope, fixture hashes and limits must be frozen before execution. Existing generic1024 and typed4324 budgets are not widened. A qualified read-only adapter would close a concrete source composition gap while deployed profile/calibration/host selection and active-model integration remain separate.
