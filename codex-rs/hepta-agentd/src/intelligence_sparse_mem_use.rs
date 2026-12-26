//! An immutable read plan, distinct from both original production operations.

use super::AgentdSparseMemClockSampleV1;
use super::failure;
use codex_hepta_intelligence::CanonicalPortFailureClassV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::canonical_calibrated_request_digest_v1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellSparseMemReadSetQueryV1;
use codex_hepta_types::Digest32;
use std::time::Duration;
use std::time::Instant;

/// Host-retained original context/query/clock binding. It grants neither native
/// execution nor a new operation ID. Fields are immutable outside this module.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdSparseMemReadUseV1 {
    pub(super) query: CellSparseMemReadSetQueryV1,
    pub(super) clock_epoch: Digest32,
    pub(super) deadline_micros: u64,
    identity: Digest32,
}

impl AgentdSparseMemReadUseV1 {
    pub fn new(
        input: &CanonicalPortInputV1,
        template: &CalibratedDecisionRequestV1,
        query: CellSparseMemReadSetQueryV1,
        clock_epoch: Digest32,
        deadline_micros: u64,
    ) -> Result<Self, CellExecutionError> {
        let identity = Self::binding(input, template, &query, clock_epoch, deadline_micros)?;
        Ok(Self {
            query,
            clock_epoch,
            deadline_micros,
            identity,
        })
    }

    pub fn query(&self) -> &CellSparseMemReadSetQueryV1 {
        &self.query
    }

    pub fn clock_epoch(&self) -> Digest32 {
        self.clock_epoch
    }

    pub fn deadline_micros(&self) -> u64 {
        self.deadline_micros
    }

    pub fn identity_digest(&self) -> Digest32 {
        self.identity
    }

    pub(super) fn require_binding(
        &self,
        input: &CanonicalPortInputV1,
        template: &CalibratedDecisionRequestV1,
    ) -> Result<(), CanonicalPortFailureV1> {
        if !Self::binding(
            input,
            template,
            &self.query,
            self.clock_epoch,
            self.deadline_micros,
        )
        .is_ok_and(|identity| identity == self.identity)
        {
            return Err(failure(
                "Sparse/MEM original read-use",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        Ok(())
    }

    fn binding(
        input: &CanonicalPortInputV1,
        template: &CalibratedDecisionRequestV1,
        query: &CellSparseMemReadSetQueryV1,
        clock_epoch: Digest32,
        deadline_micros: u64,
    ) -> Result<Digest32, CellExecutionError> {
        let sparse = &query.sparse.scope;
        let mem = &query.mem.scope;
        let template_digest = canonical_calibrated_request_digest_v1(template)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let values = [
            input.snapshot_digest,
            input.objective_digest,
            input.candidate_set_digest,
            input.predecessor_digest,
            template_digest,
            query.identity_digest()?,
            clock_epoch,
        ];
        if input.stage != CanonicalStageV1::NeuralSignalCollected
            || template.objective_digest != input.objective_digest
            || sparse.run_id != input.run_id
            || mem.run_id != input.run_id
            || sparse.agent_id != mem.agent_id
            || sparse.cell_id == mem.cell_id
            || sparse.principal_digest.is_zero()
            || sparse.principal_digest != mem.principal_digest
            || values.into_iter().any(Digest32::is_zero)
            || deadline_micros == 0
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut bytes = b"hepta.agentd.sparse-mem-read-use.v1\0".to_vec();
        bytes.extend_from_slice(&(input.run_id.as_str().len() as u32).to_be_bytes());
        bytes.extend_from_slice(input.run_id.as_str().as_bytes());
        for value in values {
            bytes.extend_from_slice(value.as_array());
        }
        bytes.extend_from_slice(&deadline_micros.to_be_bytes());
        Ok(Digest32::of_bytes(&bytes))
    }
}

pub(super) struct ReadWindow {
    epoch: Digest32,
    deadline_micros: u64,
    last_micros: u64,
    pub(super) expires_at: Instant,
}

impl ReadWindow {
    pub(super) fn start(
        input: &CanonicalPortInputV1,
        read_use: &AgentdSparseMemReadUseV1,
        clock: &mut impl FnMut() -> AgentdSparseMemClockSampleV1,
    ) -> Result<Self, CanonicalPortFailureV1> {
        let sampled_at = Instant::now();
        let sample = clock();
        if sample.epoch != read_use.clock_epoch {
            return Err(failure(
                "Sparse/MEM clock epoch",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        let remaining = read_use
            .deadline_micros
            .checked_sub(sample.micros)
            .filter(|remaining| *remaining > 0)
            .ok_or_else(|| {
                failure(
                    "expired Sparse/MEM read-use",
                    CanonicalPortFailureClassV1::TimedOut,
                )
            })?;
        if remaining > input.budget_micros {
            return Err(failure(
                "Sparse/MEM original deadline budget",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        let expires_at = sampled_at
            .checked_add(Duration::from_micros(remaining))
            .ok_or_else(|| {
                failure(
                    "Sparse/MEM local expiry",
                    CanonicalPortFailureClassV1::TimedOut,
                )
            })?;
        let mut window = Self {
            epoch: read_use.clock_epoch,
            deadline_micros: read_use.deadline_micros,
            last_micros: sample.micros,
            expires_at,
        };
        window.observe(sample)?;
        Ok(window)
    }

    pub(super) fn observe(
        &mut self,
        sample: AgentdSparseMemClockSampleV1,
    ) -> Result<(), CanonicalPortFailureV1> {
        if sample.epoch != self.epoch || sample.micros < self.last_micros {
            return Err(failure(
                "Sparse/MEM clock changed",
                CanonicalPortFailureClassV1::Rejected,
            ));
        }
        if sample.micros >= self.deadline_micros || Instant::now() >= self.expires_at {
            return Err(failure(
                "late Sparse/MEM read-use",
                CanonicalPortFailureClassV1::TimedOut,
            ));
        }
        self.last_micros = sample.micros;
        Ok(())
    }
}
