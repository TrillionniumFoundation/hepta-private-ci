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
use crate::HcsnRenewalCheckpointV1;
use crate::HcsnRenewalConfigV1;
use crate::NeuronRuntimeConfigV1;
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
    HcsnRenewal(HcsnRenewalConfigV1),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellMixedCheckpointV1 {
    Sparse(Box<SparseCheckpoint>),
    Temporal(Box<TemporalTraceCheckpointV1>),
    TemporalV2(Box<TemporalTraceCheckpointV2>),
    HcsnRenewal(Box<HcsnRenewalCheckpointV1>),
}

impl From<HcsnRenewalConfigV1> for CellMixedKernelV1 {
    fn from(config: HcsnRenewalConfigV1) -> Self {
        Self::HcsnRenewal(config)
    }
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
            Self::Temporal(_) | Self::TemporalV2(_) | Self::HcsnRenewal(_) => {
                Err(CellExecutionError::StateTransitionRejected)
            }
        }
    }

    fn temporal(&self) -> Result<&TemporalTraceCheckpointV1, CellExecutionError> {
        match self {
            Self::Temporal(checkpoint) => Ok(checkpoint),
            Self::Sparse(_) | Self::TemporalV2(_) | Self::HcsnRenewal(_) => {
                Err(CellExecutionError::StateTransitionRejected)
            }
        }
    }

    fn temporal_v2(&self) -> Result<&TemporalTraceCheckpointV2, CellExecutionError> {
        match self {
            Self::TemporalV2(checkpoint) => Ok(checkpoint),
            Self::Sparse(_) | Self::Temporal(_) | Self::HcsnRenewal(_) => {
                Err(CellExecutionError::StateTransitionRejected)
            }
        }
    }

    fn hcsn_renewal(&self) -> Result<&HcsnRenewalCheckpointV1, CellExecutionError> {
        match self {
            Self::HcsnRenewal(checkpoint) => Ok(checkpoint),
            Self::Sparse(_) | Self::Temporal(_) | Self::TemporalV2(_) => {
                Err(CellExecutionError::StateTransitionRejected)
            }
        }
    }
}

impl sealed::Checkpoint for CellMixedCheckpointV1 {}

impl CellCheckpointV1 for CellMixedCheckpointV1 {
    fn into_sparse_checkpoint(self) -> Result<SparseCheckpoint, CellExecutionError> {
        match self {
            Self::Sparse(state) => Ok(*state),
            Self::Temporal(_) | Self::TemporalV2(_) | Self::HcsnRenewal(_) => {
                Err(CellExecutionError::IncompatibleBundle)
            }
        }
    }

    fn digest(&self) -> Digest32 {
        match self {
            Self::Sparse(value) => value.digest(),
            Self::Temporal(value) => value.digest(),
            Self::TemporalV2(value) => value.digest(),
            Self::HcsnRenewal(value) => value.digest(),
        }
    }

    fn sequence(&self) -> u64 {
        match self {
            Self::Sparse(value) => value.sequence(),
            Self::Temporal(value) => value.sequence(),
            Self::TemporalV2(value) => value.sequence(),
            Self::HcsnRenewal(value) => value.sequence(),
        }
    }

    // Only the concrete state enters the existing wire format. The in-memory
    // dispatch discriminant is reconstructed from the bound partition table.
    fn bounded_encoded_bytes(&self) -> usize {
        match self {
            Self::Sparse(value) => value.bounded_encoded_bytes(),
            Self::Temporal(value) => value.bounded_encoded_bytes(),
            Self::TemporalV2(value) => value.bounded_encoded_bytes(),
            Self::HcsnRenewal(value) => value.bounded_encoded_bytes(),
        }
    }
}

impl sealed::Kernel for CellMixedKernelV1 {
    fn activation_width(&self, transport_width: usize) -> usize {
        match self {
            Self::HcsnRenewal(config) => config.activation_width(transport_width),
            Self::Sparse(_) | Self::Temporal(_) | Self::TemporalV2(_) => transport_width,
        }
    }

    fn requires_abstention(&self) -> bool {
        matches!(self, Self::HcsnRenewal(_))
    }

    fn state_schema_digest(&self) -> Option<Digest32> {
        match self {
            Self::HcsnRenewal(config) => config.state_schema_digest(),
            Self::Sparse(_) | Self::Temporal(_) | Self::TemporalV2(_) => None,
        }
    }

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
            Self::HcsnRenewal(config) => config.validate_runtime(runtime),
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
            Self::TemporalV2(config) => config.validate_frontier(
                frontier,
                previous
                    .map(CellMixedCheckpointV1::temporal_v2)
                    .transpose()?,
            ),
            Self::HcsnRenewal(config) => config.validate_frontier(
                frontier,
                previous
                    .map(CellMixedCheckpointV1::hcsn_renewal)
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
            Self::TemporalV2(config) => {
                let old = previous
                    .map(CellMixedCheckpointV1::temporal_v2)
                    .transpose()?;
                let (next, signal) = config.step(input, old)?;
                Ok((CellMixedCheckpointV1::TemporalV2(Box::new(next)), signal))
            }
            Self::HcsnRenewal(config) => {
                let old = previous
                    .map(CellMixedCheckpointV1::hcsn_renewal)
                    .transpose()?;
                let (next, signal) = config.step(input, old)?;
                Ok((CellMixedCheckpointV1::HcsnRenewal(Box::new(next)), signal))
            }
        }
    }
}
