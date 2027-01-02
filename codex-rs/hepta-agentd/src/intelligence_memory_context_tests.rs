//! The real original runner and durable Prompt owner with qualified fixtures.
//! This does not install a production provider, model profile or tokenizer.

use pretty_assertions::assert_eq;

use super::*;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn current_memory_and_context_use_one_real_portfolio_and_exact_delivery() {
    let (value, _legacy_context_trust) = signed::signed_fixture();
    let ndu = value.inputs.neural_tick.ndu_digest;
    let (mut files, mut neuron) =
        ModelFixture::create(&value.request, CalibrationFixture::InDomain);
    let tick = files.input(&value.request, ndu, /*sequence*/ 1, Digest32::ZERO);
    let output = neuron
        .tick_for_canonical(&value.request, tick)
        .expect("original model tick");
    let before = files.snapshot();
    let (prompt, compilation, _prompt_files) =
        crate::prompt_runtime::canonical_prompt_fixture(value.request.snapshot.objective_digest());
    let expected = compilation.compilation().clone();
    // The existing signed fixture attests its legacy Context compilation.
    // This route consumes the original Prompt owner's actual delivery set, so
    // its evaluator must independently attest that exact prepared Context.
    let binding = AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: value.request.snapshot.objective_digest(),
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: expected.delivery_set_digest,
        candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
            value.request.legal_candidates.clone(),
        )
        .expect("actual legal candidates")
        .candidate_set_digest,
        selected_candidate_id: value.inputs.evaluation_request.candidate_id.clone(),
    };
    let legacy = value
        .inputs
        .signed_evaluation
        .as_ref()
        .expect("legacy evaluator evidence");
    let current_payload = intelligence_evaluation_binding_payload_v1(&binding, &legacy.evidence)
        .expect("actual Context evaluation binding");
    assert!(legacy.use_attestation.payload_digest != Digest32::of_bytes(&current_payload));
    let (trust, signed_evaluation) =
        crate::intelligence_product::evaluation_tests::evidence_fixture(
            &binding,
            wall_clock_ms().expect("original clock"),
        );
    let source = prompt
        .canonical_context_source(&value.request, compilation)
        .expect("original Prompt owner binds exact result");
    let old = memory_inputs(
        value.inputs,
        neuron.canonical_source(),
        output.tick.checkpoint_after,
    );
    let inputs = AgentdIntelligenceMemoryInputsV2 {
        objective_envelope: old.objective_envelope,
        objective_profile: old.objective_profile,
        objective_context: old.objective_context,
        utility: old.utility,
        neural_source: old.neural_source,
        prompt_source: source.clone(),
        intuition_request: old.intuition_request,
        evaluation_request: old.evaluation_request,
        signed_evaluation: Some(signed_evaluation),
    };
    let temp = tempfile::tempdir().expect("authority directory");
    let authority = temp.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        crate::intelligence_authority_test_support::fixture_runner(authority, authority_verifier())
            .expect("original runner")
            .with_evaluation_trust(trust)
            .expect("original evaluator trust");
    let coordinator = product_test_coordinator();
    let outcome = runner
        .prepare_memory_context_for_composition(coordinator.composition(), value.request, inputs)
        .await
        .expect("original seven-owner path");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        panic!("qualified current inputs must prepare");
    };
    assert_eq!(
        prepared.envelope.prompt_receipt_digest,
        expected.portfolio_receipt_digest
    );
    assert_eq!(
        prepared.envelope.context_receipt_digest,
        expected.delivery_set_digest
    );
    assert_eq!(
        prepared.envelope.neural_receipt_digest,
        output.tick.checkpoint_after
    );
    assert_eq!(prepared.envelope.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(prompt.runtime_owner().staged_count().expect("pure read"), 0);
    assert_eq!(files.snapshot(), before);
    let mut substituted = prepared.clone();
    substituted.envelope.context_receipt_digest = digest("substituted context");
    assert!(
        source
            .stage_for_prepared(
                &substituted,
                "thread:canonical",
                "turn:canonical",
                "gpt-test"
            )
            .is_err()
    );
    assert_eq!(
        prompt
            .runtime_owner()
            .staged_count()
            .expect("no substituted stage"),
        0
    );
    // A second genuinely prepared legacy run has a later original budget.
    // Replacing only its public envelope must not lend that deadline to source.
    let (mut other, other_trust) = signed::signed_fixture();
    other.request.budget.total_micros += 1_000_000;
    let other_runner = crate::intelligence_authority_test_support::fixture_runner(
        temp.path().join("authority.json"),
        authority_verifier(),
    )
    .expect("second original runner")
    .with_evaluation_trust(other_trust)
    .expect("second original evaluator trust");
    let other = other_runner
        .prepare_for_composition(coordinator.composition(), other.request, other.inputs)
        .await
        .expect("second actual preparation");
    let AgentdIntelligenceProductOutcomeV1::Ready(mut borrowed) = other else {
        panic!("second qualified fixture must prepare");
    };
    assert!(borrowed.run_snapshot().deadline_ms > prepared.run_snapshot().deadline_ms);
    borrowed.envelope = prepared.envelope.clone();
    assert!(
        source
            .stage_for_prepared(&borrowed, "thread:canonical", "turn:borrowed", "gpt-test")
            .is_err()
    );
    assert_eq!(
        prompt
            .runtime_owner()
            .staged_count()
            .expect("no borrowed budget stage"),
        0
    );
    assert_eq!(
        source
            .stage_for_prepared(&prepared, "thread:canonical", "turn:canonical", "gpt-test")
            .expect("same exact original runtime writer"),
        crate::PromptRuntimeStageDisposition::Inserted
    );
    assert_eq!(
        source
            .stage_for_prepared(&prepared, "thread:canonical", "turn:canonical", "gpt-test")
            .expect("idempotent staging"),
        crate::PromptRuntimeStageDisposition::Unchanged
    );
    files.close_probes();
    drop(neuron);
    drop(prompt);
    assert!(
        source
            .stage_for_prepared(&prepared, "thread:canonical", "turn:retired", "gpt-test")
            .is_err()
    );
}

#[test]
fn current_prompt_source_rejects_run_changes_and_does_not_keep_writer_alive() {
    let value = fixture();
    let (prompt, compilation, directory) =
        crate::prompt_runtime::canonical_prompt_fixture(value.request.snapshot.objective_digest());
    let expected = compilation.compilation().clone();
    let source = prompt
        .canonical_context_source(&value.request, compilation)
        .expect("actual owner source");
    let mut input = port_input(&value.request, digest("actual prior neural stage"));
    input.stage = CanonicalStageV1::PromptPortfolioBuilt;
    let expires = deadline(&value.request);
    let observed = source
        .observe(&input, expires)
        .expect("original Prompt stage");
    assert_eq!(
        observed.portfolio_digest(),
        expected.portfolio_receipt_digest
    );
    input.stage = CanonicalStageV1::ContextCompiled;
    assert_eq!(
        observed
            .context_digest(&input)
            .expect("same Context witness"),
        expected.delivery_set_digest
    );
    let original = input.clone();
    input.run_id = id("different.run");
    assert!(observed.context_digest(&input).is_err());
    input = original.clone();
    input.objective_digest = digest("different objective");
    assert!(observed.context_digest(&input).is_err());
    input = original.clone();
    input.snapshot_digest = digest("different snapshot");
    assert!(observed.context_digest(&input).is_err());
    input = original;
    input.stage = CanonicalStageV1::PromptPortfolioBuilt;
    assert!(source.observe(&input, /*deadline_ms*/ 1).is_err());
    observed
        .revalidate()
        .expect("rejected reads did not mutate owner");
    drop(prompt);
    assert!(observed.revalidate().is_err());
    let successor = crate::AgentdPromptPipelineOwner::open_state_dirs(
        &directory.path().join("prompt-registry"),
        &directory.path().join("prompt-runtime"),
        /*maximum_registry_records*/ 64,
    )
    .expect("weak readback retained no writer lock");
    assert!(source.observe(&input, expires).is_err());
    assert_eq!(
        successor.runtime_owner().staged_count().expect("no write"),
        0
    );
}
