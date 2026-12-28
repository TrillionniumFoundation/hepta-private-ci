use super::*;

use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_prompt_optimizer::canonical::KnowledgeNodeV2;
use codex_hepta_prompt_optimizer::canonical::KnowledgeProjectionInputV2;
use codex_hepta_prompt_optimizer::canonical::KnowledgeSupportV2;
use codex_hepta_prompt_optimizer::canonical::PromptDecisionBoundaryV1;
use codex_hepta_prompt_optimizer::canonical::build_complete_generation;
use codex_hepta_prompt_optimizer::canonical::candidate_completeness_signing_payload_v1;
use codex_hepta_prompt_optimizer::verified::PromptExercisePolicyV1;
use codex_hepta_prompt_optimizer::verified::context_bound_pricing_evidence_signing_payload_v3;
use codex_hepta_prompt_registry::FactorSource;
use codex_hepta_prompt_registry::Lifecycle;
use codex_hepta_prompt_registry::PromptFactor;
use codex_hepta_prompt_registry::PromptRealizationBindingV2;
use codex_hepta_prompt_registry::PromptRoleV2;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use ed25519_dalek::SigningKey;

#[path = "prompt_optimizer_product_fixture_support.rs"]
mod support;

use support::digest;
use support::id;
use support::install_prompt_registry;
use support::model_tuple;
use support::sign_evidence;
use support::trusted_signer;

pub(super) struct ByteTokenizer;

impl ExactTokenizerV2 for ByteTokenizer {
    fn tokenizer_digest(&self) -> Digest32 {
        digest("tokenizer:agentd-product")
    }

    fn count_tokens(
        &self,
        bytes: &[u8],
    ) -> Result<u64, codex_hepta_context_compiler::ContextCompilerV2Error> {
        Ok(u64::try_from(bytes.len()).expect("fixture token count"))
    }
}

pub(super) struct ProductFixture {
    pub(super) pipeline: AgentdPromptPipelineOwner,
    pub(super) verifier: LearningEvidenceVerifierV1,
    pub(super) request: AgentdCanonicalPromptProductRequestV2,
    pub(super) payload: &'static [u8],
    _temporary: tempfile::TempDir,
}

pub(super) fn build_fixture() -> ProductFixture {
    let temporary = tempfile::tempdir().unwrap_or_else(|error| panic!("tempdir: {error}"));
    let registry_root = temporary.path().join("prompt-registry");
    let runtime_root = temporary.path().join("prompt-runtime");
    let authority_root = temporary.path().join("prompt-authority");
    let payload = b"Inspect evidence before mutation.";
    let tuple = model_tuple();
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
        token_cost: u32::try_from(payload.len()).expect("fixture token count"),
        expires_unix_ms: None,
    };
    install_prompt_registry(
        &registry_root,
        &authority_root,
        &tuple,
        &factor,
        &realization,
        payload,
    );

    let pipeline = AgentdPromptPipelineOwner::open_state_dirs(
        &registry_root,
        &runtime_root,
        /*maximum_registry_records*/ 64,
    )
    .unwrap_or_else(|error| panic!("pipeline: {error}"));
    let objective_digest = digest("objective:agentd-product");
    let state_digest = digest("state:agentd-product");
    let generation_vector_digest = digest("generation:agentd-product");
    let grammar_digest = digest("grammar:agentd-product");
    let logical_now = 100_u64;
    let enumeration = PromptEnumerationRequestV1 {
        set_id: id("enumeration:agentd-product"),
        objective_digest,
        state_digest,
        generation_vector_digest,
        model_tuple: tuple.clone(),
        now_unix_ms: logical_now,
        required_factor_ids: vec![factor.factor_id.clone()],
        maximum_candidates: 8,
        selection_grammar_digest: grammar_digest,
    };
    let preflight = pipeline
        .enumerate_candidates(enumeration.clone())
        .unwrap_or_else(|error| panic!("preflight enumeration: {error}"));
    let scope_digest = verify_enumerated_prompt_candidates_v2(preflight.clone())
        .expect("verified preflight enumeration")
        .scope_digest();

    let generator_key = SigningKey::from_bytes(&[71; 32]);
    let evaluator_key = SigningKey::from_bytes(&[72; 32]);
    let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
        scope_digest,
        objective_digest,
        authority_epoch: 7,
        signers: vec![
            trusted_signer(
                "prompt.optimizer",
                "controller:generator",
                /*seed*/ 71,
                LearningEvidenceRoleV1::Generator,
                scope_digest,
            ),
            trusted_signer(
                "evaluator:prompt",
                "controller:evaluator",
                /*seed*/ 72,
                LearningEvidenceRoleV1::Evaluator,
                scope_digest,
            ),
        ],
    })
    .unwrap_or_else(|error| panic!("verifier: {error}"));
    assert_ne!(
        generator_key.verifying_key().to_bytes(),
        evaluator_key.verifying_key().to_bytes()
    );

    let completeness = CandidateSetCompletenessReceiptV1 {
        set_id: preflight.receipt.set_id.clone(),
        state_digest,
        generator_id: id("prompt.optimizer"),
        generator_code_digest: digest("generator-code:prompt.optimizer"),
        grammar_digest,
        hard_filter_digest: digest("hard-filter:prompt.optimizer"),
        truncation_digest: digest("truncation:prompt.optimizer"),
        candidates_digest: preflight.candidates_digest,
        candidate_count: u32::try_from(preflight.candidates.len()).unwrap_or(u32::MAX),
        omitted_count_bound: preflight.omitted_count,
        canonical_order_digest: preflight.canonical_order_digest,
        complete_for_generator: true,
    };
    let completeness_payload = candidate_completeness_signing_payload_v1(&completeness)
        .unwrap_or_else(|error| panic!("completeness payload: {error}"));
    let completeness_evidence = sign_evidence(
        &verifier,
        "prompt.optimizer",
        /*seed*/ 71,
        LearningEvidenceRoleV1::Generator,
        &completeness_payload,
    );

    let pricing_policy = PromptPricingPolicyV1 {
        policy_id: id("pricing-policy:agentd-product"),
        token_cost_per_token_q32: FixedQ32::ZERO,
        latency_cost_per_micro_q32: FixedQ32::ZERO,
        interference_cost_per_ppm_q32: FixedQ32::ZERO,
        downside_weight_q32: FixedQ32::ONE,
        minimum_support_count: 1,
        maximum_interference_ppm: 1_000_000,
    };
    let policy_digest = pricing_policy
        .digest()
        .unwrap_or_else(|error| panic!("pricing policy: {error}"));
    let candidate = &preflight.candidates[0];
    let placeholder = sign_evidence(
        &verifier,
        "evaluator:prompt",
        /*seed*/ 72,
        LearningEvidenceRoleV1::Evaluator,
        b"placeholder",
    );
    let mut pricing = ContextBoundPromptPricingEvidenceV3 {
        factor_id: candidate.factor_id.clone(),
        candidate_set_digest: preflight.candidates_digest,
        registry_snapshot_digest: preflight.registry_snapshot.snapshot_digest,
        generation_vector_digest,
        realization_id: candidate.realization.realization_id.clone(),
        realization_binding_digest: candidate.binding_digest,
        objective_digest,
        scope_digest,
        state_digest,
        model_tuple_digest: tuple.digest(),
        pricing_policy_digest: policy_digest,
        expected_incremental_utility_q32: FixedQ32::from_raw(/*raw*/ 100),
        downside_q32: FixedQ32::ZERO,
        confidence_lower_q32: FixedQ32::from_raw(/*raw*/ 90),
        confidence_upper_q32: FixedQ32::from_raw(/*raw*/ 110),
        support_count: 8,
        latency_cost_micros: 1,
        interference_ppm: 0,
        context_crowding_cost_q32: FixedQ32::ZERO,
        privacy_cost_q32: FixedQ32::ZERO,
        instability_cost_q32: FixedQ32::ZERO,
        future_context_option_cost_q32: FixedQ32::ZERO,
        source_support_audit_digest: digest("pricing-support:agentd-product"),
        evidence: placeholder,
    };
    let pricing_payload = context_bound_pricing_evidence_signing_payload_v3(&pricing);
    pricing.evidence = sign_evidence(
        &verifier,
        "evaluator:prompt",
        /*seed*/ 72,
        LearningEvidenceRoleV1::Evaluator,
        &pricing_payload,
    );

    let graph_source_digest = digest("graph-source:agentd-product");
    let graph_profile_digest = digest("graph-profile:agentd-product");
    let graph = build_complete_generation(
        Generation::new(/*value*/ 1).unwrap_or_else(|error| panic!("generation: {error}")),
        KnowledgeProjectionInputV2 {
            source_snapshot_digest: graph_source_digest,
            generation_vector_digest,
            graph_profile_digest,
            complete_source_cut: true,
            nodes: vec![KnowledgeNodeV2 {
                node_id: factor.factor_id.clone(),
                node_kind_id: id("kind:prompt-factor"),
                payload_digest: factor.content_digest,
                supports: vec![KnowledgeSupportV2 {
                    source_id: id("support:agentd-product"),
                    source_revision: Revision::new(/*value*/ 1)
                        .unwrap_or_else(|error| panic!("revision: {error}")),
                    source_fact_digest: factor.content_digest,
                    validity_digest: digest("validity:agentd-product"),
                    valid_from_unix_seconds: None,
                    valid_to_unix_seconds: None,
                    tombstoned: false,
                }],
            }],
            edges: Vec::new(),
        },
    )
    .unwrap_or_else(|error| panic!("graph: {error}"));

    let exercise_policy = PromptExercisePolicyV1 {
        policy_id: id("exercise-policy:agentd-product"),
        objective_digest,
        scope_digest,
        model_tuple_digest: tuple.digest(),
        allowed_boundaries: vec![PromptDecisionBoundaryV1::BeforeModelOrToolDispatch],
        minimum_exercise_margin_q32: FixedQ32::ZERO,
        valid_from_unix_ms: 1,
        valid_until_unix_ms: 5_000,
    };
    let exercise_request = PromptExercisePolicyRequestV2 {
        decision_boundary: PromptDecisionBoundaryV1::BeforeModelOrToolDispatch,
        current_state_digest: state_digest,
        generation_vector_digest,
        model_tuple: tuple.clone(),
        now_unix_ms: logical_now,
        wait_value_q32: FixedQ32::ZERO,
        wait_value_evidence_digest: digest("wait-evidence:agentd-product"),
        policy: exercise_policy,
    };
    let wall_now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_else(|error| panic!("clock: {error}"))
        .as_millis() as u64;
    let request = AgentdCanonicalPromptProductRequestV2 {
        thread_id: "thread:product".to_owned(),
        turn_id: "turn:product".to_owned(),
        model: "gpt-test".to_owned(),
        requested_deadline_ms: wall_now + 60_000,
        enumeration,
        completeness,
        completeness_evidence,
        pricing_evidence: vec![pricing],
        pricing_policy,
        graph,
        pair_evidence: Vec::new(),
        portfolio_request: PromptPortfolioRequestV1 {
            portfolio_id: id("portfolio:agentd-product"),
            graph_query_id: id("query:agentd-product"),
            token_budget: 128,
            maximum_selected_factors: 1,
            requested_valid_until_unix_ms: 4_000,
        },
        exercise_request,
        compilation_request: PromptRegistryCompilationRequestV2 {
            compilation_id: id("compilation:agentd-product"),
            serialization_id: id("serialization:agentd-product"),
            attachment_id: id("attachment:agentd-product"),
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
            truncation_policy_digest: digest("context-truncation:agentd-product"),
        },
    };

    ProductFixture {
        pipeline,
        verifier,
        request,
        payload,
        _temporary: temporary,
    }
}
