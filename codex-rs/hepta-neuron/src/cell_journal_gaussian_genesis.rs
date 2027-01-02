//! A separate single-target, unissued bootstrap on the original File format.
//! This module does not expose a target writer or create new durable objects.

use super::gaussian_migration::UnissuedGaussianMigrationPayloadV1;
use super::genesis::GenesisReceipt;
use super::genesis::JournalGenesis;
use super::*;
use crate::CellGaussianKernelV1;

pub(super) fn unissued_bootstrap(
    payload: &UnissuedGaussianMigrationPayloadV1,
) -> Result<JournalGenesis<CellGaussianKernelV1>, CellExecutionError> {
    if Digest32::of_bytes(payload.as_bytes()) != payload.identity()
        || !payload
            .as_bytes()
            .ends_with(payload.checkpoint().retained_bytes())
        || !payload
            .checkpoint()
            .retained_bytes()
            .starts_with(b"HPTAGM01")
        || payload.checkpoint().complete_model_digest()
            != payload.target().definition.native.complete_model_digest()
        || payload.checkpoint().numeric_frame().generation()
            != payload.target().definition.native.generation().get()
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    payload
        .receipt()
        .lineage()
        .check_migration_checkpoint(payload.checkpoint())?;
    payload.target().definition.semantic_digest()?;
    Ok(JournalGenesis {
        payload: payload.as_bytes().to_vec(),
        checkpoints: vec![payload.checkpoint().clone()],
        receipt: GenesisReceipt::GaussianUnissued(payload.receipt().clone()),
    })
}

/// Single-target only. Old read_retained_payload still requires 2..=64.
/// The caller owns a shared lock; this never writes, repairs or acknowledges.
pub(super) fn read_unissued_payload<W: AnchorWitnessStore>(
    file: &mut File,
    witness: &W,
    targets: &[CellJournalPartitionV1<CellGaussianKernelV1>],
    identity: Digest32,
    max_records: usize,
) -> Result<Vec<u8>, CellExecutionError> {
    check_journal_limits(targets, max_records)?;
    if targets.len() != 1 || max_records < 4 {
        return Err(CellExecutionError::CapacityExceeded);
    }
    if witness
        .current()
        .map_err(|_| CellExecutionError::OwnerUnavailable)?
        .is_none()
    {
        return Err(CellExecutionError::AcknowledgedHistoryMissing);
    }
    let expected_header = genesis::header(targets, identity)?;
    let length = file
        .metadata()
        .map_err(|_| CellExecutionError::OwnerUnavailable)?
        .len();
    if length > MAX_JOURNAL_BYTES {
        return Err(CellExecutionError::JournalCorrupt);
    }
    if length < (expected_header.len() + 4) as u64 {
        return Err(CellExecutionError::AcknowledgedHistoryMissing);
    }
    file.rewind()
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    let mut observed_header = vec![0; expected_header.len()];
    file.read_exact(&mut observed_header)
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    if observed_header != expected_header {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let mut size = [0; 4];
    file.read_exact(&mut size)
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    let size = u32::from_be_bytes(size) as usize;
    if !(1..=MAX_FRAME_BYTES).contains(&size) {
        return Err(CellExecutionError::JournalCorrupt);
    }
    if length < (expected_header.len() + size + 36) as u64 {
        return Err(CellExecutionError::AcknowledgedHistoryMissing);
    }
    let mut payload = vec![0; size];
    file.read_exact(&mut payload)
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    let mut retained_anchor = [0; 32];
    file.read_exact(&mut retained_anchor)
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    if Digest32::of_bytes(&payload) != identity
        || next_anchor(&expected_header, None, &payload)?
            .checkpoint_digest
            .as_array()
            != &retained_anchor
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    Ok(payload)
}
