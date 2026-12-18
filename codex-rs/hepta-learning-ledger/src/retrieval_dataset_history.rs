//! Bounded historical storage and fresh admission at the original two owners.
//! Decode proves framing and internal consistency, not current authorization.
use super::RetrievalDatasetLineageReceiptV1;
use super::VerifiedRetrievalDatasetLineageV1;
use super::encoding;
use super::signed_evidence_digest;
use super::validate_request_bounds;
use crate::AuthenticatedOutcomeV1;
use crate::DatasetSnapshotReceiptV3;
use crate::LedgerSnapshot;
use crate::LedgerWriter;
use crate::ProductionLedgerError;
use crate::RetrievalOutcomeRelationRequestV1;
use crate::SignedLearningEvidenceV1;
use crate::verify_dataset_snapshot_receipt_against_ledger_v3;
use crate::verify_dataset_snapshot_receipt_v3;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
#[path = "retrieval_dataset_history_wire.rs"]
mod wire;

/// Complete encoded bound, before any untrusted sequence allocation. Original
/// capture bodies retain their 32 KiB individual and 1 MiB aggregate bounds.
pub const MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1: usize = 16 * 1024 * 1024;

#[derive(Clone, Debug)]
struct StoredRelation {
    capture_bytes: Vec<u8>,
    outcome_predecessor: Digest32,
    outcome: AuthenticatedOutcomeV1,
    outcome_evidence: SignedLearningEvidenceV1,
    relation_evidence: SignedLearningEvidenceV1,
}
impl StoredRelation {
    fn request(&self) -> RetrievalOutcomeRelationRequestV1<'_> {
        RetrievalOutcomeRelationRequestV1 {
            capture_bytes: &self.capture_bytes,
            outcome_predecessor: self.outcome_predecessor,
            outcome: &self.outcome,
            outcome_evidence: &self.outcome_evidence,
            relation_evidence: &self.relation_evidence,
        }
    }
}

/// Untrusted historical claims, with complete original signed relations. There
/// is no public receipt constructor or deserializer for current evidence.
#[derive(Clone, Debug)]
pub struct HistoricalRetrievalDatasetLineageV1 {
    receipt: RetrievalDatasetLineageReceiptV1,
    evaluator: SignedLearningEvidenceV1,
    relations: Vec<StoredRelation>,
}
impl HistoricalRetrievalDatasetLineageV1 {
    pub fn decode(bytes: &[u8]) -> Result<Self, ProductionLedgerError> {
        let value = wire::decode(bytes)?;
        value.check_historical_shape()?;
        Ok(value)
    }

    /// Retain an owner-created envelope and its exact original claims. Encoding
    /// does not assert that the historical owner observation remains current.
    pub fn encode(
        receipt: &RetrievalDatasetLineageReceiptV1,
        evaluator: &SignedLearningEvidenceV1,
        requests: &[RetrievalOutcomeRelationRequestV1<'_>],
    ) -> Result<Vec<u8>, ProductionLedgerError> {
        validate_request_bounds(requests)?;
        let mut indexed = BTreeMap::new();
        for request in requests {
            if request.capture_bytes.len() > 32768
                || indexed
                    .insert(&request.outcome.record_id, request)
                    .is_some()
            {
                return Err(invalid(
                    "retrieval history capture bound or duplicate relation",
                ));
            }
        }
        if receipt.sources.len() != indexed.len() {
            return Err(invalid("retrieval history incomplete relation set"));
        }
        let relations = receipt
            .sources
            .iter()
            .map(|source| {
                let request = indexed
                    .remove(&source.outcome.record_id)
                    .ok_or_else(|| invalid("retrieval history missing original relation"))?;
                Ok(StoredRelation {
                    capture_bytes: request.capture_bytes.to_vec(),
                    outcome_predecessor: request.outcome_predecessor,
                    outcome: request.outcome.clone(),
                    outcome_evidence: request.outcome_evidence.clone(),
                    relation_evidence: request.relation_evidence.clone(),
                })
            })
            .collect::<Result<Vec<_>, ProductionLedgerError>>()?;
        let value = Self {
            receipt: receipt.clone(),
            evaluator: evaluator.clone(),
            relations,
        };
        value.check_historical_shape()?;
        wire::encode(&value)
    }

    pub fn to_bytes(&self) -> Result<Vec<u8>, ProductionLedgerError> {
        self.check_historical_shape()?;
        wire::encode(self)
    }
    #[must_use]
    pub fn lineage_digest(&self) -> Digest32 {
        self.receipt.lineage_digest
    }
    #[must_use]
    pub fn evaluator_evidence(&self) -> &SignedLearningEvidenceV1 {
        &self.evaluator
    }
    #[must_use]
    pub fn relation_requests(&self) -> Vec<RetrievalOutcomeRelationRequestV1<'_>> {
        self.relations.iter().map(StoredRelation::request).collect()
    }
    fn check_historical_shape(&self) -> Result<(), ProductionLedgerError> {
        let receipt = &self.receipt;
        validate_request_bounds(&self.relation_requests())?;
        verify_dataset_snapshot_receipt_v3(
            &receipt.dataset,
            receipt.dataset.producer.authenticated_at,
        )?;
        if receipt.dataset.snapshot.source_record_digests.len() > crate::durable::MAX_RECORDS
            || receipt.sources.len() != self.relations.len()
            || receipt.learning_binding.is_zero()
            || receipt.retrieval_binding.is_zero()
            || receipt.learning_witness.anchor.sequence
                != receipt.dataset.snapshot.eligible_frontier
            || receipt.learning_witness.anchor.chain_digest
                != receipt.dataset.snapshot.ledger_head_digest
            || receipt.evaluator_evidence_digest != signed_evidence_digest(&self.evaluator)
            || receipt.lineage_digest != encoding::lineage_digest(receipt)?
            || receipt
                .sources
                .windows(2)
                .any(|p| p[0].outcome.sequence >= p[1].outcome.sequence)
        {
            return Err(invalid("retrieval history original envelope"));
        }
        for (source, relation) in receipt.sources.iter().zip(&self.relations) {
            if relation.capture_bytes.len() > 32768
                || source.outcome.record_id != relation.outcome.record_id
                || source.outcome.predecessor_chain_digest != relation.outcome_predecessor
                || source.capture_digest != Digest32::of_bytes(&relation.capture_bytes)
                || source.capture_digest != relation.outcome.support_digest
                || source.relation_digest != relation.relation_evidence.payload_digest
                || source.outcome_evidence_digest
                    != signed_evidence_digest(&relation.outcome_evidence)
                || source.relation_evidence_digest
                    != signed_evidence_digest(&relation.relation_evidence)
            {
                return Err(invalid("retrieval history original signed claims"));
            }
        }
        Ok(())
    }
}

fn verify_original_prefix(
    writer: &LedgerWriter,
    receipt: &DatasetSnapshotReceiptV3,
    now: u64,
) -> Result<(), ProductionLedgerError> {
    let count = usize::try_from(receipt.snapshot.eligible_frontier)
        .map_err(|_| invalid("retrieval history prefix record bound"))?;
    if !(1..=crate::durable::MAX_RECORDS).contains(&count) {
        return Err(invalid("retrieval history prefix record bound"));
    }
    let prefix = writer
        .backend
        .core()?
        .records()
        .get(..count)
        .ok_or_else(|| invalid("retrieval history incomplete original prefix"))?;
    if prefix.last().is_none_or(|record| {
        record.sequence.get() != receipt.snapshot.eligible_frontier
            || record.chain_digest != receipt.snapshot.ledger_head_digest
    }) {
        return Err(invalid("retrieval history original prefix anchor"));
    }
    // Reuse the original durable record and byte ceilings. Count the original
    // encoded frames before cloning this one bounded cold-admission prefix.
    // The unchanged V3 verifier replays the original inclusion/correction rules.
    let mut bytes = crate::durable::HEADER as u64;
    for record in prefix {
        let frame = crate::durable_codec::encode_frame(record)?;
        bytes = bytes
            .checked_add(frame.len() as u64)
            .ok_or_else(|| invalid("retrieval history prefix byte bound"))?;
        if bytes > crate::durable::MAX_BYTES {
            return Err(invalid("retrieval history prefix byte bound"));
        }
    }
    let snapshot = LedgerSnapshot {
        records: prefix.to_vec(),
        head_digest: receipt.snapshot.ledger_head_digest,
    };
    verify_dataset_snapshot_receipt_against_ledger_v3(receipt, &snapshot, now)?;
    Ok(())
}

fn invalid(message: &'static str) -> ProductionLedgerError {
    ProductionLedgerError::Binding(message)
}

// A hostile but correctly signed subset is a historical input, never a current
// view. Tests build it here because production has no mutable receipt builder.
#[cfg(test)]
pub(in crate::production) fn substituted_claim_for_test(
    original: &RetrievalDatasetLineageReceiptV1,
    dataset: DatasetSnapshotReceiptV3,
    selected_sources: &[usize],
    evaluator: &SignedLearningEvidenceV1,
    requests: &[RetrievalOutcomeRelationRequestV1<'_>],
) -> Result<Vec<u8>, ProductionLedgerError> {
    let mut receipt = original.clone();
    receipt.dataset = dataset;
    receipt.sources = selected_sources
        .iter()
        .map(|index| original.sources[*index].clone())
        .collect();
    receipt.evaluator_evidence_digest = signed_evidence_digest(evaluator);
    receipt.lineage_digest = encoding::lineage_digest(&receipt)?;
    HistoricalRetrievalDatasetLineageV1::encode(&receipt, evaluator, requests)
}

#[cfg(test)]
pub(in crate::production) fn altered_witness_for_test(
    history: &HistoricalRetrievalDatasetLineageV1,
) -> Result<Vec<u8>, ProductionLedgerError> {
    let mut changed = history.clone();
    changed.receipt.retrieval_witness.segment = Some(19);
    changed.receipt.retrieval_witness.sealed = true;
    changed.receipt.lineage_digest = encoding::lineage_digest(&changed.receipt)?;
    changed.to_bytes()
}

impl LedgerWriter {
    /// Reconstruct complete original V3 membership and recheck current trust,
    /// active sources and both actual independent owners. Never repairs/creates
    /// a witness or writer, or promotes a decoded value to current evidence.
    pub fn admit_retrieval_dataset_lineage_history_v1<'owner, 'history>(
        &'owner self,
        retrieval_owner: &'owner LedgerWriter,
        history: &'history HistoricalRetrievalDatasetLineageV1,
        now: u64,
    ) -> Result<VerifiedRetrievalDatasetLineageV1<'owner, 'history>, ProductionLedgerError> {
        history.check_historical_shape()?;
        let receipt = &history.receipt;
        let view = self.revalidate_retrieval_dataset_lineage_v1(
            retrieval_owner,
            receipt,
            &history.evaluator,
            &history.relation_requests(),
            now,
        )?;
        if !self
            .witness
            .has_acknowledged_frontier(receipt.learning_witness)?
            || !retrieval_owner
                .witness
                .has_acknowledged_frontier(receipt.retrieval_witness)?
        {
            return Err(ProductionLedgerError::WitnessLag);
        }
        verify_original_prefix(self, &receipt.dataset, now)?;
        Ok(view)
    }
}

#[cfg(test)]
pub(in crate::production) fn original_payload_for_test(
    receipt: &DatasetSnapshotReceiptV3,
) -> Vec<u8> {
    encoding::original_freeze_payload(receipt)
}
