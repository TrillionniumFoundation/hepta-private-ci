//! Private state reconstructed by the original journal, never a caller's E.
//! This arithmetic lineage is not a worker, clock-domain or adoption capability.

use super::CellPartitionOwnerV1;
use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellGaussianDispositionV1;
use crate::CellGaussianReceiptV1;
use crate::CellGaussianTransitionV1;
use crate::CellKernelV1;
use crate::CellScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum GaussianOriginV1 {
    Returned {
        operation: StableId,
        semantic: Digest32,
        predecessor: Digest32,
    },
    // A distinct origin; it must never be inserted into gaussian_receipts.
    Migrated {
        operation: StableId,
        proposal: Digest32,
        genesis: Digest32,
        predecessor: Digest32,
    },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct RetainedGaussianLineageV1 {
    root_checkpoint: Digest32,
    checkpoint: Digest32,
    cursor: u64,
    edits: u64,
    origin: GaussianOriginV1,
}

impl RetainedGaussianLineageV1 {
    pub(crate) fn origin(&self) -> &GaussianOriginV1 {
        &self.origin
    }

    pub(crate) fn edits(&self) -> u64 {
        self.edits
    }

    pub(crate) fn root_checkpoint(&self) -> Digest32 {
        self.root_checkpoint
    }

    pub(crate) fn check_checkpoint<C: CellCheckpointV1>(
        &self,
        checkpoint: &C,
    ) -> Result<(), CellExecutionError> {
        if checkpoint.digest() != self.checkpoint
            || checkpoint.sequence().checked_sub(1) != Some(self.cursor)
        {
            return Err(CellExecutionError::JournalCorrupt);
        }
        check_prefix(self.cursor, self.edits)
    }

    pub(crate) fn check_migration_checkpoint<C: CellCheckpointV1>(
        &self,
        checkpoint: &C,
    ) -> Result<(), CellExecutionError> {
        self.check_checkpoint(checkpoint)?;
        match &self.origin {
            GaussianOriginV1::Migrated { .. } => Ok(()),
            GaussianOriginV1::Returned { .. } => Err(CellExecutionError::JournalCorrupt),
        }
    }

    pub(crate) fn checked_next_edits(&self) -> Result<u64, CellExecutionError> {
        let edits = self
            .edits
            .checked_add(1)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        check_prefix(self.cursor, edits)?;
        Ok(edits)
    }

    /// Complete private replay identity, including the actual origin. The
    /// receiver compares this to its original owner; it never decodes an E.
    pub(crate) fn binding_bytes(&self) -> Result<Vec<u8>, CellExecutionError> {
        use crate::cell_journal_codec::put_digest;
        use crate::cell_journal_codec::put_id;
        use crate::cell_journal_codec::put_u64;
        let operation = match &self.origin {
            GaussianOriginV1::Returned { operation, .. }
            | GaussianOriginV1::Migrated { operation, .. } => operation,
        };
        if operation.as_str().len() > 1024 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        check_prefix(self.cursor, self.edits)?;
        let mut bytes = b"HPTAGL01".to_vec();
        put_digest(&mut bytes, self.root_checkpoint);
        put_digest(&mut bytes, self.checkpoint);
        put_u64(&mut bytes, self.cursor);
        put_u64(&mut bytes, self.edits);
        match &self.origin {
            GaussianOriginV1::Returned {
                operation,
                semantic,
                predecessor,
            } => {
                bytes.push(0);
                put_id(&mut bytes, operation);
                put_digest(&mut bytes, *semantic);
                put_digest(&mut bytes, *predecessor);
            }
            GaussianOriginV1::Migrated {
                operation,
                proposal,
                genesis,
                predecessor,
            } => {
                bytes.push(1);
                put_id(&mut bytes, operation);
                put_digest(&mut bytes, *proposal);
                put_digest(&mut bytes, *genesis);
                put_digest(&mut bytes, *predecessor);
            }
        }
        Ok(bytes)
    }

    /// Only the private validated single-target genesis may consume this
    /// derived value. Arithmetic success does not authorize that installation.
    /// There is intentionally no public constructor or caller-supplied E.
    pub(crate) fn after_migration(
        &self,
        target_checkpoint: Digest32,
        operation: StableId,
        proposal: Digest32,
        genesis: Digest32,
    ) -> Result<Self, CellExecutionError> {
        let edits = self.checked_next_edits()?;
        if [self.root_checkpoint, target_checkpoint, proposal, genesis]
            .into_iter()
            .any(codex_hepta_types::Digest32::is_zero)
            || target_checkpoint == self.checkpoint
            || operation.as_str().len() > 1024
        {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(Self {
            root_checkpoint: self.root_checkpoint,
            checkpoint: target_checkpoint,
            cursor: self.cursor,
            edits,
            origin: GaussianOriginV1::Migrated {
                operation,
                proposal,
                genesis,
                predecessor: self.checkpoint,
            },
        })
    }
}

/// This is a representational error bound, not permission for repeated native
/// edits. Every original prefix was already checked before this next event.
fn check_prefix(cursor: u64, edits: u64) -> Result<(), CellExecutionError> {
    if cursor > 64
        || edits
            .checked_mul(5)
            .is_none_or(|cost| cost > 12 + 3 * cursor)
    {
        return Err(CellExecutionError::StateTransitionRejected);
    }
    Ok(())
}

/// Called both before durable append and before in-memory publication. All
/// errors occur before checkpoint, revision, receipt or lineage mutation.
pub(super) fn checked_return<C: CellCheckpointV1>(
    previous: Option<&RetainedGaussianLineageV1>,
    before: Option<&C>,
    transition: CellGaussianTransitionV1,
    receipt: &CellGaussianReceiptV1,
    checkpoint: Option<&C>,
) -> Result<Option<RetainedGaussianLineageV1>, CellExecutionError> {
    match (previous, before) {
        (Some(lineage), Some(before)) => lineage.check_checkpoint(before)?,
        (None, None) => {}
        (Some(_), None) | (None, Some(_)) => return Err(CellExecutionError::JournalCorrupt),
    }
    let Some(checkpoint) = checkpoint else {
        if receipt.disposition == CellGaussianDispositionV1::Committed {
            return Err(CellExecutionError::CommitConflict);
        }
        return Ok(previous.cloned());
    };
    if receipt.disposition != CellGaussianDispositionV1::Committed
        || receipt.checkpoint_after != checkpoint.digest()
        || receipt.checkpoint_before != before.map_or(Digest32::ZERO, CellCheckpointV1::digest)
        || receipt.semantic_digest.is_zero()
    {
        return Err(CellExecutionError::CommitConflict);
    }
    let cursor = checkpoint
        .sequence()
        .checked_sub(1)
        .ok_or(CellExecutionError::StateTransitionRejected)?;
    let (root_checkpoint, edits) = match (transition, previous) {
        (CellGaussianTransitionV1::Seed, None) if cursor == 0 => (checkpoint.digest(), 0),
        (CellGaussianTransitionV1::Observe(_), Some(previous))
            if previous.cursor.checked_add(1) == Some(cursor) =>
        {
            (previous.root_checkpoint, previous.edits)
        }
        (CellGaussianTransitionV1::Seed, None | Some(_))
        | (CellGaussianTransitionV1::Observe(_), None | Some(_)) => {
            return Err(CellExecutionError::StateTransitionRejected);
        }
    };
    check_prefix(cursor, edits)?;
    Ok(Some(RetainedGaussianLineageV1 {
        root_checkpoint,
        checkpoint: checkpoint.digest(),
        cursor,
        edits,
        origin: GaussianOriginV1::Returned {
            operation: receipt.operation_id.clone(),
            semantic: receipt.semantic_digest,
            predecessor: receipt.checkpoint_before,
        },
    }))
}

impl<K: CellKernelV1> CellPartitionOwnerV1<K> {
    /// Internal complete lineage view. The journal still checks its whole
    /// replay and final witness; this borrowed value grants no current permit.
    pub(crate) fn gaussian_lineage(
        &self,
        scope: &CellScopeV1,
    ) -> Result<Option<&RetainedGaussianLineageV1>, CellExecutionError> {
        let partition = self
            .partitions
            .iter()
            .find(|partition| &partition.snapshot.scope == scope)
            .ok_or(CellExecutionError::ScopeMismatch)?;
        if !partition.external_gaussian {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        match (&partition.gaussian_lineage, &partition.snapshot.checkpoint) {
            (Some(lineage), Some(checkpoint)) => lineage.check_checkpoint(checkpoint)?,
            (None, None) => {}
            (Some(_), None) | (None, Some(_)) => return Err(CellExecutionError::JournalCorrupt),
        }
        Ok(partition.gaussian_lineage.as_ref())
    }
}

#[cfg(test)]
#[path = "cell_gaussian_lineage_tests.rs"]
mod tests;
