//! Concrete forward control client. The result is a candidate observation,
//! never an attached context, model input, ACK receipt or use grant.

use std::collections::BTreeSet;

use codex_hepta_contracts::Sha256Digest;

use crate::ObjectiveMemoryCandidateStageV1;
use crate::ObjectiveMemoryCandidatesV1;

use super::*;

#[path = "client_objective_submit.rs"]
mod submission;

impl AgentdClient {
    pub async fn cognitive_candidates_for_objective_v1(
        &self,
        objective_id: String,
        objective_revision: u64,
        publication_digest: Option<String>,
        query: String,
        limit: u16,
    ) -> Result<ObjectiveMemoryCandidatesV1, AgentdError> {
        let payload = self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: crate::AgentdMethod::CognitiveCandidatesForObjectiveV1 {
                    objective_id: objective_id.clone(),
                    objective_revision,
                    publication_digest: publication_digest.clone(),
                    query: query.clone(),
                    limit,
                },
            })
            .await?
            .payload;
        let AgentdPayload::ObjectiveMemoryCandidatesV1(observation) = payload else {
            return unexpected(payload);
        };
        self.validate_objective_candidates(
            &observation,
            &objective_id,
            objective_revision,
            publication_digest.as_deref(),
            &query,
            limit,
        )?;
        Ok(observation)
    }

    pub(super) fn validate_objective_candidates(
        &self,
        observation: &ObjectiveMemoryCandidatesV1,
        objective_id: &str,
        objective_revision: u64,
        publication_digest: Option<&str>,
        query: &str,
        limit: u16,
    ) -> Result<(), AgentdError> {
        let returned =
            u16::try_from(observation.candidates.len()).map_err(|_| invalid_response())?;
        let mut ids = BTreeSet::new();
        if observation.stage != ObjectiveMemoryCandidateStageV1::Candidates
            || observation.input.owner_agent_id != self.expected_agent_id.as_str()
            || observation.input.spawn_generation != self.spawn_generation
            || observation.input.objective_id != objective_id
            || observation.input.objective_revision != objective_revision
            || publication_digest
                .is_some_and(|expected| expected != observation.input.publication_digest)
            || observation.input.publication_sequence == 0
            || observation.query_sha256 != Sha256Digest::for_bytes(query.as_bytes()).as_str()
            || observation.requested_limit != limit
            || usize::try_from(observation.maximum_response_bytes).ok()
                != Some(crate::MAX_COGNITIVE_CONTEXT_BYTES)
            || !(1..=4).contains(&limit)
            || returned > limit
            || returned.checked_add(observation.omitted_observed_candidates)
                != Some(observation.observed_candidates)
            || (observation.selected_rank_policy_applied
                && observation.selected_rank_policy_digest.is_none())
            || observation.request_digest != observation.recompute_request_digest()?
            || observation.candidate_receipt_digest != observation.recompute_candidate_receipt()?
            || serde_json::to_vec(observation)?.len() > crate::MAX_COGNITIVE_CONTEXT_BYTES
            || observation.candidates.iter().any(|candidate| {
                !ids.insert(candidate.memory_id.as_str())
                    || candidate.revision == 0
                    || candidate.content_sha256
                        != Sha256Digest::for_bytes(candidate.content.as_bytes()).as_str()
            })
        {
            return Err(invalid_response());
        }
        Ok(())
    }
}

fn invalid_response() -> AgentdError {
    AgentdError::Protocol(
        "Objective candidate response does not bind its actual request and bounded read"
            .to_string(),
    )
}
