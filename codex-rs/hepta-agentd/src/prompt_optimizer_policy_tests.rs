use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use codex_hepta_learning_ledger::CandidateSetCompleteness;
use codex_hepta_learning_ledger::EpisodeDecision;
use codex_hepta_learning_ledger::LearningLedger;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::PromptDeliveryLineageV1;
use codex_hepta_prompt_optimizer::verified::product::PromptExercisePolicyBindingV2;
use codex_hepta_prompt_optimizer::verified::product::PromptExercisePolicyV2;
use codex_hepta_prompt_optimizer::verified::product::VerifiedSelectedPromptPortfolioV2;
use codex_hepta_prompt_optimizer::verified::product::verify_exercise_policy_context_v2;
use codex_hepta_types::ProbabilityQ32;

use crate::append_prompt_terminal_for_product_to_learning_v2;
use crate::optimize_compile_and_stage_prompt_with_policy_v2;

struct PolicyProductInput {
    authority: TestEvidenceAuthority,
    request: AgentdPromptOptimizationRequestV2,
    binding: PromptExercisePolicyBindingV2,
    portfolio: VerifiedSelectedPromptPortfolioV2,
    context: PromptExerciseContextV2,
}

fn policy_product_input(fixture: &PromptProductFixture) -> anyhow::Result<PolicyProductInput> {
    let PromptProductFixture {
        pipeline,
        factor,
        tuple,
        ..
    } = fixture;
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
    let candidate_receipt_digest = candidates.receipt.receipt_digest;
    let policy = pricing_policy();
    let authority =
        evidence_authority(/*same_controller*/ false, enumeration.objective_digest);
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
    let portfolio = select_portfolio_verified_v2(
        &priced,
        &graph,
        Vec::new(),
        &authority.verifier,
        portfolio_request.clone(),
        logical_now,
    )?;
    let binding = PromptExercisePolicyBindingV2 {
        policy: PromptExercisePolicyV2 {
            policy_id: id("policy:exercise-product"),
            objective_digest: enumeration.objective_digest,
            scope_digest: authority.verifier.scope_digest(),
            model_tuple_digest: tuple.digest(),
            allowed_boundaries: vec![PromptDecisionBoundaryV1::BeforeModelOrToolDispatch],
            minimum_exercise_margin_q32: FixedQ32::ZERO,
            valid_from_unix_ms: 1,
            valid_until_unix_ms: 900,
        },
        wait_value_evidence_digest: digest("wait-evidence:policy-product"),
    };
    let exercise_request = PromptExerciseRequestV1 {
        decision_boundary: PromptDecisionBoundaryV1::BeforeModelOrToolDispatch,
        current_state_digest: enumeration.state_digest,
        generation_vector_digest: enumeration.generation_vector_digest,
        model_tuple: tuple.clone(),
        now_unix_ms: logical_now,
        wait_value_q32: FixedQ32::ZERO,
        policy_digest: binding.policy.digest()?,
    };
    let context = PromptExerciseContextV2 {
        request: exercise_request.clone(),
        current_graph_generation_digest: graph.generation_digest,
        current_trust_digest: authority.verifier.trust_digest(),
        current_scope_digest: authority.verifier.scope_digest(),
        current_objective_digest: authority.verifier.objective_digest(),
        current_authority_epoch: authority.verifier.authority_epoch(),
    };
    let exercise =
        verify_exercise_policy_context_v2(&portfolio, context.clone(), &graph, &binding)?;
    let compilation_id = prompt_verified_compilation_id_v2(
        candidate_receipt_digest,
        priced.pricing_set_digest,
        portfolio.receipt.receipt_digest,
        exercise.verification_digest(),
        exercise.as_decision().portfolio_audit_digest(),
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
    Ok(PolicyProductInput {
        authority,
        request,
        binding,
        portfolio,
        context,
    })
}

#[test]
fn typed_policy_product_binds_terminal_to_its_exact_compilation() -> anyhow::Result<()> {
    let fixture = prompt_product_fixture()?;
    let input = policy_product_input(&fixture)?;
    let runtime = fixture.pipeline.runtime_owner();
    let rejected = optimize_compile_and_stage_prompt_with_policy_v2(
        &fixture.pipeline,
        &input.authority.verifier,
        AgentdPromptProductTarget {
            thread_id: "thread:one",
            turn_id: "turn:one",
            model: "gpt-test",
            requested_deadline_ms: fixture.wall_now + 60_000,
            tokenizer: &WrongTokenizer,
        },
        input.request.clone(),
        input.binding.clone(),
        Vec::new(),
    );
    assert!(matches!(
        rejected,
        Err(AgentdPromptProductErrorV2::Pipeline(_))
    ));
    assert_eq!(runtime.staged_count()?, 0);
    let receipt = optimize_compile_and_stage_prompt_with_policy_v2(
        &fixture.pipeline,
        &input.authority.verifier,
        AgentdPromptProductTarget {
            thread_id: "thread:one",
            turn_id: "turn:one",
            model: "gpt-test",
            requested_deadline_ms: fixture.wall_now + 60_000,
            tokenizer: &ByteTokenizer,
        },
        input.request,
        input.binding.clone(),
        Vec::new(),
    )?;
    receipt.validate()?;
    assert_eq!(
        receipt.product().disposition,
        AgentdPromptProductDispositionV2::Staged(PromptRuntimeStageDisposition::Inserted)
    );
    assert_eq!(
        receipt.exercise_audit().wait_value_evidence_digest,
        input.binding.wait_value_evidence_digest
    );
    assert_eq!(runtime.staged_count()?, 1);
    let staged = runtime
        .prepare(PromptRuntimePrepareRequest {
            thread_id: "thread:one".to_owned(),
            turn_id: "turn:one".to_owned(),
            model_context_window: Some(128),
        })?
        .context("policy product is staged")?;
    assert_eq!(
        staged.developer_fragments[0].text.as_bytes(),
        fixture.payload
    );
    assert_eq!(
        staged.compilation_id,
        receipt.product().compilation_binding_id
    );
    let mut ledger = LearningLedger::new();
    ledger.append(LedgerEvent::Decision(EpisodeDecision {
        record_id: id("decision:policy-product"),
        episode_id: id("episode:policy-product"),
        objective_digest: input.authority.verifier.objective_digest(),
        policy_id: id("policy:policy-product"),
        candidate_ids: vec![id("abstain"), id("prompt")],
        selected_candidate_id: id("prompt"),
        selected_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompleteness::Complete,
        support_digest: digest("decision-support:policy-product"),
    }))?;
    let lineage = PromptDeliveryLineageV1 {
        record_id: id("delivery:policy-product"),
        episode_id: id("episode:policy-product"),
        portfolio_receipt_digest: receipt.product().portfolio_receipt_digest,
        support_digest: digest("delivery-support:policy-product"),
    };
    assert!(matches!(
        append_prompt_terminal_for_product_to_learning_v2(
            &runtime,
            &mut ledger,
            "attempt:policy-product",
            receipt.product(),
            lineage.clone(),
        ),
        Err(AgentdPromptProductErrorV2::TerminalNotObserved)
    ));
    assert_eq!(ledger.records().len(), 1);
    let provider_digest = digest("provider-request:policy-product");
    runtime.record_dispatch(dispatch(
        &staged,
        "thread:one",
        "turn:one",
        "attempt:policy-product",
        "request:policy-product",
        provider_digest,
    ))?;
    runtime.record(delivered_terminal(
        &staged,
        "attempt:policy-product",
        "request:policy-product",
        provider_digest,
        /*observed_unix_ms*/ 11,
    ))?;

    let mut wrong_identity = receipt.product().clone();
    wrong_identity.compilation_binding_id = id("compilation:unbound-product");
    wrong_identity.receipt_digest = wrong_identity.compute_receipt_digest();
    assert!(matches!(
        append_prompt_terminal_for_product_to_learning_v2(
            &runtime,
            &mut ledger,
            "attempt:policy-product",
            &wrong_identity,
            lineage.clone(),
        ),
        Err(AgentdPromptProductErrorV2::InvalidProductBinding(
            "product compilation identity"
        ))
    ));
    let mut other_product = receipt.product().clone();
    other_product.pricing_set_digest = digest("pricing:other-product");
    other_product.compilation_binding_id = prompt_verified_compilation_id_v2(
        other_product.candidate_receipt_digest,
        other_product.pricing_set_digest,
        other_product.portfolio_receipt_digest,
        other_product.exercise_receipt_digest,
        other_product.portfolio_audit_digest,
    )?;
    other_product.receipt_digest = other_product.compute_receipt_digest();
    other_product.validate()?;
    assert!(matches!(
        append_prompt_terminal_for_product_to_learning_v2(
            &runtime,
            &mut ledger,
            "attempt:policy-product",
            &other_product,
            lineage.clone(),
        ),
        Err(AgentdPromptProductErrorV2::InvalidProductBinding(
            "terminal compilation identity"
        ))
    ));
    assert_eq!(ledger.records().len(), 1);
    append_prompt_terminal_for_product_to_learning_v2(
        &runtime,
        &mut ledger,
        "attempt:policy-product",
        receipt.product(),
        lineage,
    )?;
    assert_eq!(ledger.records().len(), 2);
    assert!(matches!(
        &ledger.records()[1].event,
        LedgerEvent::PromptDelivery(delivery)
            if delivery.compilation_id == receipt.product().compilation_binding_id
                && delivery.portfolio_receipt_digest == receipt.product().portfolio_receipt_digest
                && delivery.delivered
    ));
    assert_eq!(runtime.staged_count()?, 0);
    Ok(())
}

#[test]
fn typed_policy_rejects_invalid_context_before_staging() -> anyhow::Result<()> {
    let fixture = prompt_product_fixture()?;
    let input = policy_product_input(&fixture)?;
    let mut invalid = Vec::new();
    let mut missing_evidence = input.binding.clone();
    missing_evidence.wait_value_evidence_digest = Digest32::ZERO;
    invalid.push((input.context.clone(), missing_evidence.clone()));
    let mut no_epoch = input.context.clone();
    no_epoch.current_authority_epoch = 0;
    invalid.push((no_epoch, input.binding.clone()));
    let mut too_early = input.context.clone();
    too_early.request.now_unix_ms = 0;
    invalid.push((too_early, input.binding.clone()));
    let mut future_policy = input.binding.clone();
    future_policy.policy.valid_from_unix_ms = 101;
    let mut context = input.context.clone();
    context.request.policy_digest = future_policy.policy.digest()?;
    invalid.push((context, future_policy));
    let mut expired = input.context.clone();
    expired.request.now_unix_ms = input.binding.policy.valid_until_unix_ms;
    invalid.push((expired, input.binding.clone()));
    let mut wrong_boundary = input.binding.clone();
    wrong_boundary.policy.allowed_boundaries = vec![PromptDecisionBoundaryV1::BeforePlanning];
    let mut context = input.context.clone();
    context.request.policy_digest = wrong_boundary.policy.digest()?;
    invalid.push((context, wrong_boundary));
    let mut wrong_scope = input.binding.clone();
    wrong_scope.policy.scope_digest = digest("wrong-policy-scope");
    let mut context = input.context.clone();
    context.request.policy_digest = wrong_scope.policy.digest()?;
    invalid.push((context, wrong_scope));
    let mut wrong_model = input.binding.clone();
    wrong_model.policy.model_tuple_digest = digest("wrong-policy-model");
    let mut context = input.context.clone();
    context.request.policy_digest = wrong_model.policy.digest()?;
    invalid.push((context, wrong_model));
    let mut wrong_digest = input.context.clone();
    wrong_digest.request.policy_digest = digest("unbound-policy");
    invalid.push((wrong_digest, input.binding.clone()));
    for (context, binding) in invalid {
        assert!(
            verify_exercise_policy_context_v2(
                &input.portfolio,
                context,
                &input.request.graph,
                &binding,
            )
            .is_err()
        );
    }
    let mut graph = input.request.graph.clone();
    graph.source_snapshot_digest = digest("unbound-graph-source");
    assert!(matches!(
        verify_exercise_policy_context_v2(&input.portfolio, input.context, &graph, &input.binding,),
        Err(VerifiedPromptError::Graph(_))
    ));
    assert!(matches!(
        optimize_compile_and_stage_prompt_with_policy_v2(
            &fixture.pipeline,
            &input.authority.verifier,
            AgentdPromptProductTarget {
                thread_id: "thread:policy-rejected",
                turn_id: "turn:policy-rejected",
                model: "gpt-test",
                requested_deadline_ms: fixture.wall_now + 60_000,
                tokenizer: &ByteTokenizer,
            },
            input.request,
            missing_evidence,
            Vec::new(),
        ),
        Err(AgentdPromptProductErrorV2::Optimizer(
            VerifiedPromptError::EmptyDigest("wait-value evidence")
        ))
    ));
    assert_eq!(fixture.pipeline.runtime_owner().staged_count()?, 0);
    Ok(())
}

#[test]
fn typed_policy_margin_and_audit_bind_the_current_evidence() -> anyhow::Result<()> {
    let fixture = prompt_product_fixture()?;
    let input = policy_product_input(&fixture)?;
    let original = verify_exercise_policy_context_v2(
        &input.portfolio,
        input.context.clone(),
        &input.request.graph,
        &input.binding,
    )?;
    original.validate()?;
    assert_eq!(
        original.as_decision().decision,
        PromptExerciseActionV1::Exercise
    );
    assert_eq!(
        original.audit().graph_source_snapshot_digest,
        input.request.graph.source_snapshot_digest
    );
    assert_eq!(
        original.audit().graph_profile_digest,
        input.request.graph.graph_profile_digest
    );
    assert_eq!(
        original.audit().authority_epoch,
        input.authority.verifier.authority_epoch()
    );
    let mut margin = input.binding.clone();
    margin.policy.minimum_exercise_margin_q32 = FixedQ32::from_raw(/*raw*/ i64::MAX);
    let mut context = input.context.clone();
    context.request.policy_digest = margin.policy.digest()?;
    let waited = verify_exercise_policy_context_v2(
        &input.portfolio,
        context,
        &input.request.graph,
        &margin,
    )?;
    assert_eq!(waited.as_decision().decision, PromptExerciseActionV1::Wait);
    waited.validate()?;
    let mut changed_evidence = input.binding.clone();
    changed_evidence.wait_value_evidence_digest = digest("other-wait-evidence");
    let changed = verify_exercise_policy_context_v2(
        &input.portfolio,
        input.context.clone(),
        &input.request.graph,
        &changed_evidence,
    )?;
    assert_eq!(
        original.as_decision().receipt_digest,
        changed.as_decision().receipt_digest
    );
    assert_ne!(
        original.verification_digest(),
        changed.verification_digest()
    );
    let mut later = input.context.clone();
    later.request.now_unix_ms += 1;
    let later = verify_exercise_policy_context_v2(
        &input.portfolio,
        later,
        &input.request.graph,
        &input.binding,
    )?;
    assert_ne!(original.verification_digest(), later.verification_digest());
    let mut overflow = input.binding.clone();
    overflow.policy.minimum_exercise_margin_q32 = FixedQ32::from_raw(/*raw*/ 1);
    let mut context = input.context;
    context.request.wait_value_q32 = FixedQ32::from_raw(/*raw*/ i64::MAX);
    context.request.policy_digest = overflow.policy.digest()?;
    assert!(matches!(
        verify_exercise_policy_context_v2(
            &input.portfolio,
            context,
            &input.request.graph,
            &overflow,
        ),
        Err(VerifiedPromptError::Arithmetic)
    ));
    assert_eq!(fixture.pipeline.runtime_owner().staged_count()?, 0);
    Ok(())
}

#[test]
fn typed_policy_product_rejects_unbound_pair_input_before_staging() -> anyhow::Result<()> {
    let fixture = prompt_product_fixture()?;
    let mut input = policy_product_input(&fixture)?;
    input.request.pair_evidence.push(
        codex_hepta_prompt_optimizer::verified::product::PromptPairUtilityEvidenceV2 {
            left_factor_id: fixture.factor.factor_id.clone(),
            right_factor_id: id("factor:unbound-pair-input"),
            context: input.request.completeness.context.clone(),
            state_digest: input.request.enumeration.state_digest,
            graph_generation_digest: input.request.graph.generation_digest,
            edge_validity_digest: digest("unbound-pair-edge"),
            marginal_utility_q32: FixedQ32::ZERO,
            confidence_lower_q32: FixedQ32::ZERO,
            confidence_upper_q32: FixedQ32::ZERO,
            support_audit_digest: digest("unbound-pair-support"),
            evidence: input.request.pricing_evidence[0].evidence.clone(),
        },
    );
    assert!(matches!(
        optimize_compile_and_stage_prompt_with_policy_v2(
            &fixture.pipeline,
            &input.authority.verifier,
            AgentdPromptProductTarget {
                thread_id: "thread:unbound-pair",
                turn_id: "turn:unbound-pair",
                model: "gpt-test",
                requested_deadline_ms: fixture.wall_now + 60_000,
                tokenizer: &ByteTokenizer,
            },
            input.request,
            input.binding,
            Vec::new(),
        ),
        Err(AgentdPromptProductErrorV2::InvalidProductBinding(
            "use pricing-bound pair evidence"
        ))
    ));
    assert_eq!(fixture.pipeline.runtime_owner().staged_count()?, 0);
    Ok(())
}
