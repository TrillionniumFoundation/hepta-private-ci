//! Actual paired owner batches and per-source retention after the original fit.
use super::Calls;
use super::CellHeadDualNumericalObservationV1;
use super::CellHeadDualUpdateCandidateV1;
use super::CellHeadDualUpdateLearnerV1;
use super::CellHeadDualUpdateOutcomeV1;
use super::CellHeadDualUpdateRequestV1;
use super::elapsed;
use crate::CellExecutionError as E;
use crate::CellHeadArtifactV1;
use crate::fit_cell_head_action_only_dual_ridge;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::time::Instant;

impl CellHeadDualUpdateLearnerV1<'_> {
    pub(super) fn fit(
        &self,
        r: &CellHeadDualUpdateRequestV1,
        started: Instant,
        calls: &mut Calls,
    ) -> Result<(CellHeadDualUpdateOutcomeV1, Option<CellHeadArtifactV1>), E> {
        elapsed(started, r.budget.maximum_elapsed_micros)?;
        let encoded = if let Some(program) = &self.material.program {
            let mut observed = crate::CellHeadGatedProgramObservationV1 {
                program_digest: program.digest()?.into_array(),
                parent_evaluations_attempted: 0,
                increments_q24: vec![0; program.gates.len()],
                artifact_constructed: false,
                elapsed_nanos: 0,
            };
            let result = crate::cell_head_gated_program::execute(
                self.parent.head(),
                self.data,
                program,
                self.plan.ridge.maximum_parameter_delta_q24,
                &mut observed,
            );
            calls.program = Some(observed);
            result?.to_bytes().map_err(|_| E::InvalidInput)?
        } else {
            calls.fit_attempted = true;
            let fitter_start = Instant::now();
            let result = fit_cell_head_action_only_dual_ridge(
                self.parent.head(),
                &self.plan.ridge,
                &self.data.training,
            );
            calls.fitter_nanos = fitter_start.elapsed().as_nanos();

            {
                let fit = result.map_err(|_| E::InvalidInput)?;
                let observed = fit.receipt().fit;
                calls.numerical = Some(CellHeadDualNumericalObservationV1 {
                    training_digest: observed.training_digest,
                    plan_digest: observed.plan_digest,
                    training_rows: observed.training_rows,
                    solver_payload_bytes_bound: observed.solver_payload_bytes_bound,
                    solver_multiply_adds: observed.solver_multiply_adds,
                    fit_elapsed_nanos: observed.fit_elapsed_nanos,
                    solver_elapsed_nanos: observed.solver_elapsed_nanos,
                    freeze_elapsed_nanos: observed.freeze_elapsed_nanos,
                    condition_estimate_bits: observed.condition_estimate.to_bits(),
                    maximum_relative_residual_bits: observed.maximum_relative_residual.to_bits(),
                    maximum_parameter_delta_q24: observed.maximum_parameter_delta_q24,
                });
                elapsed(started, r.budget.maximum_elapsed_micros)?;
                fit.artifact().to_bytes().map_err(|_| E::InvalidInput)?
            }
        };
        let artifact = CellHeadArtifactV1::from_bytes(&encoded).map_err(|_| E::InvalidInput)?;
        let head = artifact.head();
        let parent = self.parent.head();
        let frozen = parent.action_width() * parent.input_width();
        if head.weights_q24()[frozen..] != parent.weights_q24()[frozen..]
            || head.bias_q24()[parent.action_width()..]
                != parent.bias_q24()[parent.action_width()..]
            || head.abstain_threshold_q24() != parent.abstain_threshold_q24()
        {
            return Err(E::InvalidInput);
        }
        let mut before_error = 0_u128;
        let mut after_error = 0_u128;
        let mut source_errors = [(0_u128, 0_u128); 16];
        for (index, row) in self.data.retention.iter().enumerate() {
            elapsed(started, r.budget.maximum_elapsed_micros)?;
            calls.parent_retention += 1;
            let before = parent
                .evaluate(&row.parent_features)
                .map_err(|_| E::InvalidInput)?;
            calls.candidate_retention += 1;
            let after = head
                .evaluate(&row.candidate_features)
                .map_err(|_| E::InvalidInput)?;
            if before.value_q24 != after.value_q24
                || before.uncertainty_q24 != after.uncertainty_q24
                || before.abstain != after.abstain
                || (winner(&before.action_logits_q24) == winner(&row.targets_q24)
                    && winner(&after.action_logits_q24) != winner(&row.targets_q24))
            {
                return Err(E::InvalidInput);
            }
            if self.material.program.is_some() {
                let action = winner(&row.targets_q24);
                if crate::cell_head_gated_program::margin(&after.action_logits_q24, action)
                    < crate::cell_head_gated_program::margin(&before.action_logits_q24, action)
                {
                    return Err(E::InvalidInput);
                }
            }
            let mut losses = (0_u128, 0_u128);
            for ((before, after), target) in before
                .action_logits_q24
                .iter()
                .zip(after.action_logits_q24.iter())
                .zip(&row.targets_q24)
            {
                if before.abs_diff(*after) > self.plan.maximum_retention_output_delta_q24 {
                    return Err(E::InvalidInput);
                }
                losses.0 += u128::from(before.abs_diff(*target)).pow(2);
                losses.1 += u128::from(after.abs_diff(*target)).pow(2);
            }
            before_error += losses.0;
            after_error += losses.1;
            let group = &mut source_errors[self.retention_groups[index]];
            group.0 += losses.0;
            group.1 += losses.1;
        }
        if self.material.program.is_none()
            && (after_error.saturating_sub(before_error)
                > self.plan.maximum_retention_error_increase_q48
                || source_errors[..self.material.groups.len()]
                    .iter()
                    .any(|(before, after)| after > before))
        {
            return Err(E::InvalidInput);
        }
        let mut changed = Vec::with_capacity(self.mask.scalar_count() as usize);
        let d = head.input_width();
        for row in 0..head.action_width() {
            for column in 0..d {
                if head.weights_q24()[row * d + column] != parent.weights_q24()[row * d + column] {
                    changed.push((row * (d + 1) + column) as u32);
                }
            }
            if head.bias_q24()[row] != parent.bias_q24()[row] {
                changed.push((row * (d + 1) + d) as u32);
            }
        }
        if changed.is_empty() {
            return Ok((CellHeadDualUpdateOutcomeV1::NoUpdate, None));
        }
        Ok((
            CellHeadDualUpdateOutcomeV1::Candidate(Box::new(CellHeadDualUpdateCandidateV1 {
                request_digest: r.digest()?,
                dataset_digest: self.dataset,
                action_mask_digest: self.mask.digest(),
                candidate_generation: r.candidate_generation,
                candidate_artifact_digest: Digest32::of_bytes(&encoded),
                changed_scalar_indices: changed,
                executed_steps: self.steps,
                elapsed_micros: 0,
                internal_payload_bytes_bound: self.payload,
                authority: AuthorityPosture::DENY_ALL,
            })),
            Some(artifact),
        ))
    }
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
