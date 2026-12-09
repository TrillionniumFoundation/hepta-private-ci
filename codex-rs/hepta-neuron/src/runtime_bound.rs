//! Explicit bound constructors. Legacy constructors retain their V1 semantics.

use super::*;

use crate::NeuronRuntimeBindingV2;
use crate::journal::bootstrap::PreparedEmptyJournal;
use crate::runtime_binding::RuntimeBindingRecordV2;

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// Start a fresh V2 generation. The empty journal is locked before the
    /// binding record is persisted, and that lock is retained during journal
    /// initialization. Neither an existing V1 journal nor a published witness
    /// is permission to create a new binding for historical state.
    /// Both handles must be fresh, non-cloned handles to distinct private files.
    pub fn bootstrap_bound_v2(
        file: File,
        binding_file: File,
        scope: JournalScope,
        max_records: usize,
        binding: NeuronRuntimeBindingV2,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        if witness.current()?.is_some() {
            return Err(NeuronRuntimeError::BootstrapWitnessPresent);
        }
        let prepared = PreparedEmptyJournal::new(file, binding.native.clone(), scope, max_records)
            .map_err(|error| match error {
                JournalError::Conflict => NeuronRuntimeError::BootstrapRequiresEmptyJournal,
                error => error.into(),
            })?;
        let record = RuntimeBindingRecordV2::bootstrap(binding_file, scope, binding)?;
        let journal = prepared.initialize()?;
        Ok(Self::from_bound_journal(record, journal, witness))
    }

    /// Recover a V2 journal using an existing binding record and independently
    /// authenticated anchor. Replacing the record cannot relabel the journal:
    /// the full tuple changes its native config and therefore its checkpoints.
    pub fn recover_bound_v2(
        file: File,
        binding_file: File,
        scope: JournalScope,
        max_records: usize,
        binding: NeuronRuntimeBindingV2,
        anchor: JournalAnchor,
        mut witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        if witness.current()? != Some(anchor) {
            return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
        }
        let record = RuntimeBindingRecordV2::recover(binding_file, scope, binding)?;
        let journal = SparseJournal::open_anchored(
            file,
            record.binding.native.clone(),
            scope,
            max_records,
            anchor,
        )?;
        let current = journal
            .current()?
            .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        let recovered = JournalAnchor {
            sequence: current.sequence(),
            checkpoint_digest: current.digest(),
        };
        if recovered.sequence < anchor.sequence {
            return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
        }
        if recovered != anchor {
            witness.compare_and_swap(Some(anchor), recovered)?;
        }
        Ok(Self::from_bound_journal(record, journal, witness))
    }

    /// Recover a bound root before composing its successor segments. A witness
    /// beyond the root requires a sealed, complete root. Missing/partial roots
    /// are never initialized or repaired by this path.
    pub fn recover_bound_chain_root_v2(
        file: File,
        binding_file: File,
        scope: JournalScope,
        max_records: usize,
        binding: NeuronRuntimeBindingV2,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        let latest = witness
            .current()?
            .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
        if latest.sequence <= max_records as u64 {
            return Self::recover_bound_v2(
                file,
                binding_file,
                scope,
                max_records,
                binding,
                latest,
                witness,
            );
        }
        let record = RuntimeBindingRecordV2::recover(binding_file, scope, binding)?;
        let journal = SparseJournal::recover_sealed_root(
            file,
            record.binding.native.clone(),
            scope,
            max_records,
        )?;
        Ok(Self::from_bound_journal(record, journal, witness))
    }

    /// Reconcile an interrupted first publication. As with the V1 API, the
    /// owner must independently authenticate a still-pending initialization
    /// intent and its exact first anchor; neither is inferred from these files.
    /// An existing matching V2 record is required even when the witness is empty.
    pub fn recover_bound_bootstrap_anchored_v2(
        file: File,
        binding_file: File,
        scope: JournalScope,
        max_records: usize,
        binding: NeuronRuntimeBindingV2,
        expected_first: JournalAnchor,
        mut witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        if expected_first.sequence != 1 || expected_first.checkpoint_digest.is_zero() {
            return Err(NeuronRuntimeError::Journal(JournalError::InvalidAnchor));
        }
        if witness.current()?.is_some() {
            return Err(NeuronRuntimeError::BootstrapWitnessPresent);
        }
        let record = RuntimeBindingRecordV2::recover(binding_file, scope, binding)?;
        let journal = SparseJournal::open_exact_anchored(
            file,
            record.binding.native.clone(),
            scope,
            max_records,
            expected_first,
        )?;
        witness.compare_and_swap(None, expected_first)?;
        Ok(Self::from_bound_journal(record, journal, witness))
    }

    fn from_bound_journal(
        record: RuntimeBindingRecordV2,
        journal: SparseJournal,
        witness: W,
    ) -> Self {
        Self {
            config: record.binding.config.clone(),
            journal,
            witness,
            pending: None,
            owner_incarnation: std::sync::Arc::new(()),
            inference: Default::default(),
            binding: Some(record),
        }
    }
}
