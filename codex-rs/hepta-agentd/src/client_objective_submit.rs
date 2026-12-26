//! Signed publication plus a first candidate read, with no automatic retry.

use codex_hepta_objective::decode_source_envelope_json_v1;
use codex_hepta_types::Digest32;

use crate::AuthBusObjectiveIngress;
use crate::ObjectiveMemoryQueryV1;
use crate::ObjectiveMemoryReadResultV1;
use crate::ObjectiveMemorySubmitOutcomeV1;

use super::*;

impl AgentdClient {
    /// Publish through the existing signed Objective writer and read candidates
    /// before Run/Context preparation. A read refusal remains a successful
    /// publication observation. This method never retries or starts a run.
    pub async fn submit_objective_with_candidates_v1(
        &self,
        request: AuthBusObjectiveIngress,
        memory: ObjectiveMemoryQueryV1,
    ) -> Result<ObjectiveMemorySubmitOutcomeV1, AgentdError> {
        let body = request.body.clone();
        let body_digest = Sha256Digest::for_bytes(&serde_json::to_vec(&body)?);
        let response = self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: crate::AgentdMethod::ObjectiveSubmitWithCandidatesV1 {
                    request,
                    memory: memory.clone(),
                },
            })
            .await?;
        if serde_json::to_vec(&response)?.len().saturating_add(1)
            > crate::MAX_COGNITIVE_CONTEXT_BYTES
        {
            return Err(invalid_response());
        }
        let observation = match response.payload {
            AgentdPayload::ObjectiveMemorySubmissionV1(observation) => observation,
            AgentdPayload::ObjectiveConflict {
                run_id,
                conflict_digest,
            } => {
                if run_id != body.run_id || conflict_digest.parse::<Digest32>().is_err() {
                    return Err(invalid_response());
                }
                return Ok(ObjectiveMemorySubmitOutcomeV1::Conflict {
                    run_id,
                    conflict_digest,
                });
            }
            payload => return unexpected(payload),
        };
        let publication = &observation.publication;
        if publication.owner_agent_id != self.expected_agent_id.as_str()
            || publication.spawn_generation != self.spawn_generation
            || publication.generation == 0
            || publication.run_id != body.run_id
            || publication.signed_body_digest != body_digest.as_str()
            || publication.publication_sequence == 0
            || [
                &publication.objective_digest,
                &publication.objective_protocol_digest,
                &publication.publication_digest,
                &publication.publication_chain_digest,
            ]
            .into_iter()
            .any(|value| {
                value
                    .parse::<Digest32>()
                    .map_or(true, codex_hepta_types::Digest32::is_zero)
            })
            || observation.query_sha256 != Sha256Digest::for_bytes(memory.query.as_bytes()).as_str()
            || observation.requested_limit != memory.limit
            || !(1..=4).contains(&memory.limit)
            || memory.query.is_empty()
            || memory.query.len() > 2048
            || observation.submission_digest != observation.recompute_digest()?
        {
            return Err(invalid_response());
        }
        match &observation.read {
            ObjectiveMemoryReadResultV1::Candidates {
                observation: candidates,
            } => {
                // Parse the same original signed input only after the server's
                // reply, preserving the server's admission/error ordering.
                let source = decode_source_envelope_json_v1(body.source_envelope_json.as_bytes())
                    .map_err(|_| invalid_response())?;
                self.validate_objective_candidates(
                    candidates,
                    &source.request_id,
                    body.objective_revision,
                    Some(&publication.publication_digest),
                    &memory.query,
                    memory.limit,
                )?;
                if candidates.input.objective_digest != publication.objective_digest
                    || candidates.input.objective_protocol_digest
                        != publication.objective_protocol_digest
                    || candidates.input.publication_sequence != publication.publication_sequence
                    || candidates.input.publication_chain_digest
                        != publication.publication_chain_digest
                    || response.current_generation != publication.generation
                {
                    return Err(invalid_response());
                }
            }
            ObjectiveMemoryReadResultV1::Refused { code, message } => {
                if code.is_empty() || code.len() > 64 || message.chars().count() > 512 {
                    return Err(invalid_response());
                }
            }
            ObjectiveMemoryReadResultV1::ExplicitAbstain => {}
        }
        Ok(ObjectiveMemorySubmitOutcomeV1::Published { observation })
    }
}
