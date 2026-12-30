//! Reuse the signed seven-owner fixture; every prepared result is produced by
//! the real canonical runner. These inputs are test data, not measured benefit.

use super::*;

pub(crate) struct PreparedPublishedFixture {
    pub(crate) _root: tempfile::TempDir,
    pub(crate) runner: std::sync::Arc<AgentdIntelligenceProductRunnerV1>,
    pub(crate) record: codex_hepta_learning_ledger::RunStartRecordV1,
    pub(crate) prepared: PreparedAgentdIntelligenceRunV1,
    pub(crate) budget: AgentdInvocationBudgetV1,
}

pub(crate) async fn prepare(identity: &crate::AgentdIdentity) -> PreparedPublishedFixture {
    let running = identity
        .spawn_generation
        .checked_add(1)
        .expect("Running generation");
    let mut owners = owner_bindings();
    let evaluator = owners
        .iter_mut()
        .find(|owner| owner.owner_id.as_str() == "learning.eval")
        .expect("evaluator");
    evaluator.key_digest = super::super::evaluation_tests::fixture_evaluator_key_digest();
    evaluator.key_epoch = 1;
    let mut fixture = fixture_with_owners(owners);
    fixture.request.snapshot = CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
        objective_digest: fixture.request.snapshot.objective_digest(),
        authority_epoch: 11,
        body_generation: generation(running),
        configuration_digest: digest("agentd-intelligence-config"),
        revocation_frontier_digest: digest("revocation-frontier"),
        owner_bindings: fixture.owners.clone(),
    })
    .expect("same owners in actual Agentd generation");
    fixture.inputs.context_request.run_snapshot_digest = fixture.request.snapshot.digest();
    let binding = AgentdEvaluationBindingV1 {
        run_id: fixture.request.run_id.clone(),
        objective_digest: fixture.request.snapshot.objective_digest(),
        snapshot_digest: fixture.request.snapshot.digest(),
        context_receipt_digest: compile(fixture.inputs.context_request.clone())
            .expect("actual context compiler")
            .context_digest,
        candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
            fixture.request.legal_candidates.clone(),
        )
        .expect("actual legal candidates")
        .candidate_set_digest,
        selected_candidate_id: fixture.inputs.evaluation_request.candidate_id.clone(),
    };
    let (trust, evidence) =
        super::super::evaluation_tests::evidence_fixture(&binding, wall_clock_ms().expect("clock"));
    fixture.inputs.signed_evaluation = Some(evidence);
    let root = tempfile::tempdir().expect("authority root");
    let authority = root.path().join("authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let runner = std::sync::Arc::new(
        AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
            .expect("existing runner")
            .with_evaluation_trust(trust)
            .expect("actual evaluator trust"),
    );
    let mut record = crate::objective_runtime::test_run_start_record(
        fixture.request.run_id.as_str(),
        1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    let now = wall_clock_ms().expect("clock");
    record.admission.deadline_unix_micros = (now + 10_000) * 1_000;
    record.authentication.expires_at_ms = now + 2_000;
    record.snapshot.objective_digest = fixture.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = fixture.request.snapshot.authority_epoch();
    record.snapshot.generation = running;
    record.snapshot.fence_digest =
        Digest32::from_str(&crate::state::objective_run_fence(identity, running))
            .expect("actual Agentd fence");
    let invocation = crate::AgentdIntelligenceInvocationV1 {
        request: fixture.request,
        inputs: fixture.inputs,
        intuition_product: None,
    };
    invocation
        .validate(identity, &record)
        .expect("valid published invocation");
    let budget = AgentdInvocationBudgetV1::reserve_published(&runner, &record)
        .expect("original permit and signed deadline");
    let (outcome, budget) = runner
        .prepare_published_for_run_start(&record, invocation.request, invocation.inputs, budget)
        .await
        .expect("actual seven-owner preparation");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        panic!("actual owner result must be ready");
    };
    assert!(!prepared.envelope.authority.grants_any());
    assert_eq!(
        prepared.run_snapshot().deadline_ms,
        record.authentication.expires_at_ms
    );
    PreparedPublishedFixture {
        _root: root,
        runner,
        record,
        prepared,
        budget,
    }
}
