//! Durable unexposed preparations and acknowledged retrieval assignment evidence.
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
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::RetrievalAssignmentFact;
use codex_hepta_learning_ledger::retrieval_assignment_event_with_delivery_policy;
use codex_hepta_learning_ledger::retrieval_preparation_event_v1;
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
    admission: Option<RetrievalLearningAdmission>,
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

pub(crate) struct RetrievalLearningAdmission {
    pub(crate) owner: AgentId,
    pub(crate) body_generation: u64,
    pub(crate) expires_at_unix_s: u64,
    pub(crate) expires_at: std::time::Instant,
}

pub(crate) struct RetrievalPreparationRequestV1<'a> {
    pub(crate) owner: &'a AgentId,
    pub(crate) body_generation: u64,
    pub(crate) request_id: u64,
    pub(crate) observation: &'a RetrievalAssignmentObservationV1,
    pub(crate) prepared_candidates: &'a [RetrievalCandidateIdentityV1],
    pub(crate) prepared_context_digest: Option<Digest32>,
    pub(crate) downstream_policy_digest: Option<Digest32>,
    pub(crate) delivery_propensity: ProbabilityQ32,
}

impl CognitiveRetrievalLearningSink {
    pub(crate) fn with_admission(
        writer: LedgerWriter,
        admission: RetrievalLearningAdmission,
    ) -> Self {
        let mut sink = Self::new(writer);
        sink.admission = Some(admission);
        sink
    }

    pub(crate) fn require_current_admission(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<(), String> {
        let now = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map_err(|error| error.to_string())?
            .as_secs();
        if self.admission.as_ref().is_some_and(|admission| {
            admission.owner != *owner
                || admission.body_generation != body_generation
                || now > admission.expires_at_unix_s
                || std::time::Instant::now() >= admission.expires_at
        }) {
            return Err(
                "retrieval learning host admission expired or identity changed".to_string(),
            );
        }
        Ok(())
    }

    /// Read-only reconciliation retains the original preparation tag and native owner evidence.
    pub fn native_delivery_receipt(
        &self,
        preparation_record_id: &StableId,
        binding: &crate::retrieval_delivery::RetrievalNativeBindingV1,
        native_owner: &codex_hepta_agent_components::infer_core::durable_control::DurableInferenceControl,
    ) -> Result<crate::retrieval_delivery::RetrievalDeliveryReceiptV1, String> {
        self.with_readonly_writer(|writer| {
            // This is an offline reconciliation port, not the latency-sensitive
            // append path. Replay reuses the canonical correction/revocation rules.
            let ledger =
                codex_hepta_agent_components::learning_ledger::LearningLedger::from_snapshot(
                    writer.snapshot().map_err(|error| error.to_string())?,
                )
                .map_err(|error| error.to_string())?;
            let record = ledger
                .active_records()
                .into_iter()
                .find(|record| record.event.record_id() == preparation_record_id)
                .ok_or_else(|| "retrieval preparation is absent or inactive".to_string())?;
            let LedgerEvent::RetrievalPrepared(preparation) = &record.event else {
                return Err(
                    "record is not a current-profile tag-12 retrieval preparation".to_string(),
                );
            };
            crate::retrieval_delivery::verify_retrieval_delivery_v1(
                preparation,
                binding,
                native_owner.native_record(&binding.request_id),
            )
            .map_err(|error| error.to_string())
        })?
    }

    pub(crate) fn append_preparation(
        &self,
        request: RetrievalPreparationRequestV1<'_>,
    ) -> Result<AppendReceipt, String> {
        self.append_preparation_with_identity(request, None)
    }

    pub(crate) fn append_preparation_for_publication(
        &self,
        request: RetrievalPreparationRequestV1<'_>,
        publication_id: Digest32,
    ) -> Result<AppendReceipt, String> {
        self.append_preparation_with_identity(request, Some(publication_id))
    }

    fn append_preparation_with_identity(
        &self,
        request: RetrievalPreparationRequestV1<'_>,
        publication_id: Option<Digest32>,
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
        self.require_current_admission(owner, body_generation)?;
        let (episode_id, record_id) = if let Some(publication_id) = publication_id {
            if publication_id.is_zero() {
                return Err("retrieval publication identity is empty".to_string());
            }
            // Wire request numbers restart per client. Use the same original
            // serving-owner publication identity as the later exact-response ACK.
            let episode_id = StableId::new(format!(
                "retrieval-preparation-v2:{request_id}:{publication_id}"
            ))
            .map_err(|error| error.to_string())?;
            let mut identity = b"hepta.agentd.retrieval-preparation.v2".to_vec();
            let owner_bytes = owner.as_str().as_bytes();
            identity.extend_from_slice(
                &u64::try_from(owner_bytes.len())
                    .unwrap_or(u64::MAX)
                    .to_be_bytes(),
            );
            identity.extend_from_slice(owner_bytes);
            identity.extend_from_slice(&body_generation.to_be_bytes());
            identity.extend_from_slice(&request_id.to_be_bytes());
            identity.extend_from_slice(publication_id.as_array());
            let record_id = StableId::new(format!(
                "retrieval-preparation-v2:{}",
                Digest32::of_bytes(&identity),
            ))
            .map_err(|error| error.to_string())?;
            (episode_id, record_id)
        } else {
            let episode_id = StableId::new(format!(
                "retrieval-episode:{}:{body_generation}:{request_id}",
                owner.as_str()
            ))
            .map_err(|error| error.to_string())?;

            let mut identity_bytes = b"hepta.agentd.retrieval-preparation.v1".to_vec();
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
                "retrieval-preparation:{}",
                Digest32::of_bytes(&identity_bytes)
            ))
            .map_err(|error| error.to_string())?;

            (episode_id, record_id)
        };
        let event = retrieval_preparation_event_v1(
            record_id,
            episode_id,
            observation,
            prepared_candidates,
            prepared_context_digest,
            downstream_policy_digest,
            delivery_propensity,
        )
        .map_err(|error| error.to_string())?;
        self.learning
            .try_with_writer(|writer| {
                self.require_current_admission(owner, body_generation)?;
                let LedgerEvent::RetrievalPrepared(assignment) = event else {
                    return Err("retrieval assignment bridge emitted wrong event kind".to_string());
                };
                writer
                    .append_retrieval_preparation_current(assignment)
                    .map_err(|error| error.to_string())
            })
            .map_err(|_| {
                "retrieval learning ledger busy or poisoned; retry only while current".to_string()
            })?
    }

    #[cfg(test)]
    fn append_preparation_observation(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request_id: u64,
        observation: &RetrievalAssignmentObservationV1,
    ) -> Result<AppendReceipt, String> {
        self.append_preparation(RetrievalPreparationRequestV1 {
            owner,
            body_generation,
            request_id,
            observation,
            prepared_candidates: &[],
            prepared_context_digest: None,
            downstream_policy_digest: None,
            delivery_propensity: ProbabilityQ32::ONE,
        })
    }

    #[must_use]
    pub fn new(writer: LedgerWriter) -> Self {
        Self::from_shared(Arc::new(crate::IntuitionPolicyLearningSink::new(writer)))
    }

    pub(crate) fn from_shared(learning: Arc<crate::IntuitionPolicyLearningSink>) -> Self {
        Self {
            learning,
            admission: None,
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
        self.append_prepared_assignment_with_owner(None, assignment)
    }

    pub(crate) fn append_prepared_assignment_for_owner(
        &self,
        owner: &AgentId,
        body_generation: u64,
        assignment: RetrievalAssignmentFact,
    ) -> Result<RetainedRetrievalAssignmentReceiptV1, String> {
        self.append_prepared_assignment_with_owner(Some((owner, body_generation)), assignment)
    }

    fn require_assignment_admission(&self, owner: Option<(&AgentId, u64)>) -> Result<(), String> {
        match owner {
            Some((owner, body_generation)) => {
                self.require_current_admission(owner, body_generation)
            }
            None if self.admission.is_some() => Err(
                "admitted retrieval assignment requires its original owner and generation"
                    .to_string(),
            ),
            None => Ok(()),
        }
    }

    fn append_prepared_assignment_with_owner(
        &self,
        owner: Option<(&AgentId, u64)>,
        assignment: RetrievalAssignmentFact,
    ) -> Result<RetainedRetrievalAssignmentReceiptV1, String> {
        self.require_assignment_admission(owner)?;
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
                self.require_assignment_admission(owner)?;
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

#[cfg(test)]
#[path = "cognitive_retrieval_preparation_tests.rs"]
pub(crate) mod preparation_tests;
