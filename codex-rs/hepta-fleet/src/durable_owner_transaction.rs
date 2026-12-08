//! The one owner transaction spans the core generation and both permanent indexes.
//!
//! Schema 2 includes the original issue identity in the generation itself. Only
//! its newest operation can lack an index: recovery completes it before another
//! generation or compaction is allowed. Thus recovery never depends on a pruned
//! generation or on an allocation that has since been renewed or retired.

use super::*;

impl DurableFleetOwner {
    pub(super) fn lock_and_recover(&mut self) -> Result<core::OwnerLock, DurableFleetError> {
        let guard = self.inner.lock_and_reload()?;
        self.recover_latest(&guard)?;
        Ok(guard)
    }

    pub(super) fn try_lock_and_recover(&mut self) -> Result<core::OwnerLock, DurableFleetError> {
        let guard = self.inner.try_lock_and_reload()?;
        self.recover_latest(&guard)?;
        Ok(guard)
    }

    pub(super) fn recover_latest(
        &mut self,
        guard: &core::OwnerLock,
    ) -> Result<(), DurableFleetError> {
        self.operation_index.check()?;
        self.allocation_index.check()?;
        // A visible link alone is not a durable acknowledgement. This also
        // completes a previous process's failed directory sync before replay.
        self.inner.sync_current_state(guard)?;
        if self.inner.state().generation == 0 {
            return self.inner.seal_indexed_generation(guard, None);
        }
        let operation = self
            .inner
            .state()
            .fleet_operation_receipts
            .back()
            .ok_or(DurableFleetError::CorruptState)?
            .clone();
        if operation.committed_generation != self.inner.state().generation {
            return Err(DurableFleetError::CorruptState);
        }
        let entry = operation_index_entry(operation, self.inner.state().content_sha256.clone())?;
        if entry.operation_kind == FleetOperationKindV1::Issue {
            self.ensure_allocation_identity(&entry)?;
            #[cfg(all(test, unix))]
            super::process_tests::pause_at_cut("allocation_index")?;
        }
        #[cfg(test)]
        super::recovery_tests::fail_after_allocation_index(&entry.operation_id)?;
        self.persist_operation_index(&entry)?;
        self.inner
            .seal_indexed_generation(guard, Some(&entry.content_sha256))?;
        self.inner.compact_indexed_generations(guard);
        Ok(())
    }

    pub(super) fn finish_operation(
        &mut self,
        guard: &core::OwnerLock,
        operation_id: &str,
    ) -> Result<OperationIndexEntryV1, DurableFleetError> {
        let generation = self.inner.state().generation;
        let result = self.recover_latest(guard).and_then(|()| {
            self.read_operation_index(operation_id)?
                .ok_or(DurableFleetError::CorruptState)
        });
        result.map_err(|error| DurableFleetError::IndeterminateCommit {
            operation_id: operation_id.to_string(),
            generation,
            detail: error.to_string(),
        })
    }

    pub(super) fn lookup_operation(
        &self,
        operation_id: &str,
        expected_kind: FleetOperationKindV1,
        expected_digest: Option<&str>,
    ) -> Result<Option<OperationIndexEntryV1>, DurableFleetError> {
        validate_identity(operation_id)?;
        let Some(entry) = self.read_operation_index(operation_id)? else {
            // Latest recovery has already run under this same lock. An older
            // retained receipt without its permanent index violates schema 2.
            if self
                .inner
                .state()
                .fleet_operation_receipts
                .iter()
                .any(|operation| operation.operation_id == operation_id)
            {
                return Err(DurableFleetError::CorruptState);
            }
            return Ok(None);
        };
        if entry.operation_kind != expected_kind
            || expected_digest.is_some_and(|digest| entry.operation_digest != digest)
        {
            return Err(DurableFleetError::OperationConflict(
                operation_id.to_string(),
            ));
        }
        Ok(Some(entry))
    }
}
