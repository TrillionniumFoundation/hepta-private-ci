//! One journal may carry a different audited kernel in each partition.
//! This dispatch layer preserves the underlying config and state digests.
//! The journal still replays each tick through the originally bound kernel.

use codex_hepta_types::Digest32;

use crate::CellCheckpointV1;
use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::NeuronRuntimeConfigV1;
use crate::PhaseBeliefCheckpointV1;
use crate::PhaseBeliefConfigV1;
use crate::PhasePairProgramCheckpointV1;
use crate::PhasePairProgramConfigV1;
use crate::ProgramCellCheckpointV1;
use crate::ProgramCellConfigV1;
use crate::SparseCheckpoint;
use crate::SparseConfig;
use crate::TemporalTraceCheckpointV1;
use crate::TemporalTraceCheckpointV2;
use crate::TemporalTraceConfigV1;
use crate::TemporalTraceConfigV2;
use crate::cell_kernel::sealed;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellMixedKernelV1 {
    Sparse(Box<SparseConfig>),
    Temporal(TemporalTraceConfigV1),
    TemporalV2(TemporalTraceConfigV2),
    Program(Box<ProgramCellConfigV1>),
    PhaseBelief(Box<PhaseBeliefConfigV1>),
    PhasePairProgram(Box<PhasePairProgramConfigV1>),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellMixedCheckpointV1 {
    Sparse(Box<SparseCheckpoint>),
    Temporal(Box<TemporalTraceCheckpointV1>),
    TemporalV2(Box<TemporalTraceCheckpointV2>),
    Program(Box<ProgramCellCheckpointV1>),
    PhaseBelief(Box<PhaseBeliefCheckpointV1>),
    PhasePairProgram(Box<PhasePairProgramCheckpointV1>),
}

impl From<SparseConfig> for CellMixedKernelV1 {
    fn from(config: SparseConfig) -> Self {
        Self::Sparse(Box::new(config))
    }
}

impl From<TemporalTraceConfigV1> for CellMixedKernelV1 {
    fn from(config: TemporalTraceConfigV1) -> Self {
        Self::Temporal(config)
    }
}

impl From<TemporalTraceConfigV2> for CellMixedKernelV1 {
    fn from(config: TemporalTraceConfigV2) -> Self {
        Self::TemporalV2(config)
    }
}

impl From<ProgramCellConfigV1> for CellMixedKernelV1 {
    fn from(config: ProgramCellConfigV1) -> Self {
        Self::Program(Box::new(config))
    }
}

impl From<PhaseBeliefConfigV1> for CellMixedKernelV1 {
    fn from(config: PhaseBeliefConfigV1) -> Self {
        Self::PhaseBelief(Box::new(config))
    }
}

impl From<PhasePairProgramConfigV1> for CellMixedKernelV1 {
    fn from(config: PhasePairProgramConfigV1) -> Self {
        Self::PhasePairProgram(Box::new(config))
    }
}

impl<K> CellDefinitionV1<K>
where
    K: CellKernelV1 + Into<CellMixedKernelV1>,
{
    /// Assemble the table before binding the role. No kernel switch is allowed
    /// within a partition. Explicitly retain the original calibration and costs.
    pub fn into_mixed(self) -> CellDefinitionV1<CellMixedKernelV1> {
        CellDefinitionV1 {
            cell_id: self.cell_id,
            bundle_digest: self.bundle_digest,
            state_schema_digest: self.state_schema_digest,
            runtime: self.runtime,
            native: self.native.into(),
            candidates: self.candidates,
            max_input_bytes: self.max_input_bytes,
            max_queue_age_micros: self.max_queue_age_micros,
            max_resident_bytes: self.max_resident_bytes,
        }
    }
}

impl CellMixedCheckpointV1 {
    fn sparse(&self) -> Result<&SparseCheckpoint, CellExecutionError> {
        match self {
            Self::Sparse(checkpoint) => Ok(checkpoint),
            Self::Temporal(_)
            | Self::TemporalV2(_)
            | Self::Program(_)
            | Self::PhaseBelief(_)
            | Self::PhasePairProgram(_) => Err(CellExecutionError::StateTransitionRejected),
        }
    }

    fn temporal(&self) -> Result<&TemporalTraceCheckpointV1, CellExecutionError> {
        match self {
            Self::Temporal(checkpoint) => Ok(checkpoint),
            Self::Sparse(_)
            | Self::TemporalV2(_)
            | Self::Program(_)
            | Self::PhaseBelief(_)
            | Self::PhasePairProgram(_) => Err(CellExecutionError::StateTransitionRejected),
        }
    }

    fn temporal_v2(&self) -> Result<&TemporalTraceCheckpointV2, CellExecutionError> {
        match self {
            Self::TemporalV2(checkpoint) => Ok(checkpoint),
            Self::Sparse(_)
            | Self::Temporal(_)
            | Self::Program(_)
            | Self::PhaseBelief(_)
            | Self::PhasePairProgram(_) => Err(CellExecutionError::StateTransitionRejected),
        }
    }

    fn program(&self) -> Result<&ProgramCellCheckpointV1, CellExecutionError> {
        match self {
            Self::Program(checkpoint) => Ok(checkpoint),
            Self::Sparse(_)
            | Self::Temporal(_)
            | Self::TemporalV2(_)
            | Self::PhaseBelief(_)
            | Self::PhasePairProgram(_) => Err(CellExecutionError::StateTransitionRejected),
        }
    }

    fn phase_belief(&self) -> Result<&PhaseBeliefCheckpointV1, CellExecutionError> {
        match self {
            Self::PhaseBelief(checkpoint) => Ok(checkpoint),
            Self::Sparse(_)
            | Self::Temporal(_)
            | Self::TemporalV2(_)
            | Self::Program(_)
            | Self::PhasePairProgram(_) => Err(CellExecutionError::StateTransitionRejected),
        }
    }

    fn phase_pair_program(&self) -> Result<&PhasePairProgramCheckpointV1, CellExecutionError> {
        match self {
            Self::PhasePairProgram(checkpoint) => Ok(checkpoint),
            Self::Sparse(_)
            | Self::Temporal(_)
            | Self::TemporalV2(_)
            | Self::Program(_)
            | Self::PhaseBelief(_) => Err(CellExecutionError::StateTransitionRejected),
        }
    }
}

impl sealed::Checkpoint for CellMixedCheckpointV1 {}

impl CellCheckpointV1 for CellMixedCheckpointV1 {
    fn as_phase_pair_checkpoint(
        &self,
    ) -> Result<&PhasePairProgramCheckpointV1, CellExecutionError> {
        match self {
            Self::PhasePairProgram(checkpoint) => Ok(checkpoint),
            Self::Sparse(_)
            | Self::Temporal(_)
            | Self::TemporalV2(_)
            | Self::Program(_)
            | Self::PhaseBelief(_) => Err(CellExecutionError::IncompatibleBundle),
        }
    }

    fn into_sparse_checkpoint(self) -> Result<SparseCheckpoint, CellExecutionError> {
        match self {
            Self::Sparse(state) => Ok(*state),
            Self::Temporal(_)
            | Self::TemporalV2(_)
            | Self::Program(_)
            | Self::PhaseBelief(_)
            | Self::PhasePairProgram(_) => Err(CellExecutionError::IncompatibleBundle),
        }
    }

    fn digest(&self) -> Digest32 {
        match self {
            Self::Sparse(value) => value.digest(),
            Self::Temporal(value) => value.digest(),
            Self::TemporalV2(value) => value.digest(),
            Self::Program(value) => value.digest(),
            Self::PhaseBelief(value) => value.digest(),
            Self::PhasePairProgram(value) => value.digest(),
        }
    }

    fn sequence(&self) -> u64 {
        match self {
            Self::Sparse(value) => value.sequence(),
            Self::Temporal(value) => value.sequence(),
            Self::TemporalV2(value) => value.sequence(),
            Self::Program(value) => value.sequence(),
            Self::PhaseBelief(value) => value.sequence(),
            Self::PhasePairProgram(value) => value.sequence(),
        }
    }

    // Only the concrete state enters the existing wire format. The in-memory
    // dispatch discriminant is reconstructed from the bound partition table.
    fn bounded_encoded_bytes(&self) -> usize {
        match self {
            Self::Sparse(value) => value.bounded_encoded_bytes(),
            Self::Temporal(value) => value.bounded_encoded_bytes(),
            Self::TemporalV2(value) => value.bounded_encoded_bytes(),
            Self::Program(value) => value.bounded_encoded_bytes(),
            Self::PhaseBelief(value) => value.bounded_encoded_bytes(),
            Self::PhasePairProgram(value) => value.bounded_encoded_bytes(),
        }
    }
}

impl sealed::Kernel for CellMixedKernelV1 {
    fn uses_sparse_checkpoint(&self) -> bool {
        matches!(self, Self::Sparse(_))
    }
}

impl CellKernelV1 for CellMixedKernelV1 {
    type Checkpoint = CellMixedCheckpointV1;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        match self {
            Self::Sparse(config) => config.validate_runtime(runtime),
            Self::Temporal(config) => config.validate_runtime(runtime),
            Self::TemporalV2(config) => config.validate_runtime(runtime),
            Self::Program(config) => config.validate_runtime(runtime),
            Self::PhaseBelief(config) => config.validate_runtime(runtime),
            Self::PhasePairProgram(config) => config.validate_runtime(runtime),
        }
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(), CellExecutionError> {
        match self {
            Self::Sparse(config) => config.validate_frontier(
                frontier,
                previous.map(CellMixedCheckpointV1::sparse).transpose()?,
            ),
            Self::Temporal(config) => config.validate_frontier(
                frontier,
                previous.map(CellMixedCheckpointV1::temporal).transpose()?,
            ),
            Self::Program(config) => config.validate_frontier(
                frontier,
                previous.map(CellMixedCheckpointV1::program).transpose()?,
            ),
            Self::PhaseBelief(config) => config.validate_frontier(
                frontier,
                previous
                    .map(CellMixedCheckpointV1::phase_belief)
                    .transpose()?,
            ),
            Self::PhasePairProgram(config) => config.validate_frontier(
                frontier,
                previous
                    .map(CellMixedCheckpointV1::phase_pair_program)
                    .transpose()?,
            ),
            Self::TemporalV2(config) => config.validate_frontier(
                frontier,
                previous
                    .map(CellMixedCheckpointV1::temporal_v2)
                    .transpose()?,
            ),
        }
    }

    fn step(
        &self,
        input: &CellKernelTickV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(Self::Checkpoint, CellKernelSignalV1), CellExecutionError> {
        match self {
            Self::Sparse(config) => {
                let old = previous.map(CellMixedCheckpointV1::sparse).transpose()?;
                let (next, signal) = config.step(input, old)?;
                Ok((CellMixedCheckpointV1::Sparse(Box::new(next)), signal))
            }
            Self::Temporal(config) => {
                let old = previous.map(CellMixedCheckpointV1::temporal).transpose()?;
                let (next, signal) = config.step(input, old)?;
                Ok((CellMixedCheckpointV1::Temporal(Box::new(next)), signal))
            }
            Self::Program(config) => {
                let old = previous.map(CellMixedCheckpointV1::program).transpose()?;
                let (next, signal) = config.step(input, old)?;
                Ok((CellMixedCheckpointV1::Program(Box::new(next)), signal))
            }
            Self::PhaseBelief(config) => {
                let old = previous
                    .map(CellMixedCheckpointV1::phase_belief)
                    .transpose()?;
                let (next, signal) = config.step(input, old)?;
                Ok((CellMixedCheckpointV1::PhaseBelief(Box::new(next)), signal))
            }
            Self::PhasePairProgram(config) => {
                let old = previous
                    .map(CellMixedCheckpointV1::phase_pair_program)
                    .transpose()?;
                let (next, signal) = config.step(input, old)?;
                Ok((
                    CellMixedCheckpointV1::PhasePairProgram(Box::new(next)),
                    signal,
                ))
            }
            Self::TemporalV2(config) => {
                let old = previous
                    .map(CellMixedCheckpointV1::temporal_v2)
                    .transpose()?;
                let (next, signal) = config.step(input, old)?;
                Ok((CellMixedCheckpointV1::TemporalV2(Box::new(next)), signal))
            }
        }
    }
}
