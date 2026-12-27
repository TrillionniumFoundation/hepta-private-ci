//! Private lifecycle state for one explicitly selected CJ05 split.

use super::CellPartitionOwnerV1;
use crate::CellExecutionError;
use crate::CellOwnerSnapshotV1;
use crate::CellScopeV1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Lifecycle {
    Active,
    Dormant,
    Retired,
}

impl Lifecycle {
    pub(super) fn require_active(self) -> Result<(), CellExecutionError> {
        match self {
            Self::Active => Ok(()),
            Self::Dormant => Err(CellExecutionError::PartitionDormant),
            Self::Retired => Err(CellExecutionError::PartitionRetired),
        }
    }
}

pub(crate) struct SplitOwnerDelta {
    parent: usize,
    children: [usize; 2],
    parent_revision: u64,
    successor_epoch: u64,
    snapshots: [CellOwnerSnapshotV1; 2],
}

impl CellPartitionOwnerV1 {
    pub(crate) fn initialize_dormant(
        &mut self,
        children: &[CellScopeV1; 2],
    ) -> Result<(), CellExecutionError> {
        let indices = children
            .iter()
            .map(|scope| {
                self.partitions
                    .iter()
                    .position(|p| &p.snapshot.scope == scope)
                    .ok_or(CellExecutionError::ScopeMismatch)
            })
            .collect::<Result<Vec<_>, _>>()?;
        for &index in &indices {
            let p = &self.partitions[index];
            if p.snapshot.revision != 0
                || p.snapshot.checkpoint.is_some()
                || p.pending.is_some()
                || !p.receipts.is_empty()
                || p.lifecycle != Lifecycle::Active
            {
                return Err(CellExecutionError::CommitConflict);
            }
        }
        if indices[0] == indices[1] {
            return Err(CellExecutionError::ScopeMismatch);
        }
        for index in indices {
            self.partitions[index].lifecycle = Lifecycle::Dormant;
        }
        Ok(())
    }

    pub(crate) fn check_split_install(
        &self,
        parent: &CellOwnerSnapshotV1,
        snapshots: [CellOwnerSnapshotV1; 2],
    ) -> Result<SplitOwnerDelta, CellExecutionError> {
        let index = self
            .partitions
            .iter()
            .position(|p| p.snapshot.scope == parent.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        let p = &self.partitions[index];
        p.lifecycle.require_active()?;
        if p.pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        if &p.snapshot != parent || parent.checkpoint.is_none() {
            return Err(CellExecutionError::CommitConflict);
        }
        let successor_epoch = parent
            .writer_epoch
            .checked_add(1)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        let parent_revision = parent
            .revision
            .checked_add(1)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        let mut children = [0; 2];
        for (position, child) in snapshots.iter().enumerate() {
            let child_index = self
                .partitions
                .iter()
                .position(|p| p.snapshot.scope == child.scope)
                .ok_or(CellExecutionError::ScopeMismatch)?;
            let old = &self.partitions[child_index];
            if old.lifecycle != Lifecycle::Dormant
                || old.pending.is_some()
                || !old.receipts.is_empty()
                || old.snapshot.revision != 0
                || old.snapshot.checkpoint.is_some()
                || child.definition_digest != old.snapshot.definition_digest
                || child.source_frontier != parent.source_frontier
                || child.writer_epoch != successor_epoch
                || child.writer_epoch <= old.snapshot.writer_epoch
                || child.revision != 1
                || child.checkpoint.is_none()
                || child_index == index
            {
                return Err(CellExecutionError::CommitConflict);
            }
            children[position] = child_index;
        }
        if children[0] == children[1] {
            return Err(CellExecutionError::ScopeMismatch);
        }
        Ok(SplitOwnerDelta {
            parent: index,
            children,
            parent_revision,
            successor_epoch,
            snapshots,
        })
    }

    /// All validation and allocation precedes durable publication. The owner is
    /// exclusively borrowed and its partition table cannot change during apply.
    pub(crate) fn apply_split_install(&mut self, delta: SplitOwnerDelta) {
        let parent = &mut self.partitions[delta.parent];
        parent.snapshot.revision = delta.parent_revision;
        parent.snapshot.writer_epoch = delta.successor_epoch;
        parent.lifecycle = Lifecycle::Retired;
        for (index, snapshot) in delta.children.into_iter().zip(delta.snapshots) {
            self.partitions[index].snapshot = snapshot;
            self.partitions[index].lifecycle = Lifecycle::Active;
        }
    }
}
