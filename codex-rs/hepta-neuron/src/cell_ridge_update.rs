//! Concrete bounded ridge proposals through the existing Cell update interface.
//!
//! The host supplies already acquired immutable statistics and must revalidate
//! their source permission before and after fitting. A numeric snapshot binding
//! is not a ledger admission, efficacy result, selection or install capability.

use std::time::Duration;
use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellCandidateKindV1;
use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellHeadV1;
use crate::CellUpdateCandidateV1;
use crate::CellUpdateOutcomeV1;
use crate::CellUpdatePortV1;
use crate::CellUpdateRequestV1;
use crate::HeadRidgeFitV1;
use crate::HeadStatisticsV1;
use crate::canonical_cell_head_digest_v1;
use crate::fit_cell_head_ridge_v1;
use crate::ridge_objective_digest_v1;
use crate::ridge_prior_digest_v1;

// Reserved numeric workspace, excluding the caller-owned immutable statistics,
// allocator overhead and process RSS. The fitter has d <= 65, a <= 16, two d*d
// f64 matrices, bounded per-action vectors, Q72 residuals and head copies; this
// 1 MiB reservation exceeds their combined backing storage. Hosts requiring an
// RSS/OS quota must enforce it outside this synchronous numerical adapter.
const WORKSPACE_BYTES: u64 = 1 << 20;

/// Exact numerical input and supported trainable groups for one frozen solve.
/// `dataset_bytes` is the canonical moment snapshot size, not raw trace bytes.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRidgeInputBindingV1 {
    pub definition_digest: Digest32,
    pub normalization_digest: Digest32,
    pub dataset_digest: Digest32,
    pub dataset_bytes: u64,
    pub credit_profile_digest: Digest32,
    pub trainable_parameters: Vec<StableId>,
    pub trainable_mask_digest: Digest32,
    pub reserved_working_bytes: u64,
}

/// Successor bytes alongside the original source-generation fit diagnostics.
/// The training contract continues to describe the prior's numerical space.
#[derive(Clone, Debug)]
pub struct CellRidgeCandidateV1 {
    pub head: CellHeadV1,
    pub training_fit: HeadRidgeFitV1,
}

/// A single immutable proposal slot. Exact retries return the original outcome;
/// a second proposal requires a fresh learner and separately admitted inputs.
/// Readback returns candidate parameters only and grants no consumer authority.
/// The elapsed limit rejects late completion; it does not preempt a running
/// solve. The candidate's working-byte field reports the numeric reservation,
/// not a measurement of allocator overhead or process peak RSS.
/// Constructor/input preparation costs are separate from the fit reservation
/// and elapsed interval reported for `propose`.
pub struct CellHeadRidgeLearnerV1<'a> {
    prior: &'a CellHeadV1,
    statistics: &'a HeadStatisticsV1,
    regularization_q24: u64,
    base_bundle_digest: Digest32,
    binding: CellRidgeInputBindingV1,
    completed: Option<(
        CellUpdateRequestV1,
        Result<CellUpdateOutcomeV1, CellExecutionError>,
    )>,
    candidate: Option<CellRidgeCandidateV1>,
}

impl<'a> CellHeadRidgeLearnerV1<'a> {
    pub fn new(
        definition: &CellDefinitionV1,
        prior: &'a CellHeadV1,
        statistics: &'a HeadStatisticsV1,
        regularization_q24: u64,
    ) -> Result<Self, CellExecutionError> {
        let definition_digest = definition.semantic_digest()?;
        if definition.cell_id != *prior.cell_id()
            || definition.runtime.head_digest != prior.head_digest()
            || definition.runtime.encoder_digest != prior.encoder_digest()
            || definition.runtime.generation != prior.generation()
            || definition.runtime.input_feature_dimension != prior.input_width()
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let contract = statistics.contract();
        contract
            .require_head(prior)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let actions: Vec<_> = definition
            .candidates
            .iter()
            .filter(|candidate| candidate.kind != CellCandidateKindV1::Abstain)
            .collect();
        if contract.normalization_digest != definition.runtime.normalization_digest
            || actions.len() != contract.action_ids.len()
            || contract
                .action_ids
                .iter()
                .enumerate()
                .any(|(index, action)| {
                    !actions.iter().any(|candidate| {
                        candidate.activation_index == index && candidate.candidate_id == *action
                    })
                })
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        if contract.objective_digest
            != ridge_objective_digest_v1(regularization_q24)
                .map_err(|_| CellExecutionError::InvalidInput)?
            || contract.prior_digest
                != ridge_prior_digest_v1(prior, &contract.action_ids)
                    .map_err(|_| CellExecutionError::InvalidInput)?
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let trainable_parameters = ["head.action.weights", "head.action.bias"]
            .into_iter()
            .map(StableId::new)
            .collect::<Result<Vec<_>, _>>()
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
        for parameter in &trainable_parameters {
            mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
            mask.extend_from_slice(parameter.as_str().as_bytes());
        }
        let (dataset_digest, dataset_bytes) = statistics
            .snapshot_binding()
            .map_err(|_| CellExecutionError::InvalidInput)?;
        Ok(Self {
            prior,
            statistics,
            regularization_q24,
            base_bundle_digest: definition.bundle_digest,
            binding: CellRidgeInputBindingV1 {
                definition_digest,
                normalization_digest: definition.runtime.normalization_digest,
                dataset_digest,
                dataset_bytes,
                credit_profile_digest: contract
                    .digest()
                    .map_err(|_| CellExecutionError::InvalidInput)?,
                trainable_parameters,
                trainable_mask_digest: Digest32::of_bytes(&mask),
                reserved_working_bytes: WORKSPACE_BYTES,
            },
            completed: None,
            candidate: None,
        })
    }

    pub fn input_binding(&self) -> &CellRidgeInputBindingV1 {
        &self.binding
    }

    pub fn prior_head(&self) -> &CellHeadV1 {
        self.prior
    }

    /// Recover the exact candidate produced by this slot after an acknowledgement
    /// loss. Source/owner revalidation and durable artifact publication are host
    /// obligations; dropping this learner drops its in-memory readback record.
    pub fn readback(
        &self,
        request: &CellUpdateRequestV1,
    ) -> Result<Option<&CellRidgeCandidateV1>, CellExecutionError> {
        match &self.completed {
            Some((original, _)) if original != request => {
                Err(CellExecutionError::OperationConflict)
            }
            Some((_, Err(error))) => Err(error.clone()),
            Some((_, Ok(_))) => Ok(self.candidate.as_ref()),
            None => Ok(None),
        }
    }
}

impl CellHeadRidgeLearnerV1<'_> {
    fn propose_measured(
        &mut self,
        request: &CellUpdateRequestV1,
        elapsed: impl FnOnce(Instant) -> Duration,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        if let Some((original, outcome)) = &self.completed {
            return if original == request {
                outcome.clone()
            } else {
                Err(CellExecutionError::OperationConflict)
            };
        }
        if request.scope.cell_id != *self.prior.cell_id()
            || request.scope.principal_digest.is_zero()
            || request.source_frontier.is_zero()
            || request.base_bundle_digest != self.base_bundle_digest
            || request.from_generation != self.prior.generation()
            || request.from_generation.get().checked_add(1)
                != Some(request.candidate_generation.get())
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let binding = &self.binding;
        if request.dataset_digest != binding.dataset_digest
            || request.dataset_bytes != binding.dataset_bytes
            || request.credit_profile_digest != binding.credit_profile_digest
            || request.trainable_parameters != binding.trainable_parameters
            || request.trainable_mask_digest != binding.trainable_mask_digest
        {
            return Err(CellExecutionError::InvalidInput);
        }
        if request.budget.maximum_steps < 1
            || request.budget.maximum_dataset_bytes < binding.dataset_bytes
            || request.budget.maximum_working_bytes < WORKSPACE_BYTES
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        if request.budget.maximum_elapsed_micros == 0 {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        let outcome = (|| {
            let started = Instant::now();
            let fit = fit_cell_head_ridge_v1(self.statistics, self.prior, self.regularization_q24)
                .map_err(|_| CellExecutionError::InvalidInput)?;
            let weight_count = self.prior.input_width() * self.prior.action_width();
            let mut changed_parameters = Vec::new();
            if fit.head.weights_q24()[..weight_count] != self.prior.weights_q24()[..weight_count] {
                changed_parameters.push(binding.trainable_parameters[0].clone());
            }
            if fit.head.bias_q24()[..self.prior.action_width()]
                != self.prior.bias_q24()[..self.prior.action_width()]
            {
                changed_parameters.push(binding.trainable_parameters[1].clone());
            }
            // Preserve every non-action coefficient and threshold; only rebind the
            // immutable fitted head to the owner's exact successor generation.
            let head = &fit.head;
            let head_digest = canonical_cell_head_digest_v1(
                head.cell_id(),
                request.candidate_generation,
                head.encoder_digest(),
                head.input_width(),
                head.action_width(),
                head.weights_q24(),
                head.bias_q24(),
                head.abstain_threshold_q24(),
            );
            let successor = CellHeadV1::new(
                head.cell_id().clone(),
                request.candidate_generation,
                head.encoder_digest(),
                head_digest,
                head.input_width(),
                head.action_width(),
                head.weights_q24().to_vec(),
                head.bias_q24().to_vec(),
                head.abstain_threshold_q24(),
            )
            .map_err(|_| CellExecutionError::InvalidInput)?;
            let elapsed_micros = u64::try_from(elapsed(started).as_nanos().div_ceil(1_000))
                .map_err(|_| CellExecutionError::DeadlineExceeded)?;
            if elapsed_micros > request.budget.maximum_elapsed_micros {
                return Err(CellExecutionError::DeadlineExceeded);
            }
            let outcome = if changed_parameters.is_empty() {
                CellUpdateOutcomeV1::NoUpdate
            } else {
                CellUpdateOutcomeV1::Candidate(Box::new(CellUpdateCandidateV1 {
                    proposal_id: request.proposal_id.clone(),
                    base_bundle_digest: request.base_bundle_digest,
                    dataset_digest: request.dataset_digest,
                    credit_profile_digest: request.credit_profile_digest,
                    trainable_mask_digest: request.trainable_mask_digest,
                    candidate_generation: request.candidate_generation,
                    candidate_artifact_digest: head_digest,
                    changed_parameters,
                    executed_steps: 1,
                    elapsed_micros,
                    peak_working_bytes: WORKSPACE_BYTES,
                    authority: AuthorityPosture::DENY_ALL,
                }))
            };
            if matches!(outcome, CellUpdateOutcomeV1::Candidate(_)) {
                self.candidate = Some(CellRidgeCandidateV1 {
                    head: successor,
                    training_fit: fit,
                });
            }
            Ok(outcome)
        })();
        self.completed = Some((request.clone(), outcome.clone()));
        outcome
    }
}

impl CellUpdatePortV1 for CellHeadRidgeLearnerV1<'_> {
    fn prepared_definition_digest(&self) -> Option<Digest32> {
        Some(self.binding.definition_digest)
    }

    fn propose(
        &mut self,
        request: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        self.propose_measured(request, |started| started.elapsed())
    }
}

#[cfg(test)]
#[path = "cell_ridge_update_tests.rs"]
mod tests;
