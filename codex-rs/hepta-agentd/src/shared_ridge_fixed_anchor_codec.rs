//! Bounded checkpoint claims. Only source requests are decoded for owner reads.
//! Numerical claims are exact canonical bytes, compared with full reconstruction.
//! Every Gram/RHS i128 uses 16 big-endian two's-complement bytes; no float/JSON.

use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::Write;

use codex_hepta_types::Digest32;

use super::FixedAnchorRidgeCheckpointV1;
use super::FixedAnchorStateInnerV1;
use super::SharedRidgeSourceBatchV2;
use crate::SharedRidgeCellErrorV1;
use crate::SharedRidgeRestoreErrorV1 as Error;
use crate::shared_ridge_restore::MAX_SHARED_RIDGE_RESTORE_BYTES_V1;
use crate::shared_ridge_restore_codec::Reader;
use crate::shared_ridge_restore_codec::Wire;
use crate::shared_ridge_restore_codec::append;

const HEADER: &[u8] = b"hepta.fixed-anchor-ridge-state\0\x01";

pub(super) fn encode(state: &FixedAnchorStateInnerV1) -> Result<Vec<u8>, SharedRidgeCellErrorV1> {
    let mut output = Vec::new();
    append(&mut output, HEADER)?;
    (state.batches.len() as u32).put(&mut output)?;
    for batch in &state.batches {
        batch.policy_id.put(&mut output)?;
        batch.dataset.put(&mut output)?;
        batch.relations.put(&mut output)?;
    }
    let snapshot = &state.snapshot;
    snapshot.parent_artifact_id.put(&mut output)?;
    for digest in [
        snapshot.parent_manifest_digest,
        snapshot.parent_head_digest,
        snapshot.anchor.head_digest(),
        snapshot.statistics.contract().digest()?,
        snapshot.member_index_digest,
        snapshot.statistics.snapshot_binding()?.0,
    ] {
        digest.put(&mut output)?;
    }
    (snapshot.members.len() as u32).put(&mut output)?;
    for member in &snapshot.members {
        member.record_id.put(&mut output)?;
        member.event_digest.put(&mut output)?;
        member.sample_id.put(&mut output)?;
        member.values_digest.put(&mut output)?;
    }
    snapshot.source_entry_digests.put(&mut output)?;
    snapshot.source_dataset_digests.put(&mut output)?;
    snapshot.statistics.sample_count().put(&mut output)?;
    for values in [
        snapshot.statistics.gram_q48(),
        snapshot.statistics.rhs_q48(),
    ] {
        values.len().put(&mut output)?;
        for value in values {
            append(&mut output, &value.to_be_bytes())?;
        }
    }
    Ok(output)
}

pub(super) fn decode_batches(bytes: &[u8]) -> Result<Vec<SharedRidgeSourceBatchV2>, Error> {
    if bytes.len() > MAX_SHARED_RIDGE_RESTORE_BYTES_V1 {
        return Err(Error::Bounds);
    }
    let mut input = Reader::new(bytes);
    if input.take(HEADER.len())? != HEADER {
        return Err(Error::Invalid("fixed-anchor version"));
    }
    let count = u32::get(&mut input)? as usize;
    if count >= 64 || count > input.remaining() {
        return Err(Error::Bounds);
    }
    let mut batches = Vec::with_capacity(count);
    let mut rows = 0_usize;
    for _ in 0..count {
        let batch = SharedRidgeSourceBatchV2 {
            policy_id: Wire::get(&mut input)?,
            dataset: Wire::get(&mut input)?,
            relations: Wire::get(&mut input)?,
        };
        rows = rows
            .checked_add(batch.relations.len())
            .ok_or(Error::Bounds)?;
        if rows > 65_536 {
            return Err(Error::Bounds);
        }
        batches.push(batch);
    }
    if input.remaining() == 0 {
        return Err(Error::Invalid("missing numerical claims"));
    }
    // No numeric or membership claim is promoted to HeadStatistics. The host
    // re-encodes all fresh owner-derived values and requires exact whole bytes.
    Ok(batches)
}

pub(super) fn read_pinned(
    mut file: File,
    expected: &FixedAnchorRidgeCheckpointV1,
) -> Result<Vec<u8>, Error> {
    let metadata = file.metadata()?;
    if !metadata.is_file()
        || metadata.len() != expected.byte_count
        || expected.byte_count == 0
        || expected.byte_count > MAX_SHARED_RIDGE_RESTORE_BYTES_V1 as u64
    {
        return Err(Error::Bounds);
    }
    file.rewind()?;
    let mut bytes = Vec::with_capacity(expected.byte_count as usize);
    file.take(MAX_SHARED_RIDGE_RESTORE_BYTES_V1 as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 != expected.byte_count
        || Digest32::of_bytes(&bytes) != expected.bytes_digest
    {
        return Err(Error::Invalid("fixed-anchor checkpoint identity"));
    }
    Ok(bytes)
}

pub(super) fn write_staged(mut file: File, bytes: &[u8]) -> Result<(), Error> {
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() != 0 {
        return Err(Error::Invalid("empty staged file required"));
    }
    file.rewind()?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}

#[cfg(test)]
#[path = "shared_ridge_fixed_anchor_codec_tests.rs"]
mod tests;
