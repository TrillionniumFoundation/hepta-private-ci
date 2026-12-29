//! Replay the original native operation sequence solely to retain its tape.
//! The original predict call and its complete return are kept separately.

use super::super::affine;
use super::super::checked_f32;
use super::super::erf_bounded;
use super::LoadedTaskHeadV1;
use super::TaskHeadPullbackErrorV1 as Error;
use super::TaskHeadPullbackProgressV1;
use super::check;
use super::valid_native_word;

pub(super) fn capture(
    head: &LoadedTaskHeadV1,
    features: &[f32],
    output: &mut TaskHeadPullbackProgressV1,
    checkpoint: &mut dyn FnMut() -> bool,
) -> Result<(), Error> {
    let s = head.continuous_pullback_shape_v1();
    let tape = &mut output.tape;
    for values in [&mut tape.down, &mut tape.hidden] {
        values
            .try_reserve_exact(s.rank)
            .map_err(|_| Error::Capacity)?;
    }
    for values in [&mut tape.residual, &mut tape.adapted] {
        values
            .try_reserve_exact(s.width)
            .map_err(|_| Error::Capacity)?;
    }
    tape.logits
        .try_reserve_exact(s.tasks)
        .map_err(|_| Error::Capacity)?;
    check(checkpoint)?;
    let gate_pre = affine(
        &head.weights[..s.width],
        features,
        head.weights[s.gate_bias],
    )
    .map_err(Error::Native)?;
    tape.gate_pre = Some(gate_pre);
    valid_native_word(gate_pre)?;
    let gate_score = f64::from(gate_pre);
    let gate = if gate_score >= 0.0 {
        1.0 / (1.0 + (-gate_score).exp())
    } else {
        let exponential = gate_score.exp();
        exponential / (1.0 + exponential)
    } as f32;
    tape.gate = Some(gate);
    valid_native_word(gate)?;
    for row in 0..s.rank {
        check(checkpoint)?;
        let start = s.down_start + row * s.width;
        let x =
            affine(&head.weights[start..start + s.width], features, 0.0).map_err(Error::Native)?;
        tape.down.push(x);
        valid_native_word(x)?;
        let x64 = f64::from(x);
        let hidden =
            checked_f32(0.5 * x64 * (1.0 + erf_bounded(x64 * std::f64::consts::FRAC_1_SQRT_2)))
                .map_err(Error::Native)?;
        tape.hidden.push(hidden);
        valid_native_word(hidden)?;
    }
    for (row, feature) in features.iter().enumerate() {
        check(checkpoint)?;
        let start = s.up_start + row * s.rank;
        let residual = affine(&head.weights[start..start + s.rank], &tape.hidden, 0.0)
            .map_err(Error::Native)?;
        tape.residual.push(residual);
        valid_native_word(residual)?;
        let value = *feature + gate * residual;
        tape.adapted.push(value);
        valid_native_word(value)?;
    }
    for row in 0..s.tasks {
        check(checkpoint)?;
        let start = s.task_start + row * s.width;
        let value = affine(
            &head.weights[start..start + s.width],
            &tape.adapted,
            head.weights[s.task_bias + row],
        )
        .map_err(Error::Native)?;
        tape.logits.push(value);
        valid_native_word(value)?;
    }
    let scaled: Vec<f64> = tape
        .logits
        .iter()
        .map(|value| f64::from(*value) / head.manifest.temperature)
        .collect();
    if scaled.iter().any(|value| !value.is_finite()) {
        return Err(Error::Native(super::TaskHeadError::NonFinite));
    }
    let maximum = scaled.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let mut probabilities: Vec<f64> = scaled.iter().map(|v| (v - maximum).exp()).collect();
    let sum: f64 = probabilities.iter().sum();
    let mut predicted_class = 0;
    for (index, probability) in probabilities.iter_mut().enumerate() {
        *probability /= sum;
        if scaled[index] > scaled[predicted_class] {
            predicted_class = index;
        }
    }
    let native = output.native.as_ref().ok_or(Error::ReplayMismatch)?;
    if native.task_logits.len() != tape.logits.len()
        || native.task_probabilities.len() != probabilities.len()
        || !native
            .task_logits
            .iter()
            .zip(&tape.logits)
            .all(|(a, b)| a.to_bits() == b.to_bits())
        || !native
            .task_probabilities
            .iter()
            .zip(&probabilities)
            .all(|(a, b)| a.to_bits() == b.to_bits())
        || native.gate.to_bits() != gate.to_bits()
        || native.predicted_class != predicted_class
        || native.accepted != (probabilities[predicted_class] >= head.manifest.confidence_threshold)
        || native.mode != "SHADOW_ONLY"
        || native.authority != "DENY_ALL"
    {
        return Err(Error::ReplayMismatch);
    }
    check(checkpoint)
}
