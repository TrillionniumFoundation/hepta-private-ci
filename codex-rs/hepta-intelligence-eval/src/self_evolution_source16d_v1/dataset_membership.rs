//! Original Source16d dataset-membership protocol for this explicit selection profile.
//!
//! This replays the real ledger, checks the exact head/frontier and active
//! non-revocation source set, and retains the original self-verifying receipt.
//! It does not satisfy or replace the default Current authenticated projection.

use codex_hepta_learning_ledger::DatasetReceiptError;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningLedger;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_learning_ledger::verify_dataset_snapshot_receipt_v3;
use codex_hepta_types::Digest32;

const MAX_DATASET_RECORDS: usize = 1_000_000;

/// Rebind an issued dataset receipt to the authoritative replayed ledger.
pub fn verify_dataset_snapshot_receipt_against_ledger_v3(
    receipt: &DatasetSnapshotReceiptV3,
    ledger_snapshot: &LedgerSnapshot,
    now: u64,
) -> Result<(), DatasetReceiptError> {
    verify_dataset_snapshot_receipt_v3(receipt, now)?;
    if receipt.snapshot.ledger_head_digest != ledger_snapshot.head_digest {
        return Err(DatasetReceiptError::LedgerHeadMismatch);
    }
    let expected =
        derive_active_source_digests(ledger_snapshot, receipt.snapshot.eligible_frontier)?;
    if receipt.snapshot.source_record_digests != expected {
        return Err(DatasetReceiptError::LedgerSourceSetMismatch);
    }
    Ok(())
}

fn derive_active_source_digests(
    snapshot: &LedgerSnapshot,
    eligible_frontier: u64,
) -> Result<Vec<Digest32>, DatasetReceiptError> {
    if eligible_frontier == 0 {
        return Err(DatasetReceiptError::InvalidFrontier);
    }
    let head_sequence = snapshot
        .records()
        .last()
        .map_or(0, |record| record.sequence.get());
    if eligible_frontier > head_sequence {
        return Err(DatasetReceiptError::InvalidFrontier);
    }
    let ledger = LearningLedger::from_snapshot(snapshot.clone())?;
    let mut digests = ledger
        .active_records()
        .into_iter()
        .filter(|record| record.sequence.get() <= eligible_frontier)
        .filter(|record| !matches!(record.event, LedgerEvent::Revocation(_)))
        .map(|record| record.event_digest)
        .collect::<Vec<_>>();
    digests.sort_unstable();
    digests.dedup();
    if digests.is_empty() || digests.len() > MAX_DATASET_RECORDS {
        return Err(DatasetReceiptError::RecordLimit);
    }
    Ok(digests)
}
