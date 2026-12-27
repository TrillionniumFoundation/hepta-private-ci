//! Bounded, canonical CJ05-only install record. Seeds are replayed, not trusted.

use super::INSTALL_TAG as TAG;
use super::Material;
use super::SparseSplitRequestV1;
use super::install::snapshot_context;
use crate::CellExecutionError;
use crate::JournalAnchor;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

const MAX_BYTES: usize = 8192;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Record {
    version: u8,
    operation: String,
    descriptor: [u8; 32],
    parent_operation: String,
    parent_request: [u8; 32],
    header: [u8; 32],
    before_sequence: u64,
    before_digest: [u8; 32],
    parent_context: [u8; 32],
    child_contexts: [[u8; 32]; 2],
}

fn encode_record(record: &Record) -> Result<Vec<u8>, CellExecutionError> {
    let mut bytes = vec![TAG];
    bytes.extend(serde_json::to_vec(record).map_err(|_| CellExecutionError::InvalidInput)?);
    if bytes.len() > MAX_BYTES {
        return Err(CellExecutionError::CapacityExceeded);
    }
    Ok(bytes)
}

pub(super) fn encode(material: &Material) -> Result<Vec<u8>, CellExecutionError> {
    let request = &material.request;
    encode_record(&Record {
        version: 1,
        operation: request.operation_id.as_str().to_owned(),
        descriptor: *request.descriptor_digest.as_array(),
        parent_operation: request.parent_operation_id.as_str().to_owned(),
        parent_request: *request.parent_semantic_request_digest.as_array(),
        header: *material.header.as_array(),
        before_sequence: material.before.sequence,
        before_digest: *material.before.checkpoint_digest.as_array(),
        parent_context: *snapshot_context(&material.parent)?.as_array(),
        child_contexts: [
            *snapshot_context(&material.children[0])?.as_array(),
            *snapshot_context(&material.children[1])?.as_array(),
        ],
    })
}

pub(super) fn decode(
    bytes: &[u8],
) -> Result<(SparseSplitRequestV1, JournalAnchor), CellExecutionError> {
    if bytes.first() != Some(&TAG) || bytes.len() > MAX_BYTES {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let record: Record =
        serde_json::from_slice(&bytes[1..]).map_err(|_| CellExecutionError::JournalCorrupt)?;
    if record.version != 1 || encode_record(&record)?.as_slice() != bytes {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let request = SparseSplitRequestV1 {
        operation_id: StableId::new(record.operation)
            .map_err(|_| CellExecutionError::JournalCorrupt)?,
        descriptor_digest: Digest32::from_array(record.descriptor),
        parent_operation_id: StableId::new(record.parent_operation)
            .map_err(|_| CellExecutionError::JournalCorrupt)?,
        parent_semantic_request_digest: Digest32::from_array(record.parent_request),
    };
    request.digest()?;
    Ok((
        request,
        JournalAnchor {
            sequence: record.before_sequence,
            checkpoint_digest: Digest32::from_array(record.before_digest),
        },
    ))
}
