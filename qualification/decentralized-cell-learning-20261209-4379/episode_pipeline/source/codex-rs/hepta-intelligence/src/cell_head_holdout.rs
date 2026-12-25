//! Real CellHead execution behind the existing consumed-holdout product API.
//!
//! The host supplies independent, authorized observations and predecision
//! features. This adapter does not authenticate an arbitrary cohort or infer
//! missing behavior propensities. It decodes both policy byte slices and derives
//! only their evaluation probabilities from actual deterministic forwards.

use std::collections::BTreeSet;

use codex_hepta_intelligence_eval::ClusterAssignment;
use codex_hepta_intelligence_eval::FinalHoldoutJournalReceiptV1;
use codex_hepta_intelligence_eval::HeldOutTarget;
use codex_hepta_intelligence_eval::OpeAction;
use codex_hepta_intelligence_eval::OpeRow;
use codex_hepta_intelligence_eval::OutcomeTrainingSample;
use codex_hepta_intelligence_eval::ProductArtifactComparisonInputsV1;
use codex_hepta_intelligence_eval::ProductArtifactHoldoutProviderV1;
use codex_hepta_intelligence_eval::ProductArtifactPairV1;
use codex_hepta_intelligence_eval::ProductProviderErrorV1;
use codex_hepta_intelligence_eval::TemporalComparisonInputsV1;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use crate::cell_head_policy_adapter_digest_v1;
use crate::decode_cell_head_policy_v1;

const MAX_ROWS: usize = 4096;
const MAX_FEATURE_CELLS: usize = 1_048_576;
const MAX_ROSTER_CELLS: usize = 65_536;

/// Observed behavior fact. Every action probability must come from the actual
/// behavior policy; unknown teacher probabilities cannot enter this OPE path.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadObservedActionV1 {
    pub action_id: StableId,
    pub behavior_probability: ProbabilityQ32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadObservedDecisionV1 {
    pub decision_id: StableId,
    pub chosen_action: StableId,
    pub actions: Vec<CellHeadObservedActionV1>,
    pub finalized_outcome: FixedQ32,
    pub outcome_observed_at: u64,
    pub outcome_evidence: Digest32,
}

/// A real shared-encoder batch, explicitly joined to one held-out decision.
/// available_at is host-authenticated causal metadata, not a self-authenticating
/// timestamp. The host must authorize the original input and feature reuse.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDecisionFeaturesV1 {
    pub decision_id: StableId,
    pub available_at: u64,
    pub batch: SharedFeatureBatchV1,
}

/// Cohort accepted from the trusted data owner. Training means nuisance outcome
/// model fitting, never fitting the policy artifact on its held-out labels.
#[derive(Clone, Debug)]
pub struct CellHeadHoldoutCohortV1 {
    pub source_binding_digest: Digest32,
    pub training: Vec<OutcomeTrainingSample>,
    pub targets: Vec<HeldOutTarget>,
    pub observations: Vec<CellHeadObservedDecisionV1>,
    pub features: Vec<CellHeadDecisionFeaturesV1>,
    pub assignments: Vec<ClusterAssignment>,
    pub snapshot_ids: Vec<StableId>,
    pub future_window_ids: Vec<StableId>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadExecutionRowV1 {
    pub decision_id: StableId,
    pub candidate_action: StableId,
    pub baseline_action: StableId,
    pub candidate_output: CellHeadOutputV1,
    pub baseline_output: CellHeadOutputV1,
}

/// Bounded immutable cohort plus actual execution diagnostics. Use only through
/// ProductEvaluationRunnerV1: the supplied receipt is not an append capability.
/// Exact-plan retries repeat pure deterministic heads and retain cumulative
/// attempted-forward accounting; they never create fresh independent samples.
pub struct CellHeadArtifactHoldoutProviderV1 {
    cohort: CellHeadHoldoutCohortV1,
    manifest: Digest32,
    runtime_digest: Digest32,
    attempted_forward_calls: u64,
    completed_forward_calls: u64,
    last_execution: Vec<CellHeadExecutionRowV1>,
}

impl CellHeadArtifactHoldoutProviderV1 {
    pub fn new(
        mut cohort: CellHeadHoldoutCohortV1,
        runtime_digest: Digest32,
    ) -> Result<Self, ProductProviderErrorV1> {
        if runtime_digest.is_zero() {
            return Err(ProductProviderErrorV1::Rejected);
        }
        normalize_cohort(&mut cohort)?;
        let manifest = cohort_digest(&cohort);
        Ok(Self {
            cohort,
            manifest,
            runtime_digest,
            attempted_forward_calls: 0,
            completed_forward_calls: 0,
            last_execution: Vec::new(),
        })
    }

    #[must_use]
    pub fn last_execution(&self) -> &[CellHeadExecutionRowV1] {
        &self.last_execution
    }

    #[must_use]
    pub const fn forward_counts(&self) -> (u64, u64) {
        (self.attempted_forward_calls, self.completed_forward_calls)
    }
}

impl ProductArtifactHoldoutProviderV1 for CellHeadArtifactHoldoutProviderV1 {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        Ok(self.manifest)
    }

    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
        artifacts: ProductArtifactPairV1<'_>,
    ) -> Result<ProductArtifactComparisonInputsV1, ProductProviderErrorV1> {
        self.last_execution.clear();
        if receipt.use_receipt.holdout_digest != self.manifest
            || receipt.record_digest.is_zero()
            || receipt.use_receipt.use_digest.is_zero()
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
        for artifact in [artifacts.candidate, artifacts.baseline] {
            if artifact.identity().runtime_digest != self.runtime_digest
                || artifact.identity().adapter_semantics_digest
                    != cell_head_policy_adapter_digest_v1()
            {
                return Err(ProductProviderErrorV1::Rejected);
            }
        }
        let candidate = decode_cell_head_policy_v1(artifacts.candidate.bytes())
            .map_err(|_| ProductProviderErrorV1::Rejected)?;
        let baseline = decode_cell_head_policy_v1(artifacts.baseline.bytes())
            .map_err(|_| ProductProviderErrorV1::Rejected)?;
        if candidate.head().generation() != artifacts.candidate.identity().generation
            || baseline.head().generation() != artifacts.baseline.identity().generation
            || candidate.head().generation() != baseline.head().generation()
            || candidate.head().cell_id() != baseline.head().cell_id()
            || candidate.head().encoder_digest() != baseline.head().encoder_digest()
            || candidate.head().input_width() != baseline.head().input_width()
            || candidate.ordered_actions() != baseline.ordered_actions()
            || candidate.abstention_action() != baseline.abstention_action()
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
        let mut policy_actions: Vec<_> = candidate
            .ordered_actions()
            .iter()
            .cloned()
            .chain([candidate.abstention_action().clone()])
            .collect();
        policy_actions.sort();
        // Validate every binding before the first actual head call.
        for (target, feature) in self.cohort.targets.iter().zip(&self.cohort.features) {
            if target.actions != policy_actions
                || feature.batch.encoder_digest() != candidate.head().encoder_digest()
                || feature.batch.generation() != candidate.head().generation()
                || feature.batch.feature_vector_q24().len() != candidate.head().input_width()
                || feature
                    .batch
                    .features_for_cell(candidate.head().cell_id())
                    .is_none()
            {
                return Err(ProductProviderErrorV1::Rejected);
            }
        }
        let mut candidate_observations = Vec::with_capacity(self.cohort.observations.len());
        let mut baseline_observations = Vec::with_capacity(self.cohort.observations.len());
        let mut executions = Vec::with_capacity(self.cohort.observations.len());
        for (observation, feature) in self.cohort.observations.iter().zip(&self.cohort.features) {
            self.attempted_forward_calls = self
                .attempted_forward_calls
                .checked_add(1)
                .ok_or(ProductProviderErrorV1::Rejected)?;
            let (candidate_action, candidate_output) = candidate
                .evaluate(&feature.batch)
                .map_err(|_| ProductProviderErrorV1::Rejected)?;
            self.completed_forward_calls += 1;
            self.attempted_forward_calls = self
                .attempted_forward_calls
                .checked_add(1)
                .ok_or(ProductProviderErrorV1::Rejected)?;
            let (baseline_action, baseline_output) = baseline
                .evaluate(&feature.batch)
                .map_err(|_| ProductProviderErrorV1::Rejected)?;
            self.completed_forward_calls += 1;
            candidate_observations.push(ope_row(observation, &candidate_action));
            baseline_observations.push(ope_row(observation, &baseline_action));
            executions.push(CellHeadExecutionRowV1 {
                decision_id: observation.decision_id.clone(),
                candidate_action,
                baseline_action,
                candidate_output,
                baseline_output,
            });
        }
        self.last_execution = executions;
        Ok(ProductArtifactComparisonInputsV1 {
            candidate: artifacts.candidate.identity(),
            baseline: artifacts.baseline.identity(),
            inputs: TemporalComparisonInputsV1 {
                training: self.cohort.training.clone(),
                targets: self.cohort.targets.clone(),
                candidate_observations,
                baseline_observations,
                assignments: self.cohort.assignments.clone(),
                snapshot_ids: self.cohort.snapshot_ids.clone(),
                future_window_ids: self.cohort.future_window_ids.clone(),
            },
        })
    }
}

fn normalize_cohort(cohort: &mut CellHeadHoldoutCohortV1) -> Result<(), ProductProviderErrorV1> {
    let count = cohort.targets.len();
    if !(1..=MAX_ROWS).contains(&count)
        || !(1..=MAX_ROWS).contains(&cohort.training.len())
        || cohort.observations.len() != count
        || cohort.features.len() != count
        || cohort.assignments.len() != count
        || cohort.source_binding_digest.is_zero()
        || !(1..=MAX_ROWS).contains(&cohort.snapshot_ids.len())
        || !(1..=MAX_ROWS).contains(&cohort.future_window_ids.len())
    {
        return Err(ProductProviderErrorV1::Rejected);
    }
    cohort
        .training
        .sort_by(|a, b| a.decision_id.cmp(&b.decision_id));
    cohort
        .targets
        .sort_by(|a, b| a.decision_id.cmp(&b.decision_id));
    cohort
        .observations
        .sort_by(|a, b| a.decision_id.cmp(&b.decision_id));
    cohort
        .features
        .sort_by(|a, b| a.decision_id.cmp(&b.decision_id));
    cohort
        .assignments
        .sort_by(|a, b| a.decision_id.cmp(&b.decision_id));
    cohort.snapshot_ids.sort();
    cohort.future_window_ids.sort();
    let mut seen = BTreeSet::new();
    let mut feature_cells = 0_usize;
    let mut roster_cells = 0_usize;
    for index in 0..count {
        let target = &mut cohort.targets[index];
        let observation = &mut cohort.observations[index];
        let feature = &cohort.features[index];
        target.actions.sort();
        observation
            .actions
            .sort_by(|a, b| a.action_id.cmp(&b.action_id));
        feature_cells = feature_cells
            .checked_add(feature.batch.feature_vector_q24().len())
            .filter(|value| *value <= MAX_FEATURE_CELLS)
            .ok_or(ProductProviderErrorV1::Rejected)?;
        roster_cells = roster_cells
            .checked_add(feature.batch.cell_ids().len())
            .filter(|value| *value <= MAX_ROSTER_CELLS)
            .ok_or(ProductProviderErrorV1::Rejected)?;
        if !seen.insert(target.decision_id.clone())
            || observation.decision_id != target.decision_id
            || feature.decision_id != target.decision_id
            || cohort.assignments[index].decision_id != target.decision_id
            || feature.available_at > target.decision_at
            || observation.outcome_observed_at < target.decision_at
            || observation.outcome_evidence.is_zero()
            || !(FixedQ32::ZERO..=FixedQ32::ONE).contains(&observation.finalized_outcome)
            || !(2..=17).contains(&target.actions.len())
            || target.actions.windows(2).any(|pair| pair[0] == pair[1])
            || observation
                .actions
                .iter()
                .map(|value| &value.action_id)
                .collect::<Vec<_>>()
                != target.actions.iter().collect::<Vec<_>>()
            || !observation.actions.iter().any(|action| {
                action.action_id == observation.chosen_action
                    && action.behavior_probability != ProbabilityQ32::ZERO
            })
            || observation
                .actions
                .iter()
                .map(|action| action.behavior_probability.raw())
                .sum::<u64>()
                != ProbabilityQ32::ONE.raw()
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
    }
    Ok(())
}

fn ope_row(observed: &CellHeadObservedDecisionV1, action: &StableId) -> OpeRow {
    OpeRow {
        decision_id: observed.decision_id.clone(),
        chosen_action: observed.chosen_action.clone(),
        complete_candidates: true,
        actions: observed
            .actions
            .iter()
            .map(|observed| OpeAction {
                action_id: observed.action_id.clone(),
                behavior_probability: observed.behavior_probability,
                evaluation_probability: if &observed.action_id == action {
                    ProbabilityQ32::ONE
                } else {
                    ProbabilityQ32::ZERO
                },
                predicted_outcome: FixedQ32::ZERO,
            })
            .collect(),
        finalized_outcome: Some(observed.finalized_outcome),
        outcome_observed_at: observed.outcome_observed_at,
        outcome_evidence: observed.outcome_evidence,
        outcome_model_evidence: Digest32::ZERO,
    }
}

#[path = "cell_head_holdout_digest.rs"]
mod digest;
use digest::cohort_digest;

#[cfg(test)]
#[path = "cell_head_holdout_tests.rs"]
mod tests;
