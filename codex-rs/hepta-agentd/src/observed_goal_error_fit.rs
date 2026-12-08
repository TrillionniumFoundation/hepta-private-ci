//! Bounded numerical work reached only through the actual Replay/ModelUpdate
//! entry. The objective is selected-program binary cross entropy, not policy
//! imitation, pair ranking, off-policy credit or a qualification measurement.

use serde::Deserialize;
use serde::Serialize;
use std::time::Instant;

use super::model::ObservedGoalErrorModelV1;
use super::model::ObservedGoalErrorUpdatePlanV1;
use super::model::WIDTH;
use super::model::sigmoid;
use crate::SemanticPredictionResultV1;

/// Private source-owner material. The actual executed program has one target;
/// omitted programs are absent, rather than filled with a fabricated label.
#[derive(Clone, Debug, Deserialize, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ObservedGoalErrorRow {
    pub relation_sha256: String,
    pub decision_event_sha256: String,
    pub outcome_event_sha256: String,
    pub selected_candidate_id: String,
    pub feature_operation_id: String,
    pub outcome_operation_id: String,
    pub feature_f32le_sha256: String,
    pub semantic_source_sha256: String,
    pub outcome_source_sha256: String,
    pub signed_source_sha256: String,
    pub features: Vec<f32>,
    pub goal_error: bool,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ObservedGoalErrorFitMeasurementsV1 {
    pub observed_programs: usize,
    pub fabricated_counterfactual_targets: usize,
    pub steps: u32,
    pub feature_multiply_accumulates: u64,
    pub elapsed_nanos: u128,
    pub parent_observed_log_loss: f64,
    pub candidate_observed_log_loss: f64,
    pub maximum_observed_risk_change: f64,
    pub coefficient_l2_change: f64,
    pub bias_change: f64,
    pub independent_evaluation_performed: bool,
}

impl ObservedGoalErrorFitMeasurementsV1 {
    pub(super) fn numerical_bytes(&self) -> Vec<u8> {
        let mut bytes = b"hepta.observed-program-risk.f64-measurements.v1".to_vec();
        for value in [
            self.parent_observed_log_loss,
            self.candidate_observed_log_loss,
            self.maximum_observed_risk_change,
            self.coefficient_l2_change,
            self.bias_change,
        ] {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        bytes
    }
    pub(super) fn restore_numbers(&mut self, bytes: &[u8]) -> SemanticPredictionResultV1<()> {
        let bytes = bytes
            .strip_prefix(b"hepta.observed-program-risk.f64-measurements.v1")
            .ok_or("original training measurement domain changed")?;
        if bytes.len() != 40 {
            return Err("original training measurement width changed".into());
        }
        let values = bytes
            .chunks_exact(8)
            .map(|part| f64::from_le_bytes(part.try_into().expect("exact measurement f64")))
            .collect::<Vec<_>>();
        if values.iter().any(|value| !value.is_finite())
            || values[..4].iter().any(|value| *value < 0.0)
            || values[2] > 1.0
            || !(1..=16).contains(&self.observed_programs)
            || !(1..=64).contains(&self.steps)
            || self.fabricated_counterfactual_targets != 0
            || self.independent_evaluation_performed
            || self.elapsed_nanos == 0
            || self.feature_multiply_accumulates
                != self.observed_programs as u64 * WIDTH as u64 * (2 * u64::from(self.steps) + 4)
        {
            return Err("original training measurement values changed".into());
        }
        self.parent_observed_log_loss = values[0];
        self.candidate_observed_log_loss = values[1];
        self.maximum_observed_risk_change = values[2];
        self.coefficient_l2_change = values[3];
        self.bias_change = values[4];
        Ok(())
    }
}

pub(super) fn binary_log_loss(logit: f64, goal_error: bool) -> f64 {
    // The target is the observed binary error, so positive logits agree with
    // true. Form the signed margin before softplus to avoid subtracting large
    // nearly equal terms and losing a still-representable positive tail.
    let margin = if goal_error { -logit } else { logit };
    margin.max(/*other*/ 0.0) + (-margin.abs()).exp().ln_1p()
}

pub(super) fn binary_residual(logit: f64, goal_error: bool) -> f64 {
    if goal_error {
        -sigmoid(-logit)
    } else {
        sigmoid(logit)
    }
}

fn log_loss(
    model: &ObservedGoalErrorModelV1,
    features: &[Vec<f64>],
    rows: &[ObservedGoalErrorRow],
) -> SemanticPredictionResultV1<f64> {
    let mut total = 0.0;
    for (vector, row) in features.iter().zip(rows) {
        let value = model.logit(vector)?;
        total += binary_log_loss(value, row.goal_error);
    }
    let result = total / rows.len() as f64;
    if !result.is_finite() {
        return Err("observed BCE overflow".into());
    }
    Ok(result)
}

pub(super) fn fit(
    parent: &ObservedGoalErrorModelV1,
    rows: &[ObservedGoalErrorRow],
    plan: &ObservedGoalErrorUpdatePlanV1,
    check_current: &dyn Fn() -> SemanticPredictionResultV1<()>,
) -> SemanticPredictionResultV1<(ObservedGoalErrorModelV1, ObservedGoalErrorFitMeasurementsV1)> {
    let started = Instant::now();
    parent.validate()?;
    plan.validate()?;
    if !(1..=16).contains(&rows.len()) {
        return Err("1..16 genuinely observed programs required".into());
    }
    check_current()?;
    let features = rows
        .iter()
        .map(|row| parent.normalized(&row.features))
        .collect::<Result<Vec<_>, _>>()?;
    let mut candidate = parent.clone();
    candidate.generation = parent
        .generation
        .checked_add(1)
        .ok_or("risk candidate generation overflow")?;
    let before = log_loss(parent, &features, rows)?;
    for _ in 0..plan.steps {
        check_current()?;
        if started.elapsed().as_micros() >= u128::from(plan.maximum_elapsed_micros) {
            return Err("actual observed-risk fitting exceeded its original budget".into());
        }
        let mut gradient = vec![0.0; WIDTH];
        let mut bias_gradient = 0.0;
        for (vector, row) in features.iter().zip(rows) {
            let residual =
                binary_residual(candidate.logit(vector)?, row.goal_error) / rows.len() as f64;
            for (gradient, feature) in gradient.iter_mut().zip(vector) {
                *gradient += residual * feature;
            }
            bias_gradient += residual;
        }
        for ((weight, original), gradient) in candidate
            .coefficients
            .iter_mut()
            .zip(&parent.coefficients)
            .zip(gradient)
        {
            *weight -=
                plan.learning_rate * (gradient + plan.parent_anchor_l2 * (*weight - original));
        }
        candidate.bias -= plan.learning_rate
            * (bias_gradient + plan.parent_anchor_l2 * (candidate.bias - parent.bias));
        candidate.validate()?;
    }
    let after = log_loss(&candidate, &features, rows)?;
    let mut maximum_change: f64 = 0.0;
    for vector in &features {
        maximum_change = maximum_change
            .max((sigmoid(candidate.logit(vector)?) - sigmoid(parent.logit(vector)?)).abs());
    }
    let coefficient_l2_change = candidate
        .coefficients
        .iter()
        .zip(&parent.coefficients)
        .map(|(after, before)| (after - before).powi(2))
        .sum::<f64>()
        .sqrt();
    if !coefficient_l2_change.is_finite() {
        return Err("candidate displacement is nonfinite".into());
    }
    check_current()?;
    if started.elapsed().as_micros() >= u128::from(plan.maximum_elapsed_micros) {
        return Err("observed-risk measurements exceeded original fitting budget".into());
    }
    let measurements = ObservedGoalErrorFitMeasurementsV1 {
        observed_programs: rows.len(),
        fabricated_counterfactual_targets: 0,
        steps: plan.steps,
        feature_multiply_accumulates: rows.len() as u64
            * WIDTH as u64
            * (2 * u64::from(plan.steps) + 4),
        elapsed_nanos: started.elapsed().as_nanos(),
        parent_observed_log_loss: before,
        candidate_observed_log_loss: after,
        maximum_observed_risk_change: maximum_change,
        coefficient_l2_change,
        bias_change: candidate.bias - parent.bias,
        independent_evaluation_performed: false,
    };
    Ok((candidate, measurements))
}
