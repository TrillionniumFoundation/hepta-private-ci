//! Candidate-only bridge to the original Memory quantizer and hard guard gates.

use std::error::Error;
use std::fmt;
use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;

use super::super::MemoryCellArtifactV1;
use super::super::MemoryCellEditRequestV1;
use super::super::MemoryCellHeadEditBoundV1;
use super::super::MemoryCellHeadEditErrorV1;
use super::super::MemoryCellIntegerConstraintV1;
use super::super::MemoryCellWeightEditErrorV1;
use super::super::Q12;
use super::super::head_edit::finalize_memory_cell_edit;
use super::super::head_edit::prepare_memory_cell_edit;
use super::MemoryCellRidgeErrorV1;
use super::MemoryCellRidgeSnapshotV1;
use super::MemoryCellRidgeStateV1;
use super::solve::MEMORY_CELL_RIDGE_SOLVER_PROFILE_V1;
use super::solve::MemoryCellRidgeSolveErrorV1;
use super::solve::MemoryCellRidgeSolveReportV1;

/// The serving generation is a binding supplied by the owner, not a permit.
#[derive(Clone, Debug, PartialEq)]
pub struct MemoryCellRidgeProposalRequestV1 {
    pub expected_epoch: Digest32,
    pub expected_revision: u64,
    pub expected_active_digest: Digest32,
    pub active_generation: u64,
    pub minimum_objective_improvement: i128,
    /// Original bounded exact-preserve/replacement API, separate from soft rows.
    pub hard_guards: MemoryCellEditRequestV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryCellRidgeObjectiveV1 {
    pub data: i128,
    pub anchor: i128,
    pub total: i128,
}

#[derive(Clone, Debug, PartialEq)]
pub struct MemoryCellRidgeProposalReceiptV1 {
    pub request_digest: Digest32,
    pub state: MemoryCellRidgeSnapshotV1,
    pub anchor_digest: Digest32,
    pub active_digest: Digest32,
    pub active_generation: u64,
    pub candidate_digest: Digest32,
    pub hard_guard_request_digest: Digest32,
    pub anchor_objective: MemoryCellRidgeObjectiveV1,
    pub active_objective: MemoryCellRidgeObjectiveV1,
    pub candidate_objective: MemoryCellRidgeObjectiveV1,
    pub float_delta_l2: f64,
    pub quantized_delta_l2: f64,
    pub head_bound: MemoryCellHeadEditBoundV1,
    pub integer_constraints: Vec<MemoryCellIntegerConstraintV1>,
    pub solver: MemoryCellRidgeSolveReportV1,
    pub prepare_guards_wall_nanos: u128,
    pub finalize_wall_nanos: u128,
    pub objective_wall_nanos: u128,
    pub total_wall_nanos: u128,
}

/// NoUpdate is retained explicitly. A candidate does not adopt itself or prove
/// utility on another task; the owner must perform its real admission and CAS.
#[derive(Clone, Debug, PartialEq)]
pub enum MemoryCellRidgeProposalV1 {
    NoUpdate(MemoryCellRidgeProposalReceiptV1),
    Candidate {
        artifact: Vec<u8>,
        receipt: MemoryCellRidgeProposalReceiptV1,
    },
}

#[derive(Clone, Debug, PartialEq)]
pub enum MemoryCellRidgeProposalErrorV1 {
    State(MemoryCellRidgeErrorV1),
    InvalidRequest,
    ActiveBinding,
    FeatureMap(MemoryCellHeadEditErrorV1),
    Solver(MemoryCellRidgeSolveErrorV1),
    FloatTrustRegion,
    Integer(MemoryCellWeightEditErrorV1),
    ObjectiveNotImproved,
}

impl fmt::Display for MemoryCellRidgeProposalErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for MemoryCellRidgeProposalErrorV1 {}

impl MemoryCellRidgeStateV1 {
    /// Compute and validate one full integer candidate using fixed exact state.
    /// There is no state mutation, source grant, evaluator score or serving write.
    pub fn propose(
        &self,
        active: &MemoryCellArtifactV1,
        request: &MemoryCellRidgeProposalRequestV1,
    ) -> Result<MemoryCellRidgeProposalV1, MemoryCellRidgeProposalErrorV1> {
        self.propose_with_solver(
            active,
            request,
            MEMORY_CELL_RIDGE_SOLVER_PROFILE_V1,
            None,
            super::MemoryCellRidgeStateV1::solve,
        )
    }

    pub(super) fn propose_with_solver(
        &self,
        active: &MemoryCellArtifactV1,
        request: &MemoryCellRidgeProposalRequestV1,
        solver_profile: &[u8],
        numerical_input_binding: Option<Digest32>,
        solver: impl FnOnce(&Self) -> Result<super::solve::SolvedHead, MemoryCellRidgeSolveErrorV1>,
    ) -> Result<MemoryCellRidgeProposalV1, MemoryCellRidgeProposalErrorV1> {
        use MemoryCellRidgeProposalErrorV1 as E;
        let total_started = Instant::now();
        self.require_current(request.expected_epoch, request.expected_revision)
            .map_err(E::State)?;
        if request.active_generation == 0
            || request.minimum_objective_improvement < 0
            || request.hard_guards.encoder_digest != self.epoch.encoder
            || request.hard_guards.objective_digest != self.epoch.objective
        {
            return Err(E::InvalidRequest);
        }
        if request.expected_active_digest != active.digest {
            return Err(E::ActiveBinding);
        }
        self.anchor.head_edit_bound(active).map_err(E::FeatureMap)?;
        let state = self.snapshot();
        let started = Instant::now();
        let prepared =
            prepare_memory_cell_edit(active, &request.hard_guards).map_err(E::Integer)?;
        let prepare_guards_wall_nanos = started.elapsed().as_nanos();
        let solved = solver(self).map_err(E::Solver)?;
        let second = (active.input_dimension + 1) * active.hidden_width;
        let active_words = &active.weights[second..];
        let float_delta_l2 = solved
            .words
            .iter()
            .zip(active_words)
            .fold(0.0_f64, |norm, (word, prior)| {
                norm.hypot((word - f64::from(*prior)) / Q12 as f64)
            });
        if !float_delta_l2.is_finite() || float_delta_l2 > request.hard_guards.maximum_delta_l2 {
            return Err(E::FloatTrustRegion);
        }
        let p = active.hidden_width + 1;
        let k = active.output_bits;
        // The existing finalizer expects output-major normalized head parameters.
        let parameters = (0..k)
            .flat_map(|output| {
                let words = &solved.words;
                (0..p).map(move |row| words[row * k + output] / Q12 as f64)
            })
            .collect::<Vec<_>>();
        let started = Instant::now();
        let finished =
            finalize_memory_cell_edit(active, &request.hard_guards, prepared, &parameters, |_| {})
                .map_err(E::Integer)?;
        // Decode these exact returned bytes, not an independently reconstructed head.
        let candidate = MemoryCellArtifactV1::from_bytes(&finished.candidate_artifact)
            .map_err(|error| E::Integer(MemoryCellWeightEditErrorV1::Candidate(error)))?;
        let finalize_wall_nanos = started.elapsed().as_nanos();
        let started = Instant::now();
        let anchor_objective = self
            .objective_components(&self.anchor.weights[second..])
            .map_err(E::State)?;
        let active_objective = self.objective_components(active_words).map_err(E::State)?;
        let candidate_objective = self
            .objective_components(&candidate.weights[second..])
            .map_err(E::State)?;
        let unchanged = candidate.weights == active.weights;
        if !unchanged
            && (candidate_objective.total > anchor_objective.total
                || active_objective
                    .total
                    .checked_sub(candidate_objective.total)
                    .ok_or(E::State(MemoryCellRidgeErrorV1::ArithmeticOverflow))?
                    < request.minimum_objective_improvement)
        {
            return Err(E::ObjectiveNotImproved);
        }
        let objective_wall_nanos = started.elapsed().as_nanos();
        let mut digest = Digest32Builder::default();
        digest.update(b"hepta.memory.ridge.proposal-request.v1\0");
        digest.update(solver_profile);
        digest.update(state.epoch_binding.as_array());
        digest.update(state.contribution_set.as_array());
        digest.update(&state.revision.to_le_bytes());
        digest.update(active.digest.as_array());
        digest.update(&request.active_generation.to_le_bytes());
        digest.update(&request.minimum_objective_improvement.to_le_bytes());
        digest.update(finished.request_digest.as_array());
        if let Some(binding) = numerical_input_binding {
            digest.update(b"\0hepta.memory.ridge.numerical-input.v1\0");
            digest.update(binding.as_array());
        }
        let receipt = MemoryCellRidgeProposalReceiptV1 {
            request_digest: digest.finish(),
            state,
            anchor_digest: self.anchor.digest,
            active_digest: active.digest,
            active_generation: request.active_generation,
            candidate_digest: candidate.digest,
            hard_guard_request_digest: finished.request_digest,
            anchor_objective,
            active_objective,
            candidate_objective,
            float_delta_l2,
            quantized_delta_l2: finished.quantized_delta_l2,
            head_bound: finished.head_bound,
            integer_constraints: finished.integer_constraints,
            solver: solved.report,
            prepare_guards_wall_nanos,
            finalize_wall_nanos,
            objective_wall_nanos,
            total_wall_nanos: total_started.elapsed().as_nanos(),
        };
        Ok(if unchanged {
            MemoryCellRidgeProposalV1::NoUpdate(receipt)
        } else {
            MemoryCellRidgeProposalV1::Candidate {
                artifact: finished.candidate_artifact,
                receipt,
            }
        })
    }
}
