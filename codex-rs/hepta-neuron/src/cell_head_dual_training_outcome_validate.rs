//! Verify recorded facts without refitting or reconstructing Encoder capabilities.
use super::super::CellHeadTrainingErrorV1 as E;
use super::types::*;
use crate::CellExecutionError as L;
use crate::CellHeadArtifactV1;
use crate::CellHeadDualNumericalObservationV1;
use crate::CellHeadDualUpdateOutcomeV1;
use crate::cell_head_dual_update::material;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
#[path = "cell_head_gated_program_record.rs"]
mod program_record;

fn numerical(
    observed: &CellHeadDualNumericalObservationV1,
    m: &material::Material,
    input_width: usize,
    action_width: usize,
) -> Result<(), E> {
    let rows: BTreeMap<_, _> = m.rows.iter().map(|r| (r.row, r)).collect();
    let n = m.training_order.len() as u64;
    let p = input_width as u64 + 1;
    let k = action_width as u64;
    let mut samples = Digest32::of_parts(&[
        b"hepta.cell-head-action-only-onehot-ridge.samples.v1",
        &n.to_be_bytes(),
    ]);
    for id in &m.training_order {
        let row = rows.get(id).ok_or(E::ContextMismatch)?;
        let targets: Vec<u8> = row
            .targets_q24
            .iter()
            .flat_map(|v| v.to_be_bytes())
            .collect();
        samples = Digest32::of_parts(&[
            samples.as_array(),
            &row.row,
            &row.source,
            &row.input,
            &row.features,
            &m.generations[0].to_be_bytes(),
            &(row.targets_q24.len() as u64).to_be_bytes(),
            &targets,
        ]);
    }
    let profile = crate::CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1.as_bytes();
    let training = Digest32::of_parts(&[profile, samples.as_array()]);
    let plan = Digest32::of_parts(&[
        profile,
        &m.plan.0.to_be_bytes(),
        &p.to_be_bytes(),
        &n.to_be_bytes(),
        &k.to_be_bytes(),
        &m.plan.1.to_be_bytes(),
        &m.plan.2.to_be_bytes(),
        &m.plan.3.to_be_bytes(),
    ]);
    let payload = 8 * (2 * n * n + 2 * k * n + 4 * n);
    let terms = n * n * p + 2 * k * n * p + (n * n * n - n) / 6 + (n + k) * n * (2 * n - 1);
    let condition = f64::from_bits(observed.condition_estimate_bits);
    let residual = f64::from_bits(observed.maximum_relative_residual_bits);
    if observed.training_digest != training
        || observed.plan_digest != plan
        || observed.training_rows as u64 != n
        || observed.solver_payload_bytes_bound != payload
        || observed.solver_multiply_adds != terms
        || observed.maximum_parameter_delta_q24 < 0
        || observed.maximum_parameter_delta_q24 > m.plan.1
        || !condition.is_finite()
        || condition < 1.0
        || !residual.is_finite()
        || residual < 0.0
        || observed
            .solver_elapsed_nanos
            .checked_add(observed.freeze_elapsed_nanos)
            .is_none_or(|sum| sum > observed.fit_elapsed_nanos)
    {
        return Err(E::ContextMismatch);
    }
    Ok(())
}
pub(super) fn validate(
    owners: &CellHeadDualTrainingOwnerBindingV1,
    admission: &CellHeadDualTrainingAdmissionV1,
    outcome: &CellHeadDualTrainingRecordedOutcomeV1,
) -> Result<(), E> {
    let facts = super::material::validate_inputs(owners, &admission.inputs)?;
    if outcome.before_fit.sources.len() != owners.sources.len()
        || outcome.before_record.sources.len() != owners.sources.len()
    {
        return Err(E::ContextMismatch);
    }
    let entered = outcome.model_entry.as_ref() == Ok(&admission.model_update)
        && super::grants::equal_to_admission(owners, admission, &outcome.before_fit).is_ok();
    let Some(attempt) = &outcome.attempt else {
        return if !entered && outcome.artifact.is_none() {
            Ok(())
        } else {
            Err(E::ContextMismatch)
        };
    };
    if !entered {
        return Err(E::ContextMismatch);
    }
    let r = &admission.inputs.request;
    let parent = admission.inputs.parent.head();
    let before = attempt.parent_retention_evaluations_attempted;
    let after = attempt.candidate_retention_evaluations_attempted;
    let m: material::Material = serde_json::from_slice(&admission.inputs.material_observations)
        .map_err(|_| E::JournalCorrupt)?;
    let is_program = m.program.is_some();
    let numerical_attempted = attempt.fit_attempted || attempt.program.is_some();
    let numerical_succeeded = attempt.numerical.is_some()
        || attempt
            .program
            .as_ref()
            .is_some_and(|p| p.artifact_constructed);
    if attempt.authority.grants_any()
        || attempt.request_digest != r.digest()?
        || attempt.dataset_digest != r.dataset_digest()
        || attempt.parent_head_digest != parent.head_digest()
        || before as usize > facts.retention_rows
        || after > before
        || before - after > 1
        || attempt.elapsed_nanos < attempt.fitter_call_elapsed_nanos
        || (is_program
            && (attempt.fit_attempted
                || attempt.numerical.is_some()
                || attempt.fitter_call_elapsed_nanos != 0))
        || (!is_program && attempt.program.is_some())
        || (!numerical_attempted
            && (before != 0
                || after != 0
                || attempt.numerical.is_some()
                || attempt.fitter_call_elapsed_nanos != 0))
        || (!numerical_attempted
            && !matches!(
                &attempt.result,
                Err(L::DeadlineExceeded | L::CapacityExceeded)
            ))
        || (!numerical_succeeded && (before != 0 || after != 0 || attempt.result.is_ok()))
        || (attempt.result.is_ok()
            && (!numerical_attempted || before as usize != facts.retention_rows || after != before))
    {
        return Err(E::ContextMismatch);
    }
    if let Some(n) = &attempt.numerical {
        numerical(n, &m, parent.input_width(), parent.action_width())?;
        if n.fit_elapsed_nanos > attempt.fitter_call_elapsed_nanos {
            return Err(E::ContextMismatch);
        }
    }
    if let Some(program) = &attempt.program {
        if program.elapsed_nanos > attempt.elapsed_nanos {
            return Err(E::ContextMismatch);
        }
        program_record::validate(
            program,
            &m,
            parent,
            outcome.artifact.as_ref(),
            attempt.result.is_ok(),
        )?;
    }
    let candidate = match (&attempt.result, &outcome.artifact) {
        (Ok(CellHeadDualUpdateOutcomeV1::Candidate(c)), Some(_)) => c,
        (Ok(CellHeadDualUpdateOutcomeV1::NoUpdate), None) => {
            if attempt
                .numerical
                .as_ref()
                .map(|n| n.maximum_parameter_delta_q24)
                .or_else(|| {
                    attempt
                        .program
                        .as_ref()
                        .map(|p| p.increments_q24.iter().copied().max().unwrap_or(0))
                })
                != Some(0)
            {
                return Err(E::ContextMismatch);
            }
            return Ok(());
        }
        (Err(L::InvalidInput | L::DeadlineExceeded | L::CapacityExceeded), None) => return Ok(()),
        _ => return Err(E::ContextMismatch),
    };
    let artifact = outcome.artifact.as_ref().ok_or(E::ContextMismatch)?;
    let bytes = artifact.to_bytes().map_err(|_| E::ContextMismatch)?;
    let head = artifact.head();
    let d = parent.input_width();
    let a = parent.action_width();
    if candidate.request_digest != r.digest()?
        || candidate.dataset_digest != r.dataset_digest()
        || candidate.action_mask_digest != r.action_mask().digest()
        || candidate.candidate_generation != r.candidate_generation()
        || candidate.candidate_artifact_digest != Digest32::of_bytes(&bytes)
        || candidate.authority.grants_any()
        || candidate.executed_steps != facts.steps
        || candidate.internal_payload_bytes_bound != facts.payload
        || candidate.executed_steps > r.budget().maximum_steps
        || candidate.internal_payload_bytes_bound > r.budget().maximum_working_bytes
        || candidate.elapsed_micros > r.budget().maximum_elapsed_micros
        || attempt.elapsed_nanos < u128::from(candidate.elapsed_micros) * 1000
        || head.cell_id() != parent.cell_id()
        || head.encoder_digest() != parent.encoder_digest()
        || head.generation() != r.candidate_generation()
        || head.input_width() != d
        || head.action_width() != a
        || head.weights_q24()[a * d..] != parent.weights_q24()[a * d..]
        || head.bias_q24()[a..] != parent.bias_q24()[a..]
        || head.abstain_threshold_q24() != parent.abstain_threshold_q24()
    {
        return Err(E::ContextMismatch);
    }
    let mut changed = Vec::with_capacity(r.action_mask().scalar_count() as usize);
    let mut delta = 0_i64;
    for row in 0..a {
        for column in 0..=d {
            let (old, new) = if column == d {
                (parent.bias_q24()[row], head.bias_q24()[row])
            } else {
                (
                    parent.weights_q24()[row * d + column],
                    head.weights_q24()[row * d + column],
                )
            };
            if old != new {
                changed.push((row * (d + 1) + column) as u32);
            }
            delta = delta.max((new - old).abs());
        }
    }
    if changed.is_empty()
        || changed != candidate.changed_scalar_indices
        || attempt
            .numerical
            .as_ref()
            .map(|n| n.maximum_parameter_delta_q24)
            .or_else(|| {
                attempt
                    .program
                    .as_ref()
                    .map(|p| p.increments_q24.iter().copied().max().unwrap_or(0))
            })
            != Some(delta)
        || CellHeadArtifactV1::from_bytes(&bytes).map_err(|_| E::ContextMismatch)? != *artifact
    {
        return Err(E::ContextMismatch);
    }
    Ok(())
}
pub(super) fn qualification(
    owners: &CellHeadDualTrainingOwnerBindingV1,
    admission: &CellHeadDualTrainingAdmissionV1,
    outcome: &CellHeadDualTrainingRecordedOutcomeV1,
) -> Result<(), E> {
    validate(owners, admission, outcome)?;
    if outcome.model_entry.as_ref() != Ok(&admission.model_update) {
        return Err(outcome
            .model_entry
            .as_ref()
            .err()
            .cloned()
            .unwrap_or(E::AuthorizationChanged));
    }
    super::grants::equal_to_admission(owners, admission, &outcome.before_fit)?;
    super::grants::equal_to_admission(owners, admission, &outcome.before_record)?;
    let attempt = outcome.attempt.as_ref().ok_or(E::InvalidInput)?;
    attempt
        .result
        .as_ref()
        .map(|_| ())
        .map_err(|e| E::Learner(e.clone()))
}
