//! Bounded historical freeze verification through the current product owner.

use super::DatasetFreezePlanV2;
use super::LedgerWriter;
use super::ProductionLedgerError;
use super::dataset_freeze_signing_payload_v2;
use super::freeze_dataset_from_ledger;
use super::require_role;
use super::validate_witness_state;
use crate::DatasetSnapshotReceiptV3;
use crate::LearningEvidenceRoleV1;
use crate::LedgerAnchor;
use crate::LedgerSnapshot;
use crate::SignedLearningEvidenceV1;
use crate::durable_codec::encode_frame;

const MAX_PREFIX_RECORDS: usize = 4096;
const MAX_PREFIX_ENCODED_BYTES: usize = 8 * 1024 * 1024;

/// Per-call historical replay limits, capped at 4,096 records and 8 MiB.
/// Bytes count canonical journal frames, not resident memory or total CPU.
/// Indexes, copies, signature checks and both original projection replays still
/// consume resources. A preflight refusal may encode one additional bounded frame.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct DatasetHistoryReplayBoundsV1 {
    pub max_prefix_records: usize,
    pub max_encoded_bytes: usize,
}

impl LedgerWriter {
    /// Rebuild an evaluator-authorized old freeze from this owner's real prefix.
    ///
    /// The complete current backend must match its independent witness. The
    /// selector is checked against owner records before any prefix copy; no
    /// caller-supplied history or producer metadata supplies authority. Original
    /// projection helpers replay and compare every complete record, then current
    /// trust, current time and current activity remain mandatory. This method
    /// neither writes nor repairs state and does not cache an authorization.
    pub fn freeze_dataset_at_anchor(
        &self,
        plan: DatasetFreezePlanV2,
        anchor: LedgerAnchor,
        evidence: &SignedLearningEvidenceV1,
        bounds: DatasetHistoryReplayBoundsV1,
        now: u64,
    ) -> Result<DatasetSnapshotReceiptV3, ProductionLedgerError> {
        if !(1..=MAX_PREFIX_RECORDS).contains(&bounds.max_prefix_records)
            || !(1..=MAX_PREFIX_ENCODED_BYTES).contains(&bounds.max_encoded_bytes)
        {
            return Err(ProductionLedgerError::Binding("historical freeze bounds"));
        }
        if plan.objective_digest != self.trust.verifier().objective_digest() {
            return Err(ProductionLedgerError::Binding(
                "historical freeze objective",
            ));
        }
        let records = self.backend.core()?.records();
        let current = self.backend.frontier()?;
        let witness = self.witness.frontier()?;
        if validate_witness_state(records, current, witness)? != 0 {
            return Err(ProductionLedgerError::WitnessLag);
        }
        let count = usize::try_from(anchor.sequence)
            .map_err(|_| ProductionLedgerError::Binding("historical freeze anchor"))?;
        if count == 0 || count > records.len() {
            return Err(ProductionLedgerError::Binding("historical freeze anchor"));
        }
        if count > bounds.max_prefix_records {
            return Err(ProductionLedgerError::Binding(
                "historical freeze record bound",
            ));
        }
        let last = &records[count - 1];
        if last.sequence.get() != anchor.sequence || last.chain_digest != anchor.chain_digest {
            return Err(ProductionLedgerError::Binding("historical freeze anchor"));
        }
        let prefix = &records[..count];
        let mut encoded_bytes = 0_usize;
        for record in prefix {
            // These are already admitted owner records: each original durable
            // frame is bounded to 64 KiB of event bytes plus framing. Retain no
            // frame buffers and allocate no history copy before both limits pass.
            let frame = encode_frame(record)?;
            encoded_bytes =
                encoded_bytes
                    .checked_add(frame.len())
                    .ok_or(ProductionLedgerError::Binding(
                        "historical freeze byte bound",
                    ))?;
            if encoded_bytes > bounds.max_encoded_bytes {
                return Err(ProductionLedgerError::Binding(
                    "historical freeze byte bound",
                ));
            }
        }
        let snapshot = LedgerSnapshot {
            records: prefix.to_vec(),
            head_digest: anchor.chain_digest,
        };
        let payload = dataset_freeze_signing_payload_v2(&snapshot, &plan)?;
        let verified = self.trust.verifier().verify(
            LearningEvidenceRoleV1::Evaluator,
            evidence,
            &payload,
            now,
        )?;
        require_role(&verified, LearningEvidenceRoleV1::Evaluator)?;
        let receipt =
            freeze_dataset_from_ledger(&snapshot, plan, verified.principal().clone(), now)?;
        self.revalidate_dataset_snapshot(&receipt, now)?;
        Ok(receipt)
    }
}
