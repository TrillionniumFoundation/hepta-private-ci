//! Domain-separated historical footprint encoding; no alternate V3 digest.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::DatasetSnapshotReceiptV3;
use super::LedgerWitnessFrontier;
use super::ProductionLedgerError;
use super::RetrievalDatasetLineageReceiptV1;
use super::RetrievalDatasetRecordV1;

pub(super) fn lineage_digest(
    receipt: &RetrievalDatasetLineageReceiptV1,
) -> Result<Digest32, ProductionLedgerError> {
    let mut bytes = b"hepta.learning-ledger.retrieval-dataset-lineage.v1\0".to_vec();
    bytes.extend_from_slice(receipt.dataset.snapshot.dataset_digest.as_array());
    bytes.extend_from_slice(receipt.learning_binding.as_array());
    bytes.extend_from_slice(receipt.retrieval_binding.as_array());
    witness(&mut bytes, receipt.learning_witness)?;
    witness(&mut bytes, receipt.retrieval_witness)?;
    bytes.extend_from_slice(receipt.evaluator_evidence_digest.as_array());
    bytes.extend_from_slice(&(receipt.sources.len() as u64).to_be_bytes());
    for source in &receipt.sources {
        record(&mut bytes, &source.assignment);
        record(&mut bytes, &source.decision);
        record(&mut bytes, &source.outcome);
        for digest in [
            source.capture_digest,
            source.relation_digest,
            source.outcome_evidence_digest,
            source.relation_evidence_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
    }
    Ok(Digest32::of_bytes(&bytes))
}

/// Reconstruct the exact original freeze-plan v2 preimage from its owner-created
/// immutable receipt. It does not derive, filter or replace the V3 source set.
pub(super) fn original_freeze_payload(receipt: &DatasetSnapshotReceiptV3) -> Vec<u8> {
    let snapshot = &receipt.snapshot;
    let mut bytes = b"hepta.learning-ledger.dataset-freeze-plan.v2".to_vec();
    id(&mut bytes, &snapshot.snapshot_id);
    bytes.extend_from_slice(snapshot.objective_digest.as_array());
    bytes.extend_from_slice(receipt.inclusion_policy_digest.as_array());
    bytes.extend_from_slice(snapshot.ledger_head_digest.as_array());
    bytes.extend_from_slice(&snapshot.eligible_frontier.to_be_bytes());
    bytes.extend_from_slice(&snapshot.outcome_watermark.to_be_bytes());
    bytes.extend_from_slice(receipt.correction_cut_digest.as_array());
    bytes.extend_from_slice(receipt.revocation_cut_digest.as_array());
    bytes.extend_from_slice(&(snapshot.source_record_digests.len() as u64).to_be_bytes());
    for digest in &snapshot.source_record_digests {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes
}

fn record(bytes: &mut Vec<u8>, value: &RetrievalDatasetRecordV1) {
    id(bytes, &value.record_id);
    bytes.extend_from_slice(&value.sequence.to_be_bytes());
    for digest in [
        value.event_digest,
        value.predecessor_chain_digest,
        value.chain_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
}

fn id(bytes: &mut Vec<u8>, value: &StableId) {
    let text = value.as_str().as_bytes();
    bytes.extend_from_slice(&(text.len() as u64).to_be_bytes());
    bytes.extend_from_slice(text);
}

fn witness(bytes: &mut Vec<u8>, value: LedgerWitnessFrontier) -> Result<(), ProductionLedgerError> {
    bytes.extend_from_slice(&value.anchor.sequence.to_be_bytes());
    bytes.extend_from_slice(value.anchor.chain_digest.as_array());
    match value.segment {
        None => bytes.push(0),
        Some(segment) => {
            bytes.push(1);
            bytes.extend_from_slice(
                &u64::try_from(segment)
                    .map_err(|_| ProductionLedgerError::Binding("retrieval dataset segment bound"))?
                    .to_be_bytes(),
            );
        }
    }
    bytes.push(u8::from(value.sealed));
    Ok(())
}
