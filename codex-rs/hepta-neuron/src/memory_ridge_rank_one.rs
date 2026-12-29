//! Transactional square-root factor cache for the existing exact ridge state.
//! Source grants, serving adoption and useful-work evaluation remain external.

use std::error::Error;
use std::fmt;
use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;

use super::IdentityRecord;
use super::MemoryCellArtifactV1;
use super::MemoryCellRidgeErrorV1;
use super::MemoryCellRidgeMutationV1;
use super::MemoryCellRidgeObservationV1;
use super::MemoryCellRidgeProposalErrorV1;
use super::MemoryCellRidgeProposalRequestV1;
use super::MemoryCellRidgeProposalV1;
use super::MemoryCellRidgeSnapshotV1;
use super::MemoryCellRidgeSolveErrorV1;
use super::MemoryCellRidgeStateV1;
use super::solve::fresh_factor;
use super::solve::validate_lower;

pub const MEMORY_CELL_RIDGE_RANK_ONE_PROFILE_V1: &[u8] = b"hepta.memory.ridge.square-root-rank-one.v1:exact-state-clone-before-mutation;typed-row-only;add-hypot;remove-positive-pivot;centered-exact-rhs;no-jitter-no-fallback;fresh-factor-on-new-epoch;original-integer-guards;actual-factor-bits-bound;no-adoption";

#[derive(Clone, Debug, PartialEq)]
pub enum MemoryCellRidgeRankOneErrorV1 {
    State(MemoryCellRidgeErrorV1),
    Solver(MemoryCellRidgeSolveErrorV1),
    Proposal(MemoryCellRidgeProposalErrorV1),
    FactorBinding,
}

impl fmt::Display for MemoryCellRidgeRankOneErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl Error for MemoryCellRidgeRankOneErrorV1 {}

/// Initialization costs are paid once per constructed wrapper, not per clone.
/// Numerical byte counts exclude records, allocations and process RSS.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryCellRidgeRankOneInitReceiptV1 {
    pub state: MemoryCellRidgeSnapshotV1,
    pub factor_bytes: usize,
    pub factor_wall_nanos: u128,
    pub total_wall_nanos: u128,
}

/// Actual successful transaction phases. Wall intervals overlap with total;
/// they are not disjoint process CPU or useful-work measurements.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryCellRidgeRankOneMutationReceiptV1 {
    pub mutation: MemoryCellRidgeMutationV1,
    pub before: MemoryCellRidgeSnapshotV1,
    pub after: MemoryCellRidgeSnapshotV1,
    pub removal: bool,
    pub factor_updated: bool,
    pub diagonal_steps: usize,
    pub off_diagonal_steps: usize,
    pub clone_wall_nanos: u128,
    pub exact_mutation_wall_nanos: u128,
    pub factor_update_wall_nanos: u128,
    pub total_wall_nanos: u128,
}

/// Private exact state and floating factor are published as one owned value.
/// There is no mutable inner-state accessor or arbitrary-factor constructor.
#[derive(Clone, Debug)]
pub struct MemoryCellRidgeRankOneStateV1 {
    state: MemoryCellRidgeStateV1,
    lower: Vec<f64>,
    epoch_binding: Digest32,
    revision: u64,
    initialization: MemoryCellRidgeRankOneInitReceiptV1,
}

enum Change {
    Observe(MemoryCellRidgeObservationV1),
    Remove(Digest32),
}

impl MemoryCellRidgeRankOneStateV1 {
    /// Consume typed exact state and pay one ordinary full factorization.
    /// A new feature epoch or merged state requires explicit initialization.
    pub fn from_state(
        state: MemoryCellRidgeStateV1,
    ) -> Result<Self, MemoryCellRidgeRankOneErrorV1> {
        #[cfg(test)]
        let trace_call =
            super::rank_one_trace::Call::begin(super::rank_one_trace::Operation::Initialize);
        let started = Instant::now();
        let factor_started = Instant::now();
        let lower = fresh_factor(&state).map_err(MemoryCellRidgeRankOneErrorV1::Solver)?;
        let factor_wall_nanos = factor_started.elapsed().as_nanos();
        validate_lower(&lower, state.statistics.width)
            .map_err(MemoryCellRidgeRankOneErrorV1::Solver)?;
        let initialization = MemoryCellRidgeRankOneInitReceiptV1 {
            state: state.snapshot(),
            factor_bytes: lower.len() * std::mem::size_of::<f64>(),
            factor_wall_nanos,
            total_wall_nanos: started.elapsed().as_nanos(),
        };
        let mut next = Self {
            epoch_binding: state.epoch_binding,
            revision: state.revision,
            state,
            lower,
            initialization,
        };
        next.initialization.total_wall_nanos = started.elapsed().as_nanos();
        #[cfg(test)]
        trace_call.complete();
        Ok(next)
    }

    pub fn state(&self) -> &MemoryCellRidgeStateV1 {
        &self.state
    }

    pub fn initialization(&self) -> &MemoryCellRidgeRankOneInitReceiptV1 {
        &self.initialization
    }

    /// Identity of the actual finite numerical input, not only its exact state.
    /// A rebuilt factor may have different floating bits after another history.
    pub fn factor_identity(&self) -> Result<Digest32, MemoryCellRidgeRankOneErrorV1> {
        self.require_factor()?;
        Ok(self.checked_factor_identity())
    }

    fn checked_factor_identity(&self) -> Digest32 {
        let mut digest = Digest32Builder::default();
        digest.update(b"hepta.memory.ridge.actual-lower-factor.v1\0");
        digest.update(MEMORY_CELL_RIDGE_RANK_ONE_PROFILE_V1);
        digest.update(self.epoch_binding.as_array());
        digest.update(&self.revision.to_le_bytes());
        digest.update(&(self.state.statistics.width as u64).to_le_bytes());
        digest.update(&(self.state.statistics.outputs as u64).to_le_bytes());
        digest.update(&(self.lower.len() as u64).to_le_bytes());
        for value in &self.lower {
            digest.update(&value.to_bits().to_le_bytes());
        }
        digest.finish()
    }

    fn require_factor(&self) -> Result<(), MemoryCellRidgeRankOneErrorV1> {
        if self.epoch_binding != self.state.epoch_binding
            || self.revision != self.state.revision
            || self.state.statistics.width != self.state.anchor.hidden_width + 1
            || self.state.statistics.outputs != self.state.anchor.output_bits
        {
            return Err(MemoryCellRidgeRankOneErrorV1::FactorBinding);
        }
        validate_lower(&self.lower, self.state.statistics.width)
            .map_err(MemoryCellRidgeRankOneErrorV1::Solver)
    }

    pub fn observe(
        &mut self,
        expected_epoch: Digest32,
        expected_revision: u64,
        observation: MemoryCellRidgeObservationV1,
    ) -> Result<MemoryCellRidgeRankOneMutationReceiptV1, MemoryCellRidgeRankOneErrorV1> {
        self.change(
            expected_epoch,
            expected_revision,
            Change::Observe(observation),
        )
    }

    pub fn remove(
        &mut self,
        expected_epoch: Digest32,
        expected_revision: u64,
        identity: Digest32,
    ) -> Result<MemoryCellRidgeRankOneMutationReceiptV1, MemoryCellRidgeRankOneErrorV1> {
        self.change(expected_epoch, expected_revision, Change::Remove(identity))
    }

    /// Original quantizer, hard guards and exact objective checks are reused.
    pub fn propose(
        &self,
        active: &MemoryCellArtifactV1,
        request: &MemoryCellRidgeProposalRequestV1,
    ) -> Result<MemoryCellRidgeProposalV1, MemoryCellRidgeRankOneErrorV1> {
        let started = Instant::now();
        self.require_factor()?;
        let mut proposal = self
            .state
            .propose_with_solver(
                active,
                request,
                MEMORY_CELL_RIDGE_RANK_ONE_PROFILE_V1,
                Some(self.checked_factor_identity()),
                |state| state.solve_with_factor(Some(&self.lower)),
            )
            .map_err(MemoryCellRidgeRankOneErrorV1::Proposal)?;
        let receipt = match &mut proposal {
            MemoryCellRidgeProposalV1::NoUpdate(receipt)
            | MemoryCellRidgeProposalV1::Candidate { receipt, .. } => receipt,
        };
        receipt.total_wall_nanos = started.elapsed().as_nanos();
        Ok(proposal)
    }

    fn change(
        &mut self,
        expected_epoch: Digest32,
        expected_revision: u64,
        change: Change,
    ) -> Result<MemoryCellRidgeRankOneMutationReceiptV1, MemoryCellRidgeRankOneErrorV1> {
        use MemoryCellRidgeRankOneErrorV1 as E;
        let total_started = Instant::now();
        self.require_factor()?;
        let before = self.state.snapshot();
        let clone_started = Instant::now();
        let mut next = self.clone();
        let clone_wall_nanos = clone_started.elapsed().as_nanos();
        let (identity, removal) = match &change {
            Change::Observe(row) => (row.identity, false),
            Change::Remove(identity) => (*identity, true),
        };
        let exact_started = Instant::now();
        let mutation = match change {
            Change::Observe(row) => next.state.observe(expected_epoch, expected_revision, row),
            Change::Remove(identity) => {
                next.state
                    .remove(expected_epoch, expected_revision, identity)
            }
        }
        .map_err(E::State)?;
        let exact_mutation_wall_nanos = exact_started.elapsed().as_nanos();
        let (mut diagonal_steps, mut off_diagonal_steps) = (0, 0);
        let mut factor_update_wall_nanos = 0;
        let mut factor_updated = false;
        if mutation == MemoryCellRidgeMutationV1::Applied {
            let source = if removal { &self.state } else { &next.state };
            let Some(IdentityRecord::Active(row)) = source.identities.get(&identity) else {
                return Err(E::State(MemoryCellRidgeErrorV1::InvalidStatistics));
            };
            if row.observation.weight != 0 {
                let factor_started = Instant::now();
                (diagonal_steps, off_diagonal_steps) = rank_update(
                    &mut next.lower,
                    &row.hidden_q12,
                    row.observation.weight,
                    removal,
                )
                .map_err(E::Solver)?;
                factor_update_wall_nanos = factor_started.elapsed().as_nanos();
                factor_updated = true;
            }
        }
        next.epoch_binding = next.state.epoch_binding;
        next.revision = next.state.revision;
        next.require_factor()?;
        let mut receipt = MemoryCellRidgeRankOneMutationReceiptV1 {
            mutation,
            before,
            after: next.state.snapshot(),
            removal,
            factor_updated,
            diagonal_steps,
            off_diagonal_steps,
            clone_wall_nanos,
            exact_mutation_wall_nanos,
            factor_update_wall_nanos,
            total_wall_nanos: total_started.elapsed().as_nanos(),
        };
        *self = next;
        receipt.total_wall_nanos = total_started.elapsed().as_nanos();
        Ok(receipt)
    }
}

fn finite(value: f64) -> Result<f64, MemoryCellRidgeSolveErrorV1> {
    if value.is_finite() {
        Ok(value)
    } else {
        Err(MemoryCellRidgeSolveErrorV1::NonFinite)
    }
}

/// Operates only on a private candidate factor; caller publishes after success.
fn rank_update(
    lower: &mut [f64],
    features: &[i64],
    weight: u16,
    removal: bool,
) -> Result<(usize, usize), MemoryCellRidgeSolveErrorV1> {
    #[cfg(test)]
    let trace_call =
        super::rank_one_trace::Call::begin(super::rank_one_trace::Operation::RankUpdate);
    use MemoryCellRidgeSolveErrorV1 as E;
    let p = features.len();
    validate_lower(lower, p)?;
    if weight == 0 {
        #[cfg(test)]
        trace_call.complete();
        return Ok((0, 0));
    }
    let root_weight = f64::from(weight).sqrt();
    let mut vector = features
        .iter()
        .map(|value| finite((*value as f64) * root_weight))
        .collect::<Result<Vec<_>, _>>()?;
    let (mut diagonal_steps, mut off_diagonal_steps) = (0, 0);
    for index in 0..p {
        let pivot = lower[index * p + index];
        let r = if removal {
            let squared = finite(pivot * pivot - vector[index] * vector[index])?;
            if squared <= 0.0 {
                return Err(E::NonPositivePivot);
            }
            finite(squared.sqrt())?
        } else {
            finite(pivot.hypot(vector[index]))?
        };
        if r <= 0.0 {
            return Err(E::NonPositivePivot);
        }
        let c = finite(r / pivot)?;
        let s = finite(vector[index] / pivot)?;
        lower[index * p + index] = r;
        diagonal_steps += 1;
        for (row, entry) in vector.iter_mut().enumerate().skip(index + 1) {
            let position = row * p + index;
            let term = finite(s * *entry)?;
            let numerator = if removal {
                finite(lower[position] - term)?
            } else {
                finite(lower[position] + term)?
            };
            lower[position] = finite(numerator / c)?;
            *entry = finite(c * *entry - s * lower[position])?;
            off_diagonal_steps += 1;
        }
    }
    #[cfg(test)]
    trace_call.complete();
    Ok((diagonal_steps, off_diagonal_steps))
}

#[cfg(test)]
#[path = "memory_ridge_rank_one_tests.rs"]
mod tests;
