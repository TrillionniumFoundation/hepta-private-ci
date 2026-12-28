//! Integer parameter-memory execution through the existing neuron model port.
//!
//! The host supplies an admitted manifest/config and owns source revocation.
//! This module verifies immutable bytes and performs the actual integer model
//! computation. It neither authenticates a trainer nor grants serving authority.
//! Resource byte counts describe owned model and numerical-array storage, not
//! process RSS or allocator overhead. The backend has no forecasting head: its
//! temporal prediction is explicitly zero, and confidence remains the runtime
//! calibration owner's responsibility.

use std::error::Error as StdError;
use std::fmt;
use std::mem::size_of;
use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;

use crate::LocalModelRuntimeReceiptV1;
use crate::NeuronModelError;
use crate::NeuronModelOutputV1;
use crate::NeuronModelPort;
use crate::NeuronModelRequestV1;
use crate::NeuronRuntimeConfigV1;
use crate::canonical_model_output_digest_v1;

#[path = "memory_feedback_gain.rs"]
mod feedback_gain;

pub use feedback_gain::MEMORY_FEEDBACK_ERROR_DENOMINATOR_V1;
pub use feedback_gain::MEMORY_FEEDBACK_GAIN_KAPPA_Q24_V1;
pub use feedback_gain::MEMORY_FEEDBACK_GAIN_PROFILE_V1;
pub use feedback_gain::MemoryFeedbackGainErrorV1;
pub use feedback_gain::MemoryFeedbackGainV1;

#[path = "memory_head_edit.rs"]
mod head_edit;
#[path = "memory_ridge.rs"]
mod ridge;
#[cfg(test)]
#[path = "memory_ridge_trace.rs"]
mod ridge_trace;

pub use ridge::MEMORY_CELL_RIDGE_EXPANSION_PROFILE_V1;
pub use ridge::MEMORY_CELL_RIDGE_PROFILE_V1;
pub use ridge::MEMORY_CELL_RIDGE_RANK_ONE_PROFILE_V1;
pub use ridge::MEMORY_CELL_RIDGE_SOLVER_PROFILE_V1;
pub use ridge::MemoryCellRidgeEpochV1;
pub use ridge::MemoryCellRidgeErrorV1;
pub use ridge::MemoryCellRidgeExpansionErrorV1;
pub use ridge::MemoryCellRidgeExpansionReceiptV1;
pub use ridge::MemoryCellRidgeExpansionRequestV1;
pub use ridge::MemoryCellRidgeExpansionV1;
pub use ridge::MemoryCellRidgeMutationV1;
pub use ridge::MemoryCellRidgeObjectiveV1;
pub use ridge::MemoryCellRidgeObservationV1;
pub use ridge::MemoryCellRidgeProposalErrorV1;
pub use ridge::MemoryCellRidgeProposalReceiptV1;
pub use ridge::MemoryCellRidgeProposalRequestV1;
pub use ridge::MemoryCellRidgeProposalV1;
pub use ridge::MemoryCellRidgeRankOneErrorV1;
pub use ridge::MemoryCellRidgeRankOneInitReceiptV1;
pub use ridge::MemoryCellRidgeRankOneMutationReceiptV1;
pub use ridge::MemoryCellRidgeRankOneStateV1;
pub use ridge::MemoryCellRidgeSnapshotV1;
pub use ridge::MemoryCellRidgeSolveErrorV1;
pub use ridge::MemoryCellRidgeSolveReportV1;
pub use ridge::MemoryCellRidgeStateV1;

pub use head_edit::CompiledMemoryCellEditV1;
pub use head_edit::MEMORY_CELL_EDIT_PROFILE_V1;
pub use head_edit::MemoryCellEditConstraintV1;
pub use head_edit::MemoryCellEditGoalV1;
pub use head_edit::MemoryCellEditRequestV1;
pub use head_edit::MemoryCellIntegerConstraintV1;
pub use head_edit::MemoryCellWeightEditErrorV1;
pub use head_edit::compile_memory_cell_weight_edit_v1;

const Q12: i64 = 4_096;
const Q24: i64 = 1 << 24;
const MAX_DRIVE_Q24: i64 = 8 * Q24;
const MIN_DRIVE_WIDTH: usize = 5;
const HEADER_BYTES: usize = 24;
const MAX_INPUTS: usize = 512;
const MAX_HIDDEN: usize = 1_024;
const MAX_BITS: usize = 32;
const MAX_MANIFEST_BYTES: usize = 32_768;

/// Exact integer arithmetic and serialization contract shared with the writer.
pub const MEMORY_CELL_Q12_PROFILE_V1: &[u8] = b"hepta.memory.hard-tanh.q12.v1:input-round=floor(x*4096+0.5);hidden=clip(floor((dot+2048)/4096),-4096,4096);logit=int64-dot;bit=logit>=0;bit-order=little;weights=int16le;matrix-order=C;bias=last-row";

/// Separate port semantics used by the head-edit drive bound.
pub const MEMORY_CELL_DRIVE_PROFILE_V1: &[u8] = b"hepta.memory.port-drive.q24.v1:raw=int64-logit;clip=[-134217728,134217728];width=max(output_bits,5);padding=zero;prediction=zero";

/// Maximum complete HMCELL3 artifact length; the header is included.
pub const MAX_MEMORY_CELL_ARTIFACT_BYTES: usize =
    HEADER_BYTES + 2 * ((MAX_INPUTS + 1) * MAX_HIDDEN + (MAX_HIDDEN + 1) * MAX_BITS);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MemoryCellModelError {
    InvalidArtifact,
    InvalidManifest,
    BindingMismatch,
    InvalidInput,
}

impl fmt::Display for MemoryCellModelError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for MemoryCellModelError {}

/// Raw parameter output. A bit value is a prediction, not a source revision.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryCellReadoutV1 {
    pub value: u32,
    pub logits_q24: Vec<i64>,
}

/// A frozen-feature head comparison needs identical dimensions and first-layer words.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MemoryCellHeadEditErrorV1 {
    DimensionsDiffer,
    FeatureMapChanged,
}

impl fmt::Display for MemoryCellHeadEditErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for MemoryCellHeadEditErrorV1 {}

/// Uniform coordinate bounds for the same already encoded valid input vector.
///
/// These integer bounds bind the two complete artifacts and arithmetic profile.
/// They do not authorize a source, encoder change, model adoption, or bit value.
/// The port's separate prediction vector remains identically zero.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryCellHeadEditBoundV1 {
    pub source_weights_digest: Digest32,
    pub candidate_weights_digest: Digest32,
    pub quantization_digest: Digest32,
    pub drive_profile_digest: Digest32,
    pub raw_logit_delta_bound_q24: Vec<i64>,
    pub drive_delta_bound_q24: Vec<i64>,
}

/// Owned immutable integer tensors, decoded only after complete-length checks.
#[derive(Clone, Debug)]
pub struct MemoryCellArtifactV1 {
    input_dimension: usize,
    hidden_width: usize,
    output_bits: usize,
    weights: Vec<i16>,
    digest: Digest32,
}

impl MemoryCellArtifactV1 {
    pub fn from_bytes(bytes: &[u8]) -> Result<Self, MemoryCellModelError> {
        #[cfg(test)]
        let trace_call = ridge_trace::Call::begin(ridge_trace::Operation::ArtifactDecode);
        if !(HEADER_BYTES..=MAX_MEMORY_CELL_ARTIFACT_BYTES).contains(&bytes.len())
            || &bytes[..8] != b"HMCELL3\0"
        {
            return Err(MemoryCellModelError::InvalidArtifact);
        }
        let word = |offset: usize| u16::from_le_bytes([bytes[offset], bytes[offset + 1]]) as usize;
        let integer = |offset: usize| {
            u32::from_le_bytes([
                bytes[offset],
                bytes[offset + 1],
                bytes[offset + 2],
                bytes[offset + 3],
            ]) as usize
        };
        let input_dimension = word(10);
        let hidden_width = word(12);
        let output_bits = word(14);
        if word(8) != 1
            || !(1..=MAX_INPUTS).contains(&input_dimension)
            || !(1..=MAX_HIDDEN).contains(&hidden_width)
            || !(1..=MAX_BITS).contains(&output_bits)
            || integer(16) != Q12 as usize
        {
            return Err(MemoryCellModelError::InvalidArtifact);
        }
        // The dimension limits above bound both dot products well within i64.
        let parameters = (input_dimension + 1) * hidden_width + (hidden_width + 1) * output_bits;
        if integer(20) != parameters || bytes.len() != HEADER_BYTES + 2 * parameters {
            return Err(MemoryCellModelError::InvalidArtifact);
        }
        let weights = bytes[HEADER_BYTES..]
            .chunks_exact(2)
            .map(|pair| i16::from_le_bytes([pair[0], pair[1]]))
            .collect();
        let artifact = Self {
            input_dimension,
            hidden_width,
            output_bits,
            weights,
            digest: Digest32::of_bytes(bytes),
        };
        #[cfg(test)]
        trace_call.complete();
        Ok(artifact)
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    pub fn head_digest(&self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.memory.integer-head.v1",
            self.digest.as_array(),
            MEMORY_CELL_Q12_PROFILE_V1,
        ])
    }

    pub fn input_dimension(&self) -> usize {
        self.input_dimension
    }

    pub fn hidden_width(&self) -> usize {
        self.hidden_width
    }

    pub fn output_bits(&self) -> usize {
        self.output_bits
    }

    pub fn output_width(&self) -> usize {
        self.output_bits.max(MIN_DRIVE_WIDTH)
    }

    /// Bound a head-only edit without evaluating a model or using gradients.
    ///
    /// For each output k, |delta logit_k| <= 4096 * sum_j |delta weight_jk|.
    /// The hidden bias row is included. Clamping is nonexpansive and the port
    /// drive range has diameter 16 * Q24; padded coordinates remain zero.
    /// The largest possible raw bound is 275142144000, safely within i64.
    /// A strict source margin greater than its raw bound is sufficient to
    /// certify bit preservation with this symmetric bound. It is not necessary;
    /// a small bound alone does not preserve a bit.
    pub fn head_edit_bound(
        &self,
        candidate: &Self,
    ) -> Result<MemoryCellHeadEditBoundV1, MemoryCellHeadEditErrorV1> {
        if self.input_dimension != candidate.input_dimension
            || self.hidden_width != candidate.hidden_width
            || self.output_bits != candidate.output_bits
        {
            return Err(MemoryCellHeadEditErrorV1::DimensionsDiffer);
        }
        let second = (self.input_dimension + 1) * self.hidden_width;
        if self.weights[..second] != candidate.weights[..second] {
            return Err(MemoryCellHeadEditErrorV1::FeatureMapChanged);
        }
        let raw_logit_delta_bound_q24 = (0..self.output_bits)
            .map(|bit| {
                Q12 * (0..=self.hidden_width)
                    .map(|row| {
                        let index = second + row * self.output_bits + bit;
                        (i64::from(candidate.weights[index]) - i64::from(self.weights[index])).abs()
                    })
                    .sum::<i64>()
            })
            .collect::<Vec<_>>();
        let mut drive_delta_bound_q24 = raw_logit_delta_bound_q24
            .iter()
            .map(|bound| (*bound).min(2 * MAX_DRIVE_Q24))
            .collect::<Vec<_>>();
        drive_delta_bound_q24.resize(self.output_width(), 0);
        Ok(MemoryCellHeadEditBoundV1 {
            source_weights_digest: self.digest,
            candidate_weights_digest: candidate.digest,
            quantization_digest: Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1),
            drive_profile_digest: Digest32::of_bytes(MEMORY_CELL_DRIVE_PROFILE_V1),
            raw_logit_delta_bound_q24,
            drive_delta_bound_q24,
        })
    }

    pub fn predict_q12(
        &self,
        features: &[i16],
    ) -> Result<MemoryCellReadoutV1, MemoryCellModelError> {
        #[cfg(test)]
        let trace_call = ridge_trace::Call::begin(ridge_trace::Operation::FullPredict);
        let hidden = self.hidden_q12(features)?;
        let readout = self.readout_from_hidden_q12(&hidden);
        #[cfg(test)]
        trace_call.complete();
        Ok(readout)
    }

    fn hidden_q12(&self, features: &[i16]) -> Result<Vec<i64>, MemoryCellModelError> {
        #[cfg(test)]
        let trace_call = ridge_trace::Call::begin(ridge_trace::Operation::HiddenFeatures);
        if features.len() != self.input_dimension
            || features
                .iter()
                .any(|value| !(-Q12..=Q12).contains(&i64::from(*value)))
        {
            return Err(MemoryCellModelError::InvalidInput);
        }
        let mut hidden = Vec::with_capacity(self.hidden_width + 1);
        for column in 0..self.hidden_width {
            let bias = i64::from(self.weights[self.input_dimension * self.hidden_width + column]);
            let accumulator =
                features
                    .iter()
                    .enumerate()
                    .fold(Q12 * bias, |sum, (row, feature)| {
                        sum + i64::from(*feature)
                            * i64::from(self.weights[row * self.hidden_width + column])
                    });
            hidden.push(((accumulator + Q12 / 2).div_euclid(Q12)).clamp(-Q12, Q12));
        }
        hidden.push(Q12);
        #[cfg(test)]
        trace_call.complete();
        Ok(hidden)
    }

    // Only called with this artifact's valid hidden vector or after exact
    // first-layer equality has been established by head_edit_bound.
    fn readout_from_hidden_q12(&self, hidden: &[i64]) -> MemoryCellReadoutV1 {
        #[cfg(test)]
        let trace_call = ridge_trace::Call::begin(ridge_trace::Operation::CachedReadout);
        debug_assert_eq!(hidden.len(), self.hidden_width + 1);
        debug_assert_eq!(hidden.last(), Some(&Q12));
        let second = (self.input_dimension + 1) * self.hidden_width;
        let mut logits_q24 = Vec::with_capacity(self.output_bits);
        let mut value = 0;
        for bit in 0..self.output_bits {
            let logit = hidden
                .iter()
                .enumerate()
                .fold(0_i64, |sum, (row, activation)| {
                    sum + *activation
                        * i64::from(self.weights[second + row * self.output_bits + bit])
                });
            if logit >= 0 {
                value |= 1_u32 << bit;
            }
            logits_q24.push(logit);
        }
        #[cfg(test)]
        trace_call.complete();
        MemoryCellReadoutV1 { value, logits_q24 }
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct MemoryManifest {
    schema: String,
    model_id: String,
    generation: u64,
    weights_sha256: String,
    encoder_sha256: String,
    preprocessor_sha256: String,
    source_set_sha256: String,
    input_dimension: usize,
    hidden_width: usize,
    output_bits: usize,
}

/// Real integer model backend for an already selected neuron configuration.
///
/// The caller authenticates runtime/device identities, the selected manifest,
/// source-cut freshness and source authority. This local port verifies artifact
/// and manifest bytes, request generation/tuple, and every numerical bound.
pub struct MemoryCellModelPortV1 {
    artifact: MemoryCellArtifactV1,
    selected: NeuronRuntimeConfigV1,
    source_set_digest: Digest32,
    manifest: Vec<u8>,
}

impl MemoryCellModelPortV1 {
    pub fn from_bytes(
        artifact_bytes: &[u8],
        manifest_bytes: &[u8],
        selected: &NeuronRuntimeConfigV1,
    ) -> Result<Self, MemoryCellModelError> {
        if manifest_bytes.is_empty() || manifest_bytes.len() > MAX_MANIFEST_BYTES {
            return Err(MemoryCellModelError::InvalidManifest);
        }
        let artifact = MemoryCellArtifactV1::from_bytes(artifact_bytes)?;
        let manifest: MemoryManifest = serde_json::from_slice(manifest_bytes)
            .map_err(|_| MemoryCellModelError::InvalidManifest)?;
        let parse_digest = |value: &str| {
            value
                .parse::<Digest32>()
                .map_err(|_| MemoryCellModelError::InvalidManifest)
        };
        let source_set_digest = parse_digest(&manifest.source_set_sha256)?;
        if manifest.schema != "hepta.memory.native-model.v1"
            || source_set_digest.is_zero()
            || manifest.model_id != selected.model_id.as_str()
            || manifest.generation != selected.generation.get()
            || parse_digest(&manifest.weights_sha256)? != artifact.digest()
            || parse_digest(&manifest.encoder_sha256)? != selected.encoder_digest
            || parse_digest(&manifest.preprocessor_sha256)? != selected.preprocessor_digest
            || manifest.input_dimension != artifact.input_dimension
            || manifest.hidden_width != artifact.hidden_width
            || manifest.output_bits != artifact.output_bits
            || Digest32::of_bytes(manifest_bytes) != selected.model_manifest_digest
            || artifact.digest() != selected.weights_digest
            || artifact.head_digest() != selected.head_digest
            || selected.quantization_digest != Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1)
            || selected.input_feature_dimension != artifact.input_dimension
            || selected.state_width != artifact.output_width()
        {
            return Err(MemoryCellModelError::BindingMismatch);
        }
        Ok(Self {
            artifact,
            selected: selected.clone(),
            source_set_digest,
            manifest: manifest_bytes.to_vec(),
        })
    }

    pub fn source_set_digest(&self) -> Digest32 {
        self.source_set_digest
    }

    pub fn predict_q12(
        &self,
        features: &[i16],
    ) -> Result<MemoryCellReadoutV1, MemoryCellModelError> {
        self.artifact.predict_q12(features)
    }
}

impl NeuronModelPort for MemoryCellModelPortV1 {
    fn execute(
        &mut self,
        request: &NeuronModelRequestV1,
    ) -> Result<NeuronModelOutputV1, NeuronModelError> {
        if request.config_id != self.selected.config_id
            || request.generation != self.selected.generation
            || request.model_id != self.selected.model_id
            || request.encoder_digest != self.selected.encoder_digest
            || request.head_digest != self.artifact.head_digest()
            || request.weights_digest != self.artifact.digest()
            || request.expected_output_width != self.artifact.output_width()
            || request.input_digest.is_zero()
            || request.feature_vector_q24.len() != self.artifact.input_dimension
            || request
                .feature_vector_q24
                .iter()
                .any(|value| !(-Q24..=Q24).contains(value))
        {
            return Err(NeuronModelError::Rejected);
        }
        let started = Instant::now();
        let features = request
            .feature_vector_q24
            .iter()
            .map(|value| ((*value + Q12 / 2).div_euclid(Q12)) as i16)
            .collect::<Vec<_>>();
        let readout = self
            .artifact
            .predict_q12(&features)
            .map_err(|_| NeuronModelError::Rejected)?;
        let mut drive_q24 = readout
            .logits_q24
            .iter()
            .map(|value| (*value).clamp(-MAX_DRIVE_Q24, MAX_DRIVE_Q24))
            .collect::<Vec<_>>();
        drive_q24.resize(self.artifact.output_width(), 0);
        let prediction_q24 = vec![0; self.artifact.output_width()];
        let latency_micros = u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX);
        let runtime_receipt = LocalModelRuntimeReceiptV1 {
            model_id: self.selected.model_id.clone(),
            model_manifest_digest: self.selected.model_manifest_digest,
            weights_digest: self.artifact.digest(),
            tokenizer_digest: self.selected.tokenizer_digest,
            preprocessor_digest: self.selected.preprocessor_digest,
            quantization_id: StableId::new("memory.int16.q12.v1")
                .map_err(|_| NeuronModelError::Rejected)?,
            quantization_digest: Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1),
            backend_id: StableId::new("memory.integer.cpu.v1")
                .map_err(|_| NeuronModelError::Rejected)?,
            runtime_digest: self.selected.runtime_digest,
            device_identity_digest: self.selected.device_digest,
            latency_micros,
            resident_bytes: (size_of::<Self>()
                + self.artifact.weights.capacity() * size_of::<i16>()
                + self.manifest.capacity()
                + self.selected.model_id.as_str().len()
                + self.selected.config_id.as_str().len()) as u64,
        };
        let output_digest =
            canonical_model_output_digest_v1(&drive_q24, &prediction_q24, &runtime_receipt)
                .map_err(|_| NeuronModelError::Rejected)?;
        let transient_allocation_bytes = ((self.artifact.hidden_width
            + 1
            + readout.logits_q24.capacity()
            + drive_q24.capacity()
            + prediction_q24.capacity())
            * size_of::<i64>()
            + features.capacity() * size_of::<i16>())
            as u64;
        Ok(NeuronModelOutputV1 {
            encoder_digest: self.selected.encoder_digest,
            head_digest: self.artifact.head_digest(),
            output_digest,
            drive_q24,
            prediction_q24,
            queue_age_micros: 0,
            transient_allocation_bytes,
            runtime_receipt,
        })
    }
}

#[cfg(test)]
#[path = "memory_model_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "memory_head_comparison_tests.rs"]
mod head_comparison;
