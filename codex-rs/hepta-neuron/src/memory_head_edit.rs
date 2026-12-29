//! Quantized proposals for the existing integer memory head.
//!
//! The original encoder and first layer are frozen. The affine compiler works
//! in normalized real units; acceptance is decided again with actual integer
//! logits and a whole-head integer drift bound. These proposals grant no source,
//! serving, objective, or model-adoption authority.

use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;

use super::HEADER_BYTES;
use super::MEMORY_CELL_DRIVE_PROFILE_V1;
use super::MEMORY_CELL_Q12_PROFILE_V1;
use super::MemoryCellArtifactV1;
use super::MemoryCellHeadEditBoundV1;
use super::MemoryCellHeadEditErrorV1;
use super::MemoryCellModelError;
use super::Q12;
use super::Q24;
use crate::AffineEditConstraintV1;
use crate::AffineEditGoalV1;
use crate::CompiledAffineEditV1;
use crate::FrozenAffineHeadV1;
use crate::WeightDecoderV1;
use crate::WeightEditBindingV1;
use crate::WeightEditErrorV1;
use crate::WeightOutputGroupV1;
use crate::WeightTargetV1;
use crate::compile_affine_weight_edit_v1;

const MAX_EDIT_HIDDEN: usize = 256;
const MAX_EDIT_BITS: usize = 16;
const MAX_EDIT_ROWS: usize = 512;

/// Weight rounding and row-verification semantics, separate from inference.
pub const MEMORY_CELL_EDIT_PROFILE_V1: &[u8] = b"hepta.memory.quantized-head-edit.v1:hidden=original-q12;affine-feature=hidden/4096;affine-weight=word/4096;affine-target=logit/16777216;weight-round=half-up-exact-half-threshold;i16-overflow=reject;preserve-logits=exact;replace-logits=declared-integer-tolerance;whole-head-drift=integer;max-hidden=256;max-bits=16;max-rows=512";

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum MemoryCellEditGoalV1 {
    /// Absolute integer logits; the declared tolerance does not preserve bits.
    ReplaceLogitsQ24(Vec<i64>),
    /// Exactly retain all integer logits on this input, including zero margins.
    PreserveLogits,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryCellEditConstraintV1 {
    pub input_q12: Vec<i16>,
    pub goal: MemoryCellEditGoalV1,
}

#[derive(Clone, Debug, PartialEq)]
pub struct MemoryCellEditRequestV1 {
    /// Declared upstream identity; the consuming owner must authenticate it.
    pub encoder_digest: Digest32,
    pub objective_digest: Digest32,
    pub constraints: Vec<MemoryCellEditConstraintV1>,
    /// Checked on both the float proposal and represented quantized parameters.
    pub maximum_delta_l2: f64,
    pub maximum_raw_logit_delta_q24: i64,
    /// Applies to replacement rows only. Preservation always requires zero.
    pub maximum_constraint_residual_q24: i64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryCellIntegerConstraintV1 {
    pub input_digest: Digest32,
    pub source_logits_q24: Vec<i64>,
    pub target_logits_q24: Vec<i64>,
    pub candidate_logits_q24: Vec<i64>,
    pub source_value: u32,
    pub candidate_value: u32,
    pub maximum_absolute_residual_q24: i64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct CompiledMemoryCellEditV1 {
    pub request_digest: Digest32,
    pub edit_profile_digest: Digest32,
    pub candidate_artifact: Vec<u8>,
    pub float_proposal: CompiledAffineEditV1,
    pub quantized_delta_l2: f64,
    pub head_bound: MemoryCellHeadEditBoundV1,
    pub integer_constraints: Vec<MemoryCellIntegerConstraintV1>,
    pub maximum_integer_residual_q24: i64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum MemoryCellWeightEditErrorV1 {
    UnsupportedShape,
    InvalidRequest,
    Input(MemoryCellModelError),
    Affine(WeightEditErrorV1),
    QuantizationRange,
    QuantizedTrustRegion,
    Candidate(MemoryCellModelError),
    HeadBound(MemoryCellHeadEditErrorV1),
    DriftBudget,
    IntegerResidual,
}

impl fmt::Display for MemoryCellWeightEditErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for MemoryCellWeightEditErrorV1 {}

/// Compile and validate a complete immutable integer candidate without BP.
///
/// Hidden features are computed from the supplied original artifact. The QR
/// minimum-norm statement concerns real arithmetic; rounding does not solve an
/// integer optimization problem. Exact preservation covers the supplied rows.
/// Full representation learning and matched-quality total training cost are
/// outside this head operation. The owner must revalidate all source identities
/// and complete candidate bytes before any independent adoption decision.
pub fn compile_memory_cell_weight_edit_v1(
    artifact: &MemoryCellArtifactV1,
    request: &MemoryCellEditRequestV1,
) -> Result<CompiledMemoryCellEditV1, MemoryCellWeightEditErrorV1> {
    let prepared = prepare_memory_cell_edit(artifact, request)?;
    let float_proposal = compile_affine_weight_edit_v1(
        &prepared.head,
        &prepared.affine_rows,
        request.maximum_delta_l2,
    )
    .map_err(MemoryCellWeightEditErrorV1::Affine)?;
    let finished = finalize_memory_cell_edit(
        artifact,
        request,
        prepared,
        &float_proposal.parameters,
        |event| match event {
            FinalizationEvent::CandidateBytes(bytes) => debug_assert!(!bytes.is_empty()),
            FinalizationEvent::HeadBound(bound) => {
                debug_assert_eq!(bound.raw_logit_delta_bound_q24.len(), artifact.output_bits);
            }
            FinalizationEvent::IntegerRow(row) => {
                debug_assert_eq!(row.source_logits_q24.len(), artifact.output_bits);
                debug_assert_eq!(row.candidate_logits_q24.len(), row.target_logits_q24.len());
            }
        },
    )?;
    Ok(CompiledMemoryCellEditV1 {
        request_digest: finished.request_digest,
        edit_profile_digest: finished.edit_profile_digest,
        candidate_artifact: finished.candidate_artifact,
        float_proposal,
        quantized_delta_l2: finished.quantized_delta_l2,
        head_bound: finished.head_bound,
        integer_constraints: finished.integer_constraints,
        maximum_integer_residual_q24: finished.maximum_integer_residual_q24,
    })
}

type IntegerEditRow = (
    Digest32,
    Vec<i64>,
    super::MemoryCellReadoutV1,
    Vec<i64>,
    i64,
);

/// Private immutable preparation shared with the finite experiment. No permit.
pub(super) struct PreparedMemoryCellEditV1 {
    pub(super) head: FrozenAffineHeadV1,
    pub(super) affine_rows: Vec<AffineEditConstraintV1>,
    integer_rows: Vec<IntegerEditRow>,
    request_bytes: Vec<u8>,
    edit_profile_digest: Digest32,
}

/// Integer validation result, deliberately separate from a QR proposal.
pub(super) struct FinalizedMemoryCellEditV1 {
    pub(super) request_digest: Digest32,
    pub(super) edit_profile_digest: Digest32,
    pub(super) candidate_artifact: Vec<u8>,
    pub(super) quantized_delta_l2: f64,
    pub(super) head_bound: MemoryCellHeadEditBoundV1,
    pub(super) integer_constraints: Vec<MemoryCellIntegerConstraintV1>,
    pub(super) maximum_integer_residual_q24: i64,
}

pub(super) fn prepare_memory_cell_edit(
    artifact: &MemoryCellArtifactV1,
    request: &MemoryCellEditRequestV1,
) -> Result<PreparedMemoryCellEditV1, MemoryCellWeightEditErrorV1> {
    use MemoryCellWeightEditErrorV1 as E;
    let hidden = artifact.hidden_width;
    let bits = artifact.output_bits;
    if hidden > MAX_EDIT_HIDDEN || bits > MAX_EDIT_BITS {
        return Err(E::UnsupportedShape);
    }
    // Dimensions are already validated by MemoryCellArtifactV1::from_bytes.
    let maximum_logit = Q12 * (hidden as i64 + 1) * 32_768;
    let maximum_bound = Q12 * (hidden as i64 + 1) * 65_535;
    if request.encoder_digest.is_zero()
        || request.objective_digest.is_zero()
        || request.constraints.is_empty()
        || request.constraints.len() > MAX_EDIT_ROWS
        || !request.maximum_delta_l2.is_finite()
        || request.maximum_delta_l2 < 0.0
        || !(0..=maximum_bound).contains(&request.maximum_raw_logit_delta_q24)
        || !(0..=2 * maximum_logit).contains(&request.maximum_constraint_residual_q24)
    {
        return Err(E::InvalidRequest);
    }
    // Validate all caller-controlled shapes and integer ranges before features.
    for constraint in &request.constraints {
        if constraint.input_q12.len() != artifact.input_dimension
            || constraint
                .input_q12
                .iter()
                .any(|value| !(-Q12..=Q12).contains(&i64::from(*value)))
        {
            return Err(E::Input(MemoryCellModelError::InvalidInput));
        }
        if let MemoryCellEditGoalV1::ReplaceLogitsQ24(target) = &constraint.goal
            && (target.len() != bits
                || target
                    .iter()
                    .any(|value| !(-maximum_logit..=maximum_logit).contains(value)))
        {
            return Err(E::InvalidRequest);
        }
    }
    let mut dimensions = Vec::new();
    for value in [artifact.input_dimension, hidden, bits] {
        dimensions.extend_from_slice(&(value as u64).to_le_bytes());
    }
    let edit_profile_digest = Digest32::of_bytes(MEMORY_CELL_EDIT_PROFILE_V1);
    let binding = WeightEditBindingV1 {
        checkpoint: artifact.digest,
        encoder: request.encoder_digest,
        state_schema: Digest32::of_parts(&[
            b"hepta.memory.frozen-features.v1",
            artifact.digest.as_array(),
            MEMORY_CELL_Q12_PROFILE_V1,
            &dimensions,
        ]),
        decoder: Digest32::of_parts(&[
            b"hepta.memory.nonnegative-bit.v1",
            MEMORY_CELL_Q12_PROFILE_V1,
            &dimensions,
        ]),
        objective: request.objective_digest,
    };
    let second = (artifact.input_dimension + 1) * hidden;
    let parameters = (0..bits)
        .flat_map(|bit| {
            (0..=hidden)
                .map(move |row| f64::from(artifact.weights[second + row * bits + bit]) / Q12 as f64)
        })
        .collect();
    let head = FrozenAffineHeadV1 {
        binding: binding.clone(),
        groups: vec![WeightOutputGroupV1 {
            target: WeightTargetV1::MemoryBitLogit,
            decoder: WeightDecoderV1::NonnegativeBit,
            width: bits,
        }],
        feature_width: hidden,
        parameters,
    };
    let mut request_bytes = b"hepta.memory.integer-edit-request.v1\0".to_vec();
    for digest in [
        artifact.digest,
        request.encoder_digest,
        request.objective_digest,
        edit_profile_digest,
        Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1),
        Digest32::of_bytes(MEMORY_CELL_DRIVE_PROFILE_V1),
        binding.state_schema,
        binding.decoder,
    ] {
        request_bytes.extend_from_slice(digest.as_array());
    }
    request_bytes.extend_from_slice(&dimensions);
    request_bytes.extend_from_slice(&request.maximum_delta_l2.to_le_bytes());
    request_bytes.extend_from_slice(&request.maximum_raw_logit_delta_q24.to_le_bytes());
    request_bytes.extend_from_slice(&request.maximum_constraint_residual_q24.to_le_bytes());
    request_bytes.extend_from_slice(&(request.constraints.len() as u64).to_le_bytes());
    let mut affine_rows = Vec::with_capacity(request.constraints.len());
    let mut integer_rows = Vec::with_capacity(request.constraints.len());
    for constraint in &request.constraints {
        let features = artifact
            .hidden_q12(&constraint.input_q12)
            .map_err(E::Input)?;
        let original = artifact.readout_from_hidden_q12(&features);
        let (target, goal, tolerance, tag) = match &constraint.goal {
            MemoryCellEditGoalV1::ReplaceLogitsQ24(target) => (
                target.clone(),
                AffineEditGoalV1::ReplaceOutputs(
                    target
                        .iter()
                        .map(|value| *value as f64 / Q24 as f64)
                        .collect(),
                ),
                request.maximum_constraint_residual_q24,
                1_u8,
            ),
            MemoryCellEditGoalV1::PreserveLogits => (
                original.logits_q24.clone(),
                AffineEditGoalV1::PreserveOutputs,
                0,
                0,
            ),
        };
        let mut input = b"hepta.memory.edit-input.q12.v1\0".to_vec();
        input.extend_from_slice(&(constraint.input_q12.len() as u64).to_le_bytes());
        for value in &constraint.input_q12 {
            input.extend_from_slice(&value.to_le_bytes());
        }
        request_bytes.extend_from_slice(&input);
        request_bytes.push(tag);
        request_bytes.extend_from_slice(&(target.len() as u64).to_le_bytes());
        for value in &target {
            request_bytes.extend_from_slice(&value.to_le_bytes());
        }
        affine_rows.push(AffineEditConstraintV1 {
            binding: binding.clone(),
            features: features[..hidden]
                .iter()
                .map(|value| *value as f64 / Q12 as f64)
                .collect(),
            goal,
        });
        integer_rows.push((
            Digest32::of_bytes(&input),
            features,
            original,
            target,
            tolerance,
        ));
    }
    Ok(PreparedMemoryCellEditV1 {
        head,
        affine_rows,
        integer_rows,
        request_bytes,
        edit_profile_digest,
    })
}

/// Borrowed observations of work actually completed by integer finalization.
/// Debug builds check shapes. The finite experiment also retains failures.
pub(super) enum FinalizationEvent<'a> {
    CandidateBytes(&'a [u8]),
    HeadBound(&'a MemoryCellHeadEditBoundV1),
    IntegerRow(&'a MemoryCellIntegerConstraintV1),
}

/// Caller supplies its already validated float proposal. This function enforces
/// the complete original integer artifact, trust-region, head and row gates.
pub(super) fn finalize_memory_cell_edit(
    artifact: &MemoryCellArtifactV1,
    request: &MemoryCellEditRequestV1,
    prepared: PreparedMemoryCellEditV1,
    parameters: &[f64],
    mut observe: impl for<'a> FnMut(FinalizationEvent<'a>),
) -> Result<FinalizedMemoryCellEditV1, MemoryCellWeightEditErrorV1> {
    use MemoryCellWeightEditErrorV1 as E;
    let hidden = artifact.hidden_width;
    let bits = artifact.output_bits;
    let second = (artifact.input_dimension + 1) * hidden;
    // Private callers cannot silently omit an output row or supply extra words.
    if parameters.len() != (hidden + 1) * bits {
        return Err(E::InvalidRequest);
    }
    let PreparedMemoryCellEditV1 {
        integer_rows,
        request_bytes,
        edit_profile_digest,
        ..
    } = prepared;
    let mut words = artifact.weights.clone();
    for (bit, row) in parameters.chunks_exact(hidden + 1).enumerate() {
        for (column, value) in row.iter().enumerate() {
            words[second + column * bits + bit] = quantize_head_word(*value)?;
        }
    }
    let quantized_delta_l2 = words[second..]
        .iter()
        .zip(&artifact.weights[second..])
        .fold(0.0_f64, |norm, (new, old)| {
            norm.hypot((f64::from(*new) - f64::from(*old)) / Q12 as f64)
        });
    if quantized_delta_l2 > request.maximum_delta_l2 {
        return Err(E::QuantizedTrustRegion);
    }
    let mut candidate_artifact = Vec::with_capacity(HEADER_BYTES + 2 * words.len());
    candidate_artifact.extend_from_slice(b"HMCELL3\0");
    for value in [
        1_u16,
        artifact.input_dimension as u16,
        hidden as u16,
        bits as u16,
    ] {
        candidate_artifact.extend_from_slice(&value.to_le_bytes());
    }
    candidate_artifact.extend_from_slice(&(Q12 as u32).to_le_bytes());
    candidate_artifact.extend_from_slice(&(words.len() as u32).to_le_bytes());
    for value in words {
        candidate_artifact.extend_from_slice(&value.to_le_bytes());
    }
    observe(FinalizationEvent::CandidateBytes(&candidate_artifact));
    let candidate = MemoryCellArtifactV1::from_bytes(&candidate_artifact).map_err(E::Candidate)?;
    let head_bound = artifact.head_edit_bound(&candidate).map_err(E::HeadBound)?;
    observe(FinalizationEvent::HeadBound(&head_bound));
    if head_bound
        .raw_logit_delta_bound_q24
        .iter()
        .any(|value| *value > request.maximum_raw_logit_delta_q24)
    {
        return Err(E::DriftBudget);
    }
    let mut integer_constraints = Vec::with_capacity(integer_rows.len());
    let mut maximum_integer_residual_q24 = 0;
    for (input_digest, features, original, target, tolerance) in integer_rows {
        // The complete head bound above already verified identical first layers.
        let actual = candidate.readout_from_hidden_q12(&features);
        // Both operands are bounded by maximum_logit, so subtraction is safe.
        let residual = actual
            .logits_q24
            .iter()
            .zip(&target)
            .map(|(a, b)| (a - b).abs())
            .max()
            .unwrap_or(0);
        let row = MemoryCellIntegerConstraintV1 {
            input_digest,
            source_logits_q24: original.logits_q24,
            target_logits_q24: target,
            candidate_logits_q24: actual.logits_q24,
            source_value: original.value,
            candidate_value: actual.value,
            maximum_absolute_residual_q24: residual,
        };
        observe(FinalizationEvent::IntegerRow(&row));
        if residual > tolerance {
            return Err(E::IntegerResidual);
        }
        maximum_integer_residual_q24 = maximum_integer_residual_q24.max(residual);
        integer_constraints.push(row);
    }
    Ok(FinalizedMemoryCellEditV1 {
        request_digest: Digest32::of_bytes(&request_bytes),
        edit_profile_digest,
        candidate_artifact,
        quantized_delta_l2,
        head_bound,
        integer_constraints,
        maximum_integer_residual_q24,
    })
}

pub(super) fn quantize_head_word(value: f64) -> Result<i16, MemoryCellWeightEditErrorV1> {
    #[cfg(test)]
    let trace_call = super::ridge_trace::Call::begin(super::ridge_trace::Operation::HeadQuantize);
    let scaled = value * Q12 as f64;
    // Exact half-integer thresholds avoid rounding in scaled + 0.5.
    if !scaled.is_finite() || !(-32_768.5..32_767.5).contains(&scaled) {
        return Err(MemoryCellWeightEditErrorV1::QuantizationRange);
    }
    let lower = scaled.floor();
    let rounded = if scaled < lower + 0.5 {
        lower
    } else {
        lower + 1.0
    };
    #[cfg(test)]
    trace_call.complete();
    Ok(rounded as i16)
}
