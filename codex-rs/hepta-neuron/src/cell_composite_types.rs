//! Fixed two-kind observations; ordinary data, never a commit or effect grant.

use crate::CellMemWitnessedCheckpointV1;
use crate::CellScopeV1;
use crate::CellWitnessedCheckpointV1;
use crate::JournalAnchor;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// Exact current Sparse source, including its unchanged production operation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSparseCurrentCommitKeyV1 {
    pub scope: CellScopeV1,
    pub definition_digest: Digest32,
    pub source_frontier: Digest32,
    pub writer_epoch: u64,
    pub revision: u64,
    pub checkpoint_digest: Digest32,
    pub operation_id: StableId,
    pub semantic_request_digest: Digest32,
}

/// Exact current MEM source, separate from the later read-use identity.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemCurrentCommitKeyV1 {
    pub scope: CellScopeV1,
    pub definition_digest: Digest32,
    pub source_frontier: Digest32,
    pub writer_epoch: u64,
    pub revision: u64,
    pub checkpoint_digest: Digest32,
    pub operation_id: StableId,
    pub request_digest: Digest32,
}

/// Exactly one Sparse and one MEM member under one original global anchor.
/// An unrelated partition append also invalidates this fixed query.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSparseMemReadSetQueryV1 {
    pub journal_header_digest: Digest32,
    pub shared_frame_anchor: JournalAnchor,
    pub sparse: CellSparseCurrentCommitKeyV1,
    pub mem: CellMemCurrentCommitKeyV1,
}

/// Logical field-byte support domain, not an allocator, RSS or wire-codec bound.
pub const CELL_SPARSE_MEM_READSET_MAX_BYTES_V1: usize = 128 * 1024;
pub const CELL_SPARSE_MEM_QUERY_MAX_BYTES_V1: usize = 2 * 1024;

/// A single current observation, not simultaneous production of both states.
/// Consumers must obtain it from their original owner and recheck currentness.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSparseMemWitnessedReadSetV1 {
    pub journal_header_digest: Digest32,
    pub shared_frame_anchor: JournalAnchor,
    pub sparse: CellWitnessedCheckpointV1,
    pub mem: CellMemWitnessedCheckpointV1,
    pub(super) logical_material_bytes: usize,
}

impl CellSparseMemWitnessedReadSetV1 {
    /// Count complete owned fields plus Arc-referenced representation once.
    /// Definition validation, template/scorer copies and existing owner storage
    /// are separate costs and are not bounded by this number.
    pub fn logical_material_bytes(&self) -> usize {
        self.logical_material_bytes
    }
}
