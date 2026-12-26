//! Bounded dense-head proposals through the existing Cell update owner contract.
//! Data and source receipts are caller assertions; they confer no use authority.

use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellExecutionError;
use crate::CellHeadActionOnlySourceSetV1;
use crate::CellHeadActionOnlyStatisticsV1;
use crate::CellHeadArtifactV1;
use crate::CellUpdateCandidateV1;
use crate::CellUpdateOutcomeV1;
use crate::CellUpdatePortV1;
use crate::CellUpdateRequestV1;
use crate::cell_head_ridge::TargetChannels;
use crate::fit_cell_head_action_only_ridge;
use crate::fit_cell_head_ridge;

#[path = "cell_head_update_dual.rs"]
pub(crate) mod dual;
pub use dual::CellHeadDualUpdatePlanV1;

#[path = "cell_head_update_data.rs"]
mod data;

#[path = "cell_head_update_anchors.rs"]
mod anchors;
pub use anchors::CellHeadUpdateObjectiveV1;

#[path = "cell_head_update_action.rs"]
mod action_head;

#[path = "cell_head_update_statistics.rs"]
mod statistics;

#[path = "cell_head_update_source_set.rs"]
mod source_set;

#[path = "cell_head_update_source_retention.rs"]
mod source_retention;

#[path = "cell_head_source_rows.rs"]
pub(crate) mod source_rows;

#[path = "cell_head_update_observations.rs"]
pub(crate) mod observations;

#[path = "cell_head_update_request.rs"]
pub(crate) mod request;

pub use action_head::CellActionHeadTrainingSpecV1;
pub use data::CellHeadRetentionSampleV1;
pub use data::CellHeadUpdateDatasetV1;
pub use data::CellHeadUpdatePlanV1;
pub use source_retention::CELL_HEAD_ACTION_ONLY_SOURCE_RETENTION_UPDATE_PROFILE_V1;
pub use source_retention::CellHeadSourceRetentionGroupV1;
pub use source_rows::CellHeadSourceRowObservationV1;
pub use source_rows::CellHeadSourceRowsViewV1;
pub use source_rows::DecodedCellHeadSourceRowsV1;
pub use source_set::CELL_HEAD_ACTION_ONLY_SOURCE_SET_UPDATE_PROFILE_V1;
pub use statistics::CELL_HEAD_ACTION_ONLY_STATISTICS_UPDATE_PROFILE_V1;

#[derive(Clone, Copy)]
enum UpdateStatistics<'a> {
    Single(&'a CellHeadActionOnlyStatisticsV1),
    SourceSet(&'a CellHeadActionOnlySourceSetV1),
}

/// Original admitted proposal observation, including NoUpdate and errors.
/// This in-memory readback is not a physical cost meter or reward authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadUpdateAttemptReceiptV1 {
    pub request_digest: Digest32,
    pub dataset_digest: Digest32,
    pub parent_head_digest: Digest32,
    /// Entered the fitter API; does not imply that its solver completed.
    pub fit_attempted: bool,
    /// Incremented immediately before each actual parent evaluate call.
    pub parent_retention_evaluations_attempted: u32,
    /// Incremented immediately before each actual candidate evaluate call.
    pub candidate_retention_evaluations_attempted: u32,
    /// Local elapsed time from first propose entry through decision retention.
    /// Includes request preflight, fitting, cold decode and retention evaluation;
    /// excludes earlier dataset/encoder construction and caller work. Not CPU time.
    pub elapsed_nanos: u128,
    pub result: Result<CellUpdateOutcomeV1, CellExecutionError>,
    pub authority: AuthorityPosture,
}

#[derive(Default, Debug, Eq, PartialEq)]
struct AttemptCalls {
    fit_attempted: bool,
    parent_retention: u32,
    candidate_retention: u32,
}

/// One admitted immutable dataset gets one numerical attempt. The exact result,
/// including a failed attempt, replays without another fit. Conflicting retries
/// require a new admission. The enclosing host owns durable replay and consent.
/// Elapsed checks occur at bounded stage boundaries. The solver is not interrupted;
/// a hard process deadline remains the host's responsibility.
pub struct CellHeadUpdateLearnerV1<'a> {
    parent: &'a CellHeadArtifactV1,
    data: &'a CellHeadUpdateDatasetV1,
    parent_anchors: Option<anchors::ParentAnchors<'a>>,
    plan: dual::PlanRef<'a>,
    target_channels: TargetChannels,
    statistics: Option<UpdateStatistics<'a>>,
    source_retention: Option<source_retention::SourceRetentionPartition>,
    bundle: Digest32,
    dataset_digest: Digest32,
    dataset_bytes: u64,
    // Canonical observations only; never decoded back into private batches.
    admission_material: Vec<u8>,
    action_context: Option<(crate::CellActionHeadBindingV1, CellActionHeadTrainingSpecV1)>,
    parameters: Vec<StableId>,
    steps: u64,
    working_bytes: u64,
    attempt: Option<CellHeadUpdateAttemptReceiptV1>,
    artifact: Option<CellHeadArtifactV1>,
    dual_fit: Option<crate::CellHeadActionOnlyDualFitV1>,
}

impl CellHeadUpdateLearnerV1<'_> {
    /// Exact base identity required by this learner's request domain.
    /// Legacy callers retain the admitted CellDefinition bundle; action-head
    /// callers use the distinct complete training-binding commitment.
    pub fn proposal_base_digest(&self) -> Digest32 {
        self.bundle
    }
    pub fn dataset_digest(&self) -> Digest32 {
        self.dataset_digest
    }
    pub fn dataset_bytes(&self) -> u64 {
        self.dataset_bytes
    }
    /// The exact target profile's scalar mask; frozen channels are excluded.
    pub fn trainable_parameters(&self) -> &[StableId] {
        &self.parameters
    }
    /// Legacy solver terms or dual proposal + reserved integer completion check,
    /// plus both retention heads' affine products. Separate dual receipt bins
    /// remain authoritative; strict source retention adds two per-row group-loss
    /// accumulations and one comparison per source. This sum is not a physical
    /// work meter. Excludes construction, hashing, allocation and comparison overhead.
    pub fn steps_bound(&self) -> u64 {
        self.steps
    }
    /// Proposal numerical payload bound, excluding retained admission input,
    /// borrowed batches, allocator and process RSS.
    pub fn working_bytes_bound(&self) -> u64 {
        self.working_bytes
    }
    /// Original numerical proposal, including a proposal later rejected by
    /// retention or elapsed limits. It grants no artifact adoption or fresh use.
    pub fn dual_fit_observation(&self) -> Option<&crate::CellHeadActionOnlyDualFitV1> {
        self.dual_fit.as_ref()
    }
    pub fn candidate_artifact(&self) -> Option<&CellHeadArtifactV1> {
        self.artifact.as_ref()
    }
    /// Same original receipt on every replay; conflicting calls never replace it.
    /// Preflight rejection before an admitted attempt leaves None. Its validation
    /// overhead is not zero merely because no numerical attempt was admitted.
    pub fn attempt_receipt(&self) -> Option<&CellHeadUpdateAttemptReceiptV1> {
        self.attempt.as_ref()
    }

    /// A durable host can retain these observations, but cannot cold-rebuild
    /// SharedFeatureBatch capabilities. This initial owner accepts per-row
    /// action-only proposals; moments-backed ownership is a separate admission.
    pub(crate) fn training_admission_material(
        &self,
    ) -> Result<
        (
            &CellHeadArtifactV1,
            &[u8],
            &crate::CellActionHeadBindingV1,
            &CellActionHeadTrainingSpecV1,
        ),
        CellExecutionError,
    > {
        if self.target_channels != TargetChannels::ActionOnlyOneHot || self.statistics.is_some() {
            return Err(CellExecutionError::InvalidInput);
        }
        let (binding, supervision) = self
            .action_context
            .as_ref()
            .ok_or(CellExecutionError::InvalidInput)?;
        Ok((self.parent, &self.admission_material, binding, supervision))
    }

    pub(crate) fn check_request(&self, r: &CellUpdateRequestV1) -> Result<(), CellExecutionError> {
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
        &mut self,
        r: &CellUpdateRequestV1,
        started: Instant,
        calls: &mut AttemptCalls,
    ) -> Result<(CellUpdateOutcomeV1, Option<CellHeadArtifactV1>), CellExecutionError> {
        check_elapsed(started, r.budget.maximum_elapsed_micros)?;
        calls.fit_attempted = true;
        let encode = |artifact: &CellHeadArtifactV1| {
            check_elapsed(started, r.budget.maximum_elapsed_micros)?;
            artifact
                .to_bytes()
                .map_err(|_| CellExecutionError::InvalidInput)
        };
        let encoded = match self.plan {
            dual::PlanRef::Legacy(plan) => match self.statistics {
                Some(UpdateStatistics::Single(statistics)) => encode(
                    statistics
                        .fit(self.parent.head(), &plan.ridge)
                        .map_err(|_| CellExecutionError::InvalidInput)?
                        .artifact(),
                ),
                Some(UpdateStatistics::SourceSet(sources)) => encode(
                    sources
                        .fit(self.parent.head(), &plan.ridge)
                        .map_err(|_| CellExecutionError::InvalidInput)?
                        .artifact(),
                ),
                None => match self.target_channels {
                    TargetChannels::ActionAndValue => match self.parent_anchors {
                        None => encode(
                            fit_cell_head_ridge(
                                self.parent.head(),
                                &plan.ridge,
                                &self.data.training,
                            )
                            .map_err(|_| CellExecutionError::InvalidInput)?
                            .artifact(),
                        ),
                        Some(anchors) => encode(
                            crate::fit_cell_head_ridge_retained(
                                self.parent.head(),
                                &crate::CellHeadRetentionPlanV1 {
                                    ridge: plan.ridge.clone(),
                                    anchor_weight: anchors.anchor_weight,
                                },
                                &self.data.training,
                                anchors.rows,
                            )
                            .map_err(|_| CellExecutionError::InvalidInput)?
                            .artifact(),
                        ),
                    },
                    TargetChannels::ActionOnlyOneHot => encode(
                        fit_cell_head_action_only_ridge(
                            self.parent.head(),
                            &plan.ridge,
                            &self.data.training,
                        )
                        .map_err(|_| CellExecutionError::InvalidInput)?
                        .artifact(),
                    ),
                },
            },
            dual::PlanRef::Dual(plan) => {
                let (binding, supervision) = self
                    .action_context
                    .as_ref()
                    .ok_or(CellExecutionError::InvalidInput)?;
                let fit = crate::fit_cell_head_action_only_dual(
                    binding,
                    supervision,
                    &self.data.scope,
                    self.parent,
                    &plan.numerical,
                    &self.data.training,
                )
                .map_err(|_| CellExecutionError::InvalidInput)?;
                let encoded = encode(fit.artifact());
                self.dual_fit = Some(fit);
                encoded
            }
        }?;
        let (retention_error, retention_delta) = self.plan.retention_limits();
        let artifact = CellHeadArtifactV1::from_bytes(&encoded)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let head = artifact.head();
        let mut before_error = 0_u128;
        let mut after_error = 0_u128;
        let mut source_errors = [(0_u128, 0_u128); 16];
        for (row_index, row) in self.data.retention.iter().enumerate() {
            check_elapsed(started, r.budget.maximum_elapsed_micros)?;
            calls.parent_retention += 1;
            let before = self
                .parent
                .head()
                .evaluate(&row.parent_features)
                .map_err(|_| CellExecutionError::InvalidInput)?;
            calls.candidate_retention += 1;
            let after = head
                .evaluate(&row.candidate_features)
                .map_err(|_| CellExecutionError::InvalidInput)?;
            if before.abstain != after.abstain
                || before.uncertainty_q24 != after.uncertainty_q24
                || (self.target_channels == TargetChannels::ActionOnlyOneHot
                    && before.value_q24 != after.value_q24)
            {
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
            let mut row_before_error = 0_u128;
            let mut row_after_error = 0_u128;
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
                if before.abs_diff(*after) > retention_delta {
                    return Err(CellExecutionError::InvalidInput);
                }
                row_before_error += u128::from(before.abs_diff(*target)).pow(2);
                row_after_error += u128::from(after.abs_diff(*target)).pow(2);
            }
            before_error += row_before_error;
            after_error += row_after_error;
            if let Some(partition) = &self.source_retention {
                let errors = &mut source_errors[usize::from(partition.row_sources[row_index])];
                errors.0 += row_before_error;
                errors.1 += row_after_error;
            }
        }
        if after_error.saturating_sub(before_error) > retention_error {
            return Err(CellExecutionError::InvalidInput);
        }
        if let Some(partition) = &self.source_retention
            && source_errors[..partition.source_count]
                .iter()
                .any(|(before, after)| after > before)
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let d = head.input_width();
        let mut changed = Vec::new();
        for row in 0..self.target_channels.count(head.action_width()) {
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
        let fingerprint = Digest32::of_bytes(&request::encode(request)?);
        if let Some(original) = &self.attempt {
            return if original.request_digest == fingerprint {
                original.result.clone()
            } else {
                Err(CellExecutionError::CommitConflict)
            };
        }
        self.check_request(request)?;
        let mut calls = AttemptCalls::default();
        let attempt = self.fit(request, started, &mut calls);
        let decision = match u64::try_from(started.elapsed().as_micros()) {
            Err(_) => Err(CellExecutionError::CapacityExceeded),
            Ok(elapsed) if elapsed > request.budget.maximum_elapsed_micros => {
                Err(CellExecutionError::DeadlineExceeded)
            }
            Ok(elapsed) => attempt.map(|(mut outcome, artifact)| {
                if let CellUpdateOutcomeV1::Candidate(candidate) = &mut outcome {
                    candidate.elapsed_micros = elapsed;
                }
                self.artifact = artifact;
                outcome
            }),
        };
        let retained_result = decision.clone();
        self.attempt = Some(CellHeadUpdateAttemptReceiptV1 {
            request_digest: fingerprint,
            dataset_digest: self.dataset_digest,
            parent_head_digest: self.parent.head().head_digest(),
            fit_attempted: calls.fit_attempted,
            parent_retention_evaluations_attempted: calls.parent_retention,
            candidate_retention_evaluations_attempted: calls.candidate_retention,
            elapsed_nanos: started.elapsed().as_nanos(),
            result: retained_result,
            authority: AuthorityPosture::DENY_ALL,
        });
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
