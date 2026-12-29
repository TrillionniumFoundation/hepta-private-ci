//! Reuse the existing seven-owner fixture with exact published Objective inputs.

use super::*;
use std::path::Path;

pub(crate) struct PreparedPublishedFixture {
    pub(crate) outcome: AgentdIntelligenceProductOutcomeV1,
    pub(crate) intuition_request: CalibratedDecisionRequestV1,
    pub(crate) run_snapshot_digest: Digest32,
}

impl PreparedAgentdIntelligenceRunV1 {
    pub(crate) fn preparation_deadline_for_test(&self) -> tokio::time::Instant {
        self.preparation_deadline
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
) -> PreparedPublishedFixture {
    let mut owners = owner_bindings();
    let evaluator = owners
        .iter_mut()
        .find(|owner| owner.owner_id.as_str() == "learning.eval")
        .expect("independent evaluation owner");
    evaluator.key_digest = super::super::evaluation_tests::fixture_evaluator_key_digest();
    evaluator.key_epoch = 1;
    let mut fixture = fixture_for_objective(
        owners,
        ObjectiveFixture {
            profile: objective.1.clone(),
            envelope: objective.0.clone(),
            objective_context: objective.2.clone(),
            run_id: record.snapshot.run_id.clone(),
            authority_epoch: record.snapshot.authority_epoch,
            body_generation: record.snapshot.generation,
        },
    );
    fixture.request.budget = CanonicalBudgetV1 {
        total_micros: 10_000_000,
        objective_micros: 1_000_000,
        utility_micros: 1_000_000,
        neural_micros: 1_000_000,
        prompt_micros: 1_000_000,
        intuition_micros: 1_000_000,
        context_micros: 1_000_000,
        evaluation_micros: 1_000_000,
    };
    assert_eq!(
        fixture.request.snapshot.objective_digest(),
        record.snapshot.objective_digest
    );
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
    let (trust, signed) = super::super::evaluation_tests::evidence_fixture(
        &binding,
        wall_clock_ms().expect("owner clock"),
    );
    fixture.inputs.signed_evaluation = Some(signed);
    let authority = root.join("published-intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
        .expect("registered owner verifier")
        .with_evaluation_trust(trust)
        .expect("activated independent evaluation trust");
    let invocation = crate::AgentdIntelligenceInvocationV1 {
        request: fixture.request,
        inputs: fixture.inputs,
        intuition_product: None,
    };
    invocation
        .validate(identity, record)
        .expect("real publication binding");
    let intuition_request = invocation.inputs.intuition_request.clone();
    let run_snapshot_digest = invocation.request.snapshot.digest();
    let budget = AgentdInvocationBudgetV1::reserve_published(&runner, record)
        .expect("original signed limits");
    let outcome = runner
        .prepare_published_for_run_start(record, invocation.request, invocation.inputs, budget)
        .await
        .expect("actual seven-owner preparation");
    PreparedPublishedFixture {
        outcome,
        intuition_request,
        run_snapshot_digest,
    }
}

impl crate::AgentdIntelligenceInvocationV1 {
    /// Assemble test values for six readers after a real Objective publication.
    /// No authority file, runtime installation or signed evaluation is created.
    pub(crate) fn unprepared_publication_readers(
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        objective: &crate::AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Self {
        let mut fixture = fixture_for_objective(
            owner_bindings(),
            ObjectiveFixture {
                profile: objective.objective_profile().clone(),
                envelope: objective.objective_envelope().clone(),
                objective_context: objective.objective_context().clone(),
                run_id: record.snapshot.run_id.clone(),
                authority_epoch: record.snapshot.authority_epoch,
                body_generation: record.snapshot.generation,
            },
        );
        assert_eq!(
            fixture.request.snapshot.objective_digest(),
            record.snapshot.objective_digest
        );
        fixture.request.snapshot =
            CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
                objective_digest: record.snapshot.objective_digest,
                authority_epoch: record.snapshot.authority_epoch,
                body_generation: generation(record.snapshot.generation),
                configuration_digest: Self::configuration_digest(record),
                revocation_frontier_digest: fixture.request.snapshot.revocation_frontier_digest(),
                owner_bindings: fixture.owners,
            })
            .expect("test request for the actual record");
        fixture.inputs.neural_tick.body_digest = record.runtime_body_digest;
        fixture.inputs.prompt_request.registry_snapshot_digest =
            record.snapshot.prompt_registry_digest;
        Self {
            request: fixture.request,
            inputs: fixture.inputs,
            intuition_product: None,
        }
    }
}
