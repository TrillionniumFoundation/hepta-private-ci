//! Explicit durable V2 owners; legacy constructors keep their existing API.

use super::*;
use crate::NeuronRuntimeBindingV2;
use crate::OperationStoreError;
use crate::journal::bootstrap::PreparedEmptyJournal;
use crate::operation_store::MAX_OPERATION_RECORDS;
use crate::operation_store::NeuronOperationStore;
use crate::operation_store::OperationRecovery;
use crate::runtime_binding::RuntimeBindingRecordV2;

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// Start a fresh bound generation with a separately owned complete-result
    /// file. All handles must be distinct, private, fresh and non-cloned.
    pub fn bootstrap_durable_bound_v2(
        journal_file: File,
        binding_file: File,
        operation_file: File,
        scope: JournalScope,
        max_records: usize,
        binding: NeuronRuntimeBindingV2,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        if witness.current()?.is_some() {
            return Err(NeuronRuntimeError::BootstrapWitnessPresent);
        }
        let prepared =
            PreparedEmptyJournal::new(journal_file, binding.native.clone(), scope, max_records)
                .map_err(|error| match error {
                    JournalError::Conflict => NeuronRuntimeError::BootstrapRequiresEmptyJournal,
                    error => error.into(),
                })?;
        let record = RuntimeBindingRecordV2::bootstrap(binding_file, scope, binding)?;
        let mut operations =
            open_operations(operation_file, scope, &record, OperationRecovery::Bootstrap)?;
        if !operations.is_empty() {
            return Err(OperationStoreError::Conflict.into());
        }
        operations.finish_recovery()?;
        let journal = prepared.initialize()?;
        Ok(Self::from_durable_journal(
            record, journal, operations, witness, /*durable_chain_pending*/ false,
        ))
    }

    /// Recover through the independently acknowledged checkpoint before
    /// finishing any prepared successor. Missing acknowledged journal history
    /// is rejected even when an operation record could reproduce it.
    #[allow(clippy::too_many_arguments)]
    pub fn recover_durable_bound_v2(
        journal_file: File,
        binding_file: File,
        operation_file: File,
        scope: JournalScope,
        max_records: usize,
        binding: NeuronRuntimeBindingV2,
        anchor: JournalAnchor,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        if witness.current()? != Some(anchor) {
            return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
        }
        let record = RuntimeBindingRecordV2::recover(binding_file, scope, binding)?;
        let operations = open_operations(
            operation_file,
            scope,
            &record,
            OperationRecovery::Anchored(anchor),
        )?;
        let journal = SparseJournal::open_anchored(
            journal_file,
            record.binding.native.clone(),
            scope,
            max_records,
            anchor,
        )?;
        let mut runtime = Self::from_durable_journal(
            record, journal, operations, witness, /*durable_chain_pending*/ false,
        );
        runtime.reconcile_durable_frontier()?;
        Ok(runtime)
    }

    /// Resume a still-pending first publication, including a prepared operation
    /// whose first journal frame was never appended. The host must authenticate
    /// that initialization is still pending and independently retain the exact
    /// expected_first for this subject, objective, generation and model tuple.
    /// Never derive it from either local file. A published witness must use
    /// ordinary anchored recovery; this API cannot repair acknowledged rollback.
    /// The existing complete V2 binding and synced root header are required.
    #[allow(clippy::too_many_arguments)]
    pub fn recover_durable_bound_bootstrap_anchored_v2(
        journal_file: File,
        binding_file: File,
        operation_file: File,
        scope: JournalScope,
        max_records: usize,
        binding: NeuronRuntimeBindingV2,
        expected_first: JournalAnchor,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        if expected_first.sequence != 1 || expected_first.checkpoint_digest.is_zero() {
            return Err(JournalError::InvalidAnchor.into());
        }
        if witness.current()?.is_some() {
            return Err(NeuronRuntimeError::BootstrapWitnessPresent);
        }
        let record = RuntimeBindingRecordV2::recover(binding_file, scope, binding)?;
        let operations = open_operations(
            operation_file,
            scope,
            &record,
            OperationRecovery::PendingFirst(expected_first),
        )?;
        let prepared = operations.latest().ok_or(OperationStoreError::Corrupt)?;
        if prepared.expected.is_some() || prepared.next != expected_first {
            return Err(OperationStoreError::Conflict.into());
        }
        let (checkpoint, receipt) = crate::sparse_tick(
            &record.binding.native,
            &prepared.sparse_tick,
            /*previous*/ None,
        )
        .map_err(JournalError::Mechanism)?;
        durable::validate_prepared_output(&record.binding.config, prepared, &checkpoint, &receipt)?;
        // Recheck the independent witness immediately before the first API
        // permitted to repair the unacknowledged journal suffix.
        if witness.current()?.is_some() {
            return Err(NeuronRuntimeError::BootstrapWitnessPresent);
        }
        let journal = SparseJournal::recover_pending_bootstrap(
            journal_file,
            record.binding.native.clone(),
            scope,
            max_records,
            expected_first,
            &prepared.sparse_tick,
        )?;
        let mut runtime = Self::from_durable_journal(
            record, journal, operations, witness, /*durable_chain_pending*/ false,
        );
        runtime.reconcile_durable_frontier()?;
        Ok(runtime)
    }

    /// Recover a complete root before composing later segments. The operation
    /// store must cover the independent latest witness and this exact root.
    /// No replay, model invocation or operation-tail repair is allowed until
    /// recover_next_segment reaches the witnessed portion of the chain.
    pub fn recover_durable_bound_chain_root_v2(
        journal_file: File,
        binding_file: File,
        operation_file: File,
        scope: JournalScope,
        max_records: usize,
        binding: NeuronRuntimeBindingV2,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        let latest = witness
            .current()?
            .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        if latest.sequence <= max_records as u64 {
            return Self::recover_durable_bound_v2(
                journal_file,
                binding_file,
                operation_file,
                scope,
                max_records,
                binding,
                latest,
                witness,
            );
        }
        let record = RuntimeBindingRecordV2::recover(binding_file, scope, binding)?;
        let operations = open_operations(
            operation_file,
            scope,
            &record,
            OperationRecovery::Anchored(latest),
        )?;
        let journal = SparseJournal::recover_sealed_root(
            journal_file,
            record.binding.native.clone(),
            scope,
            max_records,
        )?;
        let root = journal
            .current_anchor()?
            .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        if !operations.contains_anchor(root) {
            return Err(OperationStoreError::Conflict.into());
        }
        Ok(Self::from_durable_journal(
            record, journal, operations, witness, /*durable_chain_pending*/ true,
        ))
    }

    /// Start a fresh durable generation after authenticated deletion processing.
    /// The predecessor is lineage only; no prior checkpoint or result is loaded.
    #[allow(clippy::too_many_arguments)]
    pub fn bootstrap_durable_bound_after_deletion_v2(
        journal_file: File,
        binding_file: File,
        operation_file: File,
        scope: JournalScope,
        max_records: usize,
        binding: NeuronRuntimeBindingV2,
        witness: W,
        predecessor: JournalAnchor,
        plan: &NeuronDeletionRebuildPlanV1,
    ) -> Result<(Self, NeuronDeletionRebuildReceiptV1), NeuronRuntimeError> {
        let receipt = validate_deletion_rebuild(plan)?;
        if receipt.predecessor_checkpoint_digest != predecessor.checkpoint_digest {
            return Err(NeuronRuntimeError::Deletion(
                crate::DeletionRebuildError::PredecessorMismatch,
            ));
        }
        if receipt.successor_generation != binding.config.generation
            || receipt.successor_generation != binding.native.generation
        {
            return Err(NeuronRuntimeError::Deletion(
                crate::DeletionRebuildError::SuccessorMismatch,
            ));
        }
        let runtime = Self::bootstrap_durable_bound_v2(
            journal_file,
            binding_file,
            operation_file,
            scope,
            max_records,
            binding,
            witness,
        )?;
        Ok((runtime, receipt))
    }

    fn from_durable_journal(
        record: RuntimeBindingRecordV2,
        journal: SparseJournal,
        operations: NeuronOperationStore,
        witness: W,
        durable_chain_pending: bool,
    ) -> Self {
        Self {
            config: record.binding.config.clone(),
            journal,
            operations: Some(operations),
            witness,
            pending: None,
            binding: Some(record),
            durable_chain_pending,
        }
    }
}

fn open_operations(
    file: File,
    scope: JournalScope,
    record: &RuntimeBindingRecordV2,
    recovery: OperationRecovery,
) -> Result<NeuronOperationStore, NeuronRuntimeError> {
    let operations = NeuronOperationStore::open(
        file,
        scope,
        record.binding.config.generation,
        record.binding.config.semantic_digest()?,
        MAX_OPERATION_RECORDS,
        recovery,
    )?;
    durable::validate_operation_history(&record.binding, scope, &operations)?;
    Ok(operations)
}
