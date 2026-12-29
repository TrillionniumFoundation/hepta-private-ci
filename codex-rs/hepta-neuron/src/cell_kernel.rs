//! Typed state transitions shared by Cell admission, commit, and journal replay.
//! The default implementation delegates to the unchanged Sparse mechanism.

use std::fmt::Debug;

use codex_hepta_types::Digest32;

use crate::CellExecutionError;
use crate::NeuronRuntimeConfigV1;
use crate::SparseCheckpoint;
use crate::SparseConfig;
use crate::SparseTick;
use crate::sparse::validate_sparse_frontier;
use crate::sparse_tick;

/// The existing canonical tick encoding is independent of checkpoint layout.
/// This alias preserves existing Sparse callers and their encoded bytes.
pub type CellKernelTickV1 = SparseTick;

pub(crate) mod sealed {
    /// Marker limiting the owner to audited built-in transition implementations.
    pub trait Kernel {
        /// Number of real activation coordinates, which may differ from a
        /// versioned coefficient transport's width.
        fn activation_width(&self, transport_width: usize) -> usize {
            transport_width
        }

        /// Unqualified built-in profiles retain abstention even if a caller
        /// supplies permissive legacy calibration thresholds.
        fn requires_abstention(&self) -> bool {
            false
        }

        fn state_schema_digest(&self) -> Option<codex_hepta_types::Digest32> {
            None
        }

        /// A readout contract of the concrete kernel, independent of role.
        fn uses_sparse_checkpoint(&self) -> bool {
            false
        }

        fn role_seal(&self) -> Option<&crate::cell_role::RoleSeal> {
            None
        }
    }
    /// Marker limiting checkpoint creation to those transition implementations.
    pub trait Checkpoint {}
}

/// Only built-in, replayable checkpoint implementations can enter this owner.
pub trait CellCheckpointV1: sealed::Checkpoint + Clone + Debug + Eq {
    fn digest(&self) -> Digest32;
    fn sequence(&self) -> u64;
    fn bounded_encoded_bytes(&self) -> usize;

    /// Consume an already sparse checkpoint. No numerical conversion or
    /// reinterpretation of other checkpoint formats is permitted.
    fn into_sparse_checkpoint(self) -> Result<SparseCheckpoint, CellExecutionError> {
        Err(CellExecutionError::IncompatibleBundle)
    }
}

/// The lineage and clock checked before dispatching an external model request.
#[derive(Clone, Copy, Debug)]
pub struct CellKernelFrontierV1 {
    pub(crate) scope: Digest32,
    pub(crate) objective: Digest32,
    pub(crate) body: Digest32,
    pub(crate) sequence: u64,
    pub(crate) monotonic_micros: u64,
}

/// Bounded numerical readouts consumed by the existing calibrated Cell policy.
/// These values do not carry publication or effect authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellKernelSignalV1 {
    pub(crate) activation_q24: Vec<i64>,
    pub(crate) active_fraction_ppm: u32,
    pub(crate) prediction_error_q24: i64,
    pub(crate) projection_count: u32,
}

/// A frozen kernel configuration determines its checkpoint type. This is sealed
/// so arbitrary host code cannot substitute unvalidated replay semantics.
pub trait CellKernelV1: sealed::Kernel + Clone + Debug + Eq {
    type Checkpoint: CellCheckpointV1;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError>;

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(), CellExecutionError>;

    fn step(
        &self,
        input: &CellKernelTickV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(Self::Checkpoint, CellKernelSignalV1), CellExecutionError>;
}

impl sealed::Checkpoint for SparseCheckpoint {}

impl CellCheckpointV1 for SparseCheckpoint {
    fn into_sparse_checkpoint(self) -> Result<SparseCheckpoint, CellExecutionError> {
        Ok(self)
    }

    fn digest(&self) -> Digest32 {
        self.digest()
    }

    fn sequence(&self) -> u64 {
        self.sequence()
    }

    fn bounded_encoded_bytes(&self) -> usize {
        self.bounded_encoded_bytes()
    }
}

impl sealed::Kernel for SparseConfig {
    fn uses_sparse_checkpoint(&self) -> bool {
        true
    }
}

impl CellKernelV1 for SparseConfig {
    type Checkpoint = SparseCheckpoint;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        runtime
            .validate_native(self)
            .map_err(|_| CellExecutionError::InvalidDefinition)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&SparseCheckpoint>,
    ) -> Result<(), CellExecutionError> {
        validate_sparse_frontier(
            self.digest()
                .map_err(|_| CellExecutionError::InvalidDefinition)?,
            frontier.scope,
            frontier.objective,
            frontier.body,
            frontier.sequence,
            frontier.monotonic_micros,
            previous,
        )
        .map_err(|_| CellExecutionError::StateTransitionRejected)
    }

    fn step(
        &self,
        input: &CellKernelTickV1,
        previous: Option<&SparseCheckpoint>,
    ) -> Result<(SparseCheckpoint, CellKernelSignalV1), CellExecutionError> {
        let (checkpoint, signal) = sparse_tick(self, input, previous)
            .map_err(|_| CellExecutionError::StateTransitionRejected)?;
        Ok((
            checkpoint,
            CellKernelSignalV1 {
                activation_q24: signal.activation_q24,
                active_fraction_ppm: signal.active_fraction_ppm,
                prediction_error_q24: signal.prediction_error_q24,
                projection_count: signal.projection_count,
            },
        ))
    }
}
