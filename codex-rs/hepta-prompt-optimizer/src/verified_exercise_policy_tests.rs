use super::*;
use codex_hepta_kg::KnowledgeProjectionInputV2;
use codex_hepta_kg::build_complete_generation;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_prompt_registry::DurablePromptRegistry;
use codex_hepta_types::Generation;
use ed25519_dalek::SigningKey;

use crate::canonical::PromptDecisionBoundaryV1;

#[test]
fn exercise_policy_digest_binds_policy_semantics() {
    let base = PromptExercisePolicyV1 {
        policy_id: id("policy:exercise"),
        objective_digest: digest("objective"),
        scope_digest: digest("scope"),
        model_tuple_digest: digest("model-tuple"),
        allowed_boundaries: vec![PromptDecisionBoundaryV1::BeforeModelOrToolDispatch],
        minimum_exercise_margin_q32: FixedQ32::from_raw(/*raw*/ 1),
        valid_from_unix_ms: 1,
        valid_until_unix_ms: 10_000,
    };
    let mut changed = base.clone();
    changed.minimum_exercise_margin_q32 = FixedQ32::from_raw(/*raw*/ 2);
    assert_ne!(
        base.digest()
            .unwrap_or_else(|error| panic!("base policy: {error}")),
        changed
            .digest()
            .unwrap_or_else(|error| panic!("changed policy: {error}"))
    );
}

#[test]
fn exercise_policy_rejects_noncanonical_boundary_order() {
    let policy = PromptExercisePolicyV1 {
        policy_id: id("policy:exercise"),
        objective_digest: digest("objective"),
        scope_digest: digest("scope"),
        model_tuple_digest: digest("model-tuple"),
        allowed_boundaries: vec![
            PromptDecisionBoundaryV1::BeforeModelOrToolDispatch,
            PromptDecisionBoundaryV1::BeforePlanning,
        ],
        minimum_exercise_margin_q32: FixedQ32::ZERO,
        valid_from_unix_ms: 1,
        valid_until_unix_ms: 10_000,
    };
    assert!(policy.digest().is_err());
}

#[test]
fn exercise_policy_preserves_v2_currentness_for_empty_portfolio() {
    let signing = SigningKey::from_bytes(&[7; 32]);
    let public = signing.verifying_key().to_bytes();
    let verifier_for_epoch = |epoch| {
        LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
            scope_digest: digest("scope"),
            objective_digest: digest("objective"),
            authority_epoch: epoch,
            signers: vec![TrustedLearningSignerV1 {
                principal: AuthenticatedPrincipalV1 {
                    principal_id: id("evaluator"),
                    credential_chain_digest: digest("credential"),
                    signing_key_digest: Digest32::of_bytes(&public),
                    scope_digest: digest("scope"),
                    authority_epoch: epoch,
                    authenticated_at: 1,
                    expires_at: 10_000,
                },
                controller_id: id("controller:evaluator"),
                verifying_key: public,
                roles: vec![LearningEvidenceRoleV1::Evaluator],
                revoked_at: None,
            }],
        })
        .unwrap_or_else(|error| panic!("verifier: {error}"))
    };
    let verifier = verifier_for_epoch(/*epoch*/ 1);
    let graph = build_complete_generation(
        Generation::new(/*value*/ 1).expect("generation"),
        KnowledgeProjectionInputV2 {
            source_snapshot_digest: digest("kg-source"),
            generation_vector_digest: digest("generation-vector"),
            graph_profile_digest: digest("kg-profile"),
            complete_source_cut: true,
            nodes: Vec::new(),
            edges: Vec::new(),
        },
    )
    .expect("empty complete graph");
    let (mut value, mut context) = selected("portfolio:empty-policy");
    value.selected.clear();
    value.receipt.factor_ids.clear();
    value.receipt.total_token_upper_bound = 0;
    value.receipt.expected_utility_q32 = FixedQ32::ZERO;
    value.graph_generation_digest = graph.generation_digest;
    value.receipt.receipt_digest = digest_portfolio_receipt(&value);
    context.selected_portfolio_digest = selected_portfolio_digest(&value);
    context.graph_generation_digest = graph.generation_digest;
    context.trust_digest = verifier.trust_digest();
    let portfolio =
        verify_selected_prompt_portfolio_v2(value, context).expect("verified portfolio");
    let dir = tempfile::tempdir().expect("registry directory");
    let registry_path = dir.path().join("registry");
    let registry_owner =
        DurablePromptRegistry::open_state_dir(&registry_path, /*maximum_records*/ 64)
            .expect("empty registry");
    let registry = registry_owner.registry().expect("read registry");
    let request = PromptExercisePolicyRequestV2 {
        decision_boundary: PromptDecisionBoundaryV1::BeforeModelOrToolDispatch,
        current_state_digest: portfolio.context().state_digest(),
        generation_vector_digest: portfolio.context().generation_vector_digest(),
        model_tuple: portfolio.canonical().model_tuple.clone(),
        now_unix_ms: 10,
        wait_value_q32: FixedQ32::ZERO,
        wait_value_evidence_digest: digest("wait-evidence"),
        policy: PromptExercisePolicyV1 {
            policy_id: id("policy:exercise"),
            objective_digest: portfolio.context().objective_digest(),
            scope_digest: portfolio.context().scope_digest(),
            model_tuple_digest: portfolio.context().model_tuple_digest(),
            allowed_boundaries: vec![PromptDecisionBoundaryV1::BeforeModelOrToolDispatch],
            minimum_exercise_margin_q32: FixedQ32::ZERO,
            valid_from_unix_ms: 1,
            valid_until_unix_ms: 10_000,
        },
    };
    let decision = exercise_verified_portfolio_with_policy_v2(
        registry,
        &portfolio,
        &graph,
        &verifier,
        request.clone(),
    )
    .expect("policy decision");
    assert_eq!(
        decision.canonical().decision,
        PromptExerciseActionV1::NoIntervention
    );
    assert!(!decision.canonical().authority.grants_any());
    assert_eq!(
        decision.audit().policy_digest,
        request.policy.digest().expect("policy digest")
    );
    assert_eq!(decision.validate_seal(), Ok(()));

    let mut stale = request.clone();
    stale.current_state_digest = digest("changed-state");
    assert_eq!(
        exercise_verified_portfolio_with_policy_v2(registry, &portfolio, &graph, &verifier, stale),
        Err(VerifiedPromptErrorV2::Stale),
    );
    let mut expired = request.clone();
    expired.now_unix_ms = expired.policy.valid_until_unix_ms;
    assert_eq!(
        exercise_verified_portfolio_with_policy_v2(
            registry, &portfolio, &graph, &verifier, expired
        ),
        Err(VerifiedPromptErrorV2::Stale),
    );
    let mut forbidden = request.clone();
    forbidden.decision_boundary = PromptDecisionBoundaryV1::BeforePlanning;
    assert_eq!(
        exercise_verified_portfolio_with_policy_v2(
            registry, &portfolio, &graph, &verifier, forbidden
        ),
        Err(VerifiedPromptErrorV2::Stale),
    );
    let rotated = verifier_for_epoch(/*epoch*/ 2);
    assert_eq!(
        exercise_verified_portfolio_with_policy_v2(registry, &portfolio, &graph, &rotated, request),
        Err(VerifiedPromptErrorV2::TrustRotated),
    );
}
