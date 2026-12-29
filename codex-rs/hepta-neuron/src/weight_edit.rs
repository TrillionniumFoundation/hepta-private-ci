//! Frozen-feature affine weight compilation with explicit event semantics.
//!
//! For augmented feature rows A and requested output differences R, this solves
//! A * delta^T = R by a twice-reorthogonalized row QR. The real-arithmetic
//! solution delta = C^T * Q lies in the row space of A, hence has minimum
//! Frobenius norm among feasible edits. Numerical rank and residual checks
//! qualify the returned floating-point candidate, not downstream quality.
//! The v1 dot arithmetic uses separate binary64 products and left-to-right
//! accumulation, including the final bias coordinate; it never uses mul_add.
//!
//! Bindings are caller-supplied source identities, not authentication of a
//! checkpoint, feature execution, target, or evaluation. A consuming owner
//! must verify them and evaluate the candidate using its actual decoder.

use std::collections::BTreeMap;
use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;

const MAX_WIDTH: usize = 256;
const MAX_OUTPUTS: usize = 16;
const MAX_ROWS: usize = 512;
const RANK_FLOOR: f64 = 1e-12;
const RESIDUAL_LIMIT: f64 = 1e-10;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u8)]
pub enum WeightTargetV1 {
    EndpointSign = 0,
    /// Unconditioned first-hit side, including the probability of no hit.
    FirstHitSide = 1,
    EverHit = 2,
    ContinuationQ = 3,
    NduValue = 4,
    /// Integer memory logits decoded by the raw nonnegative-bit rule.
    MemoryBitLogit = 5,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u8)]
pub enum WeightDecoderV1 {
    ComplementaryBernoulli = 0,
    FirstHitWithSurvival = 1,
    IndependentBernoulliPair = 2,
    JointEverHit = 3,
    Affine = 4,
    NonnegativeBit = 5,
}

/// Groups describe contiguous pre-decoder outputs, including logits.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightOutputGroupV1 {
    pub target: WeightTargetV1,
    pub decoder: WeightDecoderV1,
    pub width: usize,
}

/// The decoder identity includes its arithmetic, temperature, and event convention.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WeightEditBindingV1 {
    pub checkpoint: Digest32,
    pub encoder: Digest32,
    pub state_schema: Digest32,
    pub decoder: Digest32,
    pub objective: Digest32,
}

#[derive(Clone, Debug, PartialEq)]
pub struct FrozenAffineHeadV1 {
    pub binding: WeightEditBindingV1,
    pub groups: Vec<WeightOutputGroupV1>,
    pub feature_width: usize,
    /// Row-major parameters; each output row ends with its affine bias.
    pub parameters: Vec<f64>,
}

#[derive(Clone, Debug, PartialEq)]
pub enum AffineEditGoalV1 {
    /// Absolute pre-decoder outputs, not probabilities passed as logits.
    ReplaceOutputs(Vec<f64>),
    PreserveOutputs,
}

#[derive(Clone, Debug, PartialEq)]
pub struct AffineEditConstraintV1 {
    pub binding: WeightEditBindingV1,
    pub features: Vec<f64>,
    pub goal: AffineEditGoalV1,
}

#[derive(Clone, Debug, PartialEq)]
pub struct CompiledAffineEditV1 {
    pub binding: WeightEditBindingV1,
    pub source_head_digest: Digest32,
    pub request_digest: Digest32,
    pub candidate_digest: Digest32,
    pub parameters: Vec<f64>,
    pub rank: usize,
    pub delta_l2: f64,
    pub maximum_output_residual: f64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum WeightEditErrorV1 {
    Shape,
    Binding,
    Semantics,
    NonFinite,
    ConflictingTargets,
    NumericallyUnresolved,
    TrustRegion,
}

impl fmt::Display for WeightEditErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for WeightEditErrorV1 {}

/// Compile a candidate without changing the supplied head or any runtime state.
///
/// Retention constraints preserve the supplied rows only. Decoder compatibility
/// checks the declared family; it does not prove that a representation retains
/// sufficient first-hit/reset history or that an objective is an actual NDU.
/// The L2 comparison is floating-point arithmetic; the applying owner must
/// enforce any exact parameter-word or outward-rounded budget separately.
pub fn compile_affine_weight_edit_v1(
    head: &FrozenAffineHeadV1,
    constraints: &[AffineEditConstraintV1],
    maximum_delta_l2: f64,
) -> Result<CompiledAffineEditV1, WeightEditErrorV1> {
    use WeightEditErrorV1 as E;
    let width = head.feature_width.checked_add(1).ok_or(E::Shape)?;
    if head.feature_width > MAX_WIDTH
        || constraints.is_empty()
        || constraints.len() > MAX_ROWS
        || head.groups.is_empty()
        || head.groups.len() > MAX_OUTPUTS
    {
        return Err(E::Shape);
    }
    let mut outputs = 0_usize;
    for group in &head.groups {
        validate_group(group)?;
        outputs = outputs.checked_add(group.width).ok_or(E::Shape)?;
    }
    if outputs > MAX_OUTPUTS || head.parameters.len() != outputs * width {
        return Err(E::Shape);
    }
    finite(&head.parameters)?;
    finite(&[maximum_delta_l2])?;
    if maximum_delta_l2 < 0.0 {
        return Err(E::TrustRegion);
    }
    let binding = &head.binding;
    let pins = [
        binding.checkpoint,
        binding.encoder,
        binding.state_schema,
        binding.decoder,
        binding.objective,
    ];
    if pins.contains(&Digest32::ZERO) {
        return Err(E::Binding);
    }
    let mut source = b"hepta.frozen-affine-head.v1\0".to_vec();
    for pin in pins {
        source.extend_from_slice(pin.as_array());
    }
    source.extend_from_slice(&(width as u64).to_le_bytes());
    for group in &head.groups {
        source.extend_from_slice(&[group.target as u8, group.decoder as u8, group.width as u8]);
    }
    source.push(255);
    append_numbers(&mut source, &head.parameters);
    let source_head_digest = Digest32::of_bytes(&source);
    let mut request = b"hepta.frozen-affine-edit.v1\0".to_vec();
    request.extend_from_slice(source_head_digest.as_array());
    append_numbers(&mut request, &[maximum_delta_l2]);
    let mut basis: Vec<Vec<f64>> = Vec::new();
    let mut coefficients: Vec<Vec<f64>> = Vec::new();
    let mut seen = BTreeMap::new();
    let mut rows = Vec::with_capacity(constraints.len());
    for constraint in constraints {
        if constraint.binding != *binding {
            return Err(E::Binding);
        }
        if constraint.features.len() != head.feature_width {
            return Err(E::Shape);
        }
        finite(&constraint.features)?;
        let mut row = constraint.features.clone();
        row.push(1.0);
        let original: Vec<_> = head
            .parameters
            .chunks_exact(width)
            .map(|w| dot(w, &row))
            .collect();
        finite(&original)?;
        let target = match &constraint.goal {
            AffineEditGoalV1::ReplaceOutputs(values) => values.clone(),
            AffineEditGoalV1::PreserveOutputs => original.clone(),
        };
        if target.len() != outputs {
            return Err(E::Shape);
        }
        finite(&target)?;
        let key: Vec<_> = row
            .iter()
            .map(|x| if *x == 0.0 { 0 } else { x.to_bits() })
            .collect();
        if let Some(previous) = seen.insert(key, target.clone())
            && previous != target
        {
            return Err(E::ConflictingTargets);
        }
        request.push(match &constraint.goal {
            AffineEditGoalV1::ReplaceOutputs(_) => 1,
            AffineEditGoalV1::PreserveOutputs => 0,
        });
        append_numbers(&mut request, &row);
        append_numbers(&mut request, &target);
        rows.push((row.clone(), target.clone()));
        let scale = norm(&row);
        finite(&[scale])?;
        let mut residual: Vec<_> = target
            .iter()
            .zip(&original)
            .map(|(a, b)| (a - b) / scale)
            .collect();
        for value in &mut row {
            *value /= scale;
        }
        for _ in 0..2 {
            for (direction, value) in basis.iter().zip(&coefficients) {
                let projection = dot(&row, direction);
                for (x, q) in row.iter_mut().zip(direction) {
                    *x -= projection * q;
                }
                for (r, c) in residual.iter_mut().zip(value) {
                    *r -= projection * c;
                }
            }
        }
        let remaining = norm(&row);
        finite(&[remaining])?;
        finite(&residual)?;
        if remaining > RANK_FLOOR {
            if basis.len() == width {
                return Err(E::NumericallyUnresolved);
            }
            for value in &mut row {
                *value /= remaining;
            }
            for value in &mut residual {
                *value /= remaining;
            }
            finite(&residual)?;
            basis.push(row);
            coefficients.push(residual);
        }
    }
    for (i, a) in basis.iter().enumerate() {
        for (j, b) in basis.iter().enumerate() {
            let expected = if i == j { 1.0 } else { 0.0 };
            if (dot(a, b) - expected).abs() > RESIDUAL_LIMIT {
                return Err(E::NumericallyUnresolved);
            }
        }
    }
    let mut delta = vec![0.0; head.parameters.len()];
    for (direction, values) in basis.iter().zip(&coefficients) {
        for (output, value) in values.iter().enumerate() {
            for (j, coordinate) in direction.iter().enumerate() {
                delta[output * width + j] += value * coordinate;
            }
        }
    }
    let parameters: Vec<_> = head
        .parameters
        .iter()
        .zip(&delta)
        .map(|(w, d)| if *d == 0.0 { *w } else { w + d })
        .collect();
    let (delta_l2, maximum_output_residual) =
        validate_affine_parameters(head, &parameters, &rows, maximum_delta_l2)?;
    let request_digest = Digest32::of_bytes(&request);
    let mut candidate = b"hepta.compiled-affine-edit.v1\0".to_vec();
    candidate.extend_from_slice(request_digest.as_array());
    append_numbers(&mut candidate, &parameters);
    Ok(CompiledAffineEditV1 {
        binding: binding.clone(),
        source_head_digest,
        request_digest,
        candidate_digest: Digest32::of_bytes(&candidate),
        parameters,
        rank: basis.len(),
        delta_l2,
        maximum_output_residual,
    })
}

/// Reuse the actual represented-parameter and complete-row gates. This private
/// helper grants no optimizer identity or authority to its caller.
pub(crate) fn validate_affine_parameters(
    head: &FrozenAffineHeadV1,
    parameters: &[f64],
    rows: &[(Vec<f64>, Vec<f64>)],
    maximum_delta_l2: f64,
) -> Result<(f64, f64), WeightEditErrorV1> {
    use WeightEditErrorV1 as E;
    let width = head.feature_width.checked_add(1).ok_or(E::Shape)?;
    if parameters.len() != head.parameters.len()
        || parameters.is_empty()
        || !parameters.len().is_multiple_of(width)
        || rows.is_empty()
        || rows
            .iter()
            .any(|(row, target)| row.len() != width || target.len() != parameters.len() / width)
    {
        return Err(E::Shape);
    }
    finite(parameters)?;
    finite(&[maximum_delta_l2])?;
    if maximum_delta_l2 < 0.0 {
        return Err(E::TrustRegion);
    }
    // Measure the represented parameter edit, including rounding on addition.
    let actual_delta: Vec<_> = parameters
        .iter()
        .zip(&head.parameters)
        .map(|(new, old)| new - old)
        .collect();
    let delta_l2 = norm(&actual_delta);
    finite(&[delta_l2])?;
    if delta_l2 > maximum_delta_l2 {
        return Err(E::TrustRegion);
    }
    let mut maximum_output_residual = 0.0_f64;
    for (row, target) in rows {
        for (weights, expected) in parameters.chunks_exact(width).zip(target) {
            let error = (dot(weights, row) - expected).abs();
            if !error.is_finite() || error > RESIDUAL_LIMIT * (1.0 + expected.abs()) {
                return Err(E::NumericallyUnresolved);
            }
            maximum_output_residual = maximum_output_residual.max(error);
        }
    }
    Ok((delta_l2, maximum_output_residual))
}

pub(crate) fn validate_group(group: &WeightOutputGroupV1) -> Result<(), WeightEditErrorV1> {
    use WeightDecoderV1 as D;
    use WeightTargetV1 as T;
    let valid = match (group.target, group.decoder, group.width) {
        (T::EndpointSign, D::ComplementaryBernoulli, 1)
        | (T::FirstHitSide, D::FirstHitWithSurvival, 3)
        | (T::EverHit, D::IndependentBernoulliPair, 2)
        | (T::EverHit, D::JointEverHit, 4)
        | (T::NduValue, D::Affine, 1) => true,
        (T::ContinuationQ, D::Affine, width) | (T::MemoryBitLogit, D::NonnegativeBit, width) => {
            (1..=MAX_OUTPUTS).contains(&width)
        }
        _ => false,
    };
    if valid {
        Ok(())
    } else {
        Err(WeightEditErrorV1::Semantics)
    }
}

pub(crate) fn dot(a: &[f64], b: &[f64]) -> f64 {
    a.iter().zip(b).fold(0.0, |sum, (x, y)| sum + x * y)
}

pub(crate) fn norm(values: &[f64]) -> f64 {
    values
        .iter()
        .fold(0.0_f64, |length, value| length.hypot(*value))
}

fn finite(values: &[f64]) -> Result<(), WeightEditErrorV1> {
    if values.iter().all(|value| value.is_finite()) {
        Ok(())
    } else {
        Err(WeightEditErrorV1::NonFinite)
    }
}

fn append_numbers(bytes: &mut Vec<u8>, values: &[f64]) {
    for value in values {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
}

#[cfg(test)]
#[path = "weight_edit_tests.rs"]
mod tests;
