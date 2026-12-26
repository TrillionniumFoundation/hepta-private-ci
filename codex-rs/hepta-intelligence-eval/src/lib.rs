//! Independent deterministic candidate evaluation. Eligibility is not promotion.
#![forbid(unsafe_code)]

mod calibration_cycle_scope;
mod calibration_preflight;
pub use calibration_preflight::CalibrationPreflightDispositionV1;
pub use calibration_preflight::CalibrationPreflightError;
pub use calibration_preflight::SignedCalibrationPreflightDecisionV1;
pub use calibration_preflight::SignedCalibrationPreflightRequestV1;
pub use calibration_preflight::calibration_cycle_preflight_signing_payload_v2;
pub use calibration_preflight::calibration_preflight_signing_payload_v1;
pub use calibration_preflight::decide_with_signed_calibration_cycle_v2;
pub use calibration_preflight::decide_with_signed_calibration_preflight_v1;
#[cfg(test)]
mod calibration_cycle_tests;

#[cfg(any(test, feature = "trusted-inprocess-eval"))]
use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

mod artifact_product_runner;
mod cell_role_qualification_replay;
mod cell_split_automation;
mod cell_split_evaluation;
mod cell_split_lifecycle;
mod cell_split_planner;
mod cell_split_resources;

#[cfg(test)]
#[path = "cell_split_lifecycle_tests.rs"]
mod cell_split_lifecycle_tests;

#[cfg(test)]
#[path = "cell_split_ledger_owner_tests.rs"]
mod cell_split_ledger_owner_tests;
mod closure;
mod durable_holdout;
mod fenced_holdout;
mod fenced_holdout_file;
mod holdout_envelope;
mod holdout_file_lock;
mod holdout_journal;
mod paired_data;
mod paired_plan;
mod paired_runner;
pub use paired_data::PairedArmV1;
pub use paired_data::PairedBoundedIntervalV1;
pub use paired_data::PairedDataV1;
pub use paired_data::PairedManifestV1;
pub use paired_data::PairedObservationV1;
pub use paired_data::PairedSourceCaseV1;
pub use paired_data::PairedStatisticsV1;
pub use paired_data::PairedVersionV1;
pub use paired_runner::OriginalPairedFinalHoldoutConsumptionV1;
pub use paired_runner::PairedEvaluationError;
pub use paired_runner::PairedEvaluationEvidenceSinkV1;
pub use paired_runner::PairedEvaluationReceiptV1;
pub use paired_runner::PairedFinalHoldoutProviderV1;
pub use paired_runner::PublishedPairedEvaluationV1;
pub use paired_runner::SignedPairedEvaluationV1;
pub use paired_runner::evaluate_original_paired_full_information_source16d_v1;
pub use paired_runner::evaluate_paired_full_information_v1;
pub use paired_runner::paired_evaluation_signing_payload_v1;
pub use paired_runner::paired_observation_signing_payload_v1;
pub use paired_runner::paired_plan_signing_payload_v1;
#[cfg(test)]
mod paired_owner_tests;
pub use holdout_envelope::HoldoutJournalRecordV2;
pub use holdout_envelope::HoldoutJournalSnapshotV2;
pub use holdout_envelope::HoldoutPlanEnvelopeV2;
pub use holdout_envelope::HoldoutUseEnvelopeV2;
pub use holdout_envelope::PairedHoldoutJournalReceiptV1;
pub use paired_plan::FrozenPairedPlanV1;
pub use paired_plan::PairedPlanSpecV1;
pub use paired_plan::PairedProfileError;
pub use paired_plan::freeze_paired_plan_v1;
mod ndu_convergence;
mod ndu_well_posedness;
pub use durable_holdout::DurableFinalHoldoutJournalV1;
pub use durable_holdout::DurableHoldoutError;
pub use durable_holdout::HoldoutAnchorAuthorityV1;
pub use durable_holdout::HoldoutAnchorV1;
pub use fenced_holdout::FencedFinalHoldoutOwnerV1;
pub use fenced_holdout::FencedHoldoutError;
pub use fenced_holdout::FinalHoldoutCasAnchorV1;
pub use fenced_holdout::FinalHoldoutCasRecordV1;
pub use fenced_holdout::FinalHoldoutCasStoreError;
pub use fenced_holdout::FinalHoldoutCasStoreV1;
pub use fenced_holdout::HoldoutFenceIssuerV1;
pub use fenced_holdout::HoldoutWriterFenceV1;
pub use fenced_holdout_file::LockedFileCasErrorV1;
pub use fenced_holdout_file::LockedFileFinalHoldoutCasStoreV1;
mod ope;
mod paired_policy_projection;
mod product_cohort;
mod product_evidence_file;
mod product_execution_file;
mod product_execution_store;
mod product_publication;
mod product_qualification_use;
mod product_registration;
mod product_runner;
mod propensity_support;
mod qualification_evidence_file;
#[cfg(any(test, feature = "qualification-file-observation"))]
mod qualification_file_observation;
mod risk_budget;
pub use risk_budget::BudgetedFinalHoldoutCasStoreV1;
pub use risk_budget::FinalHoldoutRiskAnchorV1;
pub use risk_budget::FinalHoldoutRiskPolicyV1;
mod self_evolution_selection;
mod sequential;
mod signed_evaluation;
mod temporal_evaluation;
mod temporal_fold;

pub use artifact_product_runner::ProductArtifactComparisonInputsV1;
pub use artifact_product_runner::ProductArtifactEvaluationPlanV1;
pub use artifact_product_runner::ProductArtifactHoldoutProviderV1;
pub use artifact_product_runner::ProductArtifactIdentityV1;
pub use artifact_product_runner::ProductArtifactPairV1;
pub use artifact_product_runner::ProductArtifactPayloadV1;
pub use artifact_product_runner::freeze_product_artifact_evaluation_plan_v1;
pub use cell_role_qualification_replay::CELL_ROLE_QUALIFICATION_REPLAY_SCHEMA_V1;
pub use cell_role_qualification_replay::CellRoleQualificationReplayV1;
pub use cell_split_automation::CELL_SPLIT_TASKFLOW_ID_V1;
pub use cell_split_automation::CellSplitAutomationErrorV1;
pub use cell_split_automation::CellSplitAutomationExecutorV1;
pub use cell_split_automation::CellSplitAutomationJournalOwnerV1;
pub use cell_split_automation::CellSplitAutomationOutcomeV1;
pub use cell_split_automation::CellSplitEffectObservationV1;
pub use cell_split_automation::CellSplitEffectPhaseV1;
pub use cell_split_automation::CellSplitEffectRequestV1;
pub use cell_split_automation::CellSplitInMemoryJournalOwnerV1;
pub use cell_split_automation::CellSplitLearningLedgerJournalOwnerV1;
pub use cell_split_automation::CellSplitObservationStateV1;
pub use cell_split_automation::CellSplitOwnerCompletionV1;
pub use cell_split_automation::CellSplitProposalReceiptV1;
pub use cell_split_automation::CellSplitProposalSignalInputsV1;
pub use cell_split_automation::CellSplitProposalSignalV1;
pub use cell_split_automation::CellSplitProposalSourceV1;
pub use cell_split_automation::CellSplitProposalTriggerV1;
pub use cell_split_automation::CellSplitRetirementReceiptV1;
pub use cell_split_automation::CellSplitTaskFlowJournalOwnerV1;
pub use cell_split_automation::run_cell_split_automation_v1;
pub use cell_split_evaluation::CellSplitEvaluationErrorV1;
pub use cell_split_evaluation::CellSplitEvaluationProfileV1;
pub use cell_split_evaluation::CellSplitEvaluationRequestV1;
pub use cell_split_evaluation::CellSplitLongHorizonEvaluationReceiptV1;
pub use cell_split_evaluation::cell_split_bound_estimand_digest_v1;
pub use cell_split_evaluation::cell_split_resource_observation_signing_payload_v2;
pub use cell_split_evaluation::evaluate_cell_split_long_horizon_v1;
pub use cell_split_lifecycle::CellSplitCanaryReceiptInputsV1;
pub use cell_split_lifecycle::CellSplitCanaryReceiptV1;
pub use cell_split_lifecycle::CellSplitEvaluationDispositionV1;
pub use cell_split_lifecycle::CellSplitLifecycleErrorV1;
pub use cell_split_lifecycle::CellSplitLifecycleEventV1;
pub use cell_split_lifecycle::CellSplitLifecycleJournalV1;
pub use cell_split_lifecycle::CellSplitLifecycleStateV1;
pub use cell_split_planner::CellSplitGovernedPlannerV1;
pub use cell_split_planner::CellSplitPlannerContextV1;
pub use cell_split_planner::CellSplitPlannerErrorV1;
pub use cell_split_planner::CellSplitProposalPolicyInputsV1;
pub use cell_split_planner::CellSplitProposalPolicyV1;
pub use cell_split_planner::CellSplitTelemetryObservationV1;
pub use cell_split_planner::CellSplitTelemetrySourceV1;
pub use cell_split_planner::cell_split_signal_from_telemetry_v1;
pub use cell_split_planner::collect_cell_split_signal_v1;
pub use cell_split_resources::CellSplitResourceEvidenceOriginV1;
pub use cell_split_resources::CellSplitResourceReceiptV1;
pub use closure::CrossFoldPartitionV1;
pub use closure::CrossFoldPlanReceiptV1;
pub use closure::CrossFoldPlanV1;
pub use closure::EvaluationClaimScopeV1;
pub use closure::EvaluationClosureError;
pub use closure::EvaluationDirectionV1;
pub use closure::EvaluationIntervalV1;
pub use closure::FinalHoldoutRegistry;
pub use closure::HoldoutUseDispositionV1;
pub use closure::HoldoutUseReceiptV1;
pub use closure::IndependentEvaluationBundleV1;
pub use closure::IndependentEvaluationDecisionV1;
pub use closure::IndependentEvaluationDispositionV1;
pub use closure::MetricContractV1;
pub use closure::MetricGateV1;
pub use closure::MetricRoleContractV2;
pub use closure::MetricRoleV2;
#[cfg(any(test, feature = "trusted-inprocess-eval"))]
pub(crate) use closure::decide_independently;
pub(crate) use closure::decide_independently_v2;
pub use closure::freeze_cross_fold_plan;
pub use closure::freeze_cross_fold_plan_v2;

/// Trusted in-process compatibility surface.
///
/// This module is absent from default builds. It must never be used as a
/// qualification or production ingress because its direct decision functions
/// consume asserted principals rather than signature-verified evidence.
#[cfg(feature = "trusted-inprocess-eval")]
pub mod trusted_inprocess {
    use super::*;

    // Original signed V1 compatibility is explicit in this nondefault profile.
    pub use super::signed_evaluation::decide_with_signed_evidence_v1;

    /// Legacy threshold comparator retained only for bounded compatibility tests.
    #[deprecated(
        note = "trusted in-process compatibility only; production must use signed evaluation admission"
    )]
    pub fn evaluate_legacy_inprocess_v1(
        request: EvaluationRequest,
    ) -> Result<EvaluationReceipt, Error> {
        super::evaluate(request)
    }

    /// Direct V1 evaluator for trusted in-process compatibility only.
    pub fn decide_independently(
        bundle: IndependentEvaluationBundleV1,
        now: u64,
    ) -> Result<IndependentEvaluationDecisionV1, EvaluationClosureError> {
        super::decide_independently(bundle, now)
    }

    /// Direct V2 evaluator for trusted in-process compatibility only.
    pub fn decide_independently_v2(
        bundle: IndependentEvaluationBundleV1,
        metric_roles: Vec<MetricRoleContractV2>,
        now: u64,
    ) -> Result<IndependentEvaluationDecisionV1, EvaluationClosureError> {
        super::decide_independently_v2(bundle, metric_roles, now)
    }
}
pub use holdout_journal::FinalHoldoutJournalError;
pub use holdout_journal::FinalHoldoutJournalReceiptV1;
pub use holdout_journal::FinalHoldoutJournalRecordV1;
pub use holdout_journal::FinalHoldoutJournalSnapshotV1;
pub use holdout_journal::FinalHoldoutJournalV1;
pub use ndu_convergence::NduConvergenceCertificateV1;
pub use ndu_convergence::NduConvergenceDecisionV1;
pub use ndu_convergence::NduConvergenceError;
pub use ndu_convergence::NduConvergenceEvidenceV1;
pub use ndu_convergence::NduMultipleSolutionDispositionV1;
pub use ndu_convergence::NduSubjectClassV1;
pub use ndu_convergence::decide_ndu_convergence_v1;
pub use ndu_convergence::ndu_convergence_evaluator_signing_payload_v1;
pub use ndu_convergence::ndu_convergence_producer_signing_payload_v1;
pub use ndu_well_posedness::NduAssumptionEvidenceV1;
pub use ndu_well_posedness::NduConditionalMeanEvidenceV1;
pub use ndu_well_posedness::NduContinuityScopeV1;
pub use ndu_well_posedness::NduWellPosednessCertificateV1;
pub use ndu_well_posedness::NduWellPosednessDecisionV1;
pub use ndu_well_posedness::NduWellPosednessError;
pub use ndu_well_posedness::NduWellPosednessEvidenceV1;
pub use ndu_well_posedness::decide_ndu_well_posedness_v1;
pub use ndu_well_posedness::ndu_well_posedness_evaluator_signing_payload_v1;
pub use ndu_well_posedness::ndu_well_posedness_producer_signing_payload_v1;
pub use ope::ClusterAssignment;
pub use ope::ClusterConfidenceError;
pub use ope::ClusterConfidencePlan;
pub use ope::ClusterOpeEstimate;
pub use ope::OpeAction;
pub use ope::OpeError;
pub use ope::OpeEstimate;
pub use ope::OpeInterval;
pub use ope::OpePlan;
pub use ope::OpeRow;
pub use ope::PairedClusterIpsErrorV1;
pub use ope::PairedClusterIpsEstimateV1;
pub use ope::PairedClusterIpsPlanV1;
pub use ope::estimate_cluster_intervals;
pub use ope::estimate_cluster_intervals_strict_support;
pub use ope::estimate_ope;
pub use ope::estimate_ope_strict_support;
pub use ope::estimate_paired_cluster_ips_v1;
pub use paired_policy_projection::PairedPolicyProjectionErrorV1;
pub use paired_policy_projection::project_paired_policy_v1;
pub use product_evidence_file::LockedFileProductEvidenceSinkV1 as LockedFileOriginalProductEvidenceSinkV1;
pub use product_evidence_file::ProductPublicationRecoveryV1;
pub use product_execution_file::LockedFileProductEvaluationExecutionErrorV1;
pub use product_execution_file::LockedFileProductEvaluationExecutionStoreV1;
pub use product_execution_file::ProductEvaluationExecutionAnchorV1;
pub use product_execution_file::ReadOnlyProductEvaluationExecutionStoreV1;
pub use product_execution_file::decode_original_product_evaluation_execution_image_v1;
pub use product_execution_file::decode_original_product_evaluation_execution_records_v1;
pub use product_execution_store::MAX_PRODUCT_EVALUATION_EXECUTION_BYTES_V1;
pub use product_execution_store::ProductEvaluationExecutionClaimV1;
pub use product_execution_store::ProductEvaluationExecutionKeyV1;
pub use product_execution_store::ProductEvaluationExecutionStateV1;
pub use product_execution_store::ProductEvaluationExecutionStoreErrorV1;
pub use product_execution_store::ProductEvaluationExecutionStoreV1;
pub use product_publication::LockedFileProductEvidenceSinkV1;
pub use product_publication::ProductPublicationCheckpointV1;
pub use product_publication::ProductPublicationLookupV1;
pub use product_publication::ProductPublicationObservationV1;
pub use product_publication::ProductPublicationStoreErrorV1;
pub use product_qualification_use::revalidate_product_qualification_v1;
pub use product_registration::AuthenticatedProductRegistrationV1;
pub use product_registration::ProductRegistrationBindingV1;
pub use product_registration::product_registration_signing_payload_v1;
pub use product_runner::FinalHoldoutProviderV1;
pub use product_runner::OnPolicyArmBindingV1;
pub use product_runner::OnPolicyArmProvenanceV1;
pub use product_runner::OnPolicyEvaluationArmInputsV1;
pub use product_runner::OnPolicyPairContractV1;
pub use product_runner::OnPolicyPairingContractV1;
pub use product_runner::OnPolicyTemporalComparisonInputsV1;
pub use product_runner::OriginalFinalHoldoutConsumptionV1;
pub use product_runner::OriginalProductQualificationCommitmentsV1;
pub use product_runner::ProductComparisonModeV1;
pub use product_runner::ProductEvaluationError;
pub use product_runner::ProductEvaluationPolicyBindingsV2;
pub use product_runner::ProductEvaluationPolicyCommitmentsV2;
pub use product_runner::ProductEvaluationPolicyContextV2;
pub use product_runner::ProductEvaluationPolicyInputV2;
pub use product_runner::ProductEvaluationPolicyV2;
pub use product_runner::ProductEvaluationRunnerV1;
pub use product_runner::ProductEvidenceSinkErrorV1;
pub use product_runner::ProductFrozenEvaluationPlanV1;
pub use product_runner::ProductMetricSourceContractV1;
pub use product_runner::ProductMetricSourceV1;
pub use product_runner::ProductProviderErrorV1;
pub use product_runner::ProductQualificationContextV1;
pub use product_runner::ProductQualificationEvidenceSinkV1;
pub use product_runner::ProductQualificationReceiptV1;
pub use product_runner::ProductTemporalEvaluationReceiptV1;
pub use product_runner::ProductTimingEvidenceV1;
pub use product_runner::TemporalComparisonInputsV1;
pub use product_runner::execution::OriginalProductEvaluationExecutionEvidenceV1;
pub use product_runner::execution::ProductEvaluationExecutionAttestationRequestV1;
pub use product_runner::execution::ProductEvaluationExecutionAttestorV1;
pub use product_runner::execution::ProductEvaluationExecutionErrorV1;
pub use product_runner::execution::ProductEvaluationExecutionRequestV1;
pub use product_runner::execution::product_evaluation_execution_key_v1;
pub use product_runner::freeze_paired_on_policy_product_evaluation_plan_v1;
pub use product_runner::freeze_product_evaluation_plan_v1;
pub use qualification_evidence_file::FileProductQualificationEvidenceSinkV1;
pub use qualification_evidence_file::ProductQualificationEvidenceRecordV1;
pub use qualification_evidence_file::read_product_qualification_evidence_v1;
pub use self_evolution_selection::PreparedSelfEvolutionSelectionV1;
pub use self_evolution_selection::ProductSelfEvolutionSelectionBindingV1;
pub use self_evolution_selection::SelfEvolutionSelectionError;
pub use self_evolution_selection::SelfEvolutionSelectionPolicyV1;
pub use self_evolution_selection::SelfEvolutionSelectionReceiptV1;
pub use self_evolution_selection::SelfEvolutionSelectionRequestV1;
pub use self_evolution_selection::VerifiedSelfEvolutionRollbackV1;
pub use self_evolution_selection::VerifiedSelfEvolutionSelectionV1;
pub use self_evolution_selection::admit_self_evolution_rollback_v1;
pub use self_evolution_selection::admit_self_evolution_selection_v1;
pub use self_evolution_selection::prepare_self_evolution_product_selection_v1;
pub use self_evolution_selection::prepare_self_evolution_selection_v1;
pub use self_evolution_selection::product_candidate_binding_payload_v1;
pub use self_evolution_selection::rollback_signing_payload_v1;
pub use self_evolution_selection::selection_signing_payload_v1;
pub use sequential::DepthSupport;
pub use sequential::FiniteHorizonEstimand;
pub use sequential::SequentialError;
pub use sequential::SequentialEstimate;
pub use sequential::SequentialEvidenceGap;
pub use sequential::SequentialPlan;
pub use sequential::TerminalRewardConvention;
pub use sequential::Trajectory;
pub use sequential::TrajectoryAction;
pub use sequential::TrajectoryBoundary;
pub use sequential::TrajectoryClaimScope;
pub use sequential::TrajectoryEstimate;
pub use sequential::TrajectoryStep;
pub use sequential::estimate_sequential;
pub use sequential::estimate_sequential_strict_support;
pub use signed_evaluation::SignedEvaluationDecisionV1;
pub use signed_evaluation::SignedEvaluationError;
pub use signed_evaluation::SignedEvaluationEvidenceV1;
#[cfg(test)]
pub(crate) use signed_evaluation::decide_with_signed_evidence_v1;
pub use signed_evaluation::decide_with_signed_evidence_v2;
pub use signed_evaluation::evaluation_signing_payload_v1;
pub use signed_evaluation::evaluation_signing_payload_v2;

pub use temporal_evaluation::TemporalEvaluationError;
pub use temporal_evaluation::TemporalEvaluationPlan;
pub use temporal_evaluation::TemporalEvaluationReceipt;
pub use temporal_evaluation::evaluate_temporal_holdout;
pub use temporal_fold::HeldOutPrediction;
pub use temporal_fold::HeldOutTarget;
pub use temporal_fold::OutcomeTrainingSample;
pub use temporal_fold::TemporalFoldError;
pub use temporal_fold::TemporalFoldPlan;
pub use temporal_fold::TemporalFoldReceipt;
pub use temporal_fold::fit_temporal_fold;

#[cfg(any(test, feature = "trusted-inprocess-eval"))]
const MAX_METRICS: usize = 128;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Direction {
    Maximize,
    Minimize,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MetricComparison {
    pub metric_id: StableId,
    pub direction: Direction,
    pub candidate: FixedQ32,
    pub baseline: FixedQ32,
    pub minimum_delta: FixedQ32,
    /// Classification retained in the immutable evidence receipt. Every
    /// registered threshold is eligibility-gating; this flag does not erase a
    /// non-hard threshold or silently strengthen its preregistered value.
    pub hard: bool,
    pub support_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct EvaluationRequest {
    pub evaluation_id: StableId,
    pub evaluator_id: StableId,
    pub candidate_id: StableId,
    pub candidate_producer_id: StableId,
    pub baseline_id: StableId,
    pub objective_digest: Digest32,
    pub comparisons: Vec<MetricComparison>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Disposition {
    EligibleForFurtherReview,
    Ineligible,
    InsufficientEvidence,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct EvaluationReceipt {
    pub evaluation_id: StableId,
    pub candidate_id: StableId,
    pub baseline_id: StableId,
    pub disposition: Disposition,
    pub failed_metrics: Vec<StableId>,
    pub evidence_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Error {
    SelfEvaluation,
    EmptyDigest(&'static str),
    MetricLimitExceeded,
    DuplicateMetric(String),
    Arithmetic,
}

impl fmt::Display for Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for Error {}

#[cfg(any(test, feature = "trusted-inprocess-eval"))]
fn evaluate(mut request: EvaluationRequest) -> Result<EvaluationReceipt, Error> {
    if request.evaluator_id == request.candidate_producer_id {
        return Err(Error::SelfEvaluation);
    }
    if request.objective_digest.is_zero() {
        return Err(Error::EmptyDigest("objective"));
    }
    if request.comparisons.len() > MAX_METRICS {
        return Err(Error::MetricLimitExceeded);
    }

    request
        .comparisons
        .sort_by(|left, right| left.metric_id.cmp(&right.metric_id));
    let mut seen = BTreeSet::new();
    let mut failed_metrics = Vec::new();
    let mut insufficient = request.comparisons.is_empty();
    for metric in &request.comparisons {
        if !seen.insert(metric.metric_id.clone()) {
            return Err(Error::DuplicateMetric(metric.metric_id.to_string()));
        }
        if metric.support_digest.is_zero() {
            insufficient = true;
            continue;
        }
        let delta = match metric.direction {
            Direction::Maximize => subtract(metric.candidate, metric.baseline)?,
            Direction::Minimize => subtract(metric.baseline, metric.candidate)?,
        };
        if delta.raw() < metric.minimum_delta.raw() {
            failed_metrics.push(metric.metric_id.clone());
        }
    }

    // A partial comparison retains known failures but is not a complete negative.
    let disposition = if insufficient {
        Disposition::InsufficientEvidence
    } else if !failed_metrics.is_empty() {
        Disposition::Ineligible
    } else {
        Disposition::EligibleForFurtherReview
    };
    let evidence_digest = digest(&request, disposition, &failed_metrics);
    Ok(EvaluationReceipt {
        evaluation_id: request.evaluation_id,
        candidate_id: request.candidate_id,
        baseline_id: request.baseline_id,
        disposition,
        failed_metrics,
        evidence_digest,
    })
}

#[cfg(any(test, feature = "trusted-inprocess-eval"))]
fn subtract(left: FixedQ32, right: FixedQ32) -> Result<FixedQ32, Error> {
    let raw = i128::from(left.raw()) - i128::from(right.raw());
    Ok(FixedQ32::from_raw(
        i64::try_from(raw).map_err(|_| Error::Arithmetic)?,
    ))
}

#[cfg(any(test, feature = "trusted-inprocess-eval"))]
fn digest(request: &EvaluationRequest, disposition: Disposition, failed: &[StableId]) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.intelligence-eval.v1");
    for id in [
        &request.evaluation_id,
        &request.evaluator_id,
        &request.candidate_id,
        &request.candidate_producer_id,
        &request.baseline_id,
    ] {
        push_id(&mut bytes, id);
    }
    bytes.extend_from_slice(request.objective_digest.as_array());
    bytes.push(match disposition {
        Disposition::EligibleForFurtherReview => 0,
        Disposition::Ineligible => 1,
        Disposition::InsufficientEvidence => 2,
    });
    for metric in &request.comparisons {
        push_id(&mut bytes, &metric.metric_id);
        bytes.push(match metric.direction {
            Direction::Maximize => 0,
            Direction::Minimize => 1,
        });
        bytes.extend_from_slice(&metric.candidate.raw().to_be_bytes());
        bytes.extend_from_slice(&metric.baseline.raw().to_be_bytes());
        bytes.extend_from_slice(&metric.minimum_delta.raw().to_be_bytes());
        bytes.push(u8::from(metric.hard));
        bytes.extend_from_slice(metric.support_digest.as_array());
    }
    for id in failed {
        push_id(&mut bytes, id);
    }
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&u32::try_from(raw.len()).unwrap_or(u32::MAX).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
#[path = "lib_tests.rs"]
mod tests;

mod longitudinal_time;
pub use longitudinal_time::LongitudinalTimeEvidenceV1;
pub use longitudinal_time::ObservedFutureWindowV1;
pub(crate) use longitudinal_time::decide_with_signed_longitudinal_evidence_v3;
pub use longitudinal_time::future_window_signing_payload_v1;
pub use longitudinal_time::longitudinal_evaluation_signing_payload_v3;

#[cfg(test)]
#[path = "signed_qualification_e2e_tests.rs"]
mod signed_qualification_e2e_tests;

mod citation_audit;
pub use citation_audit::CitationAuditCountsV1;
pub use citation_audit::CitationAuditError;
pub use citation_audit::CitationAuditJudgementV1;
pub use citation_audit::CitationAuditRequestV1;
pub use citation_audit::CitationClaimKindV1;
pub use citation_audit::CitationClaimV1;
pub use citation_audit::CitationJudgementV1;
pub use citation_audit::CitationSourceV1;
pub use citation_audit::CitationVerdictV1;
pub use citation_audit::VerifiedCitationAuditV1;
pub use citation_audit::citation_judgement_payload_v1;
pub use citation_audit::citation_request_payload_v1;
pub use citation_audit::validate_citation_judgement_v1;
pub use citation_audit::verify_signed_citation_audit_v1;

mod memory_citation_gate;
pub use memory_citation_gate::MemoryCitationCensusV1;
pub use memory_citation_gate::MemoryCitationGateCountsV1;
pub use memory_citation_gate::MemorySnapshotCensusV1;
pub use memory_citation_gate::VerifiedMemoryCitationGateV1;
pub use memory_citation_gate::memory_citation_census_payload_v1;
pub use memory_citation_gate::verify_memory_citation_census_v1;

mod structural_comparison;
pub use structural_comparison::FrozenStructuralComparisonV1;
pub use structural_comparison::SignedStructuralComparisonDecisionV1;
pub use structural_comparison::SignedStructuralComparisonV1;
pub use structural_comparison::StructuralComparisonDispositionV1;
pub use structural_comparison::StructuralComparisonErrorV1;
pub use structural_comparison::StructuralComparisonObservationV1;
pub use structural_comparison::StructuralMutationKindV1;
pub use structural_comparison::assess_signed_structural_comparison_v1;
pub use structural_comparison::source16d_v1 as source16d_structural_comparison_v1;
pub use structural_comparison::structural_comparison_plan_digest_v1;
pub use structural_comparison::structural_comparison_plan_signing_payload_v1;
pub use structural_comparison::structural_comparison_signing_payload_v1;

#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_calibration_cycle_evaluator;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_calibration_host;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_calibration_host::initialize_fixed_evaluator_key;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_calibration_host::run_fixed_calibration_evaluator;

#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_calibration_cycle_host;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_host_custody;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_calibration_cycle_host::HistoricalCalibrationRejectionV1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_calibration_cycle_host::inspect_completed_calibration_rejection;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_calibration_cycle_host::resume_fixed_calibration_evaluation;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_calibration_cycle_host::run_fixed_calibration_cycle;

mod task_execution_lineage;
mod task_lineage;
mod task_lineage_plan;
pub use task_execution_lineage::TaskExecutionRegistrationV1;
pub use task_execution_lineage::TaskExecutionWindowV1;
pub use task_execution_lineage::TaskObservedOutcomeV1;
pub use task_execution_lineage::TaskPredictionEventV1;
pub use task_execution_lineage::TaskPredictionLineageV1;
pub use task_lineage::FrozenTaskSourceLineageV1;
pub use task_lineage::TaskCrossFoldInputsV1;
pub use task_lineage::TaskLineageError;
pub use task_lineage::TaskSourceRecordV1;
pub use task_lineage::TaskSourceScopeV1;

#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_product_host;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_product_source;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_product_host::inspect_fixed_product_evaluation;

#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_generator_custody;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_public_development_host;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod paired_development_transport;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_public_development_host::run_fixed_public_development_measurement;
#[cfg(all(test, target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_host_test_support;

#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod operational_registered_program_v3;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use operational_registered_program_v3::verify_registered_operational_program_v3;

mod paired_supervised_estimate;
mod paired_supervised_facade;
mod paired_supervised_host_clock;
mod paired_supervised_plan;
mod paired_supervised_qualification;
mod paired_supervised_registration;
mod paired_supervised_runner;
mod paired_supervised_scope;
mod paired_supervised_values;
pub use paired_supervised_estimate::PairedClassObservationV1;
pub use paired_supervised_estimate::PairedNativeObservationV1;
pub use paired_supervised_estimate::PairedObservationCutV1;
pub use paired_supervised_estimate::PairedObservedMetricV1;
pub use paired_supervised_estimate::PairedSupervisedEstimateV1;
pub use paired_supervised_estimate::PairedTaskObservationV1;
pub use paired_supervised_estimate::paired_observation_cut_signing_payload_v1;
pub use paired_supervised_facade::RegisteredPairedEvaluationRunnerV1;
pub use paired_supervised_plan::PairedBenchmarkPolicyV1;
pub use paired_supervised_plan::PairedEvidenceMetricsV1;
pub use paired_supervised_plan::PairedMetricContractV1;
pub use paired_supervised_plan::PairedMetricKindV1;
pub use paired_supervised_plan::PairedRuntimeBindingV1;
pub use paired_supervised_plan::PairedSupervisedErrorV1;
pub use paired_supervised_plan::PairedSupervisedPlanInputsV1;
pub use paired_supervised_plan::PairedSupervisedPlanV1;
pub use paired_supervised_plan::PairedTaskBindingV1;
pub use paired_supervised_plan::freeze_paired_supervised_plan_v1;
pub use paired_supervised_qualification::ProductPairedQualificationReceiptV1;
pub use paired_supervised_registration::AuthenticatedPairedRegistrationV1;
pub use paired_supervised_registration::paired_registration_signing_payload_v1;
pub use paired_supervised_runner::ProductPairedEvaluationReceiptV1;
pub use paired_supervised_runner::SignedPairedObservationCutV1;

/// Protocol-specific entries for the registered supervised paired profile.
/// The existing paired full-information profile keeps its crate-root entries.
pub mod paired_supervised {
    pub use super::paired_supervised_qualification::paired_evaluation_signing_payload_v1;
    pub use super::paired_supervised_runner::PairedFinalHoldoutProviderV1;
}

#[cfg(test)]
mod paired_supervised_boundary_tests;
#[cfg(test)]
mod paired_supervised_current_trust_tests;
#[cfg(test)]
mod paired_supervised_test_support;
#[cfg(test)]
mod paired_supervised_tests;

#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_paired_generator_host;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod paired_review_plan;
mod qualification_archive_codec;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_paired_generator_host::run_fixed_paired_generator;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use paired_review_plan::PairedReviewSourcePlanV1;

mod signed_admission;
pub use signed_admission::SignedEligibilityAdmissionError;
pub use signed_admission::SignedEligibilityAdmissionReceiptV1;
pub use signed_admission::admit_signed_eligibility_v2;

mod evaluation_transport_models;
mod paired_review_plan_models;
mod plasticity_untrusted_material_codec;
mod self_iteration_evaluation_transport;
mod self_iteration_frozen_consumer;
mod self_iteration_preparation;
pub use plasticity_untrusted_material_codec::decode_untrusted_plasticity_evaluation_v1;
pub use plasticity_untrusted_material_codec::decode_untrusted_plasticity_learning_evidence_v1;
pub use plasticity_untrusted_material_codec::encode_untrusted_plasticity_evaluation_v1;
pub use plasticity_untrusted_material_codec::encode_untrusted_plasticity_learning_evidence_v1;
pub use self_iteration_evaluation_transport::MAX_SELF_ITERATION_EVALUATION_TRANSPORT_BYTES;
pub use self_iteration_evaluation_transport::VerifiedSelfIterationEvaluationTransportV1;
pub use self_iteration_evaluation_transport::decode_self_iteration_evaluation_transport_v1;
pub use self_iteration_evaluation_transport::encode_self_iteration_evaluation_transport_v1;
pub use self_iteration_evaluation_transport::self_iteration_evaluation_use_payload_v1;
pub use self_iteration_frozen_consumer::MAX_SELF_ITERATION_FROZEN_CANDIDATE_BYTES;
pub use self_iteration_frozen_consumer::MAX_SELF_ITERATION_FROZEN_CONSUMER_BYTES;
pub use self_iteration_frozen_consumer::UntrustedSelfIterationCandidateV1;
pub use self_iteration_frozen_consumer::VerifiedSelfIterationFrozenConsumerV1;
pub use self_iteration_frozen_consumer::decode_self_iteration_frozen_consumer_v1;
pub use self_iteration_frozen_consumer::encode_self_iteration_frozen_consumer_v1;
pub use self_iteration_frozen_consumer::inspect_signed_self_iteration_frozen_consumer_v1;
pub use self_iteration_frozen_consumer::inspect_unsigned_self_iteration_candidate_v1;
pub use self_iteration_preparation::MAX_SELF_ITERATION_PREPARATION_FACTS_BYTES_V1;
pub use self_iteration_preparation::MAX_SELF_ITERATION_PREPARATION_TERMINAL_BYTES_V1;
pub use self_iteration_preparation::SelfIterationPreparationDispositionV1;
pub use self_iteration_preparation::SelfIterationPreparationFactsV1;
pub use self_iteration_preparation::decode_self_iteration_preparation_facts_v1;
pub use self_iteration_preparation::decode_self_iteration_preparation_terminal_v1;
pub use self_iteration_preparation::encode_self_iteration_preparation_terminal_v1;
pub use self_iteration_preparation::self_iteration_preparation_terminal_signing_payload_v1;

#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_holdout_custody;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod paired_observer_transport;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod protected_paired_provider;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_holdout_custody::admit_fixed_paired_custody;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_holdout_custody::inspect_fixed_source_holdout;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_holdout_custody::prepare_fixed_source_holdout;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use paired_observer_transport::encode_signed_paired_observation_transport_v1;

#[cfg(all(test, target_os = "linux", feature = "fixed-calibration-host"))]
mod test_tempfile;
#[cfg(all(test, target_os = "linux", feature = "fixed-calibration-host"))]
pub(crate) use test_tempfile::NamedTempFile;

#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_paired_finish_host;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_paired_review_host;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_paired_source;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_parameter_inputs;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_parameter_no_change;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_parameter_no_change_host;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_parameter_preparation_review;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod fixed_parameter_review;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod paired_review_transport;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
mod self_iteration_role_input;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_paired_finish_host::finish_fixed_paired_custody;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_paired_review_host::run_fixed_paired_review_evaluator;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_paired_review_host::run_fixed_parameter_review_evaluator_v1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_parameter_inputs::ParameterEvaluationRoundBindingV1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_parameter_inputs::encode_fixed_parameter_evaluator_config_v1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_parameter_inputs::encode_fixed_parameter_preparation_inputs_v1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_parameter_inputs::encode_fixed_parameter_role_inputs_v1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_parameter_no_change::FixedParameterNoChangeOutputV1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_parameter_no_change::decode_fixed_parameter_no_change_output_v1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_parameter_no_change_host::FixedParameterEvaluatorConfigV1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_parameter_no_change_host::run_fixed_parameter_no_change_evaluator_v1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_parameter_no_change_host::run_fixed_parameter_preparation_evaluator_v1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_parameter_preparation_review::FixedParameterCompletedReviewSourceV1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use fixed_parameter_preparation_review::FixedParameterEvaluationSourceV1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use paired_review_transport::encode_paired_review_publication_v1;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub use self_iteration_role_input::read_self_iteration_role_input_v1;

/// Explicit Source16d Product plans, original persisted execution keys and V4
/// qualification receipts. These nominal types are separate from the default
/// Current exact-cohort and canonical-product admission interfaces.
#[path = "product_source16d_v1/mod.rs"]
pub mod product_source16d_v1;

/// Original Source16d selection wire identity and its explicit citation consumer.
/// Current canonical product and rollback admission remain the default API.
#[path = "self_evolution_source16d_v1/mod.rs"]
pub mod self_evolution_source16d_v1;
pub use self_evolution_source16d_v1::selection_signing_payload_v2;

mod product_evaluation_journal_v2;
mod product_input_codec;
mod product_input_journal;
mod product_result_codec_io;
/// Explicit retained input/result/publication profile; Current defaults are unchanged.
pub mod product_retained_v1;
mod qualification_publication_journal;
pub use temporal_evaluation::evaluate_temporal_holdout_strict_support;
