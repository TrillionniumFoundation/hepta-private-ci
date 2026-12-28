//! Retrieval provenance around an unchanged, owner-derived V3 dataset.
//! The historical envelope is not a new writer, dataset policy, training permit,
//! Evaluator identity, CreditAllocator identity, or FinalUse capability.

use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::DatasetFreezePlanV2;
use super::LedgerWriter;
use super::ProductionLedgerError;
use super::RetrievalOutcomeRelationRequestV1;
use super::VerifiedRetrievalOutcomeRelationV1;
use super::signed_evidence_digest;
use super::validate_witness_state;
use crate::DatasetSnapshotReceiptV3;
use crate::LearningEvidenceRoleV1;
use crate::LedgerEvent;
use crate::LedgerRecord;
use crate::LedgerWitnessFrontier;
use crate::SignedLearningEvidenceV1;

#[path = "retrieval_dataset_lineage_encoding.rs"]
mod encoding;

#[path = "retrieval_dataset_history.rs"]
pub(in crate::production) mod historical;
pub use historical::HistoricalRetrievalDatasetLineageV1;
pub use historical::MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1;

const MAX_SOURCES: usize = 4096;
const MAX_CAPTURE_BYTES: usize = 1024 * 1024;

/// Historical coordinates only. A copied value never establishes currentness.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetrievalDatasetRecordV1 {
    pub record_id: StableId,
    pub sequence: u64,
    pub event_digest: Digest32,
    pub predecessor_chain_digest: Digest32,
    pub chain_digest: Digest32,
}

/// One original signed relation, identified independently of either ledger tail.
/// Reusing an assignment for distinct original Outcomes is not a duplicate.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetrievalDatasetSourceV1 {
    pub assignment: RetrievalDatasetRecordV1,
    pub decision: RetrievalDatasetRecordV1,
    pub outcome: RetrievalDatasetRecordV1,
    pub capture_digest: Digest32,
    pub relation_digest: Digest32,
    pub outcome_evidence_digest: Digest32,
    pub relation_evidence_digest: Digest32,
}

/// An owner-created historical envelope. The original V3 receipt is unmodified.
///
/// No deserializer or public constructor promotes caller-provided provenance.
/// The separately versioned historical codec retains only claims; fresh
/// admission must replay the original prefix and call both configured owners.
/// Existing artifact formats do not acquire this provenance implicitly.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetrievalDatasetLineageReceiptV1 {
    dataset: DatasetSnapshotReceiptV3,
    learning_binding: Digest32,
    retrieval_binding: Digest32,
    learning_witness: LedgerWitnessFrontier,
    retrieval_witness: LedgerWitnessFrontier,
    evaluator_evidence_digest: Digest32,
    sources: Vec<RetrievalDatasetSourceV1>,
    lineage_digest: Digest32,
}

impl RetrievalDatasetLineageReceiptV1 {
    #[must_use]
    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 {
        &self.dataset
    }
    #[must_use]
    pub fn learning_ledger_binding_digest(&self) -> Digest32 {
        self.learning_binding
    }
    #[must_use]
    pub fn retrieval_ledger_binding_digest(&self) -> Digest32 {
        self.retrieval_binding
    }
    #[must_use]
    pub fn learning_witness(&self) -> LedgerWitnessFrontier {
        self.learning_witness
    }
    #[must_use]
    pub fn retrieval_witness(&self) -> LedgerWitnessFrontier {
        self.retrieval_witness
    }
    #[must_use]
    pub fn evaluator_evidence_digest(&self) -> Digest32 {
        self.evaluator_evidence_digest
    }
    #[must_use]
    pub fn source_footprint(&self) -> &[RetrievalDatasetSourceV1] {
        &self.sources
    }
    #[must_use]
    pub fn lineage_digest(&self) -> Digest32 {
        self.lineage_digest
    }
}

/// Current observation borrowing both original writers and the historical
/// envelope. It supplies no independent permission to train, allocate or use.
#[derive(Debug)]
pub struct VerifiedRetrievalDatasetLineageV1<'owner, 'receipt> {
    receipt: &'receipt RetrievalDatasetLineageReceiptV1,
    records: Vec<&'owner LedgerRecord>,
    relations: Vec<VerifiedRetrievalOutcomeRelationV1<'owner>>,
    learning_witness: LedgerWitnessFrontier,
    retrieval_witness: LedgerWitnessFrontier,
    verified_at: u64,
}

impl<'owner> VerifiedRetrievalDatasetLineageV1<'owner, '_> {
    #[must_use]
    pub fn receipt(&self) -> &RetrievalDatasetLineageReceiptV1 {
        self.receipt
    }
    #[must_use]
    pub fn dataset_records(&self) -> &[&'owner LedgerRecord] {
        &self.records
    }
    #[must_use]
    pub fn relations(&self) -> &[VerifiedRetrievalOutcomeRelationV1<'owner>] {
        &self.relations
    }
    #[must_use]
    pub fn learning_witness(&self) -> LedgerWitnessFrontier {
        self.learning_witness
    }
    #[must_use]
    pub fn retrieval_witness(&self) -> LedgerWitnessFrontier {
        self.retrieval_witness
    }
    #[must_use]
    pub fn verified_at(&self) -> u64 {
        self.verified_at
    }
}

impl LedgerWriter {
    /// Apply the unchanged V3 freeze and then require complete retrieval lineage.
    /// Every included Outcome has exactly one relation, and every included
    /// Decision is reached by at least one of them. No V3 record is filtered out.
    /// Decisions whose Outcome is still absent therefore cannot enter this
    /// stricter wrapper, while explicit Pending/Censored Outcomes remain intact.
    pub fn freeze_retrieval_dataset_lineage_v1(
        &self,
        retrieval_owner: &LedgerWriter,
        plan: DatasetFreezePlanV2,
        evaluator_evidence: &SignedLearningEvidenceV1,
        requests: &[RetrievalOutcomeRelationRequestV1<'_>],
        now: u64,
    ) -> Result<RetrievalDatasetLineageReceiptV1, ProductionLedgerError> {
        validate_request_bounds(requests)?;
        // This existing entry point still verifies the original Evaluator and
        // derives the full original source set, cuts, frontier and watermark.
        let dataset = self.freeze_dataset(plan, evaluator_evidence, now)?;
        let materialized = materialize(self, retrieval_owner, &dataset, requests, now)?;
        if dataset.snapshot.eligible_frontier != materialized.learning_witness.anchor.sequence
            || dataset.snapshot.ledger_head_digest
                != materialized.learning_witness.anchor.chain_digest
        {
            return Err(ProductionLedgerError::WitnessLag);
        }
        let mut receipt = RetrievalDatasetLineageReceiptV1 {
            dataset,
            learning_binding: self.backend.binding(),
            retrieval_binding: retrieval_owner.backend.binding(),
            learning_witness: materialized.learning_witness,
            retrieval_witness: materialized.retrieval_witness,
            evaluator_evidence_digest: signed_evidence_digest(evaluator_evidence),
            sources: materialized.sources,
            lineage_digest: Digest32::ZERO,
        };
        receipt.lineage_digest = encoding::lineage_digest(&receipt)?;
        Ok(receipt)
    }

    /// Re-read all original sources and signed relations before a later use.
    /// Unrelated witness advancement is allowed; missing, corrected or revoked
    /// sources and changed signatures are not. There is no append or repair.
    pub fn revalidate_retrieval_dataset_lineage_v1<'owner, 'receipt>(
        &'owner self,
        retrieval_owner: &'owner LedgerWriter,
        receipt: &'receipt RetrievalDatasetLineageReceiptV1,
        evaluator_evidence: &SignedLearningEvidenceV1,
        requests: &[RetrievalOutcomeRelationRequestV1<'_>],
        now: u64,
    ) -> Result<VerifiedRetrievalDatasetLineageV1<'owner, 'receipt>, ProductionLedgerError> {
        validate_request_bounds(requests)?;
        if receipt.learning_binding != self.backend.binding()
            || receipt.retrieval_binding != retrieval_owner.backend.binding()
            || receipt.lineage_digest != encoding::lineage_digest(receipt)?
            || receipt.evaluator_evidence_digest != signed_evidence_digest(evaluator_evidence)
        {
            return Err(binding("retrieval dataset original owner or envelope"));
        }
        // This is exactly the original V2 signing preimage reconstructed from
        // the already owner-created immutable V3 receipt, not a new authority.
        let evaluator = self.verifier().verify(
            LearningEvidenceRoleV1::Evaluator,
            evaluator_evidence,
            &encoding::original_freeze_payload(&receipt.dataset),
            now,
        )?;
        if evaluator.principal() != &receipt.dataset.producer {
            return Err(binding("retrieval dataset original Evaluator"));
        }
        let current = materialize(self, retrieval_owner, &receipt.dataset, requests, now)?;
        require_prefix(self, receipt.learning_witness, current.learning_witness)?;
        require_prefix(
            retrieval_owner,
            receipt.retrieval_witness,
            current.retrieval_witness,
        )?;
        if current.sources != receipt.sources {
            return Err(binding(
                "retrieval dataset original signed source footprint",
            ));
        }
        Ok(VerifiedRetrievalDatasetLineageV1 {
            receipt,
            records: current.records,
            relations: current.relations,
            learning_witness: current.learning_witness,
            retrieval_witness: current.retrieval_witness,
            verified_at: now,
        })
    }
}

struct Materialized<'owner> {
    records: Vec<&'owner LedgerRecord>,
    relations: Vec<VerifiedRetrievalOutcomeRelationV1<'owner>>,
    sources: Vec<RetrievalDatasetSourceV1>,
    learning_witness: LedgerWitnessFrontier,
    retrieval_witness: LedgerWitnessFrontier,
}

fn materialize<'owner>(
    learning: &'owner LedgerWriter,
    retrieval: &'owner LedgerWriter,
    dataset: &DatasetSnapshotReceiptV3,
    requests: &[RetrievalOutcomeRelationRequestV1<'_>],
    now: u64,
) -> Result<Materialized<'owner>, ProductionLedgerError> {
    validate_request_bounds(requests)?;
    let learning_witness = current_witness(learning)?;
    let retrieval_witness = current_witness(retrieval)?;
    let records = learning.read_dataset_records(dataset, now)?;
    let mut decisions = BTreeSet::new();
    let mut outcomes = BTreeSet::new();
    for record in &records {
        if record.sequence.get() > learning_witness.anchor.sequence {
            return Err(ProductionLedgerError::WitnessLag);
        }
        match &record.event {
            LedgerEvent::AuthenticatedDecisionV2(_) => {
                decisions.insert(record.event_digest);
            }
            LedgerEvent::AuthenticatedOutcomeV2(_) => {
                outcomes.insert(record.event_digest);
            }
            LedgerEvent::CreditBatchV2(_) => {}
            _ => return Err(binding("retrieval dataset unexpected V3 source variant")),
        }
    }
    if decisions.is_empty() || outcomes.is_empty() || requests.len() != outcomes.len() {
        return Err(binding("retrieval dataset incomplete relation set"));
    }
    let mut covered_decisions = BTreeSet::new();
    let mut covered_outcomes = BTreeSet::new();
    let mut relations = Vec::with_capacity(requests.len());
    let mut sources = Vec::with_capacity(requests.len());
    for request in requests {
        let relation = learning.current_retrieval_outcome_relation(
            retrieval,
            RetrievalOutcomeRelationRequestV1 {
                capture_bytes: request.capture_bytes,
                outcome_predecessor: request.outcome_predecessor,
                outcome: request.outcome,
                outcome_evidence: request.outcome_evidence,
                relation_evidence: request.relation_evidence,
            },
            now,
        )?;
        let decision = relation.decision_record().event_digest;
        let outcome = relation.outcome_record().event_digest;
        if !decisions.contains(&decision) || !outcomes.contains(&outcome) {
            return Err(binding("retrieval dataset foreign relation"));
        }
        if !covered_outcomes.insert(outcome) {
            return Err(binding("retrieval dataset duplicate Outcome relation"));
        }
        covered_decisions.insert(decision);
        if relation.learning_ledger_binding_digest() != learning.backend.binding()
            || relation.retrieval().ledger_binding_digest() != retrieval.backend.binding()
            || relation.learning_witness() != learning_witness
            || relation.retrieval().witness() != retrieval_witness
            || relation.verified_at() != now
        {
            return Err(binding("retrieval dataset owner observation changed"));
        }
        sources.push(RetrievalDatasetSourceV1 {
            assignment: record_footprint(relation.retrieval().record()),
            decision: record_footprint(relation.decision_record()),
            outcome: record_footprint(relation.outcome_record()),
            capture_digest: relation.capture_digest(),
            relation_digest: relation.relation_digest(),
            outcome_evidence_digest: signed_evidence_digest(request.outcome_evidence),
            relation_evidence_digest: signed_evidence_digest(request.relation_evidence),
        });
        relations.push(relation);
    }
    if covered_outcomes != outcomes || covered_decisions != decisions {
        return Err(binding(
            "retrieval dataset uncovered V3 Decision or Outcome",
        ));
    }
    if current_witness(learning)? != learning_witness
        || current_witness(retrieval)? != retrieval_witness
    {
        return Err(ProductionLedgerError::WitnessLag);
    }
    sources.sort_unstable_by_key(|source| source.outcome.sequence);
    relations.sort_unstable_by_key(|relation| relation.outcome_record().sequence);
    Ok(Materialized {
        records,
        relations,
        sources,
        learning_witness,
        retrieval_witness,
    })
}

fn current_witness(owner: &LedgerWriter) -> Result<LedgerWitnessFrontier, ProductionLedgerError> {
    let witness = owner.witness.frontier()?;
    validate_witness_state(
        owner.backend.core()?.records(),
        owner.backend.frontier()?,
        witness,
    )?;
    Ok(witness)
}

fn require_prefix(
    owner: &LedgerWriter,
    original: LedgerWitnessFrontier,
    current: LedgerWitnessFrontier,
) -> Result<(), ProductionLedgerError> {
    let index = usize::try_from(
        original
            .anchor
            .sequence
            .checked_sub(1)
            .ok_or(ProductionLedgerError::WitnessLag)?,
    )
    .map_err(|_| ProductionLedgerError::WitnessLag)?;
    let record = owner
        .backend
        .core()?
        .records()
        .get(index)
        .ok_or(ProductionLedgerError::WitnessLag)?;
    if original.anchor.sequence > current.anchor.sequence
        || original.anchor.chain_digest != record.chain_digest
    {
        return Err(ProductionLedgerError::WitnessLag);
    }
    Ok(())
}

fn record_footprint(record: &LedgerRecord) -> RetrievalDatasetRecordV1 {
    RetrievalDatasetRecordV1 {
        record_id: record.event.record_id().clone(),
        sequence: record.sequence.get(),
        event_digest: record.event_digest,
        predecessor_chain_digest: record.predecessor_chain_digest,
        chain_digest: record.chain_digest,
    }
}

fn validate_request_bounds(
    requests: &[RetrievalOutcomeRelationRequestV1<'_>],
) -> Result<(), ProductionLedgerError> {
    if requests.is_empty() || requests.len() > MAX_SOURCES {
        return Err(binding("retrieval dataset relation bound"));
    }
    let mut capture_bytes = 0_usize;
    for request in requests {
        capture_bytes = capture_bytes
            .checked_add(request.capture_bytes.len())
            .ok_or_else(|| binding("retrieval dataset aggregate capture bound"))?;
        if capture_bytes > MAX_CAPTURE_BYTES {
            return Err(binding("retrieval dataset aggregate capture bound"));
        }
    }
    Ok(())
}

fn binding(message: &'static str) -> ProductionLedgerError {
    ProductionLedgerError::Binding(message)
}
