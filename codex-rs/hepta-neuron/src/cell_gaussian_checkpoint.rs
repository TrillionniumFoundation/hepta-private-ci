//! Complete Gaussian state for the original typed Cell owner. Small readout
//! ports do not replace this model, posterior or Cell lineage.

use codex_hepta_types::Digest32;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::CellKernelFrontierV1;
use crate::CellKernelV1;
use crate::GaussianPairwiseForecastRequestV1;
use crate::GaussianPairwiseFrameV1;
use crate::GaussianPairwiseObservationV1;
use crate::GaussianPairwiseRequestV1;
use crate::cell_gaussian_kernel::CellGaussianKernelV1;
use crate::cell_kernel::sealed;

#[path = "cell_gaussian_migration_checkpoint.rs"]
mod migration;
pub(crate) use migration::GaussianMigrationCheckpointInputV1;

const MAGIC: &[u8; 8] = b"HPTAGC01";
const HEADER_BYTES: usize = 216;
const MODEL_BYTES: usize = 1712;
const FRAME_BYTES: usize = 17584;
pub(crate) const CHECKPOINT_BYTES: usize = HEADER_BYTES + MODEL_BYTES + FRAME_BYTES;

/// Seed consumes no observation. Observe follows the current retained full
/// frame; neither operation accepts a caller-supplied prior posterior.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellGaussianTransitionV1 {
    Seed,
    Observe(GaussianPairwiseObservationV1),
}

/// All 2,178 posterior words and all 1,712 model bytes, with Cell lineage.
/// Fields and durable decoding are private; the original journal authenticates
/// a complete return before installation. Numeric binding alone is not provenance.
#[derive(Clone, Eq, PartialEq)]
pub struct CellGaussianCheckpointV1 {
    bytes: Box<[u8]>,
    frame: GaussianPairwiseFrameV1,
}

impl std::fmt::Debug for CellGaussianCheckpointV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("CellGaussianCheckpointV1")
            .field("digest", &self.digest())
            .field("sequence", &self.sequence())
            .field("frame", &self.frame)
            .finish()
    }
}

impl CellGaussianCheckpointV1 {
    /// Internal full-state bytes for the explicit genesis codec; not an import.
    pub(crate) fn retained_bytes(&self) -> &[u8] {
        &self.bytes
    }

    pub fn numeric_frame(&self) -> &GaussianPairwiseFrameV1 {
        &self.frame
    }

    pub fn complete_model_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.bytes[HEADER_BYTES..HEADER_BYTES + MODEL_BYTES])
    }

    pub(crate) fn previous_checkpoint_digest(&self) -> Digest32 {
        digest(&self.bytes, 168)
    }

    pub fn monotonic_micros(&self) -> u64 {
        word(&self.bytes, 208)
    }

    /// Capture a next-observation request from this exact full checkpoint.
    /// Currentness, the fixed worker and final use still belong to the owner.
    pub fn forecast_request(
        &self,
    ) -> Result<GaussianPairwiseForecastRequestV1, CellExecutionError> {
        GaussianPairwiseForecastRequestV1::capture(
            &self.bytes[HEADER_BYTES..HEADER_BYTES + MODEL_BYTES],
            &self.frame,
        )
        .map_err(|_| CellExecutionError::StateTransitionRejected)
    }

    pub(crate) fn check_frontier(
        &self,
        kernel: &CellGaussianKernelV1,
        frontier: &CellKernelFrontierV1,
    ) -> Result<(), CellExecutionError> {
        if digest(&self.bytes, 8) != kernel.digest()
            || digest(&self.bytes, 40) != frontier.scope
            || digest(&self.bytes, 72) != frontier.objective
            || digest(&self.bytes, 104) != frontier.body
            || self.sequence().checked_add(1) != Some(frontier.sequence)
            || frontier.monotonic_micros <= self.monotonic_micros()
            || self.frame.generation() != kernel.generation().get()
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(())
    }

    /// Decode retained bytes without numerical replay. The original journal's
    /// witness and full record binding are required before making them current.
    pub(crate) fn decode_retained(
        kernel: &CellGaussianKernelV1,
        bytes: &[u8],
    ) -> Result<Self, CellExecutionError> {
        if bytes.len() != CHECKPOINT_BYTES
            || &bytes[..8] != MAGIC
            || digest(bytes, 8) != kernel.digest()
            || [40, 72, 104, 136]
                .into_iter()
                .any(|offset| digest(bytes, offset).is_zero())
            || bytes[HEADER_BYTES..HEADER_BYTES + MODEL_BYTES] != *kernel.model()
            || word(bytes, 208) == 0
        {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let frame = GaussianPairwiseFrameV1::decode_numeric(&bytes[HEADER_BYTES + MODEL_BYTES..])
            .map_err(|_| CellExecutionError::JournalCorrupt)?;
        if frame.generation() != kernel.generation().get()
            || frame.sequence().checked_add(1) != Some(word(bytes, 200))
            || frame.sequence() != frame.cursor()
            || (frame.cursor() == 0) != digest(bytes, 168).is_zero()
            || frame.as_bytes()[32..64] != kernel.model()[32..64]
        {
            return Err(CellExecutionError::JournalCorrupt);
        }
        Ok(Self {
            bytes: bytes.into(),
            frame,
        })
    }

    /// The caller first validates the original owned worker's complete normal
    /// return. This validates binding and format, not execution provenance.
    pub(crate) fn from_admitted_output(
        kernel: &CellGaussianKernelV1,
        frontier: &CellKernelFrontierV1,
        input_digest: Digest32,
        transition: CellGaussianTransitionV1,
        previous: Option<&Self>,
        output: &[u8],
    ) -> Result<Self, CellExecutionError> {
        kernel.validate_frontier(frontier, previous)?;
        if input_digest.is_zero() {
            return Err(CellExecutionError::InvalidInput);
        }
        let request = kernel.request(transition, previous)?;
        let frame = request
            .decode_output(output)
            .map_err(|_| CellExecutionError::StateTransitionRejected)?;
        let mut bytes = Vec::with_capacity(CHECKPOINT_BYTES);
        bytes.extend_from_slice(MAGIC);
        for value in [
            kernel.digest(),
            frontier.scope,
            frontier.objective,
            frontier.body,
            input_digest,
            previous.map_or(Digest32::ZERO, CellCheckpointV1::digest),
        ] {
            bytes.extend_from_slice(value.as_array());
        }
        bytes.extend_from_slice(&frontier.sequence.to_be_bytes());
        bytes.extend_from_slice(&frontier.monotonic_micros.to_be_bytes());
        bytes.extend_from_slice(kernel.model());
        bytes.extend_from_slice(frame.as_bytes());
        Self::decode_retained(kernel, &bytes)
    }
}

impl CellGaussianKernelV1 {
    pub(crate) fn request(
        &self,
        transition: CellGaussianTransitionV1,
        previous: Option<&CellGaussianCheckpointV1>,
    ) -> Result<GaussianPairwiseRequestV1, CellExecutionError> {
        let request = match (transition, previous) {
            (CellGaussianTransitionV1::Seed, None) => {
                GaussianPairwiseRequestV1::seed(self.model(), self.generation().get())
            }
            (CellGaussianTransitionV1::Observe(observation), Some(previous)) => {
                GaussianPairwiseRequestV1::step(self.model(), &previous.frame, observation)
            }
            (CellGaussianTransitionV1::Seed, Some(_))
            | (CellGaussianTransitionV1::Observe(_), None) => {
                return Err(CellExecutionError::StateTransitionRejected);
            }
        };
        request.map_err(|_| CellExecutionError::StateTransitionRejected)
    }
}

impl sealed::Checkpoint for CellGaussianCheckpointV1 {}

impl CellCheckpointV1 for CellGaussianCheckpointV1 {
    fn digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.bytes)
    }

    fn sequence(&self) -> u64 {
        word(&self.bytes, 200)
    }

    fn bounded_encoded_bytes(&self) -> usize {
        self.bytes.len()
    }
}

fn digest(bytes: &[u8], offset: usize) -> Digest32 {
    let mut value = [0; 32];
    value.copy_from_slice(&bytes[offset..offset + 32]);
    Digest32::from_array(value)
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_be_bytes(value)
}
