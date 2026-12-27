//! Signed-control fixtures only. The checked run opens a real Sparse journal.
//! The model, observation, scoring rule and evaluator data remain synthetic.
use super::cell::support;
use super::selected_evaluation::ReturnMode;
use super::selected_evaluation::selected_port;
use super::*;
use crate::AgentdCanonicalObjectiveMaterialV1;
use crate::AgentdCellScoredPolicyV1;
use crate::AgentdCellScoringPortV1;
use crate::AgentdCommittedCellFeaturesV1;
use crate::AgentdCommittedRunV1;
use crate::AgentdIdentity;
use crate::AgentdIntuitionProductInvocationV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;

type Qualify = Box<
    dyn FnOnce(
            &CalibratedDecisionRequestV1,
            Digest32,
            Digest32,
        ) -> AgentdIntuitionProductInvocationV1
        + Send
        + Sync,
>;

struct SignedScorer {
    first: support::Scorer,
    snapshot: Digest32,
    qualify: Option<Qualify>,
}

impl AgentdCellScoringPortV1 for SignedScorer {
    fn score_committed(
        &mut self,
        features: &AgentdCommittedCellFeaturesV1,
        request: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        let mut scored = self.first.score_committed(features, request)?;
        let sign = self.qualify.take().expect("only one committed score");
        let decision = sign(
            &scored.request,
            self.snapshot,
            features.feature_snapshot_digest(),
        );
        assert_eq!(
            decision.scoring.scored_outputs_digest,
            scored.product.scoring.scored_outputs_digest
        );
        assert_eq!(
            decision.scoring.feature_snapshot_digest,
            features.feature_snapshot_digest()
        );
        scored.product = decision;
        Ok(scored)
    }
}

fn owners() -> Vec<OwnerBindingV1> {
    let mut owners = owner_bindings();
    let evaluator = owners
        .iter_mut()
        .find(|owner| owner.owner_id == id("learning.eval"))
        .expect("evaluation owner");
    evaluator.key_digest = super::super::evaluation_tests::fixture_evaluator_key_digest();
    evaluator.key_epoch = 1;
    owners
}

pub(crate) fn runner(
    root: &Path,
    objective_digest: Digest32,
    activation: u64,
) -> Arc<AgentdIntelligenceProductRunnerV1> {
    // Only the objective, signer definitions and their activation affect trust.
    // Discard this temporary bundle. Only the selected owner's port can supply
    // the actual run's signed candidate to the runner below.
    let identity = AgentdEvaluationBindingV1 {
        run_id: id("run.preflight"),
        objective_digest,
        snapshot_digest: digest("preflight-snapshot"),
        context_receipt_digest: digest("preflight-context"),
        candidate_set_digest: digest("preflight-set"),
        selected_candidate_id: id("action.read"),
    };
    let (trust, _) = super::super::evaluation_tests::evidence_fixture(&identity, activation);
    let path = root.join("committed-owner-authority.json");
    write_authority_file(&path, &owners(), digest("revocation-frontier"));
    Arc::new(
        AgentdIntelligenceProductRunnerV1::new(path, authority_verifier())
            .expect("actual runner")
            .with_evaluation_trust(trust)
            .expect("registered evaluator"),
    )
}

pub(crate) fn open(
    identity: &AgentdIdentity,
    record: &RunStartRecordV1,
    objective: &AgentdCanonicalObjectiveMaterialV1<'_>,
    activation: u64,
    observed: Arc<Mutex<Vec<AgentdEvaluationBindingV1>>>,
    qualify: Qualify,
) -> AgentdCommittedRunV1 {
    let mut fixture = fixture_for_publication(
        owners(),
        ObjectiveFixture {
            profile: objective.objective_profile().clone(),
            envelope: objective.objective_envelope().clone(),
            objective_context: objective.objective_context().clone(),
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
    let binding = AgentdEvaluationBindingV1 {
        run_id: fixture.request.run_id.clone(),
        objective_digest: fixture.request.snapshot.objective_digest(),
        snapshot_digest: fixture.request.snapshot.digest(),
        context_receipt_digest: compile(fixture.inputs.context_request.clone())
            .expect("context compiler")
            .context_digest,
        candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
            fixture.request.legal_candidates.clone(),
        )
        .expect("legal candidates")
        .candidate_set_digest,
        selected_candidate_id: fixture.inputs.evaluation_request.candidate_id.clone(),
    };
    assert_eq!(binding.objective_digest, record.snapshot.objective_digest);
    let (_, signed) = super::super::evaluation_tests::evidence_fixture(&binding, activation);
    let scorer = SignedScorer {
        first: support::Scorer(
            Arc::new(Mutex::new(Vec::new())),
            codex_hepta_intuition::CanonicalRiskRuleV1::HighOnlySlowPath,
        ),
        snapshot: binding.snapshot_digest,
        qualify: Some(qualify),
    };
    let root = identity.home_root.join("committed-cell");
    std::fs::create_dir(&root).expect("fresh owner directory");
    let stage = support::stage_with_scorer(
        &root,
        &fixture,
        /*observation*/ 3,
        Arc::new(Mutex::new(support::ControlState::default())),
        scorer,
        identity.agent_id.as_str(),
    );
    assert!(fixture.inputs.signed_evaluation.is_none());
    AgentdCommittedRunV1 {
        request: fixture.request,
        inputs: fixture.inputs,
        cell: crate::AgentdCanonicalCellStageV3::Single(crate::AgentdCanonicalCellStageV2::Sparse(
            stage,
        )),
        evaluation: selected_port(vec![signed], observed, ReturnMode::Exact),
    }
}
