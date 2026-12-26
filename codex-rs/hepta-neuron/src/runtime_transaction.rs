//! Shared journal/witness publication for private, owner-bound preparations.
//!
//! Callers validate their private preparation token and complete every fallible
//! output calculation before entering publication. These helpers are internal;
//! they do not accept a model callback or grant model-use authority.

use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use super::PendingWitness;
use crate::JournalAnchor;
use crate::JournalError;
use crate::NeuronShadowOutputV1;
use crate::SparseCheckpoint;
use crate::SparseJournal;
use crate::SparseTick;
use crate::runtime_types::*;

/// The shared journal frontier checks, before either runtime invokes a model.
pub(super) fn verify_tick_frontier<W: AnchorWitnessStore>(
    journal: &SparseJournal,
    witness: &W,
    head_digest: Digest32,
    generation: Generation,
    input: &NeuronTickInputV1,
) -> Result<Option<JournalAnchor>, NeuronRuntimeError> {
    let current = journal.current()?;
    let expected_checkpoint = current.map_or(Digest32::ZERO, SparseCheckpoint::digest);
    if input.checkpoint_digest != expected_checkpoint {
        return Err(NeuronRuntimeError::CheckpointMismatch);
    }
    journal.verify_owner_context(
        subject_scope_digest(&input.subject_id)?,
        input.objective_digest,
    )?;
    if let Some(checkpoint) = current {
        if checkpoint.sequence().checked_add(/*rhs*/ 1) != Some(input.logical_sequence) {
            return Err(NeuronRuntimeError::Journal(JournalError::Mechanism(
                crate::SparseError::Sequence,
            )));
        }
        if input.monotonic_time_micros <= checkpoint.monotonic_micros() {
            return Err(NeuronRuntimeError::Journal(JournalError::Mechanism(
                crate::SparseError::Clock,
            )));
        }
        if checkpoint.body_digest() != body_digest_for_profile(head_digest, generation, input) {
            return Err(NeuronRuntimeError::Journal(JournalError::Mechanism(
                crate::SparseError::ScopeDrift,
            )));
        }
    } else if input.logical_sequence != 1 {
        return Err(NeuronRuntimeError::Journal(JournalError::Mechanism(
            crate::SparseError::Sequence,
        )));
    }
    if journal.remaining_capacity()? == 0 {
        return Err(NeuronRuntimeError::Journal(JournalError::Capacity));
    }
    let expected_anchor = current.map(|checkpoint| JournalAnchor {
        sequence: checkpoint.sequence(),
        checkpoint_digest: checkpoint.digest(),
    });
    if witness.current()? != expected_anchor {
        return Err(NeuronRuntimeError::Witness(WitnessStoreError::Conflict));
    }
    witness.check_append_capacity()?;
    Ok(expected_anchor)
}

/// Non-fallible accounting on an output already built from a private preview.
/// Only the two runtime output types implement this internal interface.
pub(super) trait PreparedOutput {
    fn add_publication_micros(&mut self, elapsed: u64, p99_latency_micros: u64);
}

impl PreparedOutput for NeuronRuntimeOutputV1 {
    fn add_publication_micros(&mut self, elapsed: u64, p99_latency_micros: u64) {
        self.tick.resource_receipt.execution_micros = self
            .tick
            .resource_receipt
            .execution_micros
            .saturating_add(elapsed);
        if self.tick.resource_receipt.execution_micros > p99_latency_micros {
            self.tick.abstain = true;
            self.signal.abstain = true;
        }
    }
}

impl PreparedOutput for NeuronShadowOutputV1 {
    fn add_publication_micros(&mut self, elapsed: u64, _p99_latency_micros: u64) {
        self.resource_receipt.execution_micros = self
            .resource_receipt
            .execution_micros
            .saturating_add(elapsed);
        self.abstain = true;
        self.authority = AuthorityPosture::DENY_ALL;
    }
}

/// Inputs moved out of a private preparation after its owner and frontier
/// checks. This object is not exposed to callers or deserialized from storage.
pub(super) struct PreparedPublication<O> {
    pub(super) input: NeuronTickInputV1,
    pub(super) input_digest: Digest32,
    pub(super) tick: SparseTick,
    pub(super) expected_anchor: Option<JournalAnchor>,
    pub(super) output: O,
    pub(super) started: Instant,
    pub(super) p99_latency_micros: u64,
}

pub(super) fn publish_prepared<W: AnchorWitnessStore, O: PreparedOutput>(
    journal: &mut SparseJournal,
    witness: &mut W,
    pending: &mut Option<PendingWitness<O>>,
    prepared: PreparedPublication<O>,
) -> Result<O, NeuronRuntimeError> {
    let receipt = journal.commit(prepared.input.checkpoint_digest, &prepared.tick)?;
    // The private token and exact frontier bind the deterministic preview
    // to this recomputation. No caller-controlled checkpoint is imported.
    let mut output = prepared.output;
    // Include model, kernel and journal work up to witness CAS, retaining the
    // caller's start instant. Exclude CAS/reconciliation and the Ready wait.
    let elapsed = u64::try_from(prepared.started.elapsed().as_micros()).unwrap_or(u64::MAX);
    output.add_publication_micros(elapsed, prepared.p99_latency_micros);
    let next_anchor = JournalAnchor {
        sequence: prepared.input.logical_sequence,
        checkpoint_digest: receipt.checkpoint_after,
    };
    if let Err(error) = witness.compare_and_swap(prepared.expected_anchor, next_anchor) {
        *pending = Some(PendingWitness {
            input_digest: prepared.input_digest,
            expected: prepared.expected_anchor,
            next: next_anchor,
            output,
        });
        return Err(NeuronRuntimeError::WitnessAfterCommit {
            anchor: next_anchor,
            error,
        });
    }
    Ok(output)
}

/// Reconcile the exact retained publication without another model execution
/// or journal append. Errors leave the owner's pending output untouched.
pub(super) fn reconcile_pending<W: AnchorWitnessStore, O>(
    journal: &SparseJournal,
    witness: &mut W,
    pending_slot: &mut Option<PendingWitness<O>>,
    pending: PendingWitness<O>,
    input_digest: Digest32,
    expected_anchor: JournalAnchor,
) -> Result<O, NeuronRuntimeError> {
    if input_digest != pending.input_digest || pending.next != expected_anchor {
        return Err(NeuronRuntimeError::PendingReconciliation);
    }
    let current_anchor = journal.current()?.map(|checkpoint| JournalAnchor {
        sequence: checkpoint.sequence(),
        checkpoint_digest: checkpoint.digest(),
    });
    if current_anchor != Some(expected_anchor) {
        return Err(NeuronRuntimeError::CheckpointMismatch);
    }
    match witness.compare_and_swap(pending.expected, pending.next) {
        Ok(()) => {
            *pending_slot = None;
            Ok(pending.output)
        }
        Err(error) => Err(NeuronRuntimeError::WitnessAfterCommit {
            anchor: pending.next,
            error,
        }),
    }
}
