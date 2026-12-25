//! Late acquisition of evaluator evidence for the actual selected context.

use super::*;
use std::sync::Arc;

/// A host-installed, read-only evaluator client. Called once only after the
/// actual ContextCompiled receipt and candidate are known. Implementations must
/// honor the absolute deadline and must not dispatch effects or publish ledger
/// events. A request cannot install this client or evaluator trust. Returned
/// evidence still passes the existing independent signature and trust checks.
/// A timed-out blocking call may finish later; its result cannot be admitted.
pub trait AgentdEvaluationProviderV1: Send + Sync {
    fn provide(
        &self,
        binding: &AgentdEvaluationBindingV1,
        deadline: Instant,
    ) -> Result<AgentdSignedEvaluationV1, CanonicalPortFailureV1>;
}

pub(super) enum AgentdEvaluationMaterialV1 {
    Signed(AgentdSignedEvaluationV1),
    Deferred(Arc<dyn AgentdEvaluationProviderV1>),
}

pub(super) struct AgentdEvaluationSourceV1 {
    pub run_id: StableId,
    pub current_owner: CurrentOwnerStateV1,
    pub trust: Arc<codex_hepta_learning_ledger::ActivatedLearningTrustV1>,
    pub material: AgentdEvaluationMaterialV1,
    pub overall_deadline: Instant,
}

impl AgentdEvaluationSourceV1 {
    pub(super) fn evaluate(
        self,
        input: &CanonicalPortInputV1,
        candidate: &StableId,
    ) -> Result<Digest32, CanonicalPortFailureV1> {
        if self.run_id != input.run_id || input.stage != CanonicalStageV1::EvaluationAdmitted {
            return Err(AgentdOwnerPortsV1::reject(
                input.stage,
                "evaluation source binding",
            ));
        }
        let expired = || CanonicalPortFailureV1 {
            class: CanonicalPortFailureClassV1::TimedOut,
            evidence_digest: Digest32::of_bytes(b"hepta.agentd.evaluation-source.deadline.v1"),
        };
        let deadline = Instant::now()
            .checked_add(Duration::from_micros(input.budget_micros))
            .ok_or_else(expired)?
            .min(self.overall_deadline);
        if Instant::now() >= deadline {
            return Err(expired());
        }
        let signed = match self.material {
            AgentdEvaluationMaterialV1::Signed(signed) => signed,
            AgentdEvaluationMaterialV1::Deferred(provider) => provider.provide(
                &AgentdEvaluationBindingV1 {
                    run_id: input.run_id.clone(),
                    objective_digest: input.objective_digest,
                    snapshot_digest: input.snapshot_digest,
                    context_receipt_digest: input.predecessor_digest,
                    candidate_set_digest: input.candidate_set_digest,
                    selected_candidate_id: candidate.clone(),
                },
                deadline,
            )?,
        };
        if Instant::now() >= deadline {
            return Err(expired());
        }
        // Validate expiration at consumption time, after acquisition completes.
        let now = wall_clock_ms()
            .map_err(|_| AgentdOwnerPortsV1::reject(input.stage, "evaluation clock"))?;
        let receipt = AgentdEvaluationSessionV1 {
            run_id: self.run_id,
            current_owner: self.current_owner,
            trust: self.trust,
            signed,
        }
        .evaluate(input, candidate, now)
        .map_err(|_| {
            AgentdOwnerPortsV1::reject(input.stage, "signed evaluation binding or evidence")
        })?;
        if Instant::now() >= deadline {
            return Err(expired());
        }
        Ok(receipt)
    }
}
