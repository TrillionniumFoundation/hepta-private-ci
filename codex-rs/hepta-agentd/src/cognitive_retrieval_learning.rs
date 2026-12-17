//! Concrete durable learning-ledger sink for retrieval assignment evidence.
//!
//! This adapter owns one host-authorized DurableLedger handle. Agentd never
//! invents a parallel file format or treats an in-memory callback as durable
//! causal evidence.
//!
//! Reads that are never acknowledged, expire, or are evicted from the serving
//! lease registry produce no assignment event. Their absence is unknown exposure,
//! not a negative outcome or a complete sample of retrieval requests. An
//! acknowledged empty/abstaining response is recorded with no exposed context.

use std::sync::Mutex;
#[cfg(test)]
use std::sync::atomic::AtomicUsize;
#[cfg(test)]
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::RetrievalAssignmentFact;
use codex_hepta_learning_ledger::retrieval_assignment_event_with_delivery_policy;
use codex_hepta_memory_retrieval::RetrievalAssignmentObservationV1;
use codex_hepta_memory_retrieval::RetrievalCandidateIdentityV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

pub struct CognitiveRetrievalLearningSink {
    writer: Mutex<LedgerWriter>,
    #[cfg(test)]
    append_attempts: AtomicUsize,
    #[cfg(test)]
    append_pause: Mutex<Option<RetrievalAppendPause>>,
}

#[cfg(test)]
struct RetrievalAppendPause {
    entered: std::sync::mpsc::SyncSender<()>,
    release: std::sync::mpsc::Receiver<()>,
    completed: std::sync::mpsc::SyncSender<()>,
}

#[cfg(test)]
pub(crate) struct RetrievalAppendPauseControl {
    pub(crate) entered: std::sync::mpsc::Receiver<()>,
    pub(crate) release: std::sync::mpsc::SyncSender<()>,
    pub(crate) completed: std::sync::mpsc::Receiver<()>,
}

impl CognitiveRetrievalLearningSink {
    #[must_use]
    pub fn new(writer: LedgerWriter) -> Self {
        Self {
            writer: Mutex::new(writer),
            #[cfg(test)]
            append_attempts: AtomicUsize::new(0),
            #[cfg(test)]
            append_pause: Mutex::new(None),
        }
    }

    // Historical fixture compatibility only. Production always records the
    // actual retrieval delivery policy/propensity via the complete port.
    #[cfg(test)]
    pub(crate) fn append(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request_id: u64,
        observation: &RetrievalAssignmentObservationV1,
    ) -> Result<AppendReceipt, String> {
        self.append_with_delivery_policy(
            owner,
            body_generation,
            request_id,
            observation,
            &[],
            false,
            None,
            None,
            ProbabilityQ32::ONE,
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn prepare_assignment(
        owner: &AgentId,
        body_generation: u64,
        request_id: u64,
        publication_id: Digest32,
        observation: &RetrievalAssignmentObservationV1,
        delivered_candidates: &[RetrievalCandidateIdentityV1],
        context_exposed: bool,
        published_context_digest: Option<Digest32>,
        downstream_policy_digest: Option<Digest32>,
        delivery_propensity: ProbabilityQ32,
    ) -> Result<RetrievalAssignmentFact, String> {
        if publication_id.is_zero() {
            return Err("retrieval publication identity is empty".to_string());
        }
        // Keep the client-local wire ID as correlation data. The owner-issued
        // publication digest binds owner, process incarnation, generation and
        // checked sequence, so fresh clients cannot collide at request 1.
        let episode_id = StableId::new(format!(
            "retrieval-episode-v2:{request_id}:{publication_id}"
        ))
        .map_err(|error| error.to_string())?;

        let mut identity_bytes = b"hepta.agentd.retrieval-assignment.v2".to_vec();
        let owner_bytes = owner.as_str().as_bytes();
        identity_bytes.extend_from_slice(
            &u64::try_from(owner_bytes.len())
                .unwrap_or(u64::MAX)
                .to_be_bytes(),
        );
        identity_bytes.extend_from_slice(owner_bytes);
        identity_bytes.extend_from_slice(&body_generation.to_be_bytes());
        identity_bytes.extend_from_slice(&request_id.to_be_bytes());
        identity_bytes.extend_from_slice(publication_id.as_array());
        let record_id = StableId::new(format!(
            "retrieval-assignment-v2:{}",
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
        let LedgerEvent::RetrievalAssignment(assignment) = event else {
            return Err("retrieval assignment bridge emitted wrong event kind".to_string());
        };
        Ok(assignment)
    }

    pub(crate) fn append_prepared_assignment(
        &self,
        assignment: RetrievalAssignmentFact,
    ) -> Result<AppendReceipt, String> {
        #[cfg(test)]
        self.append_attempts.fetch_add(1, Ordering::SeqCst);
        #[cfg(test)]
        let pause = self.append_pause.lock().expect("test append pause").take();
        #[cfg(test)]
        if let Some(pause) = &pause {
            pause
                .entered
                .send(())
                .map_err(|_| "append test observer disconnected".to_string())?;
            pause
                .release
                .recv_timeout(std::time::Duration::from_secs(10))
                .map_err(|_| "append test release deadline exceeded".to_string())?;
        }
        let result = self
            .writer
            .lock()
            .map_err(|_| "retrieval learning ledger writer lock poisoned".to_string())
            .and_then(|mut writer| {
                writer
                    .append_retrieval_assignment_current(assignment)
                    .map_err(|error| error.to_string())
            });
        #[cfg(test)]
        if let Some(pause) = pause {
            let _ = pause.completed.send(());
        }
        result
    }

    #[cfg(test)]
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn append_with_delivery_policy(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request_id: u64,
        observation: &RetrievalAssignmentObservationV1,
        delivered_candidates: &[RetrievalCandidateIdentityV1],
        context_exposed: bool,
        published_context_digest: Option<Digest32>,
        downstream_policy_digest: Option<Digest32>,
        delivery_propensity: ProbabilityQ32,
    ) -> Result<AppendReceipt, String> {
        // Deterministic fixture identity for sink-only compatibility tests.
        // Production obtains this identity from ContextPlanningHostV1.
        let publication_id = Digest32::of_bytes(
            format!(
                "retrieval-sink-fixture:{}:{body_generation}:{request_id}",
                owner.as_str()
            )
            .as_bytes(),
        );
        let assignment = Self::prepare_assignment(
            owner,
            body_generation,
            request_id,
            publication_id,
            observation,
            delivered_candidates,
            context_exposed,
            published_context_digest,
            downstream_policy_digest,
            delivery_propensity,
        )?;
        self.append_prepared_assignment(assignment)
    }
}

#[cfg(test)]
#[path = "cognitive_retrieval_learning_tests.rs"]
pub(crate) mod tests;
