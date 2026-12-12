//! Scoped barrier-event qualification of the existing affine compiler.
//! This module never writes a checkpoint or grants runtime activation.

use codex_hepta_types::Digest32;

use crate::barrier_event::BarrierEventErrorV1;
use crate::barrier_event::BarrierToleranceV1;
use crate::barrier_event::validate_joint_barrier_events_v1;
use crate::weight_edit::AffineEditConstraintV1;
use crate::weight_edit::AffineEditGoalV1;
use crate::weight_edit::CompiledAffineEditV1;
use crate::weight_edit::FrozenAffineHeadV1;
use crate::weight_edit::WeightDecoderV1;
use crate::weight_edit::WeightEditErrorV1;
use crate::weight_edit::WeightOutputGroupV1;
use crate::weight_edit::WeightTargetV1;
use crate::weight_edit::compile_affine_weight_edit_v1;

/// Per-row provenance pins supplied and independently verified by the owner.
/// Window, barrier ordering/touch convention, horizon and reset epoch must
/// describe the same events; digest equality is not source authentication.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct BarrierEventScopeV1 {
    pub state: Digest32,
    pub window: Digest32,
    pub clock: Digest32,
    pub barriers: Digest32,
    pub horizon: Digest32,
    pub reset: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct BarrierOutputGroupsV1 {
    pub first_hit: usize,
    pub joint_ever: usize,
    pub marginal_ever: usize,
}

#[derive(Clone, Debug, PartialEq)]
pub struct BarrierEditConstraintV1 {
    pub affine: AffineEditConstraintV1,
    /// First-hit, joint-ever, marginal-ever scopes, respectively.
    pub scopes: [BarrierEventScopeV1; 3],
}

#[derive(Clone, Debug, PartialEq)]
pub struct CompiledBarrierEditV1 {
    pub affine: CompiledAffineEditV1,
    pub guarded_request_digest: Digest32,
    pub guarded_candidate_digest: Digest32,
    /// Diagnostic binary64 residual; the guard uses exact integer comparisons.
    pub maximum_projection_residual: f64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum BarrierEditErrorV1 {
    Shape,
    Scope,
    Decoder,
    Compile(WeightEditErrorV1),
    Events(BarrierEventErrorV1),
}

/// Semantic identity of unit-temperature stable-softmax first/joint heads,
/// sign-stable logistic marginal heads, output order, and the complete layout.
/// arithmetic_profile pins the owner-verified source/build/runtime math profile.
/// Rust exp precision is implementation-dependent: this digest never establishes
/// bit-identical decoding on another runtime; target execution must be rechecked.
/// First=[none,up,down], joint=[neither,only_up,only_down,both], ever=[up,down].
pub fn joint_barrier_decoder_digest_v1(
    groups: &[WeightOutputGroupV1],
    selected: BarrierOutputGroupsV1,
    arithmetic_profile: Digest32,
) -> Result<Digest32, BarrierEditErrorV1> {
    use WeightDecoderV1 as D;
    use WeightTargetV1 as T;
    let mut bytes = b"hepta.joint-barrier-decoder.v1\0stable-softmax;stable-sigmoid;unit-temperature;none-up-down;neither-only_up-only_down-both;ever_up-ever_down\0".to_vec();
    if arithmetic_profile == Digest32::ZERO {
        return Err(BarrierEditErrorV1::Decoder);
    }
    bytes.extend_from_slice(arithmetic_profile.as_array());
    if groups.is_empty() || groups.len() > 16 {
        return Err(BarrierEditErrorV1::Shape);
    }
    for (index, target, decoder, width) in [
        (
            selected.first_hit,
            T::FirstHitSide,
            D::FirstHitWithSurvival,
            3,
        ),
        (selected.joint_ever, T::EverHit, D::JointEverHit, 4),
        (
            selected.marginal_ever,
            T::EverHit,
            D::IndependentBernoulliPair,
            2,
        ),
    ] {
        let group = groups.get(index).ok_or(BarrierEditErrorV1::Shape)?;
        if group.target != target || group.decoder != decoder || group.width != width {
            return Err(BarrierEditErrorV1::Decoder);
        }
        bytes.extend_from_slice(&(index as u64).to_le_bytes());
    }
    for group in groups {
        bytes.extend_from_slice(&[group.target as u8, group.decoder as u8]);
        bytes.extend_from_slice(&(group.width as u64).to_le_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
}

/// Call the original affine compiler, then qualify both requested outputs and
/// the represented parameter readback before returning a candidate. The owner
/// must retain guarded_candidate_digest, recheck after storage quantization
/// and under the actual target runtime/decoder implementation,
/// and use its independent NDU/retention evaluation before activation.
pub fn compile_joint_barrier_weight_edit_v1(
    head: &FrozenAffineHeadV1,
    selected: BarrierOutputGroupsV1,
    arithmetic_profile: Digest32,
    constraints: &[BarrierEditConstraintV1],
    maximum_delta_l2: f64,
    tolerance: BarrierToleranceV1,
) -> Result<CompiledBarrierEditV1, BarrierEditErrorV1> {
    use BarrierEditErrorV1 as E;
    if constraints.is_empty() || constraints.len() > 512 {
        return Err(E::Shape);
    }
    if head.binding.decoder
        != joint_barrier_decoder_digest_v1(&head.groups, selected, arithmetic_profile)?
    {
        return Err(E::Decoder);
    }
    let mut request = b"hepta.joint-barrier-edit.v1\0".to_vec();
    match tolerance {
        BarrierToleranceV1::ExactDyadic => request.push(0),
        BarrierToleranceV1::AbsoluteResidual(value) => {
            request.push(1);
            request.extend_from_slice(&value.to_le_bytes());
        }
    }
    for constraint in constraints {
        if constraint.scopes[0] != constraint.scopes[1]
            || constraint.scopes[0] != constraint.scopes[2]
        {
            return Err(E::Scope);
        }
        let scope = &constraint.scopes[0];
        for pin in [
            scope.state,
            scope.window,
            scope.clock,
            scope.barriers,
            scope.horizon,
            scope.reset,
        ] {
            if pin == Digest32::ZERO {
                return Err(E::Scope);
            }
            request.extend_from_slice(pin.as_array());
        }
    }
    let affine_constraints: Vec<_> = constraints.iter().map(|row| row.affine.clone()).collect();
    let affine = compile_affine_weight_edit_v1(head, &affine_constraints, maximum_delta_l2)
        .map_err(E::Compile)?;
    let width = head.feature_width + 1;
    let mut maximum_projection_residual = 0.0_f64;
    for row in constraints {
        let mut features = row.affine.features.clone();
        features.push(1.0);
        let outputs = |parameters: &[f64]| {
            parameters
                .chunks_exact(width)
                .map(|weights| {
                    weights
                        .iter()
                        .zip(&features)
                        .fold(0.0, |sum, (a, b)| sum + a * b)
                })
                .collect::<Vec<_>>()
        };
        let target = match &row.affine.goal {
            AffineEditGoalV1::ReplaceOutputs(values) => values.clone(),
            AffineEditGoalV1::PreserveOutputs => outputs(&head.parameters),
        };
        for values in [target, outputs(&affine.parameters)] {
            let offsets: Vec<_> = head
                .groups
                .iter()
                .scan(0, |offset, group| {
                    let start = *offset;
                    *offset += group.width;
                    Some(start)
                })
                .collect();
            let read = |group: usize, count: usize| &values[offsets[group]..offsets[group] + count];
            let first = softmax(read(selected.first_hit, 3));
            let joint = softmax(read(selected.joint_ever, 4));
            let marginal = read(selected.marginal_ever, 2)
                .iter()
                .map(|value| {
                    if *value >= 0.0 {
                        1.0 / (1.0 + (-value).exp())
                    } else {
                        let e = value.exp();
                        e / (1.0 + e)
                    }
                })
                .collect::<Vec<_>>();
            let law = validate_joint_barrier_events_v1(
                [first[0], first[1], first[2]],
                [joint[0], joint[1], joint[2], joint[3]],
                [marginal[0], marginal[1]],
                tolerance,
            )
            .map_err(E::Events)?;
            maximum_projection_residual = maximum_projection_residual.max(law.projection_residual);
        }
    }
    request.extend_from_slice(affine.request_digest.as_array());
    let guarded_request_digest = Digest32::of_bytes(&request);
    let mut candidate = b"hepta.joint-barrier-candidate.v1\0".to_vec();
    candidate.extend_from_slice(guarded_request_digest.as_array());
    candidate.extend_from_slice(affine.candidate_digest.as_array());
    Ok(CompiledBarrierEditV1 {
        affine,
        guarded_request_digest,
        guarded_candidate_digest: Digest32::of_bytes(&candidate),
        maximum_projection_residual,
    })
}

fn softmax(values: &[f64]) -> Vec<f64> {
    let maximum = values.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let exponentials: Vec<_> = values.iter().map(|value| (value - maximum).exp()).collect();
    let sum: f64 = exponentials.iter().sum();
    exponentials.into_iter().map(|value| value / sum).collect()
}

#[cfg(test)]
#[path = "weight_edit_barrier_tests.rs"]
mod tests;
