//! Full-state Gaussian transitions run in an original owned worker, never in
//! the journal's synchronous tick/replay path.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CellExecutionError;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::GaussianPairwiseRequestV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_gaussian_checkpoint::CellGaussianCheckpointV1;
use crate::cell_gaussian_checkpoint::CellGaussianTransitionV1;
use crate::cell_gaussian_journal_types::CellGaussianWorkerBindingV1;
use crate::cell_kernel::sealed;

/// A frozen numeric configuration. The original artifacts/selection owner must
/// authenticate its complete model and runtime before admitting a definition.
/// This constructor does not verify learned parameters or authorize adoption.
#[derive(Clone, Eq, PartialEq)]
pub struct CellGaussianKernelV1 {
    model: Box<[u8]>,
    generation: Generation,
    normalization: Digest32,
    runtime: Digest32,
    worker: CellGaussianWorkerBindingV1,
}

impl std::fmt::Debug for CellGaussianKernelV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("CellGaussianKernelV1")
            .field("digest", &self.digest())
            .field("generation", &self.generation)
            .finish()
    }
}

impl CellGaussianKernelV1 {
    pub fn capture(
        model: &[u8],
        generation: Generation,
        normalization: Digest32,
        runtime: Digest32,
        worker: CellGaussianWorkerBindingV1,
    ) -> Result<Self, CellExecutionError> {
        if normalization.is_zero()
            || runtime.is_zero()
            || worker.worker_digest.is_zero()
            || worker.archive_digest.is_zero()
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        GaussianPairwiseRequestV1::seed(model, generation.get())
            .map_err(|_| CellExecutionError::InvalidDefinition)?;
        Ok(Self {
            model: model.into(),
            generation,
            normalization,
            runtime,
            worker,
        })
    }

    pub fn complete_model_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.model)
    }

    pub fn generation(&self) -> Generation {
        self.generation
    }

    pub fn digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell.gaussian.full-state.v1".to_vec();
        for value in [
            self.complete_model_digest(),
            self.normalization,
            self.runtime,
            self.worker.worker_digest,
            self.worker.archive_digest,
        ] {
            bytes.extend_from_slice(value.as_array());
        }
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        Digest32::of_bytes(&bytes)
    }

    /// Content compatibility only; no arithmetic, clock or adoption authority.
    pub(crate) fn check_prior_successor(&self, target: &Self) -> Result<(), CellExecutionError> {
        if self.generation.get().checked_add(1) != Some(target.generation.get())
            || self.normalization != target.normalization
            || self.runtime != target.runtime
            || self.worker != target.worker
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        Ok(())
    }

    pub(crate) fn model(&self) -> &[u8] {
        &self.model
    }
}

impl sealed::Kernel for CellGaussianKernelV1 {}

impl CellKernelV1 for CellGaussianKernelV1 {
    type Checkpoint = CellGaussianCheckpointV1;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        if runtime.input_feature_dimension != 1
            || runtime.weights_digest != self.complete_model_digest()
            || runtime.runtime_digest != self.runtime
            || runtime.resource_envelope.checkpoint_bytes
                < crate::cell_gaussian_checkpoint::CHECKPOINT_BYTES as u64
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        // Two small readout ports do not replace the 2,178-word checkpoint.
        runtime
            .validate_kernel_binding(
                self.generation,
                self.complete_model_digest(),
                self.normalization,
                Ok(self.digest()),
                /*state_width*/ 2,
            )
            .map_err(|_| CellExecutionError::InvalidDefinition)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(), CellExecutionError> {
        if frontier.scope.is_zero()
            || frontier.objective.is_zero()
            || frontier.body.is_zero()
            || frontier.monotonic_micros == 0
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        match previous {
            Some(previous) => previous.check_frontier(self, frontier),
            None if frontier.sequence == 1 => Ok(()),
            None => Err(CellExecutionError::StateTransitionRejected),
        }
    }

    fn step(
        &self,
        _input: &CellKernelTickV1,
        _previous: Option<&Self::Checkpoint>,
    ) -> Result<(Self::Checkpoint, CellKernelSignalV1), CellExecutionError> {
        Err(CellExecutionError::IncompatibleBundle)
    }

    fn gaussian_worker_binding(&self) -> Option<CellGaussianWorkerBindingV1> {
        Some(self.worker)
    }

    fn gaussian_request(
        &self,
        frontier: &CellKernelFrontierV1,
        transition: CellGaussianTransitionV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<GaussianPairwiseRequestV1, CellExecutionError> {
        self.validate_frontier(frontier, previous)?;
        self.request(transition, previous)
    }

    fn gaussian_checkpoint(
        &self,
        frontier: &CellKernelFrontierV1,
        input_digest: Digest32,
        transition: CellGaussianTransitionV1,
        previous: Option<&Self::Checkpoint>,
        output: &[u8],
    ) -> Result<Self::Checkpoint, CellExecutionError> {
        CellGaussianCheckpointV1::from_admitted_output(
            self,
            frontier,
            input_digest,
            transition,
            previous,
            output,
        )
    }
}
