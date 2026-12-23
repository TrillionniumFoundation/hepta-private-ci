//! Local-operator control of the embedding's original App Server observation owner.
//! This does not install a writer, grant Replay, or expose a model-visible tool.

use codex_app_server::OrdinaryMemoryHostError;
use codex_hepta_agent_protocol::OrdinaryMemoryControlV1;
use codex_hepta_agent_protocol::OrdinaryMemoryQueryV1;
use codex_hepta_agent_protocol::OrdinaryMemoryReadOutcomeV1;
use codex_hepta_agent_protocol::OrdinaryMemoryResponseV1;
use codex_hepta_agent_protocol::OrdinaryMemoryResultV1;
use codex_hepta_memory::ProductionCognitiveCommitAcknowledgementV1;
use codex_hepta_memory::ProductionCognitiveMutationQueryV1;
use codex_hepta_memory::ProductionCognitiveReadbackError;
use codex_protocol::ThreadId;

use super::*;

impl AgentdState {
    fn ordinary_memory_current(&self, generation: u64) -> bool {
        if self.refresh_generation().is_err() {
            return false;
        }
        let Ok(runtime) = self.runtime.lock() else {
            return false;
        };
        runtime.current_generation == generation
            && require_cognitive_control_ready(
                runtime.lifecycle,
                runtime.app_server_ready,
                runtime.critical_stores_ready,
                runtime.revocation_ready,
                runtime.required_ports_ready,
                runtime.admission_open,
                runtime.fenced,
            )
            .is_ok()
    }

    pub(super) async fn ordinary_memory_control(
        &self,
        generation: u64,
        request: OrdinaryMemoryControlV1,
    ) -> AgentdPayload {
        if !cfg!(unix) || request.validate().is_err() || !self.ordinary_memory_current(generation) {
            return rejected("ordinary observation control is not current or request is invalid");
        }
        let Some(host) = self.ordinary_memory.get() else {
            return rejected("this runtime has no installed ordinary observation writer");
        };
        // The stored capability is embedding-owned. No request supplies this identity.
        if host.owner_agent_id() != self.identity.agent_id.as_str() {
            return rejected("ordinary observation owner does not match this Agent");
        }
        let result = match request {
            OrdinaryMemoryControlV1::Enable { thread_id } => {
                let Ok(id) = parse_thread(&thread_id) else {
                    return rejected("invalid thread identifier");
                };
                match host.enable(id).await {
                    Ok(()) => OrdinaryMemoryResultV1::Enabled,
                    Err(error) => return host_rejected(error),
                }
            }
            OrdinaryMemoryControlV1::Disable { thread_id } => {
                let Ok(id) = parse_thread(&thread_id) else {
                    return rejected("invalid thread identifier");
                };
                match host.disable(id).await {
                    Ok(query) => {
                        let query = match query.map(query_wire).transpose() {
                            Ok(query) => query,
                            Err(()) => return rejected("historical query metadata is unavailable"),
                        };
                        OrdinaryMemoryResultV1::Disabled { query }
                    }
                    Err(error) => return host_rejected(error),
                }
            }
            OrdinaryMemoryControlV1::Prepare { thread_id } => {
                let Ok(id) = parse_thread(&thread_id) else {
                    return rejected("invalid thread identifier");
                };
                match host.prepare(id).await {
                    Ok(query) => match query_wire(query) {
                        Ok(query) => OrdinaryMemoryResultV1::Prepared { query },
                        Err(()) => return rejected("prepared query metadata exceeds its limit"),
                    },
                    Err(error) => return host_rejected(error),
                }
            }
            OrdinaryMemoryControlV1::Commit { thread_id, query } => {
                let Ok(id) = parse_thread(&thread_id) else {
                    return rejected("invalid thread identifier");
                };
                let Ok(parsed) = parse_query(&query) else {
                    return rejected("invalid historical query metadata");
                };
                let acknowledgement_json = match host.commit(id, &parsed).await {
                    Ok(receipt) => acknowledgement_wire(&receipt),
                    Err(
                        OrdinaryMemoryHostError::AlreadySubmitted
                        | OrdinaryMemoryHostError::CommitNotAcknowledged,
                    ) => None,
                    Err(error) => return host_rejected(error),
                };
                // Retain submitted/query-only semantics even if current lifecycle
                // changes after commit, or compact ACK serialization is unavailable.
                OrdinaryMemoryResultV1::Submitted {
                    query,
                    acknowledgement_json,
                }
            }
            OrdinaryMemoryControlV1::ReadCommit { query } => {
                let Ok(parsed) = parse_query(&query) else {
                    return rejected("invalid historical query metadata");
                };
                let outcome = match host.read_commit(&parsed).await {
                    Ok(None) => OrdinaryMemoryReadOutcomeV1::AbsentAtObservedCut,
                    Ok(Some(receipt)) => {
                        let Some(acknowledgement_json) = acknowledgement_wire(&receipt) else {
                            return rejected(
                                "historical acknowledgement metadata exceeds its limit",
                            );
                        };
                        OrdinaryMemoryReadOutcomeV1::Committed {
                            acknowledgement_json,
                        }
                    }
                    Err(ProductionCognitiveReadbackError::UnprovenHistoricalCommit) => {
                        OrdinaryMemoryReadOutcomeV1::UnprovenHistoricalCommit
                    }
                    Err(
                        ProductionCognitiveReadbackError::Store(_)
                        | ProductionCognitiveReadbackError::Authority(_),
                    ) => {
                        return rejected("current owner rejected historical readback");
                    }
                };
                OrdinaryMemoryResultV1::ReadBack { query, outcome }
            }
        };
        self.ordinary_memory_response(generation, result)
    }

    fn ordinary_memory_response(
        &self,
        generation: u64,
        result: OrdinaryMemoryResultV1,
    ) -> AgentdPayload {
        AgentdPayload::OrdinaryMemory(OrdinaryMemoryResponseV1 {
            owner_current_observed: self.ordinary_memory_current(generation),
            result,
        })
    }
}

fn parse_thread(value: &str) -> Result<ThreadId, ()> {
    ThreadId::from_string(value).map_err(|_| ())
}

fn parse_query(query: &OrdinaryMemoryQueryV1) -> Result<ProductionCognitiveMutationQueryV1, ()> {
    serde_json::from_str(query.as_str()).map_err(|_| ())
}

fn query_wire(query: ProductionCognitiveMutationQueryV1) -> Result<OrdinaryMemoryQueryV1, ()> {
    OrdinaryMemoryQueryV1::new(serde_json::to_string(&query).map_err(|_| ())?).map_err(|_| ())
}

fn acknowledgement_wire(receipt: &ProductionCognitiveCommitAcknowledgementV1) -> Option<String> {
    let text = serde_json::to_string(receipt).ok()?;
    (text.len() <= codex_hepta_agent_protocol::MAX_ORDINARY_MEMORY_QUERY_BYTES).then_some(text)
}

fn rejected(message: &str) -> AgentdPayload {
    AgentdPayload::Error {
        code: "ordinary_observation_rejected".into(),
        message: message.into(),
    }
}

fn host_rejected(error: OrdinaryMemoryHostError) -> AgentdPayload {
    // These errors contain only fixed descriptions, never source text or SQL errors.
    rejected(&error.to_string())
}

#[cfg(all(test, unix))]
#[path = "state_ordinary_memory_tests.rs"]
mod tests;
