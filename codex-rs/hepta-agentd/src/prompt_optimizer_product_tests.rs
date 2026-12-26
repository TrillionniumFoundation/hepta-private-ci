use super::*;
use anyhow::Context;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use codex_hepta_kg::KnowledgeNodeV2;
use codex_hepta_kg::KnowledgeProjectionInputV2;
use codex_hepta_kg::KnowledgeSupportV2;
use codex_hepta_kg::build_complete_generation;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_prompt_optimizer::verified::product::PromptCompletenessEvidenceV2;
use codex_hepta_prompt_optimizer::verified::product::PromptEvidenceContextV2;
use codex_hepta_prompt_optimizer::verified::product::PromptExerciseContextV2;
use codex_hepta_prompt_optimizer::verified::product::PromptPricingEvidenceV2;
use codex_hepta_prompt_optimizer::verified::product::VerifiedEnumeratedPromptCandidatesV2;
use codex_hepta_prompt_optimizer::verified::product::VerifiedPromptError;
use codex_hepta_prompt_optimizer::verified::product::completeness_evidence_signing_payload_v2;
use codex_hepta_prompt_optimizer::verified::product::price_factors_verified_v2;
use codex_hepta_prompt_optimizer::verified::product::pricing_evidence_signing_payload_v2;
use codex_hepta_prompt_optimizer::verified::product::select_portfolio_verified_v2;
use codex_hepta_prompt_optimizer::verified::product::verify_exercise_context_v2;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;

use crate::AgentdPromptOptimizationRequestV2;
use crate::AgentdPromptProductDispositionV2;
use crate::AgentdPromptProductErrorV2;
use crate::AgentdPromptProductTarget;
use crate::optimize_compile_and_stage_prompt_v2;
use crate::prompt_verified_compilation_id_v2;

pub(super) struct PromptProductFixture {
    pub(super) _temporary: tempfile::TempDir,
    pub(super) _authority: FinalUseAuthority,
    pub(super) pipeline: AgentdPromptPipelineOwner,
    pub(super) payload: &'static [u8],
    pub(super) factor: PromptFactor,
    pub(super) tuple: PromptModelTupleV2,
    pub(super) realization: PromptRealizationBindingV2,
    pub(super) wall_now: u64,
}

pub(super) fn prompt_product_fixture() -> anyhow::Result<PromptProductFixture> {
    let temporary = tempfile::tempdir().unwrap_or_else(|error| panic!("tempdir: {error}"));
    let registry_root = temporary.path().join("prompt-registry");
    let runtime_root = temporary.path().join("prompt-runtime");
    let authority_root = temporary.path().join("prompt-authority");
    let pipeline = AgentdPromptPipelineOwner::open_state_dirs(
        &registry_root,
        &runtime_root,
        /*maximum_registry_records*/ 64,
    )
    .unwrap_or_else(|error| panic!("pipeline owner: {error}"));
    let payload = b"Inspect evidence before mutation.";
    let factor = PromptFactor {
        factor_id: id("factor:agentd-product"),
        proposer_id: id("proposer:agentd-product"),
        semantic_version: id("v1"),
        semantic_purpose: "inspect evidence before mutation".to_owned(),
        authority_class: "registered_prompt_factor".to_owned(),
        eligible_objective_dimensions: vec![id("dimension:truth")],
        content_digest: digest("factor:agentd-product"),
        source: FactorSource::GovernedInternal,
        lifecycle: Lifecycle::Draft,
    };
    let signing_key = SigningKey::from_bytes(&[61; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        &authority_root,
        "review-authority:agentd-prompt".to_owned(),
        signing_key.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .unwrap_or_else(|error| panic!("authority: {error}"));
    let wall_now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_else(|error| panic!("clock: {error}"))
        .as_millis() as u64;
    let reviewer = id("reviewer:agentd-prompt");
    let admission_scope = digest("scope:agentd-prompt-admission");
    let admission_evidence = digest("evidence:agentd-prompt");
    let admission_binding =
        final_use_admission_binding(&factor, &reviewer, admission_scope, admission_evidence)
            .unwrap_or_else(|error| panic!("admission binding: {error}"));
    let admission_grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "review-authority:agentd-prompt".to_owned(),
        authority_epoch: 1,
        grant_id: "grant:agentd-prompt-admission".to_owned(),
        nonce: [62; 32],
        binding: admission_binding,
        not_before_unix_ms: wall_now.saturating_sub(/*rhs*/ 1_000),
        expires_at_unix_ms: wall_now + 30_000,
    };
    let signed_admission = SignedFinalUseGrant {
        signature: signing_key
            .sign(
                &admission_grant
                    .signing_bytes()
                    .unwrap_or_else(|error| panic!("admission signing bytes: {error}")),
            )
            .to_bytes()
            .to_vec(),
        grant: admission_grant,
    };

    let tuple = PromptModelTupleV2 {
        model_id: id("model:agentd-product"),
        model_version: "2026-09-20".to_owned(),
        model_digest: digest("model:agentd-product"),
        tokenizer_digest: digest("tokenizer:agentd-product"),
        template_digest: digest("template:agentd-product"),
        tool_schema_digest: digest("tool-schema:agentd-product"),
        context_profile_digest: digest("context-profile:agentd-product"),
        locale_id: id("locale:en-US"),
    };
    let realization = PromptRealizationBindingV2 {
        realization_id: id("realization:agentd-product"),
        factor_id: factor.factor_id.clone(),
        model_id: tuple.model_id.clone(),
        model_version: tuple.model_version.clone(),
        model_digest: tuple.model_digest,
        tokenizer_digest: tuple.tokenizer_digest,
        template_digest: tuple.template_digest,
        tool_schema_digest: tuple.tool_schema_digest,
        context_profile_digest: tuple.context_profile_digest,
        locale_id: tuple.locale_id.clone(),
        role: PromptRoleV2::DeveloperInstruction,
        payload_digest: Digest32::of_bytes(payload),
        token_cost: u32::try_from(payload.len()).context("bounded test payload")?,
        expires_unix_ms: None,
    };
    let publisher = id("publisher:agentd-prompt");
    let realization_scope = digest("scope:agentd-prompt-realization");

    {
        let mut registry = pipeline
            .registry
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        registry
            .register_factor(factor.clone())
            .unwrap_or_else(|error| panic!("register factor: {error}"));
        registry
            .admit_factor_final_use(
                &authority,
                &signed_admission,
                &factor.factor_id,
                admission_scope,
                admission_evidence,
            )
            .unwrap_or_else(|error| panic!("admit factor: {error}"));
        let admitted_factor = registry
            .registry()
            .unwrap_or_else(|error| panic!("registry read: {error}"))
            .factor(&factor.factor_id)
            .cloned()
            .unwrap_or_else(|| panic!("admitted factor missing"));
        let realization_binding = final_use_realization_binding(
            &admitted_factor,
            &publisher,
            realization_scope,
            &realization,
            /*supersedes_realization_id*/ None,
        )
        .unwrap_or_else(|error| panic!("realization binding: {error}"));
        let realization_grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "review-authority:agentd-prompt".to_owned(),
            authority_epoch: 1,
            grant_id: "grant:agentd-prompt-realization".to_owned(),
            nonce: [63; 32],
            binding: realization_binding,
            not_before_unix_ms: wall_now.saturating_sub(/*rhs*/ 1_000),
            expires_at_unix_ms: wall_now + 30_000,
        };
        let signed_realization = SignedFinalUseGrant {
            signature: signing_key
                .sign(
                    &realization_grant
                        .signing_bytes()
                        .unwrap_or_else(|error| panic!("realization signing bytes: {error}")),
                )
                .to_bytes()
                .to_vec(),
            grant: realization_grant,
        };
        registry
            .register_realization_payload_final_use_v2(
                &authority,
                &signed_realization,
                &publisher,
                realization_scope,
                realization.clone(),
                payload.to_vec(),
                /*supersedes_realization_id*/ None,
            )
            .unwrap_or_else(|error| panic!("register realization: {error}"));
    }

    Ok(PromptProductFixture {
        _temporary: temporary,
        _authority: authority,
        pipeline,
        payload,
        factor,
        tuple,
        realization,
        wall_now,
    })
}

struct TestEvidenceAuthority {
    verifier: LearningEvidenceVerifierV1,
    generator_key: SigningKey,
    evaluator_key: SigningKey,
    generator_id: StableId,
    evaluator_id: StableId,
}

fn pricing_policy() -> PromptPricingPolicyV1 {
    PromptPricingPolicyV1 {
        policy_id: id("pricing-policy:test"),
        token_cost_per_token_q32: FixedQ32::ZERO,
        latency_cost_per_micro_q32: FixedQ32::ZERO,
        interference_cost_per_ppm_q32: FixedQ32::ZERO,
        downside_weight_q32: FixedQ32::ZERO,
        minimum_support_count: 1,
        maximum_interference_ppm: 1_000_000,
    }
}

fn evidence_context(
    candidates: &VerifiedEnumeratedPromptCandidatesV2,
    policy: &PromptPricingPolicyV1,
) -> PromptEvidenceContextV2 {
    PromptEvidenceContextV2 {
        scope_digest: digest("scope"),
        objective_digest: candidates.receipt.objective_digest,
        candidate_set_digest: candidates.candidates_digest,
        registry_snapshot_digest: candidates.registry_snapshot.snapshot_digest,
        generation_vector_digest: candidates.generation_vector_digest,
        model_tuple_digest: candidates.model_tuple.digest(),
        selection_grammar_digest: candidates.receipt.selection_grammar_digest,
        generator_code_digest: digest("generator-code"),
        hard_filter_digest: digest("hard-filter"),
        truncation_digest: digest("truncation"),
        pricing_policy_digest: policy
            .digest()
            .unwrap_or_else(|error| panic!("policy digest: {error}")),
    }
}

fn evidence_authority(same_controller: bool, objective_digest: Digest32) -> TestEvidenceAuthority {
    let generator_key = SigningKey::from_bytes(&[11; 32]);
    let evaluator_key = SigningKey::from_bytes(&[12; 32]);
    let generator_id = id("principal:generator");
    let evaluator_id = id("principal:evaluator");
    let evaluator_controller = if same_controller {
        id("controller:shared")
    } else {
        id("controller:evaluator")
    };
    let trust = LearningEvidenceTrustV1 {
        scope_digest: digest("scope"),
        objective_digest,
        authority_epoch: 7,
        signers: vec![
            trusted_signer(
                generator_id.clone(),
                id("controller:shared"),
                &generator_key,
                LearningEvidenceRoleV1::Generator,
            ),
            trusted_signer(
                evaluator_id.clone(),
                evaluator_controller,
                &evaluator_key,
                LearningEvidenceRoleV1::Evaluator,
            ),
        ],
    };
    TestEvidenceAuthority {
        verifier: LearningEvidenceVerifierV1::new(trust)
            .unwrap_or_else(|error| panic!("evidence verifier: {error}")),
        generator_key,
        evaluator_key,
        generator_id,
        evaluator_id,
    }
}

fn trusted_signer(
    principal_id: StableId,
    controller_id: StableId,
    key: &SigningKey,
    role: LearningEvidenceRoleV1,
) -> TrustedLearningSignerV1 {
    let verifying_key = key.verifying_key().to_bytes();
    let credential_chain_digest =
        Digest32::of_bytes(format!("credential:{}", principal_id.as_str()).as_bytes());
    TrustedLearningSignerV1 {
        principal: AuthenticatedPrincipalV1 {
            principal_id,
            credential_chain_digest,
            signing_key_digest: Digest32::of_bytes(&verifying_key),
            scope_digest: digest("scope"),
            authority_epoch: 7,
            authenticated_at: 1,
            expires_at: 10_000,
        },
        controller_id,
        verifying_key,
        roles: vec![role],
        revoked_at: None,
    }
}

fn signed_evidence(
    verifier: &LearningEvidenceVerifierV1,
    key: &SigningKey,
    principal_id: StableId,
    role: LearningEvidenceRoleV1,
    evidence_id: &str,
    payload: &[u8],
) -> SignedLearningEvidenceV1 {
    let mut evidence = SignedLearningEvidenceV1 {
        evidence_id: id(evidence_id),
        principal_id,
        role,
        trust_digest: verifier.trust_digest(),
        scope_digest: verifier.scope_digest(),
        objective_digest: verifier.objective_digest(),
        authority_epoch: verifier.authority_epoch(),
        issued_at: 10,
        expires_at: 1_000,
        payload_digest: Digest32::of_bytes(payload),
        signature: [0; 64],
    };
    evidence.signature = key.sign(&evidence.signing_bytes()).to_bytes();
    evidence
}

fn signed_inputs(
    candidates: &VerifiedEnumeratedPromptCandidatesV2,
    authority: &TestEvidenceAuthority,
    policy: &PromptPricingPolicyV1,
) -> (PromptCompletenessEvidenceV2, Vec<PromptPricingEvidenceV2>) {
    let context = evidence_context(candidates, policy);
    let receipt = CandidateSetCompletenessReceiptV1 {
        set_id: candidates.receipt.set_id.clone(),
        state_digest: candidates.receipt.state_digest,
        generator_id: id("prompt.optimizer"),
        generator_code_digest: context.generator_code_digest,
        grammar_digest: candidates.receipt.selection_grammar_digest,
        hard_filter_digest: context.hard_filter_digest,
        truncation_digest: context.truncation_digest,
        candidates_digest: candidates.candidates_digest,
        candidate_count: u32::try_from(candidates.candidates.len()).unwrap_or(u32::MAX),
        omitted_count_bound: candidates.omitted_count,
        canonical_order_digest: candidates.canonical_order_digest,
        complete_for_generator: true,
    };
    let mut completeness = PromptCompletenessEvidenceV2 {
        receipt,
        context: context.clone(),
        evidence: placeholder_evidence(),
    };
    let completeness_payload = completeness_evidence_signing_payload_v2(&completeness);
    completeness.evidence = signed_evidence(
        &authority.verifier,
        &authority.generator_key,
        authority.generator_id.clone(),
        LearningEvidenceRoleV1::Generator,
        "evidence:completeness",
        &completeness_payload,
    );

    let pricing = candidates
        .candidates
        .iter()
        .enumerate()
        .map(|(index, candidate)| {
            let utility = i64::try_from(index)
                .unwrap_or(i64::MAX)
                .saturating_add(/*rhs*/ 100);
            let mut evidence = PromptPricingEvidenceV2 {
                factor_id: candidate.factor_id.clone(),
                realization_id: candidate.realization.realization_id.clone(),
                realization_binding_digest: candidate.binding_digest,
                context: context.clone(),
                state_digest: candidates.receipt.state_digest,
                expected_incremental_utility_q32: FixedQ32::from_raw(utility),
                downside_q32: FixedQ32::ZERO,
                confidence_lower_q32: FixedQ32::from_raw(utility.saturating_sub(/*rhs*/ 1)),
                confidence_upper_q32: FixedQ32::from_raw(utility.saturating_add(/*rhs*/ 1)),
                support_count: 10,
                latency_cost_micros: 0,
                interference_ppm: 0,
                context_crowding_cost_q32: FixedQ32::ZERO,
                privacy_cost_q32: FixedQ32::ZERO,
                instability_cost_q32: FixedQ32::ZERO,
                future_context_option_cost_q32: FixedQ32::ZERO,
                support_audit_digest: digest(&format!("support:{index}")),
                evidence: placeholder_evidence(),
            };
            let payload = pricing_evidence_signing_payload_v2(&evidence);
            evidence.evidence = signed_evidence(
                &authority.verifier,
                &authority.evaluator_key,
                authority.evaluator_id.clone(),
                LearningEvidenceRoleV1::Evaluator,
                &format!("evidence:pricing:{index}"),
                &payload,
            );
            evidence
        })
        .collect();
    (completeness, pricing)
}

fn placeholder_evidence() -> SignedLearningEvidenceV1 {
    SignedLearningEvidenceV1 {
        evidence_id: id("evidence:placeholder"),
        principal_id: id("principal:placeholder"),
        role: LearningEvidenceRoleV1::Evaluator,
        trust_digest: digest("placeholder-trust"),
        scope_digest: digest("placeholder-scope"),
        objective_digest: digest("placeholder-objective"),
        authority_epoch: 1,
        issued_at: 1,
        expires_at: 2,
        payload_digest: digest("placeholder-payload"),
        signature: [0; 64],
    }
}

struct WrongTokenizer;

impl codex_hepta_context_compiler::ExactTokenizerV2 for WrongTokenizer {
    fn tokenizer_digest(&self) -> Digest32 {
        digest("tokenizer:wrong-product")
    }

    fn count_tokens(
        &self,
        bytes: &[u8],
    ) -> Result<u64, codex_hepta_context_compiler::ContextCompilerV2Error> {
        Ok(bytes.len() as u64)
    }
}

#[test]
fn optimizer_product_requires_exact_tokenizer_and_stages_registry_bytes() -> anyhow::Result<()> {
    let PromptProductFixture {
        _temporary,
        _authority,
        pipeline,
        payload,
        factor,
        tuple,
        realization,
        wall_now,
    } = prompt_product_fixture()?;
    let logical_now = 100_u64;
    let enumeration = PromptEnumerationRequestV1 {
        set_id: id("enumeration:verified-agentd-product"),
        objective_digest: digest("objective:agentd-product"),
        state_digest: digest("state:agentd-product"),
        generation_vector_digest: digest("generation:agentd-product"),
        model_tuple: tuple.clone(),
        now_unix_ms: logical_now,
        required_factor_ids: vec![factor.factor_id.clone()],
        maximum_candidates: 8,
        selection_grammar_digest: digest("grammar:agentd-product"),
    };
    let candidates = VerifiedEnumeratedPromptCandidatesV2::try_from_v1(
        pipeline.enumerate_candidates(enumeration.clone())?,
    )?;
    assert_eq!(candidates.candidates[0].realization, realization);
    let candidate_receipt_digest = candidates.receipt.receipt_digest;
    let policy = pricing_policy();
    let authority =
        evidence_authority(/*same_controller*/ false, enumeration.objective_digest);
    assert_ne!(
        authority.generator_key.verifying_key().to_bytes(),
        authority.evaluator_key.verifying_key().to_bytes()
    );
    let (completeness, pricing_evidence) = signed_inputs(&candidates, &authority, &policy);
    let priced = price_factors_verified_v2(
        candidates,
        completeness.clone(),
        pricing_evidence.clone(),
        &authority.verifier,
        &policy,
        logical_now,
    )?;
    let graph = build_complete_generation(
        Generation::new(/*value*/ 1)?,
        KnowledgeProjectionInputV2 {
            source_snapshot_digest: digest("graph-source:agentd-product"),
            generation_vector_digest: enumeration.generation_vector_digest,
            graph_profile_digest: digest("graph-profile:agentd-product"),
            complete_source_cut: true,
            nodes: vec![KnowledgeNodeV2 {
                node_id: factor.factor_id.clone(),
                node_kind_id: id("kind:prompt-factor"),
                payload_digest: factor.content_digest,
                supports: vec![KnowledgeSupportV2 {
                    source_id: id("source:agentd-prompt-factor"),
                    source_revision: Revision::new(/*value*/ 1)?,
                    source_fact_digest: factor.content_digest,
                    validity_digest: digest("graph-validity:agentd-product"),
                    valid_from_unix_seconds: None,
                    valid_to_unix_seconds: None,
                    tombstoned: false,
                }],
            }],
            edges: Vec::new(),
        },
    )?;
    let portfolio_request = PromptPortfolioRequestV1 {
        portfolio_id: id("portfolio:verified-agentd-product"),
        graph_query_id: id("query:verified-agentd-product"),
        token_budget: 4096,
        maximum_selected_factors: 1,
        requested_valid_until_unix_ms: 900,
    };
    // Pricing and selection must use the same trust snapshot even when their
    // objective and scope remain equal and no pair evidence is needed.
    for (authority_epoch, evaluator_controller) in
        [(7, "controller:rotated"), (8, "controller:evaluator")]
    {
        let mut generator = trusted_signer(
            authority.generator_id.clone(),
            id("controller:shared"),
            &authority.generator_key,
            LearningEvidenceRoleV1::Generator,
        );
        let mut evaluator = trusted_signer(
            authority.evaluator_id.clone(),
            id(evaluator_controller),
            &authority.evaluator_key,
            LearningEvidenceRoleV1::Evaluator,
        );
        generator.principal.authority_epoch = authority_epoch;
        evaluator.principal.authority_epoch = authority_epoch;
        let rotated = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
            scope_digest: authority.verifier.scope_digest(),
            objective_digest: authority.verifier.objective_digest(),
            authority_epoch,
            signers: vec![generator, evaluator],
        })?;
        assert!(matches!(
            select_portfolio_verified_v2(
                &priced,
                &graph,
                Vec::new(),
                &rotated,
                portfolio_request.clone(),
                logical_now,
            ),
            Err(VerifiedPromptError::TrustRotated)
        ));
    }
    let portfolio = select_portfolio_verified_v2(
        &priced,
        &graph,
        Vec::new(),
        &authority.verifier,
        portfolio_request.clone(),
        logical_now,
    )?;
    assert_eq!(portfolio.receipt.factor_ids, vec![factor.factor_id.clone()]);
    let exercise_request = PromptExerciseRequestV1 {
        decision_boundary: PromptDecisionBoundaryV1::BeforeModelOrToolDispatch,
        current_state_digest: enumeration.state_digest,
        generation_vector_digest: enumeration.generation_vector_digest,
        model_tuple: tuple.clone(),
        now_unix_ms: logical_now,
        wait_value_q32: FixedQ32::ZERO,
        policy_digest: digest("exercise-policy:verified-agentd-product"),
    };
    let exercise = verify_exercise_context_v2(
        &portfolio,
        PromptExerciseContextV2 {
            request: exercise_request.clone(),
            current_graph_generation_digest: graph.generation_digest,
            current_trust_digest: authority.verifier.trust_digest(),
            current_scope_digest: authority.verifier.scope_digest(),
            current_objective_digest: authority.verifier.objective_digest(),
            current_authority_epoch: authority.verifier.authority_epoch(),
        },
    )?;
    assert_eq!(exercise.decision, PromptExerciseActionV1::Exercise);
    let compilation_id = prompt_verified_compilation_id_v2(
        candidate_receipt_digest,
        priced.pricing_set_digest,
        portfolio.receipt.receipt_digest,
        exercise.receipt_digest,
        exercise.portfolio_audit_digest(),
    )?;
    let request = AgentdPromptOptimizationRequestV2 {
        enumeration,
        completeness,
        pricing_evidence,
        pricing_policy: policy,
        graph,
        pair_evidence: Vec::new(),
        portfolio: portfolio_request,
        exercise: exercise_request,
        compilation: codex_hepta_intelligence::PromptRegistryCompilationRequestV2 {
            compilation_id: compilation_id.clone(),
            serialization_id: id("serialization:verified-agentd-product"),
            attachment_id: id("attachment:verified-agentd-product"),
            registry_model_tuple: tuple.clone(),
            context_model_profile: ContextModelProfileV2 {
                model_digest: tuple.model_digest,
                provider_id_digest: digest("provider:agentd-product"),
                provider_model_digest: tuple.model_digest,
                tokenizer_digest: tuple.tokenizer_digest,
                serializer_digest: digest("serializer:agentd-product"),
                template_digest: tuple.template_digest,
                tool_schema_digest: tuple.tool_schema_digest,
                maximum_context_tokens: 4096,
            },
            now_unix_ms: logical_now,
            token_budget: 4096,
            truncation_policy_digest: digest("truncation:agentd-product"),
        },
    };
    let runtime = pipeline.runtime_owner();
    let prepare = || PromptRuntimePrepareRequest {
        thread_id: "thread:verified-product".to_owned(),
        turn_id: "turn:verified-product".to_owned(),
        model_context_window: Some(128),
    };
    let rejected = optimize_compile_and_stage_prompt_v2(
        &pipeline,
        &authority.verifier,
        AgentdPromptProductTarget {
            thread_id: "thread:verified-product",
            turn_id: "turn:verified-product",
            model: "gpt-test",
            requested_deadline_ms: wall_now + 60_000,
            tokenizer: &WrongTokenizer,
        },
        request.clone(),
    );
    assert!(matches!(
        rejected,
        Err(AgentdPromptProductErrorV2::Pipeline(_))
    ));
    assert!(runtime.prepare(prepare())?.is_none());
    let receipt = optimize_compile_and_stage_prompt_v2(
        &pipeline,
        &authority.verifier,
        AgentdPromptProductTarget {
            thread_id: "thread:verified-product",
            turn_id: "turn:verified-product",
            model: "gpt-test",
            requested_deadline_ms: wall_now + 60_000,
            tokenizer: &ByteTokenizer,
        },
        request,
    )?;
    receipt.validate()?;
    assert!(!receipt.portfolio_audit_digest.is_zero());
    assert_eq!(
        receipt.disposition,
        AgentdPromptProductDispositionV2::Staged(PromptRuntimeStageDisposition::Inserted)
    );
    assert_eq!(receipt.compilation_binding_id, compilation_id);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(runtime.staged_count()?, 1);
    let staged = runtime
        .prepare(prepare())?
        .context("staged product attachment")?;
    assert_eq!(staged.developer_fragments.len(), 1);
    assert_eq!(staged.developer_fragments[0].text.as_bytes(), payload);
    Ok(())
}

#[path = "prompt_optimizer_policy_tests.rs"]
mod policy_tests;
