//! Read-only canonical handoff from the existing local MemoryCell runtime.
//!
//! The host supplies the already-selected model and its V2-bound runtime. This
//! wrapper neither selects artifacts nor authenticates their activation. The
//! original model, journal, independent witness and resource checks still own
//! execution. Canonical workers receive only a weak read capability; they cannot
//! run the model, append a tick, reopen a journal or extend the owner's lifetime.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::TryLockError;
use std::sync::Weak;

use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::MemoryCellModelPortV1;
use codex_hepta_neuron::NeuronProtocolError;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::NeuronRuntimeOutputV1;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// An explicitly selected local model plus its original exclusive runtime.
/// No constructor accepts a caller-supplied numerical receipt or drive vector.
pub struct AgentdMemoryNeuronOwnerV1<W: AnchorWitnessStore> {
    state: Arc<Mutex<MemoryNeuronState<W>>>,
}

struct MemoryNeuronState<W: AnchorWitnessStore> {
    runtime: NeuronRuntime<W>,
    model: MemoryCellModelPortV1,
    completed: Option<Arc<CompletedMemoryTick>>,
    pending: Option<PendingMemoryTick>,
}

#[derive(Clone, Eq, PartialEq)]
struct PendingMemoryTick {
    run_id: StableId,
    snapshot_digest: Digest32,
    input_digest: Digest32,
}

struct CompletedMemoryTick {
    run_id: StableId,
    snapshot_digest: Digest32,
    input: NeuronTickInputV1,
    output: NeuronRuntimeOutputV1,
}

#[derive(Debug)]
pub enum AgentdMemoryNeuronErrorV1 {
    MissingBoundRuntime,
    RunBinding,
    MissingObservation,
    OwnerUnavailable,
    Busy,
    Poisoned,
    Deadline,
    Clock,
    ObservationAdvanced,
    Runtime(NeuronRuntimeError),
    Checkpoint(NeuronProtocolError),
}

impl std::fmt::Display for AgentdMemoryNeuronErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for AgentdMemoryNeuronErrorV1 {}

impl<W: AnchorWitnessStore> AgentdMemoryNeuronOwnerV1<W> {
    /// Keep the host's actual model and persisted V2 binding together. A legacy
    /// journal cannot be relabelled. Model/config compatibility remains checked
    /// by the original runtime at every actual tick, before its journal commit.
    pub fn new(
        runtime: NeuronRuntime<W>,
        model: MemoryCellModelPortV1,
    ) -> Result<Self, AgentdMemoryNeuronErrorV1> {
        if runtime.runtime_binding_v2().is_none() {
            return Err(AgentdMemoryNeuronErrorV1::MissingBoundRuntime);
        }
        runtime
            .witnessed_current_anchor()
            .map_err(AgentdMemoryNeuronErrorV1::Runtime)?;
        Ok(Self {
            state: Arc::new(Mutex::new(MemoryNeuronState {
                runtime,
                model,
                completed: None,
                pending: None,
            })),
        })
    }

    /// Execute outside the canonical computation worker. The host still owns
    /// selection, authorization and the real NDU/feature inputs. This call binds
    /// a successful original tick to one admitted canonical request; it does
    /// not grant the request authority or synthesize any of its owner inputs.
    pub fn tick_for_canonical(
        &mut self,
        request: &CanonicalIntelligenceRunRequestV1,
        input: NeuronTickInputV1,
    ) -> Result<NeuronRuntimeOutputV1, AgentdMemoryNeuronErrorV1> {
        let mut state = self.state.try_lock().map_err(lock_error)?;
        // A new attempt, including a rejected one, cannot leave an older result
        // selectable. The original runtime retains uncertain-commit recovery.
        state.completed = None;
        if input.objective_digest != request.snapshot.objective_digest()
            || input.body_generation != Some(request.snapshot.body_generation().get())
        {
            return Err(AgentdMemoryNeuronErrorV1::RunBinding);
        }
        let input_digest = input
            .semantic_digest()
            .map_err(AgentdMemoryNeuronErrorV1::Runtime)?;
        let attempt = PendingMemoryTick {
            run_id: request.run_id.clone(),
            snapshot_digest: request.snapshot.digest(),
            input_digest,
        };
        if state
            .pending
            .as_ref()
            .is_some_and(|pending| pending != &attempt)
        {
            return Err(AgentdMemoryNeuronErrorV1::RunBinding);
        }
        let MemoryNeuronState { runtime, model, .. } = &mut *state;
        let output = match runtime.tick_reference_memory(model, input.clone()) {
            Ok(output) => output,
            Err(error) => {
                if matches!(error, NeuronRuntimeError::WitnessAfterCommit { .. }) {
                    state.pending = Some(attempt);
                }
                return Err(AgentdMemoryNeuronErrorV1::Runtime(error));
            }
        };
        state.pending = None;
        state.completed = Some(Arc::new(CompletedMemoryTick {
            run_id: request.run_id.clone(),
            snapshot_digest: request.snapshot.digest(),
            input,
            output: output.clone(),
        }));
        Ok(output)
    }

    /// Read the actual runtime frontier without returning a mutable runtime.
    pub fn current_anchor(&self) -> Result<Option<JournalAnchor>, AgentdMemoryNeuronErrorV1> {
        self.state
            .try_lock()
            .map_err(lock_error)?
            .runtime
            .current_anchor()
            .map_err(AgentdMemoryNeuronErrorV1::Runtime)
    }

    /// Rollover keeps the original runtime protocol; an old read observation is
    /// invalidated even when rollover fails.
    pub fn rollover(
        &mut self,
        file: std::fs::File,
        max_records: usize,
    ) -> Result<(), AgentdMemoryNeuronErrorV1> {
        let mut state = self.state.try_lock().map_err(lock_error)?;
        state.completed = None;
        state
            .runtime
            .rollover(file, max_records)
            .map_err(AgentdMemoryNeuronErrorV1::Runtime)
    }

    pub fn recover_next_segment(
        &mut self,
        file: std::fs::File,
        max_records: usize,
    ) -> Result<(), AgentdMemoryNeuronErrorV1> {
        let mut state = self.state.try_lock().map_err(lock_error)?;
        state.completed = None;
        state
            .runtime
            .recover_next_segment(file, max_records)
            .map_err(AgentdMemoryNeuronErrorV1::Runtime)
    }
}

impl<W: AnchorWitnessStore + Send + 'static> AgentdMemoryNeuronOwnerV1<W> {
    /// A non-authorizing, process-local read capability. Dropping this owner
    /// invalidates all copies; reconstructing even the same files is a new owner.
    pub fn canonical_source(&self) -> AgentdCurrentMemoryNeuronV1 {
        let erased: Arc<dyn CurrentMemoryRead> = self.state.clone();
        AgentdCurrentMemoryNeuronV1 {
            owner: Arc::downgrade(&erased),
        }
    }
}

/// Only a live model owner can construct this handle. It carries no model-use,
/// effect, selection or artifact-currentness authority and has no wire decoder.
#[derive(Clone)]
pub struct AgentdCurrentMemoryNeuronV1 {
    owner: Weak<dyn CurrentMemoryRead>,
}

#[derive(Clone)]
struct ReadBinding {
    run_id: StableId,
    snapshot_digest: Digest32,
    objective_digest: Digest32,
    ndu_digest: Digest32,
    body_generation: u64,
    deadline_ms: u64,
}

/// Erases only the independent witness type. Implementations are private and
/// must read the original runtime/witness without invoking or mutating a model.
trait CurrentMemoryRead: Send + Sync {
    fn read(
        &self,
        binding: &ReadBinding,
    ) -> Result<Arc<CompletedMemoryTick>, AgentdMemoryNeuronErrorV1>;
}

impl<W: AnchorWitnessStore + Send> CurrentMemoryRead for Mutex<MemoryNeuronState<W>> {
    fn read(
        &self,
        binding: &ReadBinding,
    ) -> Result<Arc<CompletedMemoryTick>, AgentdMemoryNeuronErrorV1> {
        let state = self.try_lock().map_err(lock_error)?;
        let completed = state
            .completed
            .as_ref()
            .ok_or(AgentdMemoryNeuronErrorV1::MissingObservation)?;
        if completed.run_id != binding.run_id
            || completed.snapshot_digest != binding.snapshot_digest
            || completed.input.objective_digest != binding.objective_digest
            || completed.input.ndu_snapshot_digest != binding.ndu_digest
            || completed.input.body_generation != Some(binding.body_generation)
            || completed.output.signal.authority.grants_any()
        {
            return Err(AgentdMemoryNeuronErrorV1::RunBinding);
        }
        // The deadline belongs to this bounded canonical preparation, not to a
        // manufactured model grant. This original method checks the persisted
        // tuple, current checkpoint, pending state and independent witness.
        state
            .runtime
            .canonical_checkpoint(&completed.output.tick, binding.deadline_ms)
            .map_err(AgentdMemoryNeuronErrorV1::Checkpoint)?;
        Ok(Arc::clone(completed))
    }
}

pub(super) struct MemoryNeuronObservation {
    source: AgentdCurrentMemoryNeuronV1,
    binding: ReadBinding,
    completed: Arc<CompletedMemoryTick>,
}

impl AgentdCurrentMemoryNeuronV1 {
    pub(super) fn observe(
        &self,
        input: &CanonicalPortInputV1,
        body_generation: u64,
        deadline_ms: u64,
    ) -> Result<MemoryNeuronObservation, AgentdMemoryNeuronErrorV1> {
        if input.stage != CanonicalStageV1::NeuralSignalCollected {
            return Err(AgentdMemoryNeuronErrorV1::RunBinding);
        }
        check_deadline(deadline_ms)?;
        let binding = ReadBinding {
            run_id: input.run_id.clone(),
            snapshot_digest: input.snapshot_digest,
            objective_digest: input.objective_digest,
            ndu_digest: input.predecessor_digest,
            body_generation,
            deadline_ms,
        };
        let completed = self
            .owner
            .upgrade()
            .ok_or(AgentdMemoryNeuronErrorV1::OwnerUnavailable)?
            .read(&binding)?;
        check_deadline(deadline_ms)?;
        Ok(MemoryNeuronObservation {
            source: self.clone(),
            binding,
            completed,
        })
    }
}

impl MemoryNeuronObservation {
    pub(super) fn output(&self) -> &NeuronRuntimeOutputV1 {
        &self.completed.output
    }

    pub(super) fn revalidate(&self) -> Result<(), AgentdMemoryNeuronErrorV1> {
        check_deadline(self.binding.deadline_ms)?;
        let current = self
            .source
            .owner
            .upgrade()
            .ok_or(AgentdMemoryNeuronErrorV1::OwnerUnavailable)?
            .read(&self.binding)?;
        check_deadline(self.binding.deadline_ms)?;
        if !Arc::ptr_eq(&current, &self.completed) {
            return Err(AgentdMemoryNeuronErrorV1::ObservationAdvanced);
        }
        Ok(())
    }
}

fn lock_error<T>(error: TryLockError<T>) -> AgentdMemoryNeuronErrorV1 {
    match error {
        TryLockError::WouldBlock => AgentdMemoryNeuronErrorV1::Busy,
        TryLockError::Poisoned(_) => AgentdMemoryNeuronErrorV1::Poisoned,
    }
}

fn check_deadline(deadline_ms: u64) -> Result<(), AgentdMemoryNeuronErrorV1> {
    let now_ms = super::wall_clock_ms().map_err(|_| AgentdMemoryNeuronErrorV1::Clock)?;
    if now_ms >= deadline_ms {
        return Err(AgentdMemoryNeuronErrorV1::Deadline);
    }
    Ok(())
}
