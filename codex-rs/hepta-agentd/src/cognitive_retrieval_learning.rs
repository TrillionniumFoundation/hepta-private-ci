//! Concrete durable learning-ledger sink for retrieval assignment evidence.
//!
//! This adapter uses the original host-authorized writer through the intuition
//! learning sink. Standalone construction moves one writer into that sink;
//! shared composition borrows the same Arc without opening another Ledger.
//!
//! The publication-selector route records only its explicit response ACK.
//! Typed operation V2 separately retains initial assignment preparation receipts.
//! Neither an absent record nor an append proves physical context/model exposure;
//! the two identity domains are not converted into one another.

use std::sync::Arc;
#[cfg(test)]
use std::sync::Mutex;
#[cfg(test)]
use std::sync::atomic::AtomicUsize;
#[cfg(test)]
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
#[cfg(test)]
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

#[path = "cognitive_retrieval_selector.rs"]
mod selector;
pub(crate) use selector::RetainedRetrievalAssignmentReceiptV1;

pub struct CognitiveRetrievalLearningSink {
    learning: Arc<crate::IntuitionPolicyLearningSink>,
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
        Self::from_shared(Arc::new(crate::IntuitionPolicyLearningSink::new(writer)))
    }

    pub(crate) fn from_shared(learning: Arc<crate::IntuitionPolicyLearningSink>) -> Self {
        Self {
            learning,
            #[cfg(test)]
            append_attempts: AtomicUsize::new(0),
            #[cfg(test)]
            append_pause: Mutex::new(None),
        }
    }

    /// Read the configured original retrieval owner synchronously. The
    /// callback cannot return a borrowed writer or guard and cannot append.
    pub(crate) fn with_readonly_writer<T>(
        &self,
        operation: impl FnOnce(&LedgerWriter) -> T,
    ) -> Result<T, String> {
        self.learning
            .with_writer(|writer| operation(writer))
            .map_err(|_| "retrieval learning ledger writer lock poisoned".to_string())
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

        let record_id = selector::record_id_for_publication(
            owner,
            body_generation,
            request_id,
            publication_id,
        )?;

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
    ) -> Result<RetainedRetrievalAssignmentReceiptV1, String> {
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
            .learning
            .with_writer(|writer| {
                let receipt = writer
                    .append_retrieval_assignment_current(assignment.clone())
                    .map_err(|error| error.to_string())?;
                RetainedRetrievalAssignmentReceiptV1::from_owner(writer, &assignment, receipt)
            })
            .map_err(|_| "retrieval learning ledger writer lock poisoned".to_string())
            .and_then(std::convert::identity);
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
            .map(|retained| retained.append_receipt().clone())
    }
}

#[path = "cognitive_retrieval_recording.rs"]
mod recording;
#[path = "cognitive_retrieval_wire.rs"]
pub(crate) mod wire;
pub(crate) use recording::RetrievalAppendIntentV2;
pub(crate) use recording::RetrievalCommitProgressV2;
#[path = "cognitive_retrieval_identity.rs"]
mod identity;
pub(crate) use identity::RetrievalCommitQueryV2;
pub(crate) use recording::RetrievalCommitStateV2;
pub(crate) use recording::RetrievalRecordingErrorV2;

#[cfg(test)]
#[path = "cognitive_retrieval_learning_tests.rs"]
pub(crate) mod tests;
