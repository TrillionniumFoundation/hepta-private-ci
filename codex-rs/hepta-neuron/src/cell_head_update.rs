//! Bounded dense-head proposals through the existing Cell update owner contract.
//! Data and source receipts are caller assertions; they confer no use authority.

use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellExecutionError;
use crate::CellHeadArtifactV1;
use crate::CellHeadRetentionPlanV1;
use crate::CellScopeV1;
use crate::CellUpdateBudgetV1;
use crate::CellUpdateCandidateV1;
use crate::CellUpdateOutcomeV1;
use crate::CellUpdatePortV1;
use crate::CellUpdateRequestV1;
use crate::fit_cell_head_ridge;
use crate::fit_cell_head_ridge_retained;

#[path = "cell_head_update_data.rs"]
mod data;

pub use data::CellHeadRetentionSampleV1;
pub use data::CellHeadUpdateDatasetV1;
pub use data::CellHeadUpdateObjectiveV1;
pub use data::CellHeadUpdatePlanV1;

/// One admitted immutable dataset gets one numerical attempt. The exact result,
/// including a failed attempt, replays without another fit. Conflicting retries
/// require a new admission. The enclosing host owns durable replay and consent.
/// Elapsed checks occur at bounded stage boundaries. The solver is not interrupted;
/// a hard process deadline remains the host's responsibility.
pub struct CellHeadUpdateLearnerV1<'a> {
    parent: &'a CellHeadArtifactV1,
    data: &'a CellHeadUpdateDatasetV1,
    plan: &'a CellHeadUpdatePlanV1,
    bundle: Digest32,
    dataset_digest: Digest32,
    dataset_bytes: u64,
    parameters: Vec<StableId>,
    steps: u64,
    working_bytes: u64,
    decision: Option<(Digest32, Result<CellUpdateOutcomeV1, CellExecutionError>)>,
    artifact: Option<CellHeadArtifactV1>,
}

impl CellHeadUpdateLearnerV1<'_> {
    pub fn dataset_digest(&self) -> Digest32 {
        self.dataset_digest
    }
    pub fn dataset_bytes(&self) -> u64 {
        self.dataset_bytes
    }
    /// The whole action/value scalar mask is required; uncertainty is excluded.
    pub fn trainable_parameters(&self) -> &[StableId] {
        &self.parameters
    }
    /// Weighted solver terms plus anchor-parent and both retention heads'
    /// affine products; excludes construction, hashing, allocation and comparison
    /// overhead. This arithmetic metric is not total FLOPs or CPU time.
    pub fn steps_bound(&self) -> u64 {
        self.steps
    }
    /// Local owned payload allowance, excluding borrowed inputs, allocator and
    /// RSS. Row layout uses this platform's size_of; it is not a wire-size bound.
    pub fn working_bytes_bound(&self) -> u64 {
        self.working_bytes
    }
    pub fn candidate_artifact(&self) -> Option<&CellHeadArtifactV1> {
        self.artifact.as_ref()
    }

    fn check_request(&self, r: &CellUpdateRequestV1) -> Result<(), CellExecutionError> {
        let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
        for parameter in &self.parameters {
            mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
            mask.extend_from_slice(parameter.as_str().as_bytes());
        }
        if r.scope != self.data.scope
            || r.source_frontier != self.data.source_frontier
            || r.base_bundle_digest != self.bundle
            || r.dataset_digest != self.dataset_digest
            || r.dataset_bytes != self.dataset_bytes
            || r.credit_profile_digest != self.data.credit_profile_digest
            || r.from_generation != self.parent.head().generation()
            || r.from_generation.get().checked_add(1) != Some(r.candidate_generation.get())
            || r.trainable_parameters != self.parameters
            || r.trainable_mask_digest != Digest32::of_bytes(&mask)
            || r.budget.maximum_dataset_bytes < self.dataset_bytes
            || r.budget.maximum_steps < self.steps
            || r.budget.maximum_working_bytes < self.working_bytes
            || r.budget.maximum_elapsed_micros == 0
        {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(())
    }

    fn fit(
        &self,
        r: &CellUpdateRequestV1,
        started: Instant,
    ) -> Result<(CellUpdateOutcomeV1, Option<CellHeadArtifactV1>), CellExecutionError> {
        check_elapsed(started, r.budget.maximum_elapsed_micros)?;
        let fit = match self.plan.objective {
            CellHeadUpdateObjectiveV1::Ridge => {
                fit_cell_head_ridge(self.parent.head(), &self.plan.ridge, &self.data.training)
            }
            CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight } => {
                fit_cell_head_ridge_retained(
                    self.parent.head(),
                    &CellHeadRetentionPlanV1 {
                        ridge: self.plan.ridge.clone(),
                        anchor_weight,
                    },
                    &self.data.training,
                    &self.data.anchors,
                )
            }
        }
        .map_err(|_| CellExecutionError::InvalidInput)?;
        check_elapsed(started, r.budget.maximum_elapsed_micros)?;
        let encoded = fit
            .artifact()
            .to_bytes()
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let artifact = CellHeadArtifactV1::from_bytes(&encoded)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let head = artifact.head();
        let mut before_error = 0_u128;
        let mut after_error = 0_u128;
        for row in &self.data.retention {
            check_elapsed(started, r.budget.maximum_elapsed_micros)?;
            let before = self
                .parent
                .head()
                .evaluate(&row.parent_features)
                .map_err(|_| CellExecutionError::InvalidInput)?;
            let after = head
                .evaluate(&row.candidate_features)
                .map_err(|_| CellExecutionError::InvalidInput)?;
            if before.abstain != after.abstain || before.uncertainty_q24 != after.uncertainty_q24 {
                return Err(CellExecutionError::InvalidInput);
            }
            // A lower aggregate logit loss must not conceal a formerly correct
            // action becoming wrong. Ties retain the first canonical action.
            let target = winning_action(&row.targets_q24[..head.action_width()]);
            if winning_action(&before.action_logits_q24) == target
                && winning_action(&after.action_logits_q24) != target
            {
                return Err(CellExecutionError::InvalidInput);
            }
            for ((before, after), target) in before
                .action_logits_q24
                .iter()
                .chain(std::iter::once(&before.value_q24))
                .zip(
                    after
                        .action_logits_q24
                        .iter()
                        .chain(std::iter::once(&after.value_q24)),
                )
                .zip(&row.targets_q24)
            {
                if before.abs_diff(*after) > self.plan.maximum_retention_output_delta_q24 {
                    return Err(CellExecutionError::InvalidInput);
                }
                before_error += u128::from(before.abs_diff(*target)).pow(2);
                after_error += u128::from(after.abs_diff(*target)).pow(2);
            }
        }
        if after_error.saturating_sub(before_error) > self.plan.maximum_retention_error_increase_q48
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let d = head.input_width();
        let mut changed = Vec::new();
        for row in 0..=head.action_width() {
            for column in 0..d {
                if head.weights_q24()[row * d + column]
                    != self.parent.head().weights_q24()[row * d + column]
                {
                    changed.push(self.parameters[row * (d + 1) + column].clone());
                }
            }
            if head.bias_q24()[row] != self.parent.head().bias_q24()[row] {
                changed.push(self.parameters[row * (d + 1) + d].clone());
            }
        }
        if changed.is_empty() {
            return Ok((CellUpdateOutcomeV1::NoUpdate, None));
        }
        Ok((
            CellUpdateOutcomeV1::Candidate(Box::new(CellUpdateCandidateV1 {
                proposal_id: r.proposal_id.clone(),
                base_bundle_digest: self.bundle,
                dataset_digest: self.dataset_digest,
                credit_profile_digest: r.credit_profile_digest,
                trainable_mask_digest: r.trainable_mask_digest,
                candidate_generation: r.candidate_generation,
                candidate_artifact_digest: Digest32::of_bytes(&encoded),
                changed_parameters: changed,
                executed_steps: self.steps,
                elapsed_micros: 0,
                peak_working_bytes: self.working_bytes,
                authority: AuthorityPosture::DENY_ALL,
            })),
            Some(artifact),
        ))
    }
}

impl CellUpdatePortV1 for CellHeadUpdateLearnerV1<'_> {
    fn propose(
        &mut self,
        request: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        let started = Instant::now();
        // Bound request encoding even when called directly through the trait.
        if request.trainable_parameters.len() > 1024
            || request
                .trainable_parameters
                .iter()
                .any(|id| id.as_str().len() > 64)
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let CellUpdateRequestV1 {
            proposal_id,
            scope:
                CellScopeV1 {
                    agent_id,
                    cell_id,
                    run_id,
                    principal_digest,
                },
            base_bundle_digest,
            source_frontier,
            dataset_digest,
            dataset_bytes,
            credit_profile_digest,
            trainable_mask_digest,
            trainable_parameters,
            from_generation,
            candidate_generation,
            budget:
                CellUpdateBudgetV1 {
                    maximum_dataset_bytes,
                    maximum_steps,
                    maximum_elapsed_micros,
                    maximum_working_bytes,
                },
        } = request;
        let bytes = serde_json::to_vec(&(
            "hepta.cell.dense-head.update-request.v1",
            [
                proposal_id.as_str(),
                agent_id.as_str(),
                cell_id.as_str(),
                run_id.as_str(),
            ],
            [
                principal_digest.as_array(),
                base_bundle_digest.as_array(),
                source_frontier.as_array(),
                dataset_digest.as_array(),
                credit_profile_digest.as_array(),
                trainable_mask_digest.as_array(),
            ],
            [
                *dataset_bytes,
                from_generation.get(),
                candidate_generation.get(),
                *maximum_dataset_bytes,
                *maximum_steps,
                *maximum_elapsed_micros,
                *maximum_working_bytes,
            ],
            trainable_parameters
                .iter()
                .map(StableId::as_str)
                .collect::<Vec<_>>(),
        ))
        .map_err(|_| CellExecutionError::InvalidInput)?;
        let fingerprint = Digest32::of_bytes(&bytes);
        if let Some((original, decision)) = &self.decision {
            return if *original == fingerprint {
                decision.clone()
            } else {
                Err(CellExecutionError::CommitConflict)
            };
        }
        self.check_request(request)?;
        let attempt = self.fit(request, started);
        let elapsed = u64::try_from(started.elapsed().as_micros())
            .map_err(|_| CellExecutionError::CapacityExceeded)?;
        let decision = if elapsed > request.budget.maximum_elapsed_micros {
            Err(CellExecutionError::DeadlineExceeded)
        } else {
            attempt.map(|(mut outcome, artifact)| {
                if let CellUpdateOutcomeV1::Candidate(candidate) = &mut outcome {
                    candidate.elapsed_micros = elapsed;
                }
                self.artifact = artifact;
                outcome
            })
        };
        self.decision = Some((fingerprint, decision.clone()));
        decision
    }
}

fn check_elapsed(started: Instant, maximum_micros: u64) -> Result<(), CellExecutionError> {
    if started.elapsed().as_micros() > u128::from(maximum_micros) {
        Err(CellExecutionError::DeadlineExceeded)
    } else {
        Ok(())
    }
}

fn winning_action(values: &[i64]) -> usize {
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

#[cfg(test)]
#[path = "cell_head_update_tests.rs"]
mod tests;
