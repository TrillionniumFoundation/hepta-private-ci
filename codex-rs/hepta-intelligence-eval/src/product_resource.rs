//! Signed resource metrics alongside the original temporal OPE estimator.
//! A finite-window measurement is not a claim about unobserved future traffic.

use std::collections::BTreeSet;

use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::verify_verified_role_separation;
use codex_hepta_types::CellSplitV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::FinalHoldoutCasStoreV1;
use super::FinalHoldoutProviderV1;
use super::ProductComparisonModeV1;
use super::ProductEvaluationError;
use super::ProductEvaluationRunnerV1;
use super::ProductFrozenEvaluationPlanV1;
use super::ProductMetricSourceV1;
use super::ProductTemporalEvaluationReceiptV1;
use super::TemporalEvaluationPlan;
use crate::CellSplitEvaluationProfileV1;
use crate::CellSplitResourceEvidenceOriginV1;
use crate::CellSplitResourceMetricArmV1;
use crate::CellSplitResourceReceiptV1;
use crate::ClusterOpeEstimate;
use crate::EvaluationClaimScopeV1;
use crate::EvaluationDirectionV1;
use crate::EvaluationIntervalV1;
use crate::LongitudinalTimeEvidenceV1;
use crate::MetricGateV1;
use crate::cell_split_bound_estimand_digest_v1;
use crate::cell_split_resource_metrics::observed_interval;
use crate::longitudinal_time::future_window_payload_v1;
use crate::longitudinal_time::validate_observed_window_ids;

/// Explicit resource-aware entry. The same product owner still consumes the
/// original holdout once. No caller supplies metric intervals or a receipt seal.
pub struct CellSplitProductEvaluationRequestV1<'a> {
    pub product_plan: &'a ProductFrozenEvaluationPlanV1,
    pub candidate_plan: &'a TemporalEvaluationPlan,
    pub baseline_plan: &'a TemporalEvaluationPlan,
    pub split: &'a CellSplitV1,
    pub profile: &'a CellSplitEvaluationProfileV1,
    pub resources: &'a CellSplitResourceReceiptV1,
    pub timing: &'a LongitudinalTimeEvidenceV1,
    pub resource_evidence: &'a SignedLearningEvidenceV1,
    pub verifier: &'a LearningEvidenceVerifierV1,
    pub now_unix_micros: u64,
}

/// Canonical observer payload available before holdout consumption. It is the
/// same payload used by the existing longitudinal evaluator after production;
/// the minimum duration must be the preregistered CellSplit profile value.
pub fn cell_split_product_window_signing_payload_v1(
    product_plan: &ProductFrozenEvaluationPlanV1,
    timing: &LongitudinalTimeEvidenceV1,
    minimum_window_micros: u64,
) -> Result<Vec<u8>, ProductEvaluationError> {
    product_plan.validate_integrity()?;
    let frozen = &product_plan.frozen_plan;
    Ok(future_window_payload_v1(
        frozen.claim_scope,
        frozen.plan_digest,
        frozen.dataset_digest,
        frozen.objective_digest,
        timing,
        minimum_window_micros,
    )?)
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct ProductResourceBindingV1 {
    receipt: CellSplitResourceReceiptV1,
    timing: LongitudinalTimeEvidenceV1,
    minimum_window_micros: u64,
}

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    /// Shared-behavior OPE plus independently signed complete resource
    /// observations. Qualify/persist through the unchanged signed product path.
    pub fn evaluate_cell_split_temporal_comparison<P: FinalHoldoutProviderV1>(
        &mut self,
        request: CellSplitProductEvaluationRequestV1<'_>,
        provider: &mut P,
    ) -> Result<ProductTemporalEvaluationReceiptV1, ProductEvaluationError> {
        let plan = request.product_plan;
        plan.validate_integrity()?;
        let expected_estimand = cell_split_bound_estimand_digest_v1(request.split, request.profile)
            .map_err(|_| ProductEvaluationError::Binding("resource estimand"))?;
        if plan.base_estimand_digest != expected_estimand
            || plan.frozen_plan.candidate_id != request.split.split_id
            || plan.frozen_plan.plan_id != request.split.evaluation.evaluation_id
            || plan.frozen_plan.baseline_id != request.split.evaluation.no_change_baseline_id
        {
            return Err(ProductEvaluationError::Binding("resource split identity"));
        }
        request
            .resources
            .validate_for(request.split, request.timing)
            .map_err(ProductEvaluationError::Binding)?;
        let expected = [
            (
                &request.profile.latency,
                ProductMetricSourceV1::ResourceLatencySeconds,
            ),
            (
                &request.profile.memory,
                ProductMetricSourceV1::ResourceResidentMiB,
            ),
            (
                &request.profile.communication,
                ProductMetricSourceV1::ResourceCommunicationMiB,
            ),
            (
                &request.profile.training_cost,
                ProductMetricSourceV1::ResourceTrainingSteps,
            ),
            (
                &request.profile.failure_rate,
                ProductMetricSourceV1::ResourceFailureRate,
            ),
            (
                &request.profile.rollback_rate,
                ProductMetricSourceV1::ResourceRollbackRate,
            ),
        ];
        if plan.metric_sources.len() != 10
            || expected.iter().any(|(id, source)| {
                !plan
                    .metric_sources
                    .iter()
                    .any(|row| &row.metric_id == *id && row.source == *source)
            })
        {
            return Err(ProductEvaluationError::Binding("resource metric profile"));
        }
        for (id, direction) in [
            (&request.profile.utility, EvaluationDirectionV1::Maximize),
            (&request.profile.retention, EvaluationDirectionV1::Maximize),
            (
                &request.profile.task_coverage,
                EvaluationDirectionV1::Maximize,
            ),
            (
                &request.profile.negative_transfer,
                EvaluationDirectionV1::Minimize,
            ),
            (&request.profile.latency, EvaluationDirectionV1::Minimize),
            (&request.profile.memory, EvaluationDirectionV1::Minimize),
            (
                &request.profile.communication,
                EvaluationDirectionV1::Minimize,
            ),
            (
                &request.profile.training_cost,
                EvaluationDirectionV1::Minimize,
            ),
            (
                &request.profile.failure_rate,
                EvaluationDirectionV1::Minimize,
            ),
            (
                &request.profile.rollback_rate,
                EvaluationDirectionV1::Minimize,
            ),
        ] {
            if !plan
                .metric_contracts
                .iter()
                .any(|row| &row.metric_id == id && row.direction == direction)
            {
                return Err(ProductEvaluationError::Binding("resource metric profile"));
            }
        }
        let binding = ProductResourceBindingV1 {
            receipt: request.resources.clone(),
            timing: request.timing.clone(),
            minimum_window_micros: request.profile.minimum_future_window_micros,
        };
        binding.validate(plan)?;
        let resource_observer = request
            .verifier
            .verify(
                LearningEvidenceRoleV1::Observer,
                request.resource_evidence,
                &binding.receipt.signing_payload(),
                request.now_unix_micros,
            )
            .map_err(|_| ProductEvaluationError::Binding("resource measurement authentication"))?;
        let timing_payload = binding.window_payload(plan)?;
        let timing_observer = request
            .verifier
            .verify(
                LearningEvidenceRoleV1::Observer,
                &request.timing.observer,
                &timing_payload,
                request.now_unix_micros,
            )
            .map_err(|_| ProductEvaluationError::Binding("resource timing authentication"))?;
        verify_verified_role_separation(
            &resource_observer,
            &timing_observer,
            request.now_unix_micros,
        )
        .map_err(|_| ProductEvaluationError::Binding("resource observer separation"))?;
        self.evaluate_temporal_comparison_inner(
            plan,
            request.candidate_plan,
            request.baseline_plan,
            provider,
            Some(binding),
        )
    }
}

pub(super) fn has_resource_sources(plan: &ProductFrozenEvaluationPlanV1) -> bool {
    plan.metric_sources
        .iter()
        .any(|row| row.source.is_resource())
}

impl ProductResourceBindingV1 {
    pub(super) fn validate(
        &self,
        plan: &ProductFrozenEvaluationPlanV1,
    ) -> Result<(), ProductEvaluationError> {
        if !matches!(
            plan.comparison_mode(),
            ProductComparisonModeV1::SharedBehavior
        ) || plan.frozen_plan.claim_scope != EvaluationClaimScopeV1::SystemLongitudinal
            || self.receipt.origin != CellSplitResourceEvidenceOriginV1::TargetHostMeasurement
        {
            return Err(ProductEvaluationError::Binding("resource product scope"));
        }
        let kinds = plan
            .metric_sources
            .iter()
            .filter(|row| row.source.is_resource())
            .map(|row| row.source.tag())
            .collect::<BTreeSet<_>>();
        if kinds != (3_u8..=8).collect::<BTreeSet<_>>()
            || plan
                .metric_sources
                .iter()
                .filter(|row| row.source.is_resource())
                .count()
                != 6
        {
            return Err(ProductEvaluationError::Binding("resource metric coverage"));
        }
        let measurements =
            self.receipt
                .metric_measurements
                .as_ref()
                .ok_or(ProductEvaluationError::Binding(
                    "resource measurements required",
                ))?;
        measurements
            .validate(&self.receipt, &self.timing)
            .map_err(ProductEvaluationError::Binding)?;
        let payload = self.window_payload(plan)?;
        if self.receipt.observed_window_digest != Digest32::of_bytes(&payload) {
            return Err(ProductEvaluationError::Binding(
                "resource observation window",
            ));
        }
        let (snapshots, windows) = self.identities();
        validate_observed_window_ids(
            &windows,
            &snapshots,
            &plan.frozen_plan.final_holdout_window_id,
            &self.timing,
            self.timing.frozen_unix_micros,
            self.minimum_window_micros,
            self.timing.observer.issued_at,
        )?;
        Ok(())
    }

    pub(super) fn validate_ids(
        &self,
        snapshots: &[StableId],
        windows: &[StableId],
    ) -> Result<(), ProductEvaluationError> {
        let (expected_snapshots, expected_windows) = self.identities();
        if snapshots != expected_snapshots.as_slice() || windows != expected_windows.as_slice() {
            return Err(ProductEvaluationError::Binding(
                "resource product window identities",
            ));
        }
        Ok(())
    }

    fn identities(&self) -> (Vec<StableId>, Vec<StableId>) {
        let snapshots = self
            .timing
            .windows
            .iter()
            .map(|row| row.snapshot_id.clone())
            .collect::<BTreeSet<_>>()
            .into_iter()
            .collect();
        let windows = self
            .timing
            .windows
            .iter()
            .map(|row| row.window_id.clone())
            .collect::<BTreeSet<_>>()
            .into_iter()
            .collect();
        (snapshots, windows)
    }

    fn window_payload(
        &self,
        plan: &ProductFrozenEvaluationPlanV1,
    ) -> Result<Vec<u8>, ProductEvaluationError> {
        cell_split_product_window_signing_payload_v1(plan, &self.timing, self.minimum_window_micros)
    }

    pub(super) fn append_seal(&self, bytes: &mut Vec<u8>) {
        bytes.extend_from_slice(b"\0hepta.intelligence-eval.product-resource-binding.v1\0");
        bytes.extend_from_slice(self.receipt.receipt_digest().as_array());
        bytes.extend_from_slice(&self.timing.observer.signing_bytes());
        bytes.extend_from_slice(&self.timing.observer.signature);
    }

    pub(super) fn derive_metrics(
        &self,
        plan: &ProductFrozenEvaluationPlanV1,
        candidate: &ClusterOpeEstimate,
        baseline: &ClusterOpeEstimate,
    ) -> Result<Vec<MetricGateV1>, ProductEvaluationError> {
        self.validate(plan)?;
        // The exact existing OPE derivation receives only its original source
        // kinds. The complete, unmodified frozen plan was verified by the caller.
        let mut ope = plan.clone();
        let resource_ids = plan
            .metric_sources
            .iter()
            .filter(|row| row.source.is_resource())
            .map(|row| row.metric_id.clone())
            .collect::<BTreeSet<_>>();
        ope.metric_contracts
            .retain(|row| !resource_ids.contains(&row.metric_id));
        ope.metric_sources.retain(|row| !row.source.is_resource());
        let mut metrics = super::derive_metric_gates(&ope, candidate, baseline)?;
        let measurements =
            self.receipt
                .metric_measurements
                .as_ref()
                .ok_or(ProductEvaluationError::Binding(
                    "resource measurements required",
                ))?;
        for (contract, source) in plan.metric_contracts.iter().zip(&plan.metric_sources) {
            if !source.source.is_resource() {
                continue;
            }
            if contract.metric_id != source.metric_id
                || contract.direction != EvaluationDirectionV1::Minimize
            {
                return Err(ProductEvaluationError::Binding("resource metric contract"));
            }
            metrics.push(MetricGateV1 {
                metric_id: contract.metric_id.clone(),
                direction: contract.direction,
                candidate: interval(source.source, &measurements.candidate)?,
                baseline: interval(source.source, &measurements.baseline)?,
                safety_floor: contract.safety_floor,
                support_digest: self.receipt.receipt_digest(),
            });
        }
        metrics.sort_by_key(|row| row.metric_id.clone());
        Ok(metrics)
    }
}

fn interval(
    source: ProductMetricSourceV1,
    arm: &CellSplitResourceMetricArmV1,
) -> Result<EvaluationIntervalV1, ProductEvaluationError> {
    let (value, units) = match source {
        ProductMetricSourceV1::ResourceLatencySeconds => {
            (arm.resources.inference_latency_micros, 1_000_000)
        }
        ProductMetricSourceV1::ResourceResidentMiB => (arm.resources.resident_bytes, 1_048_576),
        ProductMetricSourceV1::ResourceCommunicationMiB => {
            (arm.resources.communication_bytes, 1_048_576)
        }
        ProductMetricSourceV1::ResourceTrainingSteps => (arm.resources.training_steps, 1),
        ProductMetricSourceV1::ResourceFailureRate => (arm.failures, arm.observations),
        ProductMetricSourceV1::ResourceRollbackRate => (arm.rollbacks, arm.observations),
        ProductMetricSourceV1::Ips
        | ProductMetricSourceV1::Snips
        | ProductMetricSourceV1::DoublyRobust => {
            return Err(ProductEvaluationError::Binding("resource metric source"));
        }
    };
    observed_interval(value, units).map_err(ProductEvaluationError::Binding)
}
