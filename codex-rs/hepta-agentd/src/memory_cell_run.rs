//! Opt-in Memory model consumption by the existing canonical neuron owner.
//! Loading/selection is not activation. This host resource serves only the
//! original authenticated RunStart and emits deny-all advisory Cell receipts.
//! Fresh runs start empty; this is not same-run checkpoint migration.

use std::fs::File;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_learning_artifacts::VerifiedArtifactSelectionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_neuron::CellDecisionReceiptV1;
use codex_hepta_neuron::CellInputEncoderV1;
use codex_hepta_neuron::CellOwnerJournalV1;
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_neuron::CellStepEntryV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::canonical_cell_step_request_digest_v1;
use codex_hepta_neuron::commit_cell_step;
use codex_hepta_neuron::decide_cell;
use codex_hepta_neuron::enter_cell_step;
use codex_hepta_neuron::infer_cell_with_clock;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::CurrentCognitiveRegistry;

#[path = "memory_cell_run_binding.rs"]
mod binding;
pub use binding::AgentdMemoryCellPlanV1;
pub use binding::AgentdMemoryCellRunBindingV1;
#[path = "memory_cell_run_control.rs"]
mod control;
use control::SelectedControl;

#[path = "memory_cell_run_observation.rs"]
mod observation;
pub use observation::AgentdMemoryCellHostObservationV1;

type Journal = CellOwnerJournalV1<FileAnchorWitnessStore>;

/// The host preserves this epoch across reopen. A new epoch requires a new run;
/// it is bound into both the selected support descriptor and journal frontier.
pub trait AgentdMemoryCellClockV1: Send + Sync {
    fn epoch(&self) -> Digest32;
    fn now_micros(&self) -> u64;
}

/// Only the original artifact verifier can construct selection. Files and
/// encoder are installed by the trusted host, never carried on daemon wire.
pub struct AgentdSelectedMemoryCellV1 {
    pub registry_snapshot: File,
    pub payload: File,
    pub selection: VerifiedArtifactSelectionV1,
    pub native_manifest: Vec<u8>,
    pub current: Arc<dyn CurrentCognitiveRegistry>,
    pub encoder: Box<dyn CellInputEncoderV1 + Send>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AgentdMemoryCellOpenModeV1 {
    Fresh,
    Recover,
}

struct RunState {
    controls: Vec<SelectedControl>,
    unavailable: bool,
}

/// The host must map each durable run to its original journal/witness files.
/// Local Fresh/Recover checks do not prove global filename uniqueness.
///
/// Lock order is run state -> original Cell journal. No Learning LedgerWriter
/// is acquired here, and no await crosses either guard. Other owners may read
/// the returned journal, but must not call this run while holding that guard.
pub struct AgentdMemoryCellRunV1 {
    binding: AgentdMemoryCellRunBindingV1,
    clock: Arc<dyn AgentdMemoryCellClockV1>,
    state: Mutex<RunState>,
    journal: Arc<Mutex<Journal>>,
}

impl AgentdMemoryCellRunV1 {
    /// Open the exact original owner with the complete ordered admission table.
    /// Recovery is an explicit host operation using the original journal API;
    /// an uncertain running call never invokes recovery or re-dispatch itself.
    pub fn open(
        binding: AgentdMemoryCellRunBindingV1,
        selected: Vec<AgentdSelectedMemoryCellV1>,
        file: File,
        witness: FileAnchorWitnessStore,
        mode: AgentdMemoryCellOpenModeV1,
        clock: Arc<dyn AgentdMemoryCellClockV1>,
    ) -> Result<Self, AgentdError> {
        let empty = file.metadata().map_err(failure)?.len() == 0;
        if selected.len() != binding.plans.len()
            || clock.epoch() != binding.clock_epoch
            || empty != (mode == AgentdMemoryCellOpenModeV1::Fresh)
        {
            return Err(failure("model table, clock or journal open mode mismatch"));
        }
        let controls = selected
            .into_iter()
            .zip(&binding.plans)
            .map(|(selected, plan)| {
                SelectedControl::load(selected, plan, &binding, Arc::clone(&clock))
            })
            .collect::<Result<Vec<_>, _>>()?;
        // Exactly one admitted inference, host-cost record and commit per scope.
        let max_records = 3 * binding.plans.len();
        let journal = CellOwnerJournalV1::open(file, witness, binding.partitions(), max_records)
            .map_err(failure)?;
        Ok(Self {
            binding,
            clock,
            state: Mutex::new(RunState {
                controls,
                unavailable: false,
            }),
            journal: Arc::new(Mutex::new(journal)),
        })
    }

    /// The same live original owner may be supplied to existing typed history
    /// readers. This Arc is a host resource, not a wire capability or a new owner.
    pub fn cell_owner(&self) -> Arc<Mutex<Journal>> {
        Arc::clone(&self.journal)
    }

    pub(crate) fn require_invocation(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        request: &CanonicalIntelligenceRunRequestV1,
    ) -> Result<(), AgentdError> {
        self.binding.require_invocation(identity, record, request)
    }

    pub(crate) fn collect(&self, input: &CanonicalPortInputV1) -> Result<Digest32, AgentdError> {
        if input.stage != CanonicalStageV1::NeuralSignalCollected
            || input.run_id != self.binding.record.snapshot.run_id
            || input.snapshot_digest != self.binding.canonical_snapshot_digest
            || input.candidate_set_digest != self.binding.canonical_candidates_digest
            || input.objective_digest != self.binding.record.snapshot.objective_digest
            || self
                .binding
                .plans
                .iter()
                .any(|plan| plan.input.ndu_snapshot_digest != input.predecessor_digest)
        {
            return Err(failure("canonical predecessor or run binding mismatch"));
        }
        let started = Instant::now();
        let mut state = self.state.lock().map_err(failure)?;
        if state.unavailable {
            return Err(failure(
                "run requires explicit original-owner reconciliation",
            ));
        }
        state.unavailable = true;
        let mut journal = self.journal.lock().map_err(failure)?;
        let mut bytes = b"hepta.agentd.memory-cell-neural-signal.v1".to_vec();
        bytes.extend_from_slice(self.binding.support_digest().as_array());
        for (plan, control) in self.binding.plans.iter().zip(&mut state.controls) {
            require_live(
                &self.binding,
                self.clock.as_ref(),
                started,
                input.budget_micros,
            )?;
            control.require_current()?;
            let request = canonical_cell_step_request_digest_v1(&plan.definition, &plan.input)
                .map_err(failure)?;
            let snapshot = journal.snapshot(&plan.input.scope).map_err(failure)?;
            if snapshot.writer_epoch != plan.writer_epoch
                || snapshot.definition_digest
                    != plan.definition.semantic_digest().map_err(failure)?
                || snapshot.source_frontier != plan.input.source_frontier
                || journal
                    .pending_inference(&plan.input.scope)
                    .map_err(failure)?
                    .is_some()
            {
                return Err(failure("pending or changed original partition"));
            }
            let existing = journal
                .lookup(&plan.input.scope, &plan.input.operation_id, request)
                .map_err(failure)?;
            let receipt = match existing {
                Some(receipt) => {
                    if snapshot.revision != 1 || snapshot.checkpoint.is_none() {
                        return Err(failure("committed operation is not this initial run step"));
                    }
                    receipt
                }
                None => {
                    if snapshot.revision != 0 || snapshot.checkpoint.is_some() {
                        return Err(failure("new run cannot import an existing checkpoint"));
                    }
                    let entry = enter_cell_step(
                        &plan.definition,
                        &*journal,
                        &control.encoder,
                        plan.input.clone(),
                        self.clock.now_micros(),
                    )
                    .map_err(failure)?;
                    let CellStepEntryV1::Ready(prepared) = entry else {
                        return Err(failure("unexpected concurrent operation"));
                    };
                    control.dispatch_window = Some((started, input.budget_micros));
                    let inferred = infer_cell_with_clock(*prepared, &mut *journal, control, || {
                        self.clock.now_micros()
                    })
                    .map_err(failure)?;
                    // Failure after actual work retains the original pending cost;
                    // it never becomes NoUpdate, a zero-cost result or a re-dispatch.
                    control.require_current()?;
                    require_live(
                        &self.binding,
                        self.clock.as_ref(),
                        started,
                        input.budget_micros,
                    )?;
                    let proposal =
                        decide_cell(inferred, self.clock.now_micros()).map_err(failure)?;
                    commit_cell_step(&mut *journal, proposal, self.clock.now_micros())
                        .map_err(failure)?
                }
            };
            let observed = journal
                .witnessed_checkpoint(&plan.input.scope, &plan.input.operation_id, request)
                .map_err(failure)?;
            if observed.receipt != receipt || receipt.authority.grants_any() {
                return Err(failure("original committed receipt mismatch"));
            }
            // The shared head is a current witness observation, not this old
            // operation's frame anchor. It must not change the stable retry output.
            bytes.extend_from_slice(control.selection_digest.as_array());
            append_receipt(&mut bytes, &receipt);
        }
        for control in &mut state.controls {
            control.require_current()?;
        }
        require_live(
            &self.binding,
            self.clock.as_ref(),
            started,
            input.budget_micros,
        )?;
        state.unavailable = false;
        Ok(Digest32::of_bytes(&bytes))
    }
}

fn require_live(
    binding: &AgentdMemoryCellRunBindingV1,
    clock: &dyn AgentdMemoryCellClockV1,
    started: Instant,
    budget_micros: u64,
) -> Result<(), AgentdError> {
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(failure)?
        .as_micros();
    if clock.epoch() != binding.clock_epoch
        || now >= u128::from(binding.record.admission.deadline_unix_micros)
        || now >= u128::from(binding.record.authentication.expires_at_ms) * 1_000
        || started.elapsed().as_micros() > u128::from(budget_micros)
    {
        return Err(failure(
            "clock epoch, original RunStart deadline or stage budget",
        ));
    }
    Ok(())
}

fn append_receipt(bytes: &mut Vec<u8>, receipt: &CellDecisionReceiptV1) {
    for id in [&receipt.operation_id, &receipt.selected_candidate] {
        bytes.extend_from_slice(&(id.as_str().len() as u64).to_be_bytes());
        bytes.extend_from_slice(id.as_str().as_bytes());
    }
    for digest in [
        receipt.scope.digest(),
        receipt.operation_digest,
        receipt.semantic_request_digest,
        receipt.bundle_digest,
        receipt.source_frontier,
        receipt.checkpoint_before,
        receipt.checkpoint_after,
        receipt.model_output_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for vector in [
        &receipt.representation.drive_q24,
        &receipt.representation.prediction_q24,
    ] {
        bytes.extend_from_slice(&(vector.len() as u64).to_be_bytes());
        for value in vector {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
    }
    bytes.extend_from_slice(&(receipt.policy.len() as u64).to_be_bytes());
    for policy in &receipt.policy {
        bytes.extend_from_slice(&(policy.candidate_id.as_str().len() as u64).to_be_bytes());
        bytes.extend_from_slice(policy.candidate_id.as_str().as_bytes());
        bytes.push(u8::from(policy.allowed));
        bytes.extend_from_slice(&policy.probability_ppm.to_be_bytes());
    }
    bytes.extend_from_slice(&receipt.confidence_ppm.to_be_bytes());
    bytes.extend_from_slice(&receipt.ood_ppm.to_be_bytes());
    bytes.push(u8::from(receipt.deadline_exceeded));
    let cost = &receipt.cost;
    for value in [
        cost.model_latency_micros,
        cost.queue_age_micros,
        cost.resident_bytes,
        cost.transient_allocation_bytes,
        cost.checkpoint_bytes,
        cost.consumed_input_bytes as u64,
        cost.truncated_input_bytes as u64,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
}

fn failure(error: impl std::fmt::Display) -> AgentdError {
    AgentdError::Invalid(format!("memory Cell run: {error}"))
}
