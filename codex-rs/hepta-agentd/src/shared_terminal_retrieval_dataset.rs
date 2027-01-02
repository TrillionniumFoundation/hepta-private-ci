//! Retained retrieval lineage for the existing terminal-cell candidate path.
//! Evidence is supplied by the original Observer and Evaluator. Only the
//! configured owners can create a dataset, and every later use reads them again.

use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::HistoricalRetrievalDatasetLineageV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1;
use codex_hepta_learning_ledger::RetrievalDatasetLineageReceiptV1;
use codex_hepta_learning_ledger::RetrievalOutcomeRelationRequestV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::Digest32;

use super::AgentdSharedReplayHostV1;
use super::SharedTerminalCandidateV1;
use super::SharedTerminalCellError;
use crate::SignedDecisionReplayBindingV1;
use crate::SignedNativeTerminalOutcomeV1;
use crate::decode_native_retrieval_terminal_capture_payload_v2;

const MAX_RELATIONS: usize = 128;
const MAX_CAPTURE_BYTES: usize = 32 * 1024;
const MAX_TOTAL_CAPTURE_BYTES: usize = 1024 * 1024;

/// Bounded historical input, never a current owner observation. Decoding checks
/// the original signed envelope's framing; only RestoreRetrieval can re-admit it
/// through the configured Memory source and both original Ledger owners.
#[derive(Clone, Debug)]
pub struct SharedRetrievalDatasetHistoryV1 {
    historical: HistoricalRetrievalDatasetLineageV1,
    encoded_bytes: usize,
}

impl SharedRetrievalDatasetHistoryV1 {
    pub fn decode(bytes: &[u8]) -> Result<Self, SharedTerminalCellError> {
        if !(1..=MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1).contains(&bytes.len()) {
            return Err(SharedTerminalCellError::Binding(
                "retrieval history byte bound",
            ));
        }
        let history = Self {
            historical: HistoricalRetrievalDatasetLineageV1::decode(bytes)?,
            encoded_bytes: bytes.len(),
        };
        history.validate_bounds()?;
        Ok(history)
    }

    /// Apply the runtime's stricter relation and aggregate capture limits before
    /// a request is admitted to its existing bounded queue.
    pub(crate) fn validate_bounds(&self) -> Result<(), SharedTerminalCellError> {
        if !(1..=MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1).contains(&self.encoded_bytes) {
            return Err(SharedTerminalCellError::Binding(
                "retrieval history byte bound",
            ));
        }
        let requests = self.historical.relation_requests();
        if !(1..=MAX_RELATIONS).contains(&requests.len()) {
            return Err(SharedTerminalCellError::Binding(
                "retrieval dataset relation count",
            ));
        }
        let total = requests.iter().try_fold(0usize, |total, request| {
            if !(1..=MAX_CAPTURE_BYTES).contains(&request.capture_bytes.len()) {
                return None;
            }
            total.checked_add(request.capture_bytes.len())
        });
        if total.is_none_or(|bytes| bytes > MAX_TOTAL_CAPTURE_BYTES) {
            return Err(SharedTerminalCellError::Binding(
                "retrieval dataset aggregate byte bound",
            ));
        }
        Ok(())
    }

    fn evidence(&self) -> Result<SharedRetrievalDatasetEvidenceV1, SharedTerminalCellError> {
        self.validate_bounds()?;
        let relations = self
            .historical
            .relation_requests()
            .into_iter()
            .map(|request| {
                SharedRetrievalOutcomeRelationV1::new(
                    request.capture_bytes.to_vec(),
                    request.outcome_predecessor,
                    SignedNativeTerminalOutcomeV1 {
                        outcome: request.outcome.clone(),
                        outcome_evidence: request.outcome_evidence.clone(),
                        relation_evidence: request.relation_evidence.clone(),
                    },
                )
            })
            .collect::<Result<Vec<_>, _>>()?;
        SharedRetrievalDatasetEvidenceV1::new(
            self.historical.evaluator_evidence().clone(),
            relations,
        )
    }
}

/// Original signed material retained after a native terminal append. Construction
/// checks shape and bounds; the learning owner verifies both signatures and rows.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedRetrievalOutcomeRelationV1 {
    capture_bytes: Vec<u8>,
    capture_owner: AgentId,
    predecessor: Digest32,
    signed: SignedNativeTerminalOutcomeV1,
}

impl SharedRetrievalOutcomeRelationV1 {
    pub fn new(
        capture_bytes: Vec<u8>,
        predecessor: Digest32,
        signed: SignedNativeTerminalOutcomeV1,
    ) -> Result<Self, SharedTerminalCellError> {
        if !(1..=MAX_CAPTURE_BYTES).contains(&capture_bytes.len()) {
            return Err(SharedTerminalCellError::Binding(
                "retrieval capture byte bound",
            ));
        }
        let capture = decode_native_retrieval_terminal_capture_payload_v2(&capture_bytes)
            .map_err(|_| SharedTerminalCellError::Binding("retrieval capture encoding"))?;
        Ok(Self {
            capture_bytes,
            capture_owner: capture.retrieval.selector.owner_agent_id,
            predecessor,
            signed,
        })
    }

    fn request(&self) -> RetrievalOutcomeRelationRequestV1<'_> {
        RetrievalOutcomeRelationRequestV1 {
            capture_bytes: &self.capture_bytes,
            outcome_predecessor: self.predecessor,
            outcome: &self.signed.outcome,
            outcome_evidence: &self.signed.outcome_evidence,
            relation_evidence: &self.signed.relation_evidence,
        }
    }

    fn require_source(
        &self,
        source: &SharedExperienceUseV1,
    ) -> Result<(), SharedTerminalCellError> {
        let capture = decode_native_retrieval_terminal_capture_payload_v2(&self.capture_bytes)
            .map_err(|_| SharedTerminalCellError::Binding("retrieval capture encoding"))?;
        let terminal = &capture.terminal;
        let SharedExperiencePurposeV1::Replay {
            parameter_scope,
            artifact_consumer,
        } = source.purpose()
        else {
            return Err(SharedTerminalCellError::Binding(
                "retrieval source Replay purpose",
            ));
        };
        if &terminal.source_owner != source.owner_id()
            || terminal.source_policy_id.to_string() != source.policy_id().as_str()
            || terminal.source_policy_revision != source.policy_revision()
            || terminal.source_support_digest.to_string() != source.source_support_digest().as_str()
            || &terminal.consumer != source.consumer().agent_id()
            || terminal.consumer_workspace_digest.to_string()
                != source.consumer().workspace_sha256().as_str()
            || &terminal.parameter_scope != parameter_scope
            || &terminal.artifact_consumer != artifact_consumer
            || &self.capture_owner != source.consumer().agent_id()
        {
            return Err(SharedTerminalCellError::Binding(
                "retrieval capture current Replay source",
            ));
        }
        Ok(())
    }
}

/// A bounded process-local request. The original V3 Evaluator is retained
/// separately from each original Observer's Outcome and relation signatures.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedRetrievalDatasetEvidenceV1 {
    evaluator: SignedLearningEvidenceV1,
    relations: Vec<SharedRetrievalOutcomeRelationV1>,
}

impl SharedRetrievalDatasetEvidenceV1 {
    pub fn new(
        evaluator: SignedLearningEvidenceV1,
        relations: Vec<SharedRetrievalOutcomeRelationV1>,
    ) -> Result<Self, SharedTerminalCellError> {
        let evidence = Self {
            evaluator,
            relations,
        };
        evidence.validate_bounds()?;
        Ok(evidence)
    }

    /// Check the aggregate allocation before admission to the bounded queue.
    pub(crate) fn validate_bounds(&self) -> Result<(), SharedTerminalCellError> {
        if !(1..=MAX_RELATIONS).contains(&self.relations.len()) {
            return Err(SharedTerminalCellError::Binding(
                "retrieval dataset relation count",
            ));
        }
        let total = self.relations.iter().try_fold(0usize, |total, relation| {
            if !(1..=MAX_CAPTURE_BYTES).contains(&relation.capture_bytes.len()) {
                return None;
            }
            total.checked_add(relation.capture_bytes.len())
        });
        if total.is_none_or(|bytes| bytes > MAX_TOTAL_CAPTURE_BYTES) {
            return Err(SharedTerminalCellError::Binding(
                "retrieval dataset aggregate byte bound",
            ));
        }
        Ok(())
    }

    pub(crate) fn require_owner(&self, owner: &AgentId) -> Result<(), SharedTerminalCellError> {
        self.validate_bounds()?;
        if self
            .relations
            .iter()
            .any(|relation| &relation.capture_owner != owner)
        {
            return Err(SharedTerminalCellError::Binding(
                "retrieval dataset configured Agent",
            ));
        }
        Ok(())
    }

    fn requests(&self) -> Vec<RetrievalOutcomeRelationRequestV1<'_>> {
        self.relations
            .iter()
            .map(SharedRetrievalOutcomeRelationV1::request)
            .collect()
    }
}

/// Historical owner-created provenance retained with a candidate. Cloning it
/// preserves evidence; current source, trust and records are rechecked on use.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedRetrievalDatasetV1 {
    receipt: RetrievalDatasetLineageReceiptV1,
    evidence: SharedRetrievalDatasetEvidenceV1,
}

impl SharedRetrievalDatasetV1 {
    /// Export the original owner receipt and complete signed claims. This is a
    /// historical record: export does not extend current trust, source consent,
    /// witness acknowledgment or any candidate's permission to train or publish.
    pub fn export_history(&self) -> Result<Vec<u8>, SharedTerminalCellError> {
        self.evidence.validate_bounds()?;
        Ok(HistoricalRetrievalDatasetLineageV1::encode(
            &self.receipt,
            &self.evidence.evaluator,
            &self.evidence.requests(),
        )?)
    }

    pub(crate) fn restore(
        learning: &LedgerWriter,
        retrieval: &LedgerWriter,
        history: SharedRetrievalDatasetHistoryV1,
        source: &SharedExperienceUseV1,
        now: u64,
    ) -> Result<Self, SharedTerminalCellError> {
        let evidence = history.evidence()?;
        evidence.require_owner(source.consumer().agent_id())?;
        for relation in &evidence.relations {
            relation.require_source(source)?;
        }
        // Only the current configured owners may mint this private owned
        // receipt. The original B3 admission verifies full V3 membership at its
        // acknowledged historical prefix, active sources and current signatures.
        let admitted = learning.admit_retrieval_dataset_lineage_history_v1(
            retrieval,
            &history.historical,
            now,
        )?;
        Ok(Self {
            receipt: admitted.receipt().clone(),
            evidence,
        })
    }

    #[must_use]
    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 {
        self.receipt.dataset()
    }

    #[must_use]
    pub fn lineage_digest(&self) -> Digest32 {
        self.receipt.lineage_digest()
    }

    pub(crate) fn freeze(
        learning: &LedgerWriter,
        retrieval: &LedgerWriter,
        plan: DatasetFreezePlanV2,
        evidence: SharedRetrievalDatasetEvidenceV1,
        now: u64,
    ) -> Result<Self, SharedTerminalCellError> {
        evidence.validate_bounds()?;
        let receipt = learning.freeze_retrieval_dataset_lineage_v1(
            retrieval,
            plan,
            &evidence.evaluator,
            &evidence.requests(),
            now,
        )?;
        Ok(Self { receipt, evidence })
    }

    pub(crate) fn require_owner(&self, owner: &AgentId) -> Result<(), SharedTerminalCellError> {
        self.evidence.require_owner(owner)
    }

    fn revalidate(
        &self,
        learning: &LedgerWriter,
        retrieval: &LedgerWriter,
        now: u64,
    ) -> Result<(), SharedTerminalCellError> {
        self.evidence.validate_bounds()?;
        learning.revalidate_retrieval_dataset_lineage_v1(
            retrieval,
            &self.receipt,
            &self.evidence.evaluator,
            &self.evidence.requests(),
            now,
        )?;
        Ok(())
    }

    fn require_source(
        &self,
        source: &SharedExperienceUseV1,
    ) -> Result<(), SharedTerminalCellError> {
        for relation in &self.evidence.relations {
            relation.require_source(source)?;
        }
        Ok(())
    }
}

impl SharedTerminalCandidateV1 {
    pub(crate) fn requires_retrieval_owner(&self) -> bool {
        self.retrieval_dataset.is_some()
    }

    pub(crate) fn revalidate_retrieval_owners(
        &self,
        learning: &LedgerWriter,
        retrieval: &LedgerWriter,
        now: u64,
    ) -> Result<(), SharedTerminalCellError> {
        let dataset = self
            .retrieval_dataset
            .as_ref()
            .ok_or(SharedTerminalCellError::Binding(
                "retrieval candidate provenance absent",
            ))?;
        if dataset.dataset() != &self.dataset {
            return Err(SharedTerminalCellError::Binding(
                "retrieval candidate dataset changed",
            ));
        }
        self.revalidate_original_ledger(learning, now)?;
        dataset.require_source(&self.source)?;
        dataset.revalidate(learning, retrieval, now)
    }

    pub(super) fn bind_retrieval_lineage(&self, original: Digest32) -> Digest32 {
        match &self.retrieval_dataset {
            None => original,
            Some(dataset) => {
                let mut bytes = b"hepta.shared-terminal.retrieval-source-use.v1\0".to_vec();
                bytes.extend_from_slice(original.as_array());
                bytes.extend_from_slice(dataset.lineage_digest().as_array());
                Digest32::of_bytes(&bytes)
            }
        }
    }
}

impl AgentdSharedReplayHostV1 {
    pub(crate) fn fit_retrieval_bound_from_source(
        source: SharedExperienceUseV1,
        learning: &LedgerWriter,
        retrieval: &LedgerWriter,
        dataset: SharedRetrievalDatasetV1,
        profile: TerminalCellProfileV1,
        bindings: Vec<SignedDecisionReplayBindingV1>,
        now: u64,
    ) -> Result<SharedTerminalCandidateV1, SharedTerminalCellError> {
        dataset.require_source(&source)?;
        dataset.revalidate(learning, retrieval, now)?;
        let original_profile = profile.clone();
        let mut candidate = Self::fit_bound_from_source(
            source,
            learning,
            dataset.dataset(),
            profile,
            bindings,
            now,
        )?;
        candidate.retrieval_dataset = Some(Box::new(dataset));
        candidate.retrieval_training_profile = Some(original_profile);
        Ok(candidate)
    }

    pub(crate) fn fit_retrieval_supported_bound_from_source(
        source: SharedExperienceUseV1,
        learning: &LedgerWriter,
        retrieval: &LedgerWriter,
        dataset: SharedRetrievalDatasetV1,
        profile: codex_hepta_bellman_operator::TerminalSupportedCellProfileV1,
        bindings: Vec<SignedDecisionReplayBindingV1>,
        now: u64,
    ) -> Result<SharedTerminalCandidateV1, SharedTerminalCellError> {
        dataset.require_source(&source)?;
        dataset.revalidate(learning, retrieval, now)?;
        let mut candidate = Self::fit_supported_bound_from_source(
            source,
            learning,
            dataset.dataset(),
            profile,
            bindings,
            now,
        )?;
        candidate.retrieval_dataset = Some(Box::new(dataset));
        // HRTART01 encodes the legacy complete-coverage profile only.
        // Keep that export unavailable; never serialize this profile as legacy.
        debug_assert!(candidate.retrieval_training_profile.is_none());
        Ok(candidate)
    }
}
