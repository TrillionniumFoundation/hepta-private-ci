//! Reuse the existing seven-owner fixture with exact published Objective inputs.

use super::*;
use std::path::Path;

pub(crate) struct PreparedPublishedFixture {
    pub(crate) outcome: AgentdIntelligenceProductOutcomeV1,
    pub(crate) intuition_request: CalibratedDecisionRequestV1,
    pub(crate) run_snapshot_digest: Digest32,
    pub(crate) budget: AgentdInvocationBudgetV1,
    pub(crate) slots: std::sync::Arc<tokio::sync::Semaphore>,
}

impl PreparedAgentdIntelligenceRunV1 {
    pub(crate) fn preparation_deadline_for_test(&self) -> tokio::time::Instant {
        tokio::time::Instant::from_std(self.invocation_deadline.monotonic_for_test())
    }
}

pub(crate) async fn prepare_published_fixture(
    identity: &crate::AgentdIdentity,
    record: &codex_hepta_learning_ledger::RunStartRecordV1,
    objective: (
        &ObjectiveSourceEnvelopeV1,
        &ObjectiveAdmissionProfileV1,
        &ObjectiveAdmissionContextV1,
    ),
    root: &Path,
    started: AgentdInvocationStartV1,
) -> PreparedPublishedFixture {
    let mut owners = owner_bindings();
    let evaluator = owners.iter_mut()
        .find(|owner| owner.owner_id.as_str() == "learning.eval")
        .expect("independent evaluation owner");
    evaluator.key_digest = super::super::evaluation_tests::fixture_evaluator_key_digest();
    evaluator.key_epoch = 1;
    let mut fixture = fixture_for_publication(owners, ObjectiveFixture {
        profile: objective.1.clone(),
        envelope: objective.0.clone(),
        objective_context: objective.2.clone(),
        run_id: record.snapshot.run_id.clone(),
        authority_epoch: record.snapshot.authority_epoch,
        body_generation: record.snapshot.generation,
    });
    fixture.request.budget = CanonicalBudgetV1 {
        total_micros: 3_000_000,
        objective_micros: 400_000,
        utility_micros: 400_000,
        neural_micros: 400_000,
        prompt_micros: 400_000,
        intuition_micros: 400_000,
        context_micros: 400_000,
        evaluation_micros: 400_000,
    };
    assert_eq!(fixture.request.snapshot.objective_digest(), record.snapshot.objective_digest);
    let binding = AgentdEvaluationBindingV1 {
        run_id: fixture.request.run_id.clone(),
        objective_digest: fixture.request.snapshot.objective_digest(),
        snapshot_digest: fixture.request.snapshot.digest(),
        context_receipt_digest: compile(fixture.inputs.context_request.clone())
            .expect("actual context compiler").context_digest,
        candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
            fixture.request.legal_candidates.clone(),
        ).expect("actual legal candidates").candidate_set_digest,
        selected_candidate_id: fixture.inputs.evaluation_request.candidate_id.clone(),
    };
    let (trust, signed) = super::super::evaluation_tests::evidence_fixture(
        &binding, wall_clock_ms().expect("owner clock"),
    );
    fixture.inputs.signed_evaluation = Some(signed);
    let authority = root.join("published-intelligence-authority.json");
    write_authority_file(&authority, &fixture.owners, fixture.request.snapshot.revocation_frontier_digest());
    let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
        .expect("registered owner verifier").with_evaluation_trust(trust)
        .expect("activated independent evaluation trust");
    let invocation = crate::AgentdIntelligenceInvocationV1 {
        request: fixture.request,
        inputs: fixture.inputs,
        intuition_product: None,
    };
    invocation.validate(identity, record).expect("real publication binding");
    let intuition_request = invocation.inputs.intuition_request.clone();
    let run_snapshot_digest = invocation.request.snapshot.digest();
    let budget = AgentdInvocationBudgetV1::reserve_published(&runner, record, started)
        .expect("original signed limits");
    let slots = std::sync::Arc::clone(&runner.worker_slots);
    let (outcome, budget) = runner.prepare_published_for_run_start(
        record, invocation.request, invocation.inputs, None, budget,
    ).await.expect("actual seven-owner preparation");
    PreparedPublishedFixture { outcome, intuition_request, run_snapshot_digest, budget, slots }
}
