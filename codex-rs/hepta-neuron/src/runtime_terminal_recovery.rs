//! Explicit post-journal terminal constructors; no implicit legacy adoption.

use super::*;
use crate::NeuronRuntimeBindingV2;
use crate::journal::bootstrap::PreparedEmptyJournal;
use crate::journal::terminal::TerminalJournalInspection;
use crate::runtime_binding::RuntimeBindingRecordV2;
use crate::terminal_store::NeuronTerminalStore;
use crate::terminal_store::TerminalOpenMode;

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// Enable complete terminal results for one bounded root segment.
    ///
    /// The host supplies fresh, non-cloned handles to distinct private files.
    /// This is not an upgrade of HPTNOR01 or an existing journal. The ordinary
    /// constructors, Shadow runtime and multi-segment owners are unchanged.
    /// A failed bootstrap can leave unacknowledged headers; it is not atomic.
    // Scope, full profile, independent witness and all three owned files form
    // one constructor tuple; independently reusable fragments would mix owners.
    #[allow(clippy::too_many_arguments)]
    pub fn bootstrap_terminal_bound_v3(
        file: File,
        binding_file: File,
        terminal_file: File,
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
        let terminals = NeuronTerminalStore::open(
            terminal_file,
            scope,
            binding.config.generation,
            binding.tuple_digest(),
            max_records,
            TerminalOpenMode::Bootstrap,
        )?;
        let record = RuntimeBindingRecordV2::bootstrap(binding_file, scope, binding)?;
        let journal = prepared.initialize()?;
        Ok(Self {
            config: record.binding.config.clone(),
            owner_incarnation: std::sync::Arc::new(()),
            journal,
            witness,
            pending: None,
            binding: Some(record),
            terminals: Some(terminals),
        })
    }

    /// Recover only complete post-journal terminal results against an actual
    /// independent witness. Every result and journal frame is checked before
    /// synchronization or CAS. A missing result is not permission to reexecute.
    #[allow(clippy::too_many_arguments)]
    pub fn recover_terminal_bound_v3(
        file: File,
        binding_file: File,
        terminal_file: File,
        scope: JournalScope,
        max_records: usize,
        binding: NeuronRuntimeBindingV2,
        anchor: JournalAnchor,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        if witness.current()? != Some(anchor) {
            return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
        }
        recover_terminal_owner(
            file,
            binding_file,
            terminal_file,
            scope,
            max_records,
            binding,
            TerminalRecoveryWitness::Acknowledged(anchor),
            witness,
        )
    }

    /// The host independently authenticates a still-pending first publication
    /// and retains its exact expected anchor, under the existing bootstrap
    /// intent contract. Neither J nor T may supply that authority.
    /// Unlike old prepared-operation replay, both J and T must already be
    /// complete: no frame or measured output is reconstructed from its peer.
    #[allow(clippy::too_many_arguments)]
    pub fn recover_terminal_bound_bootstrap_anchored_v3(
        file: File,
        binding_file: File,
        terminal_file: File,
        scope: JournalScope,
        max_records: usize,
        binding: NeuronRuntimeBindingV2,
        expected_first: JournalAnchor,
        witness: W,
    ) -> Result<Self, NeuronRuntimeError> {
        if expected_first.sequence != 1 || expected_first.checkpoint_digest.is_zero() {
            return Err(NeuronRuntimeError::Journal(JournalError::InvalidAnchor));
        }
        if witness.current()?.is_some() {
            return Err(NeuronRuntimeError::BootstrapWitnessPresent);
        }
        recover_terminal_owner(
            file,
            binding_file,
            terminal_file,
            scope,
            max_records,
            binding,
            TerminalRecoveryWitness::PendingFirst(expected_first),
            witness,
        )
    }
}

#[derive(Clone, Copy)]
enum TerminalRecoveryWitness {
    Acknowledged(JournalAnchor),
    PendingFirst(JournalAnchor),
}

#[allow(clippy::too_many_arguments)]
fn recover_terminal_owner<W: AnchorWitnessStore>(
    file: File,
    binding_file: File,
    terminal_file: File,
    scope: JournalScope,
    max_records: usize,
    binding: NeuronRuntimeBindingV2,
    witness_mode: TerminalRecoveryWitness,
    mut witness: W,
) -> Result<NeuronRuntime<W>, NeuronRuntimeError> {
    let (floor, expected) = match witness_mode {
        TerminalRecoveryWitness::Acknowledged(anchor) => (anchor, Some(anchor)),
        TerminalRecoveryWitness::PendingFirst(anchor) => (anchor, None),
    };
    let inspection =
        TerminalJournalInspection::open(file, binding.native.clone(), scope, max_records, floor)?;
    let mut terminals = NeuronTerminalStore::open(
        terminal_file,
        scope,
        binding.config.generation,
        binding.tuple_digest(),
        max_records,
        TerminalOpenMode::Recover,
    )?;
    let record = RuntimeBindingRecordV2::recover(binding_file, scope, binding)?;
    let current = inspection
        .journal()
        .current_anchor()?
        .ok_or(NeuronRuntimeError::RecoveryWitnessMismatch)?;
    let records = terminals.records()?;
    if records.last().map(|item| item.next) != Some(current) {
        return Err(NeuronRuntimeError::CommittedResultUnavailable { anchor: current });
    }
    if !records.iter().any(|item| item.next == floor) {
        return Err(NeuronRuntimeError::CommittedResultUnavailable { anchor: floor });
    }
    match witness_mode {
        TerminalRecoveryWitness::PendingFirst(anchor) if current != anchor => {
            return Err(NeuronTerminalStoreErrorV1::Conflict.into());
        }
        TerminalRecoveryWitness::Acknowledged(anchor)
            if current != anchor
                && anchor.sequence.checked_add(/*rhs*/ 1) != Some(current.sequence) =>
        {
            return Err(NeuronTerminalStoreErrorV1::Conflict.into());
        }
        _ => {}
    }
    let mut previous: Option<SparseCheckpoint> = None;
    for item in records {
        if item.sparse_tick.scope_digest != scope.scope_digest
            || item.sparse_tick.objective_digest != scope.objective_digest
            || item.expected
                != previous.as_ref().map(|checkpoint| JournalAnchor {
                    sequence: checkpoint.sequence(),
                    checkpoint_digest: checkpoint.digest(),
                })
        {
            return Err(NeuronTerminalStoreErrorV1::Conflict.into());
        }
        let (checkpoint, receipt) =
            crate::sparse_tick(&record.binding.native, &item.sparse_tick, previous.as_ref())
                .map_err(JournalError::Mechanism)?;
        validate_terminal_output(&record.binding.config, item, &checkpoint, &receipt)?;
        inspection.verify_tick(&item.sparse_tick, &receipt)?;
        previous = Some(checkpoint);
    }
    // Complete stored results and the actual journal have now been verified.
    // Synchronization can make prior uncertain complete writes durable, but no
    // old failed operation is retroactively declared successful by readback.
    terminals.finish_recovery()?;
    let journal = inspection.finish()?;
    terminals.ensure_ready()?;
    if witness.current()? != expected {
        return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
    }
    if expected != Some(current) {
        witness
            .compare_and_swap(expected, current)
            .map_err(|error| NeuronRuntimeError::WitnessAfterCommit {
                anchor: current,
                error,
            })?;
    }
    if witness.current()? != Some(current) {
        return Err(NeuronRuntimeError::RecoveryWitnessMismatch);
    }
    Ok(NeuronRuntime {
        config: record.binding.config.clone(),
        owner_incarnation: std::sync::Arc::new(()),
        journal,
        witness,
        pending: None,
        binding: Some(record),
        terminals: Some(terminals),
    })
}
