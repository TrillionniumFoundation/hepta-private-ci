//! Owner-derived terminal fitting and a bounded Cell update port.
//! Prepared head bytes remain unpublished; default providers and adoption do
//! not change. Other actions receive no fabricated counterfactual targets.

use codex_hepta_bellman_operator::FrozenTerminalCellV1;
use codex_hepta_bellman_operator::TerminalCellError;
use codex_hepta_intelligence::CellHeadCoordinateRequestV1;
use codex_hepta_intelligence::CellHeadParameterAddressV1;
use codex_hepta_intelligence::CellHeadRowV1;
use codex_hepta_intelligence::ObservedActionBiasErrorV1;
use codex_hepta_intelligence::ObservedActionRowsV1;
use codex_hepta_intelligence::propose_observed_action_bias_v1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::CellKernelV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_neuron::CellUpdateBudgetV1;
use codex_hepta_neuron::CellUpdateCandidateV1;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::CellUpdatePortV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::propose_cell_update;
use codex_hepta_plasticity::ParameterMutationPolicyV1;
use codex_hepta_plasticity::ProposalWindowV2;
use codex_hepta_plasticity::authorize_parameter_mutation_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::time::Instant;

#[path = "terminal_head_binding.rs"]
mod binding;
#[path = "terminal_head_meter.rs"]
mod meter;
pub use meter::TerminalHeadMemoryObservationV1;
pub use meter::TerminalHeadMemoryProfileV1;

/// Host-declared mapping to an existing head and mutation-policy snapshot.
/// The outer Cell owner verifies the runtime bundle/frontier/generation.
#[derive(Clone, Debug)]
pub struct TerminalHeadUpdateProfileV1 {
    pub scope: CellScopeV1,
    pub base_bundle_digest: Digest32,
    pub source_frontier: Digest32,
    pub selected_artifact_digest: Digest32,
    pub action_ids: Vec<StableId>,
    pub action_id: StableId,
    pub action_index: usize,
    pub layer_id: StableId,
    pub parameter_id: StableId,
    pub window: ProposalWindowV2,
    pub lower_bound: FixedQ32,
    pub upper_bound: FixedQ32,
    pub output_difference_budget_q24: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TerminalHeadAttemptDispositionV1 {
    Prepared,
    Retained,
    Rejected,
}

/// Absolute virtual-memory high water is charged, not a per-attempt allocator
/// peak. Missing measurements remain None and prevent a candidate.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TerminalHeadAttemptV1 {
    pub memory_profile: TerminalHeadMemoryProfileV1,
    pub memory_before: Option<TerminalHeadMemoryObservationV1>,
    pub memory_after: Option<TerminalHeadMemoryObservationV1>,
    pub elapsed_micros: Option<u64>,
    pub executed_steps: u64,
    pub work_checkpoints: u64,
    pub disposition: TerminalHeadAttemptDispositionV1,
    pub error: Option<String>,
}

#[derive(Debug, thiserror::Error)]
pub enum TerminalHeadUpdateErrorV1 {
    #[error("terminal head binding: {0}")]
    Binding(&'static str),
    #[error("terminal head source: {0}")]
    Source(#[from] TerminalCellError),
    #[error("terminal head numeric: {0}")]
    Numeric(#[from] ObservedActionBiasErrorV1),
    #[error("terminal head memory: {0}")]
    Memory(&'static str),
    #[error("terminal head budget: {0}")]
    Budget(&'static str),
    #[error("terminal head Cell owner: {0}")]
    Cell(#[from] CellExecutionError),
}

#[derive(Clone, Debug)]
struct StagedTerminalHeadUpdateV1 {
    candidate: CellUpdateCandidateV1,
    head: CellHeadV1,
    payload: Vec<u8>,
    dataset: DatasetSnapshotReceiptV3,
    credit_profile_bytes: Vec<u8>,
    rows_digest: Digest32,
    source_profile_digest: Digest32,
    unit_profile_digest: Digest32,
    run_snapshot_digest: Digest32,
    binding: TerminalHeadUpdateProfileV1,
    artifact_id: StableId,
    producer_id: StableId,
}

/// Exact bytes and definition pins, constructible only after the original Cell
/// owner has checked both fences. A raw port result cannot construct this type.
#[derive(Clone, Debug)]
pub struct PreparedTerminalHeadUpdateV1 {
    staged: StagedTerminalHeadUpdateV1,
    original_definition_digest: Digest32,
    runtime_digest: Digest32,
    device_digest: Digest32,
    normalization_digest: Digest32,
}

impl PreparedTerminalHeadUpdateV1 {
    pub fn candidate(&self) -> &CellUpdateCandidateV1 {
        &self.staged.candidate
    }
    pub fn head(&self) -> &CellHeadV1 {
        &self.staged.head
    }
    pub fn payload(&self) -> &[u8] {
        &self.staged.payload
    }
    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 {
        &self.staged.dataset
    }
    pub fn credit_profile_bytes(&self) -> &[u8] {
        &self.staged.credit_profile_bytes
    }
    pub fn rows_digest(&self) -> Digest32 {
        self.staged.rows_digest
    }
    pub fn source_profile_digest(&self) -> Digest32 {
        self.staged.source_profile_digest
    }
    pub fn unit_profile_digest(&self) -> Digest32 {
        self.staged.unit_profile_digest
    }
    pub fn run_snapshot_digest(&self) -> Digest32 {
        self.staged.run_snapshot_digest
    }
    pub fn binding(&self) -> &TerminalHeadUpdateProfileV1 {
        &self.staged.binding
    }
    pub fn artifact_id(&self) -> &StableId {
        &self.staged.artifact_id
    }
    pub fn producer_id(&self) -> &StableId {
        &self.staged.producer_id
    }
    pub fn original_definition_digest(&self) -> Digest32 {
        self.original_definition_digest
    }
    pub fn runtime_digest(&self) -> Digest32 {
        self.runtime_digest
    }
    pub fn device_digest(&self) -> Digest32 {
        self.device_digest
    }
    pub fn normalization_digest(&self) -> Digest32 {
        self.normalization_digest
    }
}

pub struct TerminalHeadUpdatePortV1<'a> {
    ledger: &'a LedgerWriter,
    frozen: FrozenTerminalCellV1,
    base: CellHeadV1,
    profile: TerminalHeadUpdateProfileV1,
    policy: ParameterMutationPolicyV1,
    rows: ObservedActionRowsV1,
    credit_profile_bytes: Vec<u8>,
    candidate_generation: Generation,
    prepared: Option<StagedTerminalHeadUpdateV1>,
    last_attempt: Option<TerminalHeadAttemptV1>,
}

impl TerminalHeadUpdatePortV1<'_> {
    pub fn last_attempt(&self) -> Option<&TerminalHeadAttemptV1> {
        self.last_attempt.as_ref()
    }
}

impl CellUpdatePortV1 for TerminalHeadUpdatePortV1<'_> {
    fn propose(
        &mut self,
        request: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        self.prepared = None;
        let started = Instant::now();
        let mut before = None;
        let mut executed_steps = 0;
        let mut checkpoints = 0;
        let mut result = (|| -> Result<CellUpdateOutcomeV1, TerminalHeadUpdateErrorV1> {
            let observed = meter::observe_memory()?;
            before = Some(observed.clone());
            if observed.charged_upper_bound_bytes > request.budget.maximum_working_bytes {
                return Err(TerminalHeadUpdateErrorV1::Budget(
                    "absolute process virtual peak",
                ));
            }
            if request != &self.request(request.proposal_id.clone(), request.budget.clone())
                || request.dataset_bytes > request.budget.maximum_dataset_bytes
                || request.budget.maximum_steps == 0
                || request.budget.maximum_elapsed_micros == 0
            {
                return Err(TerminalHeadUpdateErrorV1::Binding(
                    "request differs from frozen binding",
                ));
            }
            let now = crate::authbus_ingress::now_ms()
                .map_err(|_| TerminalHeadUpdateErrorV1::Binding("native clock unavailable"))?;
            let plan = self.frozen.current_plan(self.ledger, now)?;
            if binding::project_rows(
                plan,
                self.frozen.unit_profile_digest(),
                &self.profile.action_id,
            )? != self.rows
            {
                return Err(TerminalHeadUpdateErrorV1::Binding("observed rows changed"));
            }
            authorize_parameter_mutation_v1(
                &self.policy,
                self.profile.selected_artifact_digest,
                &self.profile.window,
                &self.profile.layer_id,
                &self.profile.parameter_id,
                self.profile.lower_bound,
                self.profile.upper_bound,
            )
            .map_err(|_| TerminalHeadUpdateErrorV1::Binding("mutation policy mismatch"))?;
            let coordinate = CellHeadCoordinateRequestV1 {
                expected_base_head_digest: self.base.head_digest(),
                candidate_generation: request.candidate_generation,
                action_id: self.profile.action_id.clone(),
                address: CellHeadParameterAddressV1::Bias {
                    row: CellHeadRowV1::Action(self.profile.action_index),
                },
                layer_id: self.profile.layer_id.clone(),
                parameter_id: self.profile.parameter_id.clone(),
                lower_bound: self.profile.lower_bound,
                upper_bound: self.profile.upper_bound,
                evidence_digest: self.rows.digest(),
                output_difference_budget_q24: self.profile.output_difference_budget_q24,
            };
            executed_steps = 1;
            let numerical =
                propose_observed_action_bias_v1(&self.base, &self.rows, &coordinate, &mut || {
                    checkpoints += 1;
                    if started.elapsed().as_nanos()
                        > u128::from(request.budget.maximum_elapsed_micros) * 1_000
                    {
                        Err(ObservedActionBiasErrorV1::WorkStopped)
                    } else {
                        Ok(())
                    }
                })?;
            let now = crate::authbus_ingress::now_ms()
                .map_err(|_| TerminalHeadUpdateErrorV1::Binding("native clock unavailable"))?;
            self.frozen.current_plan(self.ledger, now)?;
            let Some(numeric_candidate) = numerical.candidate() else {
                return Ok(CellUpdateOutcomeV1::NoUpdate);
            };
            let head = numeric_candidate.head().clone();
            let payload = head.canonical_bytes();
            if Digest32::of_bytes(&payload) != head.head_digest() {
                return Err(TerminalHeadUpdateErrorV1::Binding("canonical head bytes"));
            }
            let candidate = CellUpdateCandidateV1 {
                proposal_id: request.proposal_id.clone(),
                base_bundle_digest: request.base_bundle_digest,
                dataset_digest: request.dataset_digest,
                credit_profile_digest: request.credit_profile_digest,
                trainable_mask_digest: request.trainable_mask_digest,
                candidate_generation: request.candidate_generation,
                candidate_artifact_digest: head.head_digest(),
                changed_parameters: vec![self.profile.parameter_id.clone()],
                executed_steps,
                elapsed_micros: 0,
                peak_working_bytes: 0,
                authority: AuthorityPosture::DENY_ALL,
            };
            self.prepared = Some(StagedTerminalHeadUpdateV1 {
                candidate: candidate.clone(),
                head,
                payload,
                dataset: self.frozen.dataset().clone(),
                credit_profile_bytes: self.credit_profile_bytes.clone(),
                rows_digest: self.rows.digest(),
                source_profile_digest: plan.training_profile_digest,
                unit_profile_digest: self.frozen.unit_profile_digest(),
                run_snapshot_digest: plan.sensor_core_digest,
                binding: self.profile.clone(),
                artifact_id: plan.artifact_id.clone(),
                producer_id: plan.producer_id.clone(),
            });
            Ok(CellUpdateOutcomeV1::Candidate(Box::new(candidate)))
        })();
        // This observation follows all numerical work and prepared payload allocation.
        let after_result = meter::observe_memory();
        let after = after_result.as_ref().ok().cloned();
        let elapsed_result = meter::elapsed_micros(started);
        let elapsed = elapsed_result.as_ref().ok().copied();
        if result.is_ok() {
            result = match (before.as_ref(), after_result, elapsed_result) {
                (Some(initial), Ok(final_memory), Ok(micros))
                    if initial.process_id == final_memory.process_id
                        && final_memory.vm_peak_kib >= initial.vm_peak_kib
                        && final_memory.charged_upper_bound_bytes
                            <= request.budget.maximum_working_bytes
                        && micros <= request.budget.maximum_elapsed_micros =>
                {
                    if let Ok(CellUpdateOutcomeV1::Candidate(candidate)) = &mut result {
                        candidate.elapsed_micros = micros;
                        candidate.peak_working_bytes = final_memory.charged_upper_bound_bytes;
                        if let Some(prepared) = &mut self.prepared {
                            prepared.candidate.elapsed_micros = micros;
                            prepared.candidate.peak_working_bytes =
                                final_memory.charged_upper_bound_bytes;
                        }
                    }
                    result
                }
                (_, Err(error), _) | (_, _, Err(error)) => Err(error),
                _ => Err(TerminalHeadUpdateErrorV1::Budget(
                    "final elapsed/memory charge",
                )),
            };
        }
        let disposition = match &result {
            Ok(CellUpdateOutcomeV1::Candidate(_)) => TerminalHeadAttemptDispositionV1::Prepared,
            Ok(CellUpdateOutcomeV1::NoUpdate) => TerminalHeadAttemptDispositionV1::Retained,
            Err(_) => {
                self.prepared = None;
                TerminalHeadAttemptDispositionV1::Rejected
            }
        };
        self.last_attempt = Some(TerminalHeadAttemptV1 {
            memory_profile: TerminalHeadMemoryProfileV1::LinuxAbsoluteProcessVirtualPeakV1,
            memory_before: before,
            memory_after: after,
            elapsed_micros: elapsed,
            executed_steps,
            work_checkpoints: checkpoints,
            disposition,
            error: result.as_ref().err().map(ToString::to_string),
        });
        result.map_err(|error| match error {
            TerminalHeadUpdateErrorV1::Source(_) => CellExecutionError::StaleSource,
            TerminalHeadUpdateErrorV1::Numeric(ObservedActionBiasErrorV1::WorkStopped) => {
                CellExecutionError::DeadlineExceeded
            }
            TerminalHeadUpdateErrorV1::Budget(_) => CellExecutionError::CapacityExceeded,
            TerminalHeadUpdateErrorV1::Memory(_) => CellExecutionError::OwnerUnavailable,
            TerminalHeadUpdateErrorV1::Binding(_) | TerminalHeadUpdateErrorV1::Numeric(_) => {
                CellExecutionError::InvalidInput
            }
            TerminalHeadUpdateErrorV1::Cell(error) => error,
        })
    }
}

/// Release prepared bytes only after the original Cell owner checks both fences.
pub fn prepare_terminal_head_update_v1<K: CellKernelV1>(
    definition: &CellDefinitionV1<K>,
    owner: &impl CellStateOwnerV1<K>,
    learner: &mut TerminalHeadUpdatePortV1<'_>,
    request: &CellUpdateRequestV1,
) -> Result<Option<PreparedTerminalHeadUpdateV1>, TerminalHeadUpdateErrorV1> {
    learner.prepared = None;
    learner.last_attempt = None;
    let mut actions: Vec<_> = definition
        .candidates
        .iter()
        .map(|candidate| candidate.candidate_id.clone())
        .collect();
    actions.sort();
    if definition.runtime.head_digest != learner.base.head_digest()
        || definition.runtime.encoder_digest != learner.base.encoder_digest()
        || actions != learner.profile.action_ids
    {
        return Err(TerminalHeadUpdateErrorV1::Binding(
            "Cell definition does not pin this head/action set",
        ));
    }
    let result = propose_cell_update(definition, owner, learner, request);
    match result {
        Ok(CellUpdateOutcomeV1::NoUpdate) => {
            learner.prepared = None;
            Ok(None)
        }
        Ok(CellUpdateOutcomeV1::Candidate(candidate)) => {
            let prepared = learner
                .prepared
                .take()
                .ok_or(TerminalHeadUpdateErrorV1::Binding(
                    "prepared payload unavailable",
                ))?;
            if prepared.candidate != *candidate {
                return Err(TerminalHeadUpdateErrorV1::Binding(
                    "prepared candidate changed",
                ));
            }
            Ok(Some(PreparedTerminalHeadUpdateV1 {
                staged: prepared,
                original_definition_digest: definition.semantic_digest()?,
                runtime_digest: definition.runtime.runtime_digest,
                device_digest: definition.runtime.device_digest,
                normalization_digest: definition.runtime.normalization_digest,
            }))
        }
        Err(error) => {
            learner.prepared = None;
            if let Some(attempt) = &mut learner.last_attempt {
                attempt.disposition = TerminalHeadAttemptDispositionV1::Rejected;
                attempt.error = Some(error.to_string());
            }
            Err(TerminalHeadUpdateErrorV1::Cell(error))
        }
    }
}

#[cfg(test)]
#[path = "terminal_head_update_test_support.rs"]
pub(crate) mod test_support;

#[cfg(test)]
#[path = "terminal_head_update_tests.rs"]
mod tests;
