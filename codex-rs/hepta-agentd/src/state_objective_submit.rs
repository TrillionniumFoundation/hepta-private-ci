//! Real first-stage caller: signed Objective publication -> existing Memory
//! candidate reader. This request creates no canonical run or Prepared context
//! and adds no writer. Its publication has the original RunStart replay rules.

use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
use codex_hepta_learning_ledger::RunStartAppendDisposition;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_objective::decode_objective_function_v1;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdPayload;
use crate::AgentdResponse;
use crate::AuthBusObjectiveIngress;
use crate::ObjectiveMemoryPublicationV1;
use crate::ObjectiveMemoryQueryV1;
use crate::ObjectiveMemoryReadResultV1;
use crate::ObjectiveMemorySubmissionV1;
use crate::objective_runtime::ObjectivePublicationResult;
use crate::objective_runtime::ObjectiveRuntimeHost;

use super::AgentdState;

impl AgentdState {
    #[allow(clippy::too_many_arguments)]
    pub(super) async fn submit_objective_candidates_response(
        &self,
        request_id: u64,
        current_generation: u64,
        host: &ObjectiveRuntimeHost,
        store: &CognitiveStore,
        request: AuthBusObjectiveIngress,
        memory: ObjectiveMemoryQueryV1,
        execution: &crate::NeuralCognitiveExecutionV1,
    ) -> Result<AgentdResponse, AgentdError> {
        // The new route validates its read before any durable publication. The
        // legacy ObjectiveStart path and signed-body encoding remain unchanged.
        if memory.query.is_empty() || memory.query.len() > 2048 || !(1..=4).contains(&memory.limit)
        {
            return Err(AgentdError::Invalid(
                "context requires a 1..2048 byte query and a 1..4 result limit".to_string(),
            ));
        }
        let publication = match host.publish(self, request, current_generation)? {
            ObjectivePublicationResult::Published(publication) => publication,
            ObjectivePublicationResult::Conflict {
                run_id,
                conflict_digest,
            } => {
                return self.response_with_payload(
                    request_id,
                    current_generation,
                    AgentdPayload::ObjectiveConflict {
                        run_id,
                        conflict_digest,
                    },
                );
            }
        };
        // Everything below runs after the original writer returned its actual
        // durable receipt. A read refusal must retain that publication identity.
        let receipt = ObjectiveMemoryPublicationV1 {
            owner_agent_id: self.identity.agent_id.to_string(),
            spawn_generation: self.identity.spawn_generation,
            generation: publication.record.snapshot.generation,
            run_id: publication.record.snapshot.run_id.to_string(),
            objective_digest: publication.record.snapshot.objective_digest.to_string(),
            objective_protocol_digest: publication.record.objective_function_v1_digest.to_string(),
            signed_body_digest: publication
                .record
                .authentication
                .signed_body_digest
                .to_string(),
            publication_digest: publication.published.publication.record_digest.to_string(),
            publication_sequence: publication.published.publication.sequence,
            publication_chain_digest: publication.published.publication.chain_digest.to_string(),
            idempotent: publication.published.publication.disposition
                == RunStartAppendDisposition::IdempotentReplay,
        };
        let mut response_generation = current_generation;
        let read = match publication.record.disposition {
            RunStartObjectiveDispositionV1::ExplicitAbstain => {
                ObjectiveMemoryReadResultV1::ExplicitAbstain
            }
            RunStartObjectiveDispositionV1::Compiled => {
                let result = async {
                    // Both selectors come from this exact published object,
                    // never from a future run, context or caller-provided ID.
                    let decoded = decode_objective_function_v1(
                        &publication.record.objective_function_v1_bytes,
                    )
                    .map_err(|error| {
                        AgentdError::Protocol(format!("published Objective: {error}"))
                    })?;
                    if decoded.protocol_digest() != publication.record.objective_function_v1_digest
                    {
                        return Err(AgentdError::Protocol(
                            "published Objective protocol binding differs".to_string(),
                        ));
                    }
                    self.objective_candidates_response(
                        request_id,
                        store,
                        decoded.objective_id(),
                        decoded.revision(),
                        Some(&receipt.publication_digest),
                        &memory.query,
                        memory.limit,
                        execution,
                    )
                    .await
                }
                .await;
                // The existing reader owns every live-authority/Objective
                // recheck across its awaits. Do not replace its selected error
                // with a second lookup or restart the signed submission.
                match result {
                    Ok(response) => {
                        response_generation = response.current_generation;
                        match response.payload {
                            AgentdPayload::ObjectiveMemoryCandidatesV1(observation) => {
                                ObjectiveMemoryReadResultV1::Candidates {
                                    observation: Box::new(observation),
                                }
                            }
                            AgentdPayload::Error { code, message } => {
                                ObjectiveMemoryReadResultV1::Refused {
                                    code,
                                    message: message.chars().take(512).collect(),
                                }
                            }
                            _ => ObjectiveMemoryReadResultV1::Refused {
                                code: "request_rejected".to_string(),
                                message: "candidate reader returned an unexpected payload"
                                    .to_string(),
                            },
                        }
                    }
                    Err(error) => ObjectiveMemoryReadResultV1::Refused {
                        // Preserve the existing control error code and bounded
                        // display of the original typed error, including its
                        // store-before-owner and live-authority precedence.
                        code: "request_rejected".to_string(),
                        message: error.to_string().chars().take(512).collect(),
                    },
                }
            }
        };
        let mut submission = ObjectiveMemorySubmissionV1 {
            publication: receipt,
            query_sha256: Digest32::of_bytes(memory.query.as_bytes()).to_string(),
            requested_limit: memory.limit,
            read,
            submission_digest: String::new(),
        };
        submission.submission_digest = submission.recompute_digest()?;
        let mut response = self.response_with_payload(
            request_id,
            response_generation,
            AgentdPayload::ObjectiveMemorySubmissionV1(submission),
        )?;
        // Bound the complete new response, including publication, Agentd
        // envelope and its wire newline. Never trim a verified observation.
        if serde_json::to_vec(&response)?.len().saturating_add(1)
            > crate::MAX_COGNITIVE_CONTEXT_BYTES
        {
            let AgentdPayload::ObjectiveMemorySubmissionV1(submission) = &mut response.payload
            else {
                unreachable!("constructed submission payload");
            };
            submission.read = ObjectiveMemoryReadResultV1::Refused {
                code: "candidate_response_too_large".to_string(),
                message: "publication retained; complete candidate response exceeds 8192 bytes"
                    .to_string(),
            };
            submission.submission_digest = submission.recompute_digest()?;
        }
        if serde_json::to_vec(&response)?.len().saturating_add(1)
            > crate::MAX_COGNITIVE_CONTEXT_BYTES
        {
            return Err(AgentdError::Protocol(
                "bounded publication receipt exceeds candidate response limit".to_string(),
            ));
        }
        Ok(response)
    }
}
