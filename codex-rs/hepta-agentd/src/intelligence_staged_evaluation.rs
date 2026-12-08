//! Late evidence consumption; construction never installs evaluator trust.

use super::*;
use crate::AgentdEvaluationStageInputV1;
use crate::bounded_execution_readiness::BoundedExecutionEvaluationSessionV1;
use std::sync::Arc;

pub(super) struct AgentdStagedEvaluationContextV1 {
    pub request: CanonicalIntelligenceRunRequestV1,
    pub intuition_request: CalibratedDecisionRequestV1,
    pub prediction: Option<Arc<crate::SoftwarePredictionObservationV1>>,
    pub has_intuition_product: bool,
    pub authority_file: PathBuf,
    pub authority_verifier: IntelligenceAuthorityVerifierV1,
    pub trust: Option<Arc<codex_hepta_learning_ledger::ActivatedLearningTrustV1>>,
    pub qualification: Option<Arc<crate::BoundedExecutionQualificationV1>>,
}

impl AgentdStagedEvaluationContextV1 {
    pub(super) fn evaluate(
        self,
        evidence: AgentdEvaluationStageInputV1,
        input: &CanonicalPortInputV1,
        candidate: &StableId,
        now: u64,
    ) -> Result<Digest32, AgentdIntelligenceEvaluationError> {
        if input.run_id != self.request.run_id
            || input.objective_digest != self.request.snapshot.objective_digest()
            || input.snapshot_digest != self.request.snapshot.digest()
        {
            return Err(AgentdIntelligenceEvaluationError::Binding);
        }
        let trust = self
            .trust
            .ok_or(AgentdIntelligenceEvaluationError::Binding)?;
        let mut oracle =
            FileBackedFreshnessOracleV1::new(self.authority_file, self.authority_verifier);
        let owner_id = StableId::new("learning.eval")
            .map_err(|_| AgentdIntelligenceEvaluationError::Binding)?;
        let current_owner = oracle
            .current(&owner_id)
            .map_err(|_| AgentdIntelligenceEvaluationError::Binding)?;
        let session = match (self.qualification, evidence) {
            (None, AgentdEvaluationStageInputV1::Independent(signed)) => {
                AgentdOwnerEvaluationSessionV1::Independent(AgentdEvaluationSessionV1 {
                    run_id: self.request.run_id,
                    current_owner,
                    trust,
                    signed,
                })
            }
            (Some(qualification), AgentdEvaluationStageInputV1::Bounded(signed)) => {
                if !self.has_intuition_product
                    || signed.binding.qualification_digest() != qualification.source_digest()
                {
                    return Err(AgentdIntelligenceEvaluationError::Binding);
                }
                signed
                    .binding
                    .require_invocation(&self.request, &self.intuition_request)
                    .map_err(|_| AgentdIntelligenceEvaluationError::Binding)?;
                signed
                    .binding
                    .require_prediction(
                        self.prediction
                            .as_deref()
                            .ok_or(AgentdIntelligenceEvaluationError::Binding)?,
                    )
                    .map_err(|_| AgentdIntelligenceEvaluationError::Binding)?;
                AgentdOwnerEvaluationSessionV1::Bounded(BoundedExecutionEvaluationSessionV1 {
                    qualification_digest: qualification.source_digest(),
                    objective_class: qualification.objective_class_digest(),
                    current_owner,
                    trust,
                    signed,
                })
            }
            _ => return Err(AgentdIntelligenceEvaluationError::Binding),
        };
        // These are the same real consumers used by preloaded V1: the use
        // attestation is verified against the actual context and selected ID,
        // followed by independent-evaluation or bounded-purpose checks.
        session.evaluate(input, candidate, now)
    }
}
