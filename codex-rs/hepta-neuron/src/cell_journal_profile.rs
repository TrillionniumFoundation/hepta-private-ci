//! Bind the replay implementation when a trusted caller opens its catalog.
//! CJ03 works with every sealed kernel. Only Sparse admits the CJ04 and CJ05
//! constructors. No record in the payload can select a different profile.

use super::*;

type Initialize<K> = fn(
    &[CellJournalPartitionV1<K>],
    Option<&split::State>,
) -> Result<CellPartitionOwnerV1<K>, CellExecutionError>;

type Apply<K> = fn(
    &[u8],
    &[u8],
    &[CellJournalPartitionV1<K>],
    &[CellMemJournalPartitionV1],
    &mut CellPartitionOwnerV1<K>,
    &mut CellMemStoreV1,
    &mut Option<split::State>,
    Option<JournalAnchor>,
    JournalAnchor,
) -> Result<(), CellExecutionError>;

pub(super) struct Replay<K: CellKernelV1> {
    pub(super) descriptor: Option<SparseSplitDescriptorV1>,
    pub(super) initialize: Initialize<K>,
    pub(super) apply: Apply<K>,
}

impl<K: CellKernelV1> Replay<K> {
    pub(super) fn kernel() -> Self {
        Self {
            descriptor: None,
            initialize: |specs, state| {
                if state.is_some() {
                    return Err(CellExecutionError::InvalidDefinition);
                }
                initial_owner(specs)
            },
            apply: |payload, header, specs, mem_specs, owner, _, state, _, _| {
                if !header.starts_with(MAGIC) || !mem_specs.is_empty() || state.is_some() {
                    return Err(CellExecutionError::JournalCorrupt);
                }
                apply_record(payload, specs, owner)
            },
        }
    }
}

impl Replay<SparseConfig> {
    pub(super) fn memory() -> Self {
        Self {
            descriptor: None,
            initialize: initial_profile_owner,
            apply: apply_profile_record,
        }
    }

    pub(super) fn split(descriptor: SparseSplitDescriptorV1) -> Self {
        Self {
            descriptor: Some(descriptor),
            ..Self::memory()
        }
    }
}

impl Replay<crate::TemporalTraceConfigV1> {
    pub(super) fn temporal_memory() -> Self {
        Self {
            descriptor: None,
            initialize: Self::kernel().initialize,
            apply: |payload, header, specs, mem_specs, owner, memory, state, _, _| {
                if !header.starts_with(temporal_memory::MAGIC)
                    || specs.len() != 1
                    || mem_specs.len() != 1
                    || state.is_some()
                    || payload.first() == Some(&split::INSTALL_TAG)
                {
                    return Err(CellExecutionError::JournalCorrupt);
                }
                super::memory::apply_record(payload, header, specs, mem_specs, owner, memory)
            },
        }
    }
}
