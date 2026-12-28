//! Private replay dispatch keeps native checkpoint types intact. Ordinary
//! journals accept any sealed kernel. MEM and split retain their original
//! Sparse-only owner, complete admission table and transition validator.

use super::CellJournalPartitionV1;
use super::apply_profile_record;
use super::initial_owner;
use super::initial_profile_owner;
use super::split;
use crate::CellExecutionError;
use crate::CellKernelV1;
use crate::JournalAnchor;
use crate::SparseConfig;
use crate::cell_journal_codec;
use crate::cell_mem_owner::CellMemJournalPartitionV1;
use crate::cell_mem_owner::CellMemStoreV1;
use crate::cell_owner::CellPartitionOwnerV1;

pub(super) struct Profile<K: CellKernelV1> {
    pub(super) initialize: fn(
        &[CellJournalPartitionV1<K>],
        &[CellMemJournalPartitionV1],
        Option<&split::State>,
    ) -> Result<CellPartitionOwnerV1<K>, CellExecutionError>,
    pub(super) apply: fn(Record<'_, K>) -> Result<(), CellExecutionError>,
}

pub(super) struct Record<'a, K: CellKernelV1> {
    pub(super) payload: &'a [u8],
    pub(super) header: &'a [u8],
    pub(super) specs: &'a [CellJournalPartitionV1<K>],
    pub(super) mem_specs: &'a [CellMemJournalPartitionV1],
    pub(super) owner: &'a mut CellPartitionOwnerV1<K>,
    pub(super) mem_owner: &'a mut CellMemStoreV1,
    pub(super) split: &'a mut Option<split::State>,
    pub(super) before: Option<JournalAnchor>,
    pub(super) after: JournalAnchor,
}

impl<K: CellKernelV1> Profile<K> {
    pub(super) const BASIC: Self = Self {
        initialize: |specs, mem_specs, split| {
            if !mem_specs.is_empty() || split.is_some() {
                return Err(CellExecutionError::InvalidDefinition);
            }
            initial_owner(specs)
        },
        apply: |record| {
            if !record.mem_specs.is_empty() || record.split.is_some() {
                return Err(CellExecutionError::JournalCorrupt);
            }
            cell_journal_codec::apply_record(record.payload, record.specs, record.owner)
        },
    };
}

impl Profile<SparseConfig> {
    pub(super) const SPARSE: Self = Self {
        initialize: |specs, _, split| initial_profile_owner(specs, split),
        apply: |record| {
            apply_profile_record(
                record.payload,
                record.header,
                record.specs,
                record.mem_specs,
                record.owner,
                record.mem_owner,
                record.split,
                record.before,
                record.after,
            )
        },
    };
}
