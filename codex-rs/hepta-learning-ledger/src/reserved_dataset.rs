//! Evaluator-signed datasets with explicit reserved ancestry and owner reads.

use codex_hepta_types::Digest32;

use super::DatasetFreezePlanV2;
use super::DerivedDataset;
use super::LedgerWriter;
use super::ProductionLedgerError;
use super::push_id;
use super::require_role;
use super::validate_witness_state;
use crate::AuthenticatedPrincipalV1;
use crate::DatasetFreezeRequestV1;
use crate::DatasetSnapshotReceiptV3;
use crate::LearningEvidenceRoleV1;
use crate::LedgerEvent;
use crate::LedgerRecord;
use crate::LedgerSnapshot;
use crate::SignedLearningEvidenceV1;
use crate::VerifiedLearningEvidenceV1;
use crate::freeze_dataset_receipt_v3;
use crate::verify_dataset_snapshot_receipt_v3;

#[path = "reserved_dataset_projection.rs"]
mod projection;

/// Frozen ancestry and original Evaluator signature. The inner V3 envelope is
/// numerical dataset compatibility, not permission to use a legacy V2 profile.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ReservedDatasetSnapshotReceiptV1 {
    pub dataset: DatasetSnapshotReceiptV3,
    pub inclusion_policy_digest: Digest32,
    pub freeze_evidence: SignedLearningEvidenceV1,
}

fn inclusion_policy(original: Digest32) -> Digest32 {
    let mut bytes = b"hepta.learning-ledger.reserved-dataset-policy.v1".to_vec();
    bytes.extend_from_slice(original.as_array());
    Digest32::of_bytes(&bytes)
}

/// Exact projection that an authorized Evaluator signs. A subsequent owner
/// freeze checks this against its current snapshot, so stale signatures fail.
pub fn reserved_dataset_freeze_signing_payload_v1(
    snapshot: &LedgerSnapshot,
    plan: &DatasetFreezePlanV2,
) -> Result<Vec<u8>, ProductionLedgerError> {
    let derived = projection::derive(snapshot, plan)?;
    Ok(freeze_payload(snapshot.head_digest, plan, &derived))
}

fn freeze_payload(head: Digest32, plan: &DatasetFreezePlanV2, derived: &DerivedDataset) -> Vec<u8> {
    let mut bytes = b"hepta.learning-ledger.reserved-dataset-freeze.v1".to_vec();
    push_id(&mut bytes, &plan.snapshot_id);
    for digest in [
        plan.objective_digest,
        inclusion_policy(plan.inclusion_policy_digest),
        head,
        derived.correction_cut_digest,
        derived.revocation_cut_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&derived.eligible_frontier.to_be_bytes());
    bytes.extend_from_slice(&derived.outcome_watermark.to_be_bytes());
    bytes.extend_from_slice(&derived.pending_outcomes.to_be_bytes());
    bytes.extend_from_slice(&derived.censored_outcomes.to_be_bytes());
    bytes.extend_from_slice(&(derived.source_record_digests.len() as u64).to_be_bytes());
    for digest in &derived.source_record_digests {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes
}

fn projected_receipt(
    snapshot: &LedgerSnapshot,
    plan: DatasetFreezePlanV2,
    producer: AuthenticatedPrincipalV1,
    now: u64,
) -> Result<DatasetSnapshotReceiptV3, ProductionLedgerError> {
    let derived = projection::derive(snapshot, &plan)?;
    Ok(freeze_dataset_receipt_v3(
        DatasetFreezeRequestV1 {
            snapshot_id: plan.snapshot_id,
            producer,
            ledger_head_digest: snapshot.head_digest,
            objective_digest: plan.objective_digest,
            eligible_frontier: derived.eligible_frontier,
            outcome_watermark: derived.outcome_watermark,
            correction_cut_digest: derived.correction_cut_digest,
            revocation_cut_digest: derived.revocation_cut_digest,
            inclusion_policy_digest: inclusion_policy(plan.inclusion_policy_digest),
            source_record_digests: derived.source_record_digests,
            pending_outcomes: derived.pending_outcomes,
            censored_outcomes: derived.censored_outcomes,
        },
        now,
    )?)
}

impl LedgerWriter {
    /// Freeze the complete objective projection, including mixed V2 and V3
    /// decisions, every original reservation and each current outcome lineage.
    pub fn freeze_reserved_dataset_v1(
        &self,
        plan: DatasetFreezePlanV2,
        evidence: &SignedLearningEvidenceV1,
        now: u64,
    ) -> Result<ReservedDatasetSnapshotReceiptV1, ProductionLedgerError> {
        self.require_reserved_dataset_witness()?;
        if plan.objective_digest != self.trust.verifier().objective_digest() {
            return Err(ProductionLedgerError::Binding("reserved dataset objective"));
        }
        let snapshot = self.backend.snapshot()?;
        let payload = reserved_dataset_freeze_signing_payload_v1(&snapshot, &plan)?;
        let verified = self.trust.verifier().verify(
            LearningEvidenceRoleV1::Evaluator,
            evidence,
            &payload,
            now,
        )?;
        require_role(&verified, LearningEvidenceRoleV1::Evaluator)?;
        let original_policy = plan.inclusion_policy_digest;
        let receipt = ReservedDatasetSnapshotReceiptV1 {
            dataset: projected_receipt(&snapshot, plan, verified.principal().clone(), now)?,
            inclusion_policy_digest: original_policy,
            freeze_evidence: evidence.clone(),
        };
        self.revalidate_reserved_dataset_v1(&receipt, now)?;
        Ok(receipt)
    }

    /// Resolve the frozen prefix in this actual owner, authenticate its complete
    /// projection, then require all original sources to remain active now.
    /// Unrelated later records do not invalidate the historical identity.
    pub fn revalidate_reserved_dataset_v1(
        &self,
        receipt: &ReservedDatasetSnapshotReceiptV1,
        now: u64,
    ) -> Result<(), ProductionLedgerError> {
        self.revalidate_reserved_dataset_authority_v1(receipt, now)
            .map(drop)
    }

    fn revalidate_reserved_dataset_authority_v1(
        &self,
        receipt: &ReservedDatasetSnapshotReceiptV1,
        now: u64,
    ) -> Result<VerifiedLearningEvidenceV1, ProductionLedgerError> {
        self.require_reserved_dataset_witness()?;
        let dataset = &receipt.dataset;
        verify_dataset_snapshot_receipt_v3(dataset, now)?;
        if dataset.snapshot.objective_digest != self.trust.verifier().objective_digest()
            || dataset.inclusion_policy_digest != inclusion_policy(receipt.inclusion_policy_digest)
            || receipt.inclusion_policy_digest.is_zero()
            || dataset.snapshot.source_record_digests.len() > 4096
        {
            return Err(ProductionLedgerError::Binding("reserved dataset profile"));
        }
        let records = self.backend.core()?.records();
        let frontier = usize::try_from(dataset.snapshot.eligible_frontier)
            .map_err(|_| ProductionLedgerError::Binding("reserved dataset frontier"))?;
        let prefix = records
            .get(..frontier)
            .filter(|prefix| {
                prefix
                    .last()
                    .is_some_and(|last| last.chain_digest == dataset.snapshot.ledger_head_digest)
            })
            .ok_or(ProductionLedgerError::Binding(
                "reserved dataset original prefix",
            ))?;
        let plan = DatasetFreezePlanV2 {
            snapshot_id: dataset.snapshot.snapshot_id.clone(),
            objective_digest: dataset.snapshot.objective_digest,
            inclusion_policy_digest: receipt.inclusion_policy_digest,
        };
        // Authenticate the bounded claimed fields before cloning/replaying the
        // history. The subsequent owner projection still proves completeness.
        let asserted = DerivedDataset {
            eligible_frontier: dataset.snapshot.eligible_frontier,
            outcome_watermark: dataset.snapshot.outcome_watermark,
            correction_cut_digest: dataset.correction_cut_digest,
            revocation_cut_digest: dataset.revocation_cut_digest,
            source_record_digests: dataset.snapshot.source_record_digests.clone(),
            pending_outcomes: dataset.snapshot.pending_outcomes,
            censored_outcomes: dataset.snapshot.censored_outcomes,
        };
        let payload = freeze_payload(dataset.snapshot.ledger_head_digest, &plan, &asserted);
        let verified = self.trust.verifier().verify(
            LearningEvidenceRoleV1::Evaluator,
            &receipt.freeze_evidence,
            &payload,
            now,
        )?;
        require_role(&verified, LearningEvidenceRoleV1::Evaluator)?;
        let frozen = LedgerSnapshot {
            records: prefix.to_vec(),
            head_digest: dataset.snapshot.ledger_head_digest,
        };
        if verified.principal() != &dataset.producer
            || projected_receipt(&frozen, plan, dataset.producer.clone(), now)? != *dataset
        {
            return Err(ProductionLedgerError::Binding(
                "reserved dataset complete projection",
            ));
        }
        for record in self.read_dataset_records(dataset, now)? {
            if let LedgerEvent::AuthenticatedInputReservationV1(input) = &record.event
                && input.context.ledger_binding != self.backend.binding()
            {
                return Err(ProductionLedgerError::Binding(
                    "reserved dataset original owner",
                ));
            }
        }
        Ok(verified)
    }

    /// Borrow only canonical current records after owner-bound V3 verification.
    pub fn read_reserved_dataset_records_v1(
        &self,
        receipt: &ReservedDatasetSnapshotReceiptV1,
        now: u64,
    ) -> Result<Vec<&LedgerRecord>, ProductionLedgerError> {
        self.read_reserved_dataset_records_with_authority_v1(receipt, now)
            .map(|(records, _authority)| records)
    }

    /// Authenticate the complete original-owner projection once and retain its
    /// Evaluator proof for cheap current-window checks during one immutable
    /// owner borrow. The proof alone does not establish a source projection.
    pub fn read_reserved_dataset_records_with_authority_v1(
        &self,
        receipt: &ReservedDatasetSnapshotReceiptV1,
        now: u64,
    ) -> Result<(Vec<&LedgerRecord>, VerifiedLearningEvidenceV1), ProductionLedgerError> {
        let authority = self.revalidate_reserved_dataset_authority_v1(receipt, now)?;
        Ok((self.read_dataset_records(&receipt.dataset, now)?, authority))
    }

    fn require_reserved_dataset_witness(&self) -> Result<(), ProductionLedgerError> {
        if validate_witness_state(
            self.backend.core()?.records(),
            self.backend.frontier()?,
            self.witness.frontier()?,
        )? != 0
        {
            return Err(ProductionLedgerError::WitnessLag);
        }
        Ok(())
    }
}
