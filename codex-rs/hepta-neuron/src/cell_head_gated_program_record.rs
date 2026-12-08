//! Historical program consistency only; no private batch or grant is rebuilt.
use super::material;
use crate::CellHeadArtifactV1;
use crate::CellHeadGatedProgramObservationV1;
use crate::CellHeadTrainingErrorV1 as E;
use crate::CellHeadV1;

fn scores(head: &CellHeadV1, row: &material::Row) -> Vec<i64> {
    // material validation admits only binary Q24 coordinates for this method.
    (0..head.action_width())
        .map(|a| {
            head.bias_q24()[a]
                + row
                    .values_q24
                    .iter()
                    .enumerate()
                    .map(|(i, x)| head.weights_q24()[a * head.input_width() + i] * (x >> 24))
                    .sum::<i64>()
        })
        .collect()
}

fn winner(values: &[i64]) -> usize {
    values
        .iter()
        .enumerate()
        .fold((0, i64::MIN), |best, (index, value)| {
            if *value > best.1 {
                (index, *value)
            } else {
                best
            }
        })
        .0
}

pub(super) fn validate(
    observation: &CellHeadGatedProgramObservationV1,
    material: &material::Material,
    parent: &CellHeadV1,
    artifact: Option<&CellHeadArtifactV1>,
    succeeded: bool,
) -> Result<(), E> {
    let program = material.program.as_ref().ok_or(E::ContextMismatch)?;
    if observation.program_digest != program.digest()?.into_array()
        || observation.increments_q24.len() != program.gates.len()
        || observation.parent_evaluations_attempted as usize > material.training_order.len()
        || observation.increments_q24.iter().any(|d| *d < 0)
        || (succeeded
            && (!observation.artifact_constructed
                || observation.parent_evaluations_attempted as usize
                    != material.training_order.len()))
    {
        return Err(E::ContextMismatch);
    }
    if !succeeded {
        return Ok(());
    }
    let mut expected = vec![0; program.gates.len()];
    for row in material.rows.iter().filter(|r| r.kind == 0) {
        let gate = program.active(&row.values_q24)?.ok_or(E::ContextMismatch)?;
        let action = program.gates[gate].action_index;
        let values = scores(parent, row);
        for (index, value) in values.iter().enumerate() {
            if index != action {
                expected[gate] =
                    expected[gate].max(value - values[action] + program.required_margin_q24);
            }
        }
    }
    if expected != observation.increments_q24 || expected.iter().any(|d| *d > material.plan.1) {
        return Err(E::ContextMismatch);
    }
    let Some(artifact) = artifact else {
        return if expected.iter().all(|d| *d == 0) {
            Ok(())
        } else {
            Err(E::ContextMismatch)
        };
    };
    let head = artifact.head();
    let mut weights = parent.weights_q24().to_vec();
    for (gate, increment) in program.gates.iter().zip(expected) {
        weights[gate.action_index * parent.input_width() + gate.feature_index] += increment;
    }
    if head.weights_q24() != weights || head.bias_q24() != parent.bias_q24() {
        return Err(E::ContextMismatch);
    }
    for row in &material.rows {
        let before = scores(parent, row);
        let after = scores(head, row);
        let action = row
            .targets_q24
            .iter()
            .position(|t| *t == 1 << 24)
            .ok_or(E::ContextMismatch)?;
        let margin = crate::cell_head_gated_program::margin(&after, action);
        if (row.kind == 0 && margin < program.required_margin_q24)
            || (row.kind == 1
                && (margin < crate::cell_head_gated_program::margin(&before, action)
                    || (winner(&before) == action && winner(&after) != action)
                    || before
                        .iter()
                        .zip(&after)
                        .any(|(a, b)| a.abs_diff(*b) > material.plan.5)))
        {
            return Err(E::ContextMismatch);
        }
    }
    Ok(())
}

#[cfg(test)]
#[path = "cell_head_gated_program_record_tests.rs"]
mod tests;
