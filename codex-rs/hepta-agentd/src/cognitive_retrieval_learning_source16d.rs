//! Explicit source-era tag-9 evidence; it is never a tag-12 preparation or
//! evidence of native delivery. The normal product constructor stays Current.

use super::*;
use codex_hepta_learning_ledger::retrieval_assignment_event_with_delivery_policy;

pub(crate) struct CognitiveRetrievalDelivery<'a> {
    pub(crate) delivered_candidates: &'a [RetrievalCandidateIdentityV1],
    pub(crate) context_exposed: bool,
    pub(crate) published_context_digest: Option<Digest32>,
    pub(crate) downstream_policy_digest: Option<Digest32>,
    pub(crate) delivery_propensity: ProbabilityQ32,
}

impl CognitiveRetrievalLearningSink {
    /// Select the historical tag-9 protocol with an already owned durable
    /// writer. Its exposure flags are historical facts, not native receipts.
    #[must_use]
    pub fn new_source16d_v1(writer: LedgerWriter) -> Self {
        Self {
            writer: Mutex::new(writer),
            admission: None,
            evidence_profile: RetrievalEvidenceProfile::Source16d,
        }
    }

    pub(super) fn append_source16d_context_evidence(
        &self,
        request: RetrievalPreparationRequestV1<'_>,
    ) -> Result<AppendReceipt, String> {
        let RetrievalPreparationRequestV1 {
            owner,
            body_generation,
            request_id,
            observation,
            prepared_candidates,
            prepared_context_digest,
            downstream_policy_digest,
            delivery_propensity,
        } = request;
        self.append_source16d_with_delivery_policy(
            owner,
            body_generation,
            request_id,
            observation,
            CognitiveRetrievalDelivery {
                delivered_candidates: prepared_candidates,
                context_exposed: !prepared_candidates.is_empty(),
                published_context_digest: prepared_context_digest,
                downstream_policy_digest,
                delivery_propensity,
            },
        )
    }

    #[cfg(test)]
    pub(super) fn append_source16d_observation(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request_id: u64,
        observation: &RetrievalAssignmentObservationV1,
    ) -> Result<AppendReceipt, String> {
        self.append_source16d_with_delivery_policy(
            owner,
            body_generation,
            request_id,
            observation,
            CognitiveRetrievalDelivery {
                delivered_candidates: &[],
                context_exposed: false,
                published_context_digest: None,
                downstream_policy_digest: None,
                delivery_propensity: ProbabilityQ32::ONE,
            },
        )
    }

    pub(super) fn append_source16d_with_delivery_policy(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request_id: u64,
        observation: &RetrievalAssignmentObservationV1,
        delivery: CognitiveRetrievalDelivery<'_>,
    ) -> Result<AppendReceipt, String> {
        let CognitiveRetrievalDelivery {
            delivered_candidates,
            context_exposed,
            published_context_digest,
            downstream_policy_digest,
            delivery_propensity,
        } = delivery;
        if !matches!(self.evidence_profile, RetrievalEvidenceProfile::Source16d) {
            return Err(
                "legacy retrieval evidence requires the explicit Source16d profile".to_string(),
            );
        }
        let episode_id = StableId::new(format!(
            "retrieval-episode:{}:{body_generation}:{request_id}",
            owner.as_str()
        ))
        .map_err(|error| error.to_string())?;

        let mut identity_bytes = b"hepta.agentd.retrieval-assignment.v1".to_vec();
        let owner_bytes = owner.as_str().as_bytes();
        identity_bytes.extend_from_slice(
            &u64::try_from(owner_bytes.len())
                .unwrap_or(u64::MAX)
                .to_be_bytes(),
        );
        identity_bytes.extend_from_slice(owner_bytes);
        identity_bytes.extend_from_slice(&body_generation.to_be_bytes());
        identity_bytes.extend_from_slice(&request_id.to_be_bytes());
        let record_id = StableId::new(format!(
            "retrieval-assignment:{}",
            Digest32::of_bytes(&identity_bytes)
        ))
        .map_err(|error| error.to_string())?;

        let event = retrieval_assignment_event_with_delivery_policy(
            record_id,
            episode_id,
            observation,
            delivered_candidates,
            context_exposed,
            published_context_digest,
            downstream_policy_digest,
            delivery_propensity,
        )
        .map_err(|error| error.to_string())?;
        let mut writer = self
            .writer
            .lock()
            .map_err(|_| "retrieval learning ledger writer lock poisoned".to_string())?;
        let LedgerEvent::RetrievalAssignment(assignment) = event else {
            return Err("retrieval assignment bridge emitted wrong event kind".to_string());
        };
        writer
            .append_retrieval_assignment_current(assignment)
            .map_err(|error| error.to_string())
    }
}
