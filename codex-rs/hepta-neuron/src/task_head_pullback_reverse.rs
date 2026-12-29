//! Reverse accumulation on the retained native anchors. All incoming terms
//! add into the same input/parameter coordinate; no Q24/raw-word scaling is used.

use super::LoadedTaskHeadV1;
use super::TaskHeadPullbackActivationV1;
use super::TaskHeadPullbackAnchorKindV1 as Kind;
use super::TaskHeadPullbackAnchorV1;
use super::TaskHeadPullbackErrorV1 as Error;
use super::TaskHeadPullbackIntervalV1 as Interval;
use super::TaskHeadPullbackProgressV1;
use super::TaskHeadPullbackSeedV1;
use super::check;
use super::nonlinear;
use super::zero_vector;

fn point(value: f32) -> Result<Interval, Error> {
    Interval::point(f64::from(value))
}
fn accumulate(target: &mut Interval, term: Interval) -> Result<(), Error> {
    *target = target.add(term)?;
    Ok(())
}
fn affine(weights: &[f32], input: &[f32], bias: f32) -> Result<Interval, Error> {
    if weights.len() != input.len() {
        return Err(Error::Shape);
    }
    let mut value = point(bias)?;
    for (weight, input) in weights.iter().zip(input) {
        value = value.add(point(*weight)?.mul(point(*input)?)?)?;
    }
    Ok(value)
}
fn anchor(
    output: &mut Vec<TaskHeadPullbackAnchorV1>,
    kind: Kind,
    row: usize,
    native: f32,
    value: Interval,
) -> Result<(), Error> {
    output.push(TaskHeadPullbackAnchorV1 {
        kind,
        row: u16::try_from(row).map_err(|_| Error::Shape)?,
        native_anchor: native,
        real_value: value,
        frozen_residual: point(native)?.sub(value)?,
    });
    Ok(())
}

fn retain_anchors(
    head: &LoadedTaskHeadV1,
    features: &[f32],
    output: &mut TaskHeadPullbackProgressV1,
    checkpoint: &mut dyn FnMut() -> bool,
) -> Result<(), Error> {
    let s = head.continuous_pullback_shape_v1();
    let t = &output.tape;
    let anchors = &mut output.anchors;
    anchors
        .try_reserve_exact(1 + s.rank + 2 * s.width + s.tasks)
        .map_err(|_| Error::Capacity)?;
    anchor(
        anchors,
        Kind::GateAffine,
        0,
        t.gate_pre.ok_or(Error::ReplayMismatch)?,
        affine(
            &head.weights[..s.width],
            features,
            head.weights[s.gate_bias],
        )?,
    )?;
    for row in 0..s.rank {
        check(checkpoint)?;
        let start = s.down_start + row * s.width;
        anchor(
            anchors,
            Kind::DownAffine,
            row,
            t.down[row],
            affine(&head.weights[start..start + s.width], features, 0.0)?,
        )?;
    }
    for row in 0..s.width {
        check(checkpoint)?;
        let start = s.up_start + row * s.rank;
        anchor(
            anchors,
            Kind::UpAffine,
            row,
            t.residual[row],
            affine(&head.weights[start..start + s.rank], &t.hidden, 0.0)?,
        )?;
        anchor(
            anchors,
            Kind::FusionBilinear,
            row,
            t.adapted[row],
            point(features[row])?
                .add(point(t.gate.ok_or(Error::ReplayMismatch)?)?.mul(point(t.residual[row])?)?)?,
        )?;
    }
    for row in 0..s.tasks {
        check(checkpoint)?;
        let start = s.task_start + row * s.width;
        anchor(
            anchors,
            Kind::TaskAffine,
            row,
            t.logits[row],
            affine(
                &head.weights[start..start + s.width],
                &t.adapted,
                head.weights[s.task_bias + row],
            )?,
        )?;
    }
    Ok(())
}

pub(super) fn pullback(
    head: &LoadedTaskHeadV1,
    features: &[f32],
    seed: &TaskHeadPullbackSeedV1,
    output: &mut TaskHeadPullbackProgressV1,
    checkpoint: &mut dyn FnMut() -> bool,
) -> Result<(), Error> {
    let s = head.continuous_pullback_shape_v1();
    retain_anchors(head, features, output, checkpoint)?;
    output
        .activations
        .try_reserve_exact(s.rank + 1)
        .map_err(|_| Error::Capacity)?;
    let gate_jet = nonlinear::sigmoid(output.tape.gate_pre.ok_or(Error::ReplayMismatch)?)?;
    let gate = output.tape.gate.ok_or(Error::ReplayMismatch)?;
    output.activations.push(TaskHeadPullbackActivationV1 {
        branch: gate_jet.branch,
        native_anchor: gate,
        real_value: gate_jet.value,
        derivative: gate_jet.derivative,
        frozen_residual: point(gate)?.sub(gate_jet.value)?,
    });
    for row in 0..s.rank {
        check(checkpoint)?;
        let jet = nonlinear::gelu(output.tape.down[row])?;
        let native = output.tape.hidden[row];
        output.activations.push(TaskHeadPullbackActivationV1 {
            branch: jet.branch,
            native_anchor: native,
            real_value: jet.value,
            derivative: jet.derivative,
            frozen_residual: point(native)?.sub(jet.value)?,
        });
    }
    check(checkpoint)?;
    output.real_probabilities =
        nonlinear::probabilities(&output.tape.logits, head.manifest.temperature)?;
    output
        .probability_residuals
        .try_reserve_exact(s.tasks)
        .map_err(|_| Error::Capacity)?;
    let native = output.native.as_ref().ok_or(Error::ReplayMismatch)?;
    for (native, real) in native
        .task_probabilities
        .iter()
        .zip(&output.real_probabilities)
    {
        output
            .probability_residuals
            .push(Interval::point(*native)?.sub(*real)?);
    }
    output.effective_logit_seeds = nonlinear::combine_seeds(
        &output.real_probabilities,
        head.manifest.temperature,
        &seed.logits,
        &seed.probabilities,
    )?;
    output.parameters = zero_vector(s.parameters)?;
    output.inputs = zero_vector(s.width)?;
    let mut adapted_seed = zero_vector(s.width)?;
    for row in 0..s.tasks {
        check(checkpoint)?;
        let lambda = output.effective_logit_seeds[row];
        output.parameters[s.task_bias + row] = lambda;
        for column in 0..s.width {
            let index = s.task_start + row * s.width + column;
            output.parameters[index] = lambda.mul(point(output.tape.adapted[column])?)?;
            accumulate(
                &mut adapted_seed[column],
                lambda.mul(point(head.weights[index])?)?,
            )?;
        }
    }
    let mut hidden_seed = zero_vector(s.rank)?;
    let mut gate_seed = Interval::zero();
    for row in 0..s.width {
        check(checkpoint)?;
        output.inputs[row] = adapted_seed[row];
        gate_seed = gate_seed.add(adapted_seed[row].mul(point(output.tape.residual[row])?)?)?;
        let residual_seed = adapted_seed[row].mul(point(gate)?)?;
        for column in 0..s.rank {
            let index = s.up_start + row * s.rank + column;
            output.parameters[index] = residual_seed.mul(point(output.tape.hidden[column])?)?;
            accumulate(
                &mut hidden_seed[column],
                residual_seed.mul(point(head.weights[index])?)?,
            )?;
        }
    }
    for row in 0..s.rank {
        check(checkpoint)?;
        let down_seed = hidden_seed[row].mul(output.activations[row + 1].derivative)?;
        for column in 0..s.width {
            let index = s.down_start + row * s.width + column;
            output.parameters[index] = down_seed.mul(point(features[column])?)?;
            accumulate(
                &mut output.inputs[column],
                down_seed.mul(point(head.weights[index])?)?,
            )?;
        }
    }
    let gate_pre_seed = gate_seed.mul(gate_jet.derivative)?;
    output.parameters[s.gate_bias] = gate_pre_seed;
    for column in 0..s.width {
        output.parameters[column] = gate_pre_seed.mul(point(features[column])?)?;
        accumulate(
            &mut output.inputs[column],
            gate_pre_seed.mul(point(head.weights[column])?)?,
        )?;
    }
    // Payload gate-state weights remain exact zero: this API has no nonzero
    // state input. It does not claim their derivative is zero for a new profile.
    check(checkpoint)
}
