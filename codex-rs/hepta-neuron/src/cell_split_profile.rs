//! Opt-in CJ05: one fixed, quiescent Sparse split; no artifact or route authority.

use std::collections::BTreeSet;
use std::fs::File;

use super::CellJournalPartitionV1;
use super::CellOwnerJournalV1;
use crate::AnchorWitnessStore;
use crate::CellDecisionReceiptV1;
use crate::CellExecutionError;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;
use crate::CellStateSplitPlanV1;
use crate::JournalAnchor;
use crate::canonical_partition_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[path = "cell_split_install_codec.rs"]
mod codec;
#[path = "cell_split_install.rs"]
pub(super) mod install;

pub(super) const MAGIC: &[u8; 8] = b"HPTACJ05";
pub(super) const INSTALL_TAG: u8 = 6;

/// A host-selected, immutable two-child partition. This data neither selects
/// artifacts nor authenticates proposal/evaluation or permits production cutover.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SparseSplitDescriptorV1 {
    pub parent_scope: CellScopeV1,
    pub child_scopes: [CellScopeV1; 2],
    pub partition: CellStateSplitPlanV1,
    pub proposal_subject_digest: Digest32,
}

impl SparseSplitDescriptorV1 {
    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        let plan = &self.partition;
        plan.validate_shape()
            .map_err(|_| CellExecutionError::InvalidDefinition)?;
        if plan.child_count() != 2
            || self.proposal_subject_digest.is_zero()
            || plan.parent_cell_id != self.parent_scope.cell_id
            || plan
                .temporal_partitions
                .iter()
                .chain(&plan.activation_partitions)
                .any(|indices| indices.len() > 256)
            || plan.temporal_partitions.iter().map(Vec::len).sum::<usize>() > 256
            || plan.temporal_partitions != plan.activation_partitions
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let mut bytes = b"hepta.cell.sparse-split-descriptor.v1".to_vec();
        bytes.extend_from_slice(self.parent_scope.digest().as_array());
        bytes.extend_from_slice(self.proposal_subject_digest.as_array());
        for (index, scope) in self.child_scopes.iter().enumerate() {
            if scope.agent_id != self.parent_scope.agent_id
                || scope.run_id != self.parent_scope.run_id
                || scope.principal_digest != self.parent_scope.principal_digest
                || scope.cell_id != plan.child_cell_ids[index]
                || scope.digest() != plan.child_scopes[index]
            {
                return Err(CellExecutionError::ScopeMismatch);
            }
            bytes.extend_from_slice(scope.digest().as_array());
        }
        bytes.extend_from_slice(&plan.parent_generation.get().to_be_bytes());
        bytes.extend_from_slice(&plan.candidate_generation.get().to_be_bytes());
        bytes.extend_from_slice(
            canonical_partition_digest_v1(
                b"hepta.cell.sparse-split-indices.v1",
                &plan.temporal_partitions,
            )
            .as_array(),
        );
        Ok(Digest32::of_bytes(&bytes))
    }

    pub(in crate::cell_journal) fn indices(
        &self,
        specs: &[CellJournalPartitionV1],
    ) -> Result<[usize; 3], CellExecutionError> {
        self.digest()?;
        let mut result = [0; 3];
        for (index, scope) in std::iter::once(&self.parent_scope)
            .chain(&self.child_scopes)
            .enumerate()
        {
            result[index] = specs
                .iter()
                .position(|p| &p.scope == scope)
                .ok_or(CellExecutionError::ScopeMismatch)?;
        }
        let parent = &specs[result[0]].definition;
        if parent.runtime.generation != self.partition.parent_generation {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        self.partition
            .validate_dimensions(parent.native.width, parent.native.width)
            .map_err(|_| CellExecutionError::InvalidDefinition)?;
        for index in 0..2 {
            let child = &specs[result[index + 1]].definition;
            child.semantic_digest()?;
            parent
                .native
                .validate_partition_child(&child.native, &self.partition.temporal_partitions[index])
                .map_err(|_| CellExecutionError::IncompatibleBundle)?;
            if child.runtime.calibration.valid_from_sequence > 1
                || child.runtime.calibration.expires_after_sequence < 1
            {
                return Err(CellExecutionError::IncompatibleBundle);
            }
        }
        Ok(result)
    }
}

/// Lookup keys only. The producing journal reads the actual parent checkpoint.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SparseSplitRequestV1 {
    pub operation_id: StableId,
    pub descriptor_digest: Digest32,
    pub parent_operation_id: StableId,
    pub parent_semantic_request_digest: Digest32,
}

impl SparseSplitRequestV1 {
    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        if self.descriptor_digest.is_zero()
            || self.parent_semantic_request_digest.is_zero()
            || self.operation_id.as_str().len() > 256
            || self.parent_operation_id.as_str().len() > 256
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut bytes = b"hepta.cell.sparse-split-request.v1".to_vec();
        for id in [&self.operation_id, &self.parent_operation_id] {
            bytes.extend_from_slice(&(id.as_str().len() as u64).to_be_bytes());
            bytes.extend_from_slice(id.as_str().as_bytes());
        }
        bytes.extend_from_slice(self.descriptor_digest.as_array());
        bytes.extend_from_slice(self.parent_semantic_request_digest.as_array());
        Ok(Digest32::of_bytes(&bytes))
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct Material {
    request: SparseSplitRequestV1,
    header: Digest32,
    before: JournalAnchor,
    parent: CellOwnerSnapshotV1,
    parent_receipt: CellDecisionReceiptV1,
    children: [CellOwnerSnapshotV1; 2],
}

/// Opaque prepared work, tied to the full owner snapshot and shared head.
/// It cannot be deserialized or used to authorize a model/route operation.
#[derive(Debug)]
pub struct PreparedSparseSplitV1 {
    material: Material,
    payload: Vec<u8>,
}

/// Historical migration result, not a decision, selection or Final-use grant.
/// Installed children describe genesis, not their possibly advanced live state.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SparseSplitReceiptV1 {
    material: Material,
    installed_anchor: JournalAnchor,
}

impl SparseSplitReceiptV1 {
    pub fn request(&self) -> &SparseSplitRequestV1 {
        &self.material.request
    }
    pub fn journal_header_digest(&self) -> Digest32 {
        self.material.header
    }
    pub fn predecessor_anchor(&self) -> JournalAnchor {
        self.material.before
    }
    pub fn installed_anchor(&self) -> JournalAnchor {
        self.installed_anchor
    }
    pub fn parent_snapshot(&self) -> &CellOwnerSnapshotV1 {
        &self.material.parent
    }
    pub fn parent_receipt(&self) -> &CellDecisionReceiptV1 {
        &self.material.parent_receipt
    }
    pub fn installed_children(&self) -> &[CellOwnerSnapshotV1; 2] {
        &self.material.children
    }
}

#[derive(Clone)]
pub(super) struct State {
    pub(super) descriptor: SparseSplitDescriptorV1,
    receipt: Option<SparseSplitReceiptV1>,
}

impl State {
    pub(super) fn new(descriptor: SparseSplitDescriptorV1) -> Self {
        Self {
            descriptor,
            receipt: None,
        }
    }
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W> {
    /// Explicit Sparse-only lifecycle profile. Reopening needs the original
    /// complete catalog, descriptor, witness and monotonic clock epoch. This
    /// neither upgrades a CJ03/CJ04 file nor installs an Agentd/CNS adapter.
    pub fn open_sparse_split_profile(
        file: File,
        witness: W,
        specs: Vec<CellJournalPartitionV1>,
        descriptor: SparseSplitDescriptorV1,
        max_records: usize,
    ) -> Result<Self, CellExecutionError> {
        super::check_journal_limits(&specs, max_records)?;
        let mut cells = BTreeSet::new();
        for spec in &specs {
            if spec.scope.agent_id != descriptor.parent_scope.agent_id
                || spec.scope.run_id != descriptor.parent_scope.run_id
                || spec.scope.principal_digest != descriptor.parent_scope.principal_digest
                || !cells.insert(spec.scope.cell_id.clone())
            {
                return Err(CellExecutionError::ScopeMismatch);
            }
        }
        descriptor.indices(&specs)?;
        let mut table = b"hepta.cell.journal.sparse-split.v1".to_vec();
        table.extend_from_slice(&super::header(&specs)?);
        table.extend_from_slice(descriptor.digest()?.as_array());
        let mut header = MAGIC.to_vec();
        header.extend_from_slice(Digest32::of_bytes(&table).as_array());
        Self::open_profile(
            file,
            witness,
            specs,
            Vec::new(),
            header,
            max_records,
            Some(descriptor),
            /*current*/ None,
            super::profile::Profile::SPARSE,
        )
    }
}

#[cfg(test)]
#[path = "cell_split_install_tests.rs"]
mod tests;
