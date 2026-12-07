//! Explicit evaluation-purpose dispatch on the same authoritative owner.
//! There is no fallback from independent selection into bounded readiness.

use super::*;
use crate::AgentdEvaluationPurposeV1;
use crate::BoundedExecutionQualificationV1;
use crate::bounded_execution_readiness::BoundedExecutionEvaluationSessionV1;
use std::sync::Arc;

pub(super) enum AgentdOwnerEvaluationSessionV1 {
    Independent(AgentdEvaluationSessionV1),
    Bounded(BoundedExecutionEvaluationSessionV1),
}

impl AgentdOwnerEvaluationSessionV1 {
    pub(super) fn evaluate(
        self,
        input: &CanonicalPortInputV1,
        candidate: &StableId,
        now: u64,
    ) -> Result<Digest32, AgentdIntelligenceEvaluationError> {
        match self {
            Self::Independent(session) => session.evaluate(input, candidate, now),
            Self::Bounded(session) => session.evaluate(input, candidate, now).map_err(|error| {
                AgentdIntelligenceEvaluationError::BoundedReadiness(error.to_string())
            }),
        }
    }
}

impl AgentdIntelligenceProductRunnerV1 {
    /// Select a different, restricted execution purpose in host configuration.
    /// It cannot accept independent-selection inputs or create adoption rights.
    pub fn with_bounded_execution_readiness(
        mut self,
        qualification: BoundedExecutionQualificationV1,
    ) -> Result<Self, AgentdIntelligenceProductError> {
        if self.bounded_execution.is_some() || self.evaluation_trust.is_none() {
            return Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier);
        }
        self.bounded_execution = Some(Arc::new(qualification));
        Ok(self)
    }

    pub fn evaluation_purpose(&self) -> AgentdEvaluationPurposeV1 {
        match &self.bounded_execution {
            None => AgentdEvaluationPurposeV1::IndependentCandidateSelection,
            Some(qualification) => AgentdEvaluationPurposeV1::BoundedRegisteredSoftwareExecution {
                qualification_digest: qualification.source_digest(),
            },
        }
    }

    pub(super) fn prepare_evaluation_session(
        &self,
        request: &CanonicalIntelligenceRunRequestV1,
        inputs: &mut AgentdIntelligenceOwnerInputsV1,
    ) -> Result<Option<AgentdOwnerEvaluationSessionV1>, AgentdIntelligenceProductError> {
        let strict = inputs.signed_evaluation.take();
        let bounded = inputs.bounded_execution_readiness.take();
        // Preserve the original no-evidence path: a selected candidate still
        // fails at evaluation; an earlier abstention does not fabricate a proof.
        if self.bounded_execution.is_none() && strict.is_none() && bounded.is_none() {
            return Ok(None);
        }
        let trust = self
            .evaluation_trust
            .as_ref()
            .ok_or(AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
        let mut oracle = FileBackedFreshnessOracleV1::new(
            self.authority_file.clone(),
            self.authority_verifier.clone(),
        );
        let owner_id = StableId::new("learning.eval")
            .map_err(|_| AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
        let current_owner = oracle
            .current(&owner_id)
            .map_err(AgentdIntelligenceProductError::Canonical)?;
        let session = match (&self.bounded_execution, strict, bounded) {
            (None, Some(signed), None) => {
                AgentdOwnerEvaluationSessionV1::Independent(AgentdEvaluationSessionV1 {
                    run_id: request.run_id.clone(),
                    current_owner,
                    trust: Arc::clone(trust),
                    signed,
                })
            }
            (Some(qualification), None, Some(signed)) => {
                signed
                    .binding
                    .require_invocation(request, &inputs.intuition_request)
                    .map_err(|_| AgentdIntelligenceProductError::InvalidAuthorityVerifier)?;
                if signed.binding.qualification_digest() != qualification.source_digest() {
                    return Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier);
                }
                AgentdOwnerEvaluationSessionV1::Bounded(BoundedExecutionEvaluationSessionV1 {
                    qualification_digest: qualification.source_digest(),
                    objective_class: qualification.objective_class_digest(),
                    current_owner,
                    trust: Arc::clone(trust),
                    signed,
                })
            }
            _ => return Err(AgentdIntelligenceProductError::InvalidAuthorityVerifier),
        };
        Ok(Some(session))
    }
}
