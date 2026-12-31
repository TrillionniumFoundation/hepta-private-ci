//! Concrete single-generation action-head proposals with retained exact bytes.
//!
//! The host admits the dataset, authenticates semantic records and binds its
//! actual bundle to the source head before construction. These input pins do not
//! grant permission. Candidates feed the existing artifact publication adapter;
//! neither live weights nor publication/selection authority are changed here.
//! Cross-generation campaigns require their own objective and payload version.

use std::collections::BTreeSet;
use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AnchoredHeadPriorV1;
use crate::CellExecutionError;
use crate::CellHeadLearningDeclarationV1;
use crate::CellHeadQ24ObjectiveChangeV1;
use crate::CellHeadQ24ObjectiveErrorV1;
use crate::CellHeadRidgeCandidateV1;
use crate::CellHeadRuntimeObjectiveAttemptV1;
use crate::CellHeadRuntimeObjectiveChangeV1;
use crate::TrajectoryHeadBatchV1;
use crate::CellHeadV1;
use crate::CellScopeV1;
use crate::CellUpdateCandidateV1;
use crate::CellUpdateOutcomeV1;
use crate::CellUpdatePortV1;
use crate::CellUpdateRequestV1;
use crate::HeadStatisticsV1;
use crate::anchored_head_ridge_objective_v1;
use crate::cell_head_ridge_q24_objective_change_v1;
use crate::encode_cell_head_ridge_payload_v1;
use crate::propose_cell_head_ridge_v1;

/// Resolved host-owned dataset and model bindings. Every parameter ID names one
/// complete action row INCLUDING its bias, in the declaration's action order.
/// The semantic owner authenticates this mapping; a matching digest is not consent.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadUpdateBindingV1 {
    pub scope: CellScopeV1,
    pub base_bundle_digest: Digest32,
    pub source_frontier: Digest32,
    pub dataset_digest: Digest32,
    pub dataset_bytes: u64,
    pub credit_profile_digest: Digest32,
    pub action_row_parameters: Vec<StableId>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadUpdateSolverV1 {
    pub lambda_q24: i64,
    pub maximum_delta_l2_q24: u64,
}

/// Available after errors and NoUpdate as well as successful proposals.
/// A step is one invocation of the existing complete ridge solver. Instant
/// measures preparation through encoding, before final receipt/cache assignment;
/// this is not whole-call wall time or hard deadline preemption. Working
/// bytes charge a conservative working-set bound, not measured RSS or allocator
/// usage. Dual mode also charges borrowed retained rows; it is not a count of new
/// allocations. Other borrowed inputs and feature generation are excluded.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadUpdateAttemptCostV1 {
    pub proposal_id: StableId,
    pub solver_invocations: u64,
    pub elapsed_micros: u64,
    pub working_bytes_upper_bound: u64,
    pub replayed_receipt: bool,
    /// Actual exact objective checks in this attempt; a receipt replay is zero.
    pub objective_checks: u64,
    /// Also retained for NoUpdate and failed verification. On an exact replay
    /// this is the original check, not a second objective gain or new work.
    pub objective_check: Option<Result<CellHeadQ24ObjectiveChangeV1, CellHeadQ24ObjectiveErrorV1>>,
    /// Present only after an actual dual-mode check or exact receipt replay.
    /// None on preflight/pre-truncation rejection; never a fabricated zero gain.
    pub runtime_objective: Option<CellHeadRuntimeObjectiveAttemptV1>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct PreparedCellHeadUpdateV1 {
    request: CellUpdateRequestV1,
    receipt: CellUpdateCandidateV1,
    candidate: CellHeadRidgeCandidateV1,
    payload: Vec<u8>,
    binding_digest: Digest32,
    q24_objective_change: Option<CellHeadQ24ObjectiveChangeV1>,
    runtime_objective: Option<CellHeadRuntimeObjectiveAttemptV1>,
}

impl PreparedCellHeadUpdateV1 {
    pub fn request(&self) -> &CellUpdateRequestV1 {
        &self.request
    }
    pub fn receipt(&self) -> &CellUpdateCandidateV1 {
        &self.receipt
    }
    pub fn candidate(&self) -> &CellHeadRidgeCandidateV1 {
        &self.candidate
    }
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
    /// Present only for an explicitly strict port's admitted negative change.
    /// Publication lineage must still bind this prepared update's full identity.
    pub fn q24_objective_change(&self) -> Option<&CellHeadQ24ObjectiveChangeV1> {
        self.q24_objective_change.as_ref()
    }
    /// Original actual-output check for a dual-mode admitted candidate.
    pub fn runtime_objective_attempt(&self) -> Option<&CellHeadRuntimeObjectiveAttemptV1> {
        self.runtime_objective.as_ref()
    }
    pub fn runtime_objective_change(&self) -> Option<&CellHeadRuntimeObjectiveChangeV1> {
        self.runtime_objective.as_ref()?.result().as_ref().ok()
    }
    /// Pins the admitted request, numerical candidate and complete row mapping.
    /// Publication includes this identity in lineage; it is not a capability.
    pub fn binding_digest(&self) -> Digest32 {
        self.binding_digest
    }
}

/// Retains at most one candidate; a failed attempt leaves it intact. An exact
/// retry returns the original receipt while last_attempt_cost reports zero new
/// solves and the retry's elapsed time. This bounded in-memory reuse does not
/// replace a durable proposal, permission-revalidation or source-exposure ledger.
pub struct CellHeadRidgeUpdatePortV1<'a> {
    source: &'a CellHeadV1,
    declaration: &'a CellHeadLearningDeclarationV1,
    statistics: &'a HeadStatisticsV1,
    binding: CellHeadUpdateBindingV1,
    solver: CellHeadUpdateSolverV1,
    prepared: Option<PreparedCellHeadUpdateV1>,
    last_attempt: Option<CellHeadUpdateAttemptCostV1>,
    require_strict_q24_decrease: bool,
    runtime_dataset: Option<&'a TrajectoryHeadBatchV1>,
}

impl<'a> CellHeadRidgeUpdatePortV1<'a> {
    pub fn new(
        source: &'a CellHeadV1,
        declaration: &'a CellHeadLearningDeclarationV1,
        statistics: &'a HeadStatisticsV1,
        binding: CellHeadUpdateBindingV1,
        solver: CellHeadUpdateSolverV1,
    ) -> Result<Self, CellExecutionError> {
        let contract = &declaration.contract;
        contract
            .require_head(source)
            .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
        let prior = AnchoredHeadPriorV1::from_cell_head(
            source,
            contract.action_ids.clone(),
            solver.lambda_q24,
        )
        .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
        if declaration.source_head_digest != source.head_digest()
            || declaration.semantic_owner_record_digest.is_zero()
            || statistics.contract() != contract
            || prior.digest() != contract.prior_digest
            || contract.objective_digest != anchored_head_ridge_objective_v1()
            || binding.scope.cell_id != *source.cell_id()
            || binding.dataset_bytes == 0
            || [
                binding.scope.principal_digest,
                binding.base_bundle_digest,
                binding.source_frontier,
                binding.dataset_digest,
                binding.credit_profile_digest,
            ]
            .iter()
            .any(|pin| pin.is_zero())
            || binding.action_row_parameters.len() != source.action_width()
            || binding
                .action_row_parameters
                .iter()
                .collect::<BTreeSet<_>>()
                .len()
                != source.action_width()
        {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        Ok(Self {
            source,
            declaration,
            statistics,
            binding,
            solver,
            prepared: None,
            last_attempt: None,
            require_strict_q24_decrease: false,
            runtime_dataset: None,
        })
    }

    /// Retain the original ridge/payload contract and require actual Q24 loss
    /// descent from the source head on the same statistics and source prior.
    /// Equal or increased objectives return NoUpdate. Checked arithmetic failure
    /// refuses with an explicit error in last_attempt_cost().objective_check.
    /// This does not substitute polished words or promise task-quality gains.
    pub fn new_strict_q24(
        source: &'a CellHeadV1,
        declaration: &'a CellHeadLearningDeclarationV1,
        statistics: &'a HeadStatisticsV1,
        binding: CellHeadUpdateBindingV1,
        solver: CellHeadUpdateSolverV1,
    ) -> Result<Self, CellExecutionError> {
        let mut port = Self::new(source, declaration, statistics, binding, solver)?;
        port.require_strict_q24_decrease = true;
        Ok(port)
    }

    /// Incremental storage bound: eight 64 KiB codec buffers; 128 bytes per
    /// matrix/parameter coordinate; 32 copies of identifier bytes; 4 KiB fixed
    /// bookkeeping. This covers numeric matrices, residuals, encoding, a new and
    /// a retained candidate. It excludes borrowed source/statistics, allocator
    /// metadata and other threads. The host meters those separate costs.
    /// Dual mode additionally charges the retained row vector capacities even
    /// though they are borrowed; its attempt reports that storage separately.
    pub fn working_bytes_upper_bound(&self, request: &CellUpdateRequestV1) -> u64 {
        let width = (self.source.input_width() + 1) as u64;
        let actions = self.source.action_width() as u64;
        let identifiers = self
            .declaration
            .contract
            .action_ids
            .iter()
            .chain(&self.binding.action_row_parameters)
            .chain([
                self.source.cell_id(),
                &request.proposal_id,
                &self.binding.scope.agent_id,
                &self.binding.scope.cell_id,
                &self.binding.scope.run_id,
            ])
            .map(|id| id.as_str().len() as u64)
            .sum::<u64>();
        8 * 64 * 1024 + 128 * width * width + 128 * width * actions + 32 * identifiers + 4096
            + self.runtime_dataset.map_or(/*default*/ 0, TrajectoryHeadBatchV1::retained_rows_bytes)
    }

    /// Retrieve only the currently retained proposal matching its complete
    /// receipt. Distinct requests can produce the same numerical payload, so
    /// an artifact digest alone cannot identify the admitted request.
    pub fn retained_candidate(
        &self,
        receipt: &CellUpdateCandidateV1,
    ) -> Option<&PreparedCellHeadUpdateV1> {
        self.prepared
            .as_ref()
            .filter(|value| &value.receipt == receipt)
    }

    pub fn last_attempt_cost(&self) -> Option<&CellHeadUpdateAttemptCostV1> {
        self.last_attempt.as_ref()
    }

    fn prepare(
        &self,
        request: &CellUpdateRequestV1,
        cost: &mut CellHeadUpdateAttemptCostV1,
    ) -> Result<Option<PreparedCellHeadUpdateV1>, CellExecutionError> {
        if request.scope != self.binding.scope {
            return Err(CellExecutionError::ScopeMismatch);
        }
        if request.source_frontier != self.binding.source_frontier {
            return Err(CellExecutionError::StaleSource);
        }
        if request.base_bundle_digest != self.binding.base_bundle_digest
            || request.from_generation != self.source.generation()
            || request.from_generation.get().checked_add(1)
                != Some(request.candidate_generation.get())
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        if request.dataset_digest != self.binding.dataset_digest
            || request.dataset_bytes != self.binding.dataset_bytes
            || request.credit_profile_digest != self.binding.credit_profile_digest
            || request.trainable_parameters.is_empty()
            || request.trainable_parameters.len() > self.binding.action_row_parameters.len()
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut allowed = BTreeSet::new();
        let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
        for parameter in &request.trainable_parameters {
            if !self.binding.action_row_parameters.contains(parameter) || !allowed.insert(parameter)
            {
                return Err(CellExecutionError::InvalidInput);
            }
            mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
            mask.extend_from_slice(parameter.as_str().as_bytes());
        }
        if Digest32::of_bytes(&mask) != request.trainable_mask_digest {
            return Err(CellExecutionError::InvalidInput);
        }
        if request.dataset_bytes > request.budget.maximum_dataset_bytes
            || request.budget.maximum_steps == 0
            || request.budget.maximum_working_bytes < cost.working_bytes_upper_bound
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        if request.budget.maximum_elapsed_micros == 0 {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        if let Some(previous) = &self.prepared
            && previous.request.proposal_id == request.proposal_id
        {
            if previous.request != *request
                || previous.q24_objective_change.is_some() != self.require_strict_q24_decrease
                || previous.runtime_objective.is_some() != self.runtime_dataset.is_some()
            {
                return Err(CellExecutionError::OperationConflict);
            }
            cost.replayed_receipt = true;
            cost.objective_check = previous.q24_objective_change.clone().map(Ok);
            cost.runtime_objective = previous.runtime_objective.as_ref()
                .map(CellHeadRuntimeObjectiveAttemptV1::for_receipt_replay);
            return Ok(Some(previous.clone()));
        }
        cost.solver_invocations = 1;
        let candidate = propose_cell_head_ridge_v1(
            self.source,
            self.declaration,
            self.statistics,
            self.solver.lambda_q24,
            self.solver.maximum_delta_l2_q24,
        )
        .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
        let width = self.source.input_width();
        let changed_parameters: Vec<_> = self
            .binding
            .action_row_parameters
            .iter()
            .enumerate()
            .filter(|(row, _)| {
                let range = row * width..(row + 1) * width;
                self.source.weights_q24()[range.clone()] != candidate.head().weights_q24()[range]
                    || self.source.bias_q24()[*row] != candidate.head().bias_q24()[*row]
            })
            .map(|(_, parameter)| parameter.clone())
            .collect();
        if changed_parameters
            .iter()
            .any(|parameter| !allowed.contains(parameter))
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let q24_objective_change = if self.require_strict_q24_decrease {
            cost.objective_checks = 1;
            let checked = cell_head_ridge_q24_objective_change_v1(
                self.source, &candidate, self.statistics, self.solver.lambda_q24,
            );
            cost.objective_check = Some(checked.clone());
            let checked = checked.map_err(|error| match error {
                CellHeadQ24ObjectiveErrorV1::Binding => CellExecutionError::ModelBindingMismatch,
                CellHeadQ24ObjectiveErrorV1::ArithmeticOverflow => CellExecutionError::CapacityExceeded,
            })?;
            if !checked.is_strict_decrease() {
                return Ok(None);
            }
            Some(checked)
        } else {
            None
        };
        let runtime_objective = self.check_runtime(&candidate, q24_objective_change.as_ref(), cost)?;
        if let Some(attempt) = &runtime_objective
            && !attempt.result().as_ref().is_ok_and(CellHeadRuntimeObjectiveChangeV1::is_strict_decrease)
        {
            return Ok(None);
        }
        if changed_parameters.is_empty() {
            return Ok(None);
        }
        let payload = encode_cell_head_ridge_payload_v1(&candidate)
            .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
        let mut identity = b"hepta.cell-head.update-binding.v1\0".to_vec();
        for value in [
            &request.proposal_id,
            &request.scope.agent_id,
            &request.scope.cell_id,
            &request.scope.run_id,
        ]
        .into_iter()
        .chain(&self.binding.action_row_parameters)
        {
            identity.extend_from_slice(&(value.as_str().len() as u64).to_be_bytes());
            identity.extend_from_slice(value.as_str().as_bytes());
        }
        for pin in [
            request.scope.principal_digest,
            request.base_bundle_digest,
            request.source_frontier,
            request.dataset_digest,
            request.credit_profile_digest,
            request.trainable_mask_digest,
            candidate.candidate_digest(),
            Digest32::of_bytes(&payload),
        ] {
            identity.extend_from_slice(pin.as_array());
        }
        for value in [
            request.dataset_bytes,
            request.from_generation.get(),
            request.candidate_generation.get(),
            request.budget.maximum_dataset_bytes,
            request.budget.maximum_steps,
            request.budget.maximum_elapsed_micros,
            request.budget.maximum_working_bytes,
        ] {
            identity.extend_from_slice(&value.to_be_bytes());
        }
        // Keep legacy lineage byte-for-byte stable. Strict lineage additionally
        // binds the acceptance mode and the complete computed objective change.
        if let Some(change) = &q24_objective_change {
            identity.extend_from_slice(b"hepta.cell-head.strict-q24-decrease.v1\0");
            identity.extend_from_slice(change.digest().as_array());
        }
        if let Some(attempt) = &runtime_objective {
            let change = attempt.result().as_ref()
                .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
            identity.extend_from_slice(b"hepta.cell-head.dual-q24-decrease.v1\0");
            identity.extend_from_slice(change.digest().as_array());
        }
        Ok(Some(PreparedCellHeadUpdateV1 {
            request: request.clone(),
            receipt: CellUpdateCandidateV1 {
                proposal_id: request.proposal_id.clone(),
                base_bundle_digest: request.base_bundle_digest,
                dataset_digest: request.dataset_digest,
                credit_profile_digest: request.credit_profile_digest,
                trainable_mask_digest: request.trainable_mask_digest,
                candidate_generation: request.candidate_generation,
                candidate_artifact_digest: Digest32::of_bytes(&payload),
                changed_parameters,
                executed_steps: cost.solver_invocations,
                elapsed_micros: 0,
                peak_working_bytes: cost.working_bytes_upper_bound,
                authority: AuthorityPosture::DENY_ALL,
            },
            candidate,
            payload,
            binding_digest: Digest32::of_bytes(&identity),
            q24_objective_change,
            runtime_objective,
        }))
    }
}

impl CellUpdatePortV1 for CellHeadRidgeUpdatePortV1<'_> {
    fn propose(
        &mut self,
        request: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        let started = Instant::now();
        let mut cost = CellHeadUpdateAttemptCostV1 {
            proposal_id: request.proposal_id.clone(),
            solver_invocations: 0,
            elapsed_micros: 0,
            working_bytes_upper_bound: self.working_bytes_upper_bound(request),
            replayed_receipt: false,
            objective_checks: 0,
            objective_check: None,
            runtime_objective: None,
        };
        let prepared = self.prepare(request, &mut cost);
        cost.elapsed_micros =
            u64::try_from(started.elapsed().as_nanos().div_ceil(1000)).unwrap_or(u64::MAX);
        self.last_attempt = Some(cost.clone());
        let prepared = prepared?;
        if cost.elapsed_micros > request.budget.maximum_elapsed_micros {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        let outcome = match prepared {
            Some(mut value) => {
                if !cost.replayed_receipt {
                    value.receipt.elapsed_micros = cost.elapsed_micros;
                }
                let outcome = CellUpdateOutcomeV1::Candidate(Box::new(value.receipt.clone()));
                self.prepared = Some(value);
                outcome
            }
            None => {
                self.prepared = None;
                CellUpdateOutcomeV1::NoUpdate
            }
        };
        Ok(outcome)
    }
}

#[path = "cell_head_update_runtime.rs"]
mod runtime;

#[cfg(test)]
#[path = "cell_head_update_port_tests.rs"]
mod tests;
