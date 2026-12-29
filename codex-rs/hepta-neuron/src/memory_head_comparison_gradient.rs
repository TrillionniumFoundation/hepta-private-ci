//! Experiment-only full-batch gradient baseline for the frozen protocol.
//! No feature training, production proposal certificate, or authority is created.

use std::collections::BTreeMap;

use crate::AffineEditConstraintV1;
use crate::AffineEditGoalV1;
use crate::FrozenAffineHeadV1;
use crate::WeightEditErrorV1;
use crate::weight_edit::dot;
use crate::weight_edit::norm;
use crate::weight_edit::validate_affine_parameters;
use crate::weight_edit::validate_group;

const MAX_UPDATES: usize = 4096;
const RESIDUAL_LIMIT: f64 = 1e-10;

#[derive(Debug)]
pub(super) enum GradientFailure {
    Affine(WeightEditErrorV1),
    IterationBudgetExhausted,
    NumericalStagnation,
}

impl From<WeightEditErrorV1> for GradientFailure {
    fn from(error: WeightEditErrorV1) -> Self {
        Self::Affine(error)
    }
}

#[derive(Default, Debug)]
pub(super) struct GradientStats {
    pub(super) update_attempts: usize,
    pub(super) completed_updates: usize,
    pub(super) quality_check_attempts: usize,
    pub(super) completed_quality_checks: usize,
    pub(super) final_float_validation_calls: usize,
    pub(super) maximum_output_residual: Option<f64>,
}

pub(super) struct GradientParameters {
    pub(super) parameters: Vec<f64>,
    pub(super) delta_l2: f64,
    pub(super) maximum_output_residual: f64,
}

pub(super) struct GradientRun {
    pub(super) result: Result<GradientParameters, GradientFailure>,
    pub(super) stats: GradientStats,
}

/// The source head is unchanged and the initial parameter increment is zero.
pub(super) fn solve(
    head: &FrozenAffineHeadV1,
    constraints: &[AffineEditConstraintV1],
    maximum_delta_l2: f64,
) -> GradientRun {
    let mut stats = GradientStats::default();
    let result = solve_inner(head, constraints, maximum_delta_l2, &mut stats);
    GradientRun { result, stats }
}

fn solve_inner(
    head: &FrozenAffineHeadV1,
    constraints: &[AffineEditConstraintV1],
    maximum_delta_l2: f64,
    stats: &mut GradientStats,
) -> Result<GradientParameters, GradientFailure> {
    use WeightEditErrorV1 as E;
    let width = head.feature_width.checked_add(1).ok_or(E::Shape)?;
    if constraints.is_empty()
        || constraints.len() > 512
        || head.feature_width > 256
        || head.groups.is_empty()
        || head.groups.len() > 16
        || head.parameters.is_empty()
        || !head.parameters.len().is_multiple_of(width)
        || head.parameters.len() / width > 16
    {
        return Err(E::Shape.into());
    }
    let outputs = head.parameters.len() / width;
    let mut declared_outputs = 0_usize;
    for group in &head.groups {
        validate_group(group)?;
        declared_outputs = declared_outputs.checked_add(group.width).ok_or(E::Shape)?;
    }
    if declared_outputs != outputs {
        return Err(E::Shape.into());
    }
    if [
        head.binding.checkpoint,
        head.binding.encoder,
        head.binding.state_schema,
        head.binding.decoder,
        head.binding.objective,
    ]
    .iter()
    .any(|digest| digest.is_zero())
    {
        return Err(E::Binding.into());
    }
    if !maximum_delta_l2.is_finite() || !head.parameters.iter().all(|value| value.is_finite()) {
        return Err(E::NonFinite.into());
    }
    if maximum_delta_l2 < 0.0 {
        return Err(E::TrustRegion.into());
    }
    let mut rows = Vec::with_capacity(constraints.len());
    let mut normalized = Vec::with_capacity(constraints.len());
    let mut seen = BTreeMap::new();
    for constraint in constraints {
        if constraint.binding != head.binding {
            return Err(E::Binding.into());
        }
        if constraint.features.len() != head.feature_width {
            return Err(E::Shape.into());
        }
        if !constraint.features.iter().all(|value| value.is_finite()) {
            return Err(E::NonFinite.into());
        }
        let mut row = constraint.features.clone();
        row.push(1.0);
        let original: Vec<_> = head
            .parameters
            .chunks_exact(width)
            .map(|weights| dot(weights, &row))
            .collect();
        let target = match &constraint.goal {
            AffineEditGoalV1::ReplaceOutputs(values) => values.clone(),
            AffineEditGoalV1::PreserveOutputs => original.clone(),
        };
        if target.len() != outputs {
            return Err(E::Shape.into());
        }
        if !original
            .iter()
            .chain(&target)
            .all(|value| value.is_finite())
        {
            return Err(E::NonFinite.into());
        }
        let key: Vec<_> = row
            .iter()
            .map(|value| if *value == 0.0 { 0 } else { value.to_bits() })
            .collect();
        if let Some(previous) = seen.insert(key, target.clone())
            && previous != target
        {
            return Err(E::ConflictingTargets.into());
        }
        let scale = norm(&row);
        if !scale.is_finite() || scale <= 0.0 {
            return Err(E::NonFinite.into());
        }
        let scaled_row = row.iter().map(|value| value / scale).collect::<Vec<_>>();
        let residual = target
            .iter()
            .zip(&original)
            .map(|(new, old)| (new - old) / scale)
            .collect::<Vec<_>>();
        if !scaled_row
            .iter()
            .chain(&residual)
            .all(|value| value.is_finite())
        {
            return Err(E::NonFinite.into());
        }
        // Preserve all rows and multiplicities; no arm-specific merging.
        rows.push((row, target));
        normalized.push((scaled_row, residual));
    }
    let mut delta = vec![0.0_f64; head.parameters.len()];
    let mut next_delta = vec![0.0_f64; head.parameters.len()];
    let mut gradient = vec![0.0_f64; head.parameters.len()];
    let mut parameters = head.parameters.clone();
    for completed in 0..=MAX_UPDATES {
        for ((parameter, original), change) in
            parameters.iter_mut().zip(&head.parameters).zip(&delta)
        {
            *parameter = if *change == 0.0 {
                *original
            } else {
                original + change
            };
        }
        stats.quality_check_attempts += 1;
        let mut within = true;
        let mut maximum = 0.0_f64;
        for (row, target) in &rows {
            for (weights, expected) in parameters.chunks_exact(width).zip(target) {
                let error = (dot(weights, row) - expected).abs();
                if !error.is_finite() {
                    return Err(E::NonFinite.into());
                }
                maximum = maximum.max(error);
                within &= error <= RESIDUAL_LIMIT * (1.0 + expected.abs());
            }
        }
        stats.completed_quality_checks += 1;
        stats.maximum_output_residual = Some(maximum);
        if within {
            stats.final_float_validation_calls += 1;
            let (delta_l2, maximum_output_residual) =
                validate_affine_parameters(head, &parameters, &rows, maximum_delta_l2)?;
            return Ok(GradientParameters {
                parameters,
                delta_l2,
                maximum_output_residual,
            });
        }
        if completed == MAX_UPDATES {
            return Err(GradientFailure::IterationBudgetExhausted);
        }
        stats.update_attempts += 1;
        gradient.fill(0.0);
        for (row, target_delta) in &normalized {
            for (output, desired) in target_delta.iter().enumerate() {
                let start = output * width;
                let residual = dot(&delta[start..start + width], row) - desired;
                for (column, feature) in row.iter().enumerate() {
                    gradient[start + column] += residual * feature;
                }
            }
        }
        let mut unchanged = true;
        for ((next, old), derivative) in next_delta.iter_mut().zip(&delta).zip(&gradient) {
            // Step is exactly one for loss ||B Delta^T-C||^2/(2n).
            *next = old - derivative / normalized.len() as f64;
            if !next.is_finite() {
                return Err(E::NonFinite.into());
            }
            unchanged &= next.to_bits() == old.to_bits();
        }
        stats.completed_updates += 1;
        if unchanged {
            return Err(GradientFailure::NumericalStagnation);
        }
        std::mem::swap(&mut delta, &mut next_delta);
    }
    Err(GradientFailure::IterationBudgetExhausted)
}
