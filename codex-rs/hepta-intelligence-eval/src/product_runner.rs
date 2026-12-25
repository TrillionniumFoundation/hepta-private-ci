//! Product composition for independent candidate evaluation.
//!
//! This adapter is the canonical source path that binds preregistration,
//! fenced final-holdout consumption, held-out data release, estimator receipts,
//! signed qualification and durable evidence publication. Callers never submit
//! final metric intervals: they are derived from sealed estimator receipts.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ClusterAssignment;
use crate::ClusterOpeEstimate;
use crate::CrossFoldPlanReceiptV1;
use crate::CrossFoldPlanV1;
use crate::EvaluationClaimScopeV1;
use crate::EvaluationClosureError;
use crate::EvaluationDirectionV1;
use crate::EvaluationIntervalV1;
use crate::FencedFinalHoldoutOwnerV1;
use crate::FencedHoldoutError;
use crate::FinalHoldoutCasStoreV1;
use crate::FinalHoldoutJournalReceiptV1;
use crate::HeldOutTarget;
use crate::HoldoutUseDispositionV1;
use crate::IndependentEvaluationBundleV1;
use crate::IndependentEvaluationDispositionV1;
use crate::LongitudinalTimeEvidenceV1;
use crate::MetricContractV1;
use crate::MetricGateV1;
use crate::MetricRoleContractV2;
use crate::MetricRoleV2;
use crate::OpeInterval;
use crate::OpeRow;
use crate::OutcomeTrainingSample;
use crate::SignedEvaluationDecisionV1;
use crate::SignedEvaluationError;
use crate::SignedEvaluationEvidenceV1;
use crate::TemporalEvaluationError;
use crate::TemporalEvaluationPlan;
use crate::TemporalEvaluationReceipt;
use crate::closure::MAX_FOLDS;
use crate::closure::MAX_LINEAGE_IDS;
use crate::decide_with_signed_evidence_v2;
use crate::decide_with_signed_longitudinal_evidence_v3;
use crate::evaluate_temporal_holdout;
use crate::freeze_cross_fold_plan_v2;
use crate::product_cohort::cohort_digest;
use crate::temporal_fold::MAX_ROWS as MAX_TEMPORAL_ROWS;

#[path = "product_policy.rs"]
mod policy;
pub use policy::ProductEvaluationPolicyBindingsV2;
pub use policy::ProductEvaluationPolicyCommitmentsV2;
pub use policy::ProductEvaluationPolicyContextV2;
pub use policy::ProductEvaluationPolicyInputV2;
pub use policy::ProductEvaluationPolicyV2;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProductMetricSourceV1 {
    Ips,
    Snips,
    DoublyRobust,
}

impl ProductMetricSourceV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::Ips => 0,
            Self::Snips => 1,
            Self::DoublyRobust => 2,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductMetricSourceContractV1 {
    pub metric_id: StableId,
    pub source: ProductMetricSourceV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductFrozenEvaluationPlanV1 {
    pub frozen_plan: CrossFoldPlanReceiptV1,
    pub metric_roles: Vec<MetricRoleContractV2>,
    pub metric_contracts: Vec<MetricContractV1>,
    pub metric_sources: Vec<ProductMetricSourceContractV1>,
    pub base_estimand_digest: Digest32,
    pub candidate_temporal_plan_digest: Digest32,
    pub baseline_temporal_plan_digest: Digest32,
    final_cohort_digest: Digest32,
    comparison: ProductComparisonModeV1,
    receipt_seal: Digest32,
}

impl ProductFrozenEvaluationPlanV1 {
    pub(crate) fn validate_integrity(&self) -> Result<(), ProductEvaluationError> {
        if self.receipt_seal != product_plan_seal(self)? {
            return Err(ProductEvaluationError::Integrity("product plan"));
        }
        let expected = Digest32::of_bytes(&plan_estimand_commitment_bytes(self)?);
        if self.frozen_plan.estimand_digest != expected {
            return Err(ProductEvaluationError::Binding("bound estimand"));
        }
        Ok(())
    }
}

#[allow(clippy::too_many_arguments)]
fn normalize_product_plan_inputs(
    objective_digest: Digest32,
    family_alpha_ppm: u32,
    simultaneous_comparisons: u32,
    estimand_digest: Digest32,
    original_metric_contracts: &[MetricContractV1],
    metric_roles: &mut [MetricRoleContractV2],
    metric_sources: &mut [ProductMetricSourceContractV1],
    candidate_temporal: &TemporalEvaluationPlan,
    baseline_temporal: &TemporalEvaluationPlan,
) -> Result<Vec<MetricContractV1>, ProductEvaluationError> {
    if candidate_temporal.plan_digest.is_zero()
        || baseline_temporal.plan_digest.is_zero()
        || candidate_temporal.plan_digest != candidate_temporal.canonical_digest()?
        || baseline_temporal.plan_digest != baseline_temporal.canonical_digest()?
        || candidate_temporal.objective_digest != objective_digest
        || baseline_temporal.objective_digest != objective_digest
        || candidate_temporal.confidence.family_alpha_ppm != family_alpha_ppm
        || baseline_temporal.confidence.family_alpha_ppm != family_alpha_ppm
        || candidate_temporal.confidence.simultaneous_comparisons != simultaneous_comparisons
        || baseline_temporal.confidence.simultaneous_comparisons != simultaneous_comparisons
    {
        return Err(ProductEvaluationError::Binding("temporal plan"));
    }
    if original_metric_contracts.is_empty() || estimand_digest.is_zero() {
        return Err(ProductEvaluationError::Binding("metric or estimand"));
    }
    let mut metric_contracts = original_metric_contracts.to_vec();
    metric_contracts.sort_by_key(|row| row.metric_id.clone());
    metric_sources.sort_by_key(|row| row.metric_id.clone());
    metric_roles.sort_by_key(|row| row.metric_id.clone());
    if metric_sources.len() != metric_contracts.len()
        || metric_roles.len() != metric_contracts.len()
        || metric_contracts
            .iter()
            .zip(metric_sources.iter())
            .any(|(contract, source)| contract.metric_id != source.metric_id)
        || metric_contracts
            .iter()
            .zip(metric_roles.iter())
            .any(|(contract, role)| contract.metric_id != role.metric_id)
    {
        return Err(ProductEvaluationError::Binding("metric source coverage"));
    }

    Ok(metric_contracts)
}

pub fn freeze_product_evaluation_plan_v1(
    mut plan: CrossFoldPlanV1,
    mut metric_roles: Vec<MetricRoleContractV2>,
    mut metric_sources: Vec<ProductMetricSourceContractV1>,
    candidate_temporal: &TemporalEvaluationPlan,
    baseline_temporal: &TemporalEvaluationPlan,
) -> Result<ProductFrozenEvaluationPlanV1, ProductEvaluationError> {
    let metric_contracts = normalize_product_plan_inputs(
        plan.objective_digest,
        plan.family_alpha_ppm,
        plan.simultaneous_comparisons,
        plan.estimand_digest,
        &plan.metric_contracts,
        &mut metric_roles,
        &mut metric_sources,
        candidate_temporal,
        baseline_temporal,
    )?;

    let base_estimand_digest = plan.estimand_digest;
    plan.estimand_digest = bound_estimand_digest(
        base_estimand_digest,
        candidate_temporal.plan_digest,
        baseline_temporal.plan_digest,
        &metric_sources,
    )?;
    if !(2..=MAX_FOLDS).contains(&plan.folds.len()) {
        return Err(EvaluationClosureError::FoldLimit.into());
    }
    if plan
        .folds
        .iter()
        .any(|fold| fold.holdout_windows.len() > MAX_LINEAGE_IDS)
    {
        return Err(EvaluationClosureError::FoldLineageLimit.into());
    }
    let final_fold = plan
        .folds
        .iter()
        .find(|fold| fold.holdout_windows.contains(&plan.final_holdout_window_id))
        .ok_or(ProductEvaluationError::Binding("final holdout cohort"))?;
    // This product adapter releases one final window; other folds remain in the
    // generic cross-fold contract and are not silently pooled into this cohort.
    if final_fold.holdout_windows.len() != 1 {
        return Err(ProductEvaluationError::Binding(
            "final holdout cohort window",
        ));
    }
    let groups = [
        &final_fold.training_principals,
        &final_fold.training_episodes,
        &final_fold.training_windows,
        &final_fold.holdout_principals,
        &final_fold.holdout_episodes,
        &final_fold.holdout_windows,
    ];
    if groups
        .iter()
        .any(|group| group.is_empty() || group.len() > MAX_LINEAGE_IDS)
    {
        return Err(EvaluationClosureError::FoldLineageLimit.into());
    }
    let final_cohort_digest = cohort_digest(groups.map(|group| group.iter().collect()));
    let frozen_plan = freeze_cross_fold_plan_v2(plan, metric_roles.clone())?;
    let mut receipt = ProductFrozenEvaluationPlanV1 {
        frozen_plan,
        metric_roles,
        metric_contracts,
        metric_sources,
        base_estimand_digest,
        candidate_temporal_plan_digest: candidate_temporal.plan_digest,
        baseline_temporal_plan_digest: baseline_temporal.plan_digest,
        final_cohort_digest,
        comparison: ProductComparisonModeV1::SharedBehavior,
        receipt_seal: Digest32::ZERO,
    };
    receipt.receipt_seal = product_plan_seal(&receipt)?;
    Ok(receipt)
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProductProviderErrorV1 {
    Rejected,
    Unavailable,
    Indeterminate,
}

impl fmt::Display for ProductProviderErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for ProductProviderErrorV1 {}

#[derive(Clone, Debug)]
pub struct TemporalComparisonInputsV1 {
    pub training: Vec<OutcomeTrainingSample>,
    pub targets: Vec<HeldOutTarget>,
    pub candidate_observations: Vec<OpeRow>,
    pub baseline_observations: Vec<OpeRow>,
    pub assignments: Vec<ClusterAssignment>,
    pub snapshot_ids: Vec<StableId>,
    pub future_window_ids: Vec<StableId>,
}

pub trait FinalHoldoutProviderV1 {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1>;

    /// Compatibility entry for existing in-process providers. A public receipt
    /// is data, not permission to release a production holdout. Production
    /// providers implement the original-owner entry below and retain this
    /// refusing default.
    fn release_after_consumption(
        &mut self,
        _receipt: &FinalHoldoutJournalReceiptV1,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        Err(ProductProviderErrorV1::Rejected)
    }

    /// The runner lends the actual owner only for its freshly recorded use.
    /// Implementations release their separately admitted data inside the
    /// borrowed observation; this does not grant a role or data-custody right.
    fn release_after_original_consumption(
        &mut self,
        consumed: OriginalFinalHoldoutConsumptionV1<'_>,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        consumed.with_current_consumption(|_, _, receipt| self.release_after_consumption(receipt))
    }

    /// Compatibility entry for an explicitly typed paired fixture. A public
    /// receipt does not authorize release of production held-out data.
    fn release_paired_after_consumption(
        &mut self,
        _receipt: &FinalHoldoutJournalReceiptV1,
        _pairing: &OnPolicyPairingContractV1,
    ) -> Result<OnPolicyTemporalComparisonInputsV1, ProductProviderErrorV1> {
        Err(ProductProviderErrorV1::Rejected)
    }

    /// Release independently admitted paired inputs while borrowing and
    /// re-reading the same original owner as the shared-behavior path.
    fn release_paired_after_original_consumption(
        &mut self,
        consumed: OriginalFinalHoldoutConsumptionV1<'_>,
        pairing: &OnPolicyPairingContractV1,
    ) -> Result<OnPolicyTemporalComparisonInputsV1, ProductProviderErrorV1> {
        consumed.with_current_paired_consumption(|_, _, receipt| {
            self.release_paired_after_consumption(receipt, pairing)
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProductEvidenceSinkErrorV1 {
    Rejected,
    Unavailable,
    Indeterminate,
}

impl fmt::Display for ProductEvidenceSinkErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for ProductEvidenceSinkErrorV1 {}

pub trait ProductQualificationEvidenceSinkV1 {
    /// Persist the terminal qualification evidence through the declared
    /// evidence owner. Return a nonzero durable publication digest only after
    /// the publication is committed.
    fn persist(
        &mut self,
        execution_digest: Digest32,
        decision: &SignedEvaluationDecisionV1,
    ) -> Result<Digest32, ProductEvidenceSinkErrorV1>;
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductTemporalEvaluationReceiptV1 {
    pub holdout: FinalHoldoutJournalReceiptV1,
    pub product_plan: ProductFrozenEvaluationPlanV1,
    pub candidate: TemporalEvaluationReceipt,
    pub baseline: TemporalEvaluationReceipt,
    pub metrics: Vec<MetricGateV1>,
    pub estimate_receipt_digest: Digest32,
    pub support_audit_digest: Digest32,
    pub confidence_receipt_digest: Digest32,
    pub snapshot_ids: Vec<StableId>,
    pub future_window_ids: Vec<StableId>,
    pub execution_digest: Digest32,
    pub authority: AuthorityPosture,
    receipt_seal: Digest32,
    // Only authenticated execution recovery sets this provenance pin.
    execution_evaluator: Option<AuthenticatedPrincipalV1>,
    // Only validated paired execution or authenticated original decoding sets this.
    paired_input_digest: Option<Digest32>,
}

impl ProductTemporalEvaluationReceiptV1 {
    pub(crate) fn validate_integrity(&self) -> Result<(), ProductEvaluationError> {
        self.product_plan.validate_integrity()?;
        paired::commitments::require_receipt_mode(&self.product_plan, self.paired_input_digest)?;
        self.candidate.validate_integrity()?;
        self.baseline.validate_integrity()?;
        let expected_metrics = derive_metric_gates(
            &self.product_plan,
            &self.candidate.estimate,
            &self.baseline.estimate,
        )?;
        if expected_metrics != self.metrics {
            return Err(ProductEvaluationError::Integrity("metric evidence"));
        }
        let (estimate, support, confidence) = paired::commitments::comparison(
            &self.product_plan,
            self.paired_input_digest,
            &self.candidate,
            &self.baseline,
            &self.metrics,
        )?;
        if self.estimate_receipt_digest != estimate
            || self.support_audit_digest != support
            || self.confidence_receipt_digest != confidence
        {
            return Err(ProductEvaluationError::Integrity("comparison evidence"));
        }
        let expected_execution = execution_digest(
            &self.holdout,
            &self.product_plan,
            &self.candidate,
            &self.baseline,
            &self.metrics,
            &self.snapshot_ids,
            &self.future_window_ids,
            estimate,
            support,
            confidence,
        );
        if self.execution_digest != expected_execution
            || self.receipt_seal != product_evaluation_seal(self)?
        {
            return Err(ProductEvaluationError::Integrity("product evaluation"));
        }
        Ok(())
    }
}

#[derive(Clone, Debug)]
pub struct ProductQualificationContextV1 {
    pub generator: AuthenticatedPrincipalV1,
    pub evaluator: AuthenticatedPrincipalV1,
    pub retention_receipt_digests: Vec<Digest32>,
    pub unlearning_receipt_digest: Digest32,
}

pub enum ProductTimingEvidenceV1<'a> {
    Qualification,
    SystemLongitudinal {
        timing: &'a LongitudinalTimeEvidenceV1,
        minimum_window_micros: u64,
    },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum ProductQualificationFormat {
    StableV3,
    OriginalV4,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductQualificationReceiptV1 {
    pub temporal_execution_digest: Digest32,
    pub candidate_id: StableId,
    pub evaluator: AuthenticatedPrincipalV1,
    pub generator: AuthenticatedPrincipalV1,
    pub objective_digest: Digest32,
    pub dataset_digest: Digest32,
    pub snapshot_ids: Vec<StableId>,
    pub claim_scope: EvaluationClaimScopeV1,
    pub decision: SignedEvaluationDecisionV1,
    pub publication_digest: Digest32,
    pub evidence_digest: Digest32,
    pub authority: AuthorityPosture,
    receipt_seal: Digest32,
    format: ProductQualificationFormat,
}

impl ProductQualificationReceiptV1 {
    pub fn validate_integrity(&self) -> Result<(), ProductEvaluationError> {
        if self.temporal_execution_digest.is_zero()
            || self.objective_digest.is_zero()
            || self.dataset_digest.is_zero()
            || self.publication_digest.is_zero()
            || self.decision.decision.evidence_digest.is_zero()
            || self.decision.trust_digest.is_zero()
            || self.decision.authentication_digest.is_zero()
            || self.snapshot_ids.is_empty()
            || self.authority.grants_any()
            || self.decision.decision.authority.grants_any()
            || self.decision.decision.candidate_id != self.candidate_id
        {
            return Err(ProductEvaluationError::Integrity("qualification receipt"));
        }
        let expected = product_qualification_evidence_digest(self);
        if self.evidence_digest != expected || self.receipt_seal != product_qualification_seal(self)
        {
            return Err(ProductEvaluationError::Integrity(
                "qualification receipt seal",
            ));
        }
        Ok(())
    }
}

#[cfg(any(
    test,
    feature = "qualification-file-observation",
    feature = "qualification-owned-file-read"
))]
#[path = "product_runner_file_observation.rs"]
mod file_observation;

#[derive(Clone, Copy)]
enum HoldoutReleaseMode {
    ReplayCompatible,
    OriginalSingleConsumption,
}

pub struct ProductEvaluationRunnerV1<S> {
    holdout: FencedFinalHoldoutOwnerV1<S>,
}

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    #[must_use]
    pub fn new(holdout: FencedFinalHoldoutOwnerV1<S>) -> Self {
        Self { holdout }
    }

    #[must_use]
    pub fn holdout_state_digest(&self) -> Digest32 {
        self.holdout.state_digest()
    }

    #[must_use]
    pub fn holdout_anchor(&self) -> crate::FinalHoldoutCasAnchorV1 {
        self.holdout.anchor()
    }

    /// Versioned execution profiles share the same authoritative custody owner.
    pub(crate) fn consume_profile_holdout(
        &mut self,
        plan: &CrossFoldPlanReceiptV1,
    ) -> Result<FinalHoldoutJournalReceiptV1, ProductEvaluationError> {
        Ok(self.holdout.consume(plan)?)
    }

    /// Distinct paired full-information profile, sharing this owner's exact
    /// fenced CAS/journal. Existing temporal/OPE entry points stay unchanged.
    #[allow(clippy::too_many_arguments)]
    pub fn evaluate_paired_profile<P, E, F>(
        &mut self,
        plan: &crate::FrozenPairedPlanV1,
        manifest: &crate::PairedManifestV1,
        provider: &mut P,
        generator_plan: &codex_hepta_learning_ledger::SignedLearningEvidenceV1,
        verifier: &LearningEvidenceVerifierV1,
        evaluator_attest: F,
        sink: &mut E,
        now: u64,
    ) -> Result<crate::PublishedPairedEvaluationV1, crate::PairedEvaluationError>
    where
        P: crate::PairedFinalHoldoutProviderV1,
        E: crate::PairedEvaluationEvidenceSinkV1,
        F: FnOnce(
            &crate::PairedEvaluationReceiptV1,
        ) -> Result<
            codex_hepta_learning_ledger::SignedLearningEvidenceV1,
            codex_hepta_learning_ledger::SignedEvidenceError,
        >,
    {
        crate::evaluate_paired_full_information_v1(
            &mut self.holdout,
            plan,
            manifest,
            provider,
            generator_plan,
            verifier,
            evaluator_attest,
            sink,
            now,
        )
    }

    /// Explicit Source16d paired release through the same original owner.
    /// The owner is checked before and after the provider callback.
    #[allow(clippy::too_many_arguments)]
    pub fn evaluate_original_paired_profile_source16d_v1<P, E, F>(
        &mut self,
        plan: &crate::FrozenPairedPlanV1,
        manifest: &crate::PairedManifestV1,
        provider: &mut P,
        generator_plan: &codex_hepta_learning_ledger::SignedLearningEvidenceV1,
        verifier: &LearningEvidenceVerifierV1,
        evaluator_attest: F,
        sink: &mut E,
        now: u64,
    ) -> Result<crate::PublishedPairedEvaluationV1, crate::PairedEvaluationError>
    where
        P: crate::PairedFinalHoldoutProviderV1,
        E: crate::PairedEvaluationEvidenceSinkV1,
        F: FnOnce(
            &crate::PairedEvaluationReceiptV1,
        ) -> Result<
            codex_hepta_learning_ledger::SignedLearningEvidenceV1,
            codex_hepta_learning_ledger::SignedEvidenceError,
        >,
    {
        crate::evaluate_original_paired_full_information_source16d_v1(
            &mut self.holdout,
            plan,
            manifest,
            provider,
            generator_plan,
            verifier,
            evaluator_attest,
            sink,
            now,
        )
    }

    /// Preserve the established SharedBehavior replay contract. A repeated
    /// consumption may be handed to the provider again; providers own their
    /// existing replay behavior. Original-owner execution uses the explicit
    /// single-consumption entry below.
    pub fn evaluate_temporal_comparison<P: FinalHoldoutProviderV1>(
        &mut self,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        provider: &mut P,
    ) -> Result<ProductTemporalEvaluationReceiptV1, ProductEvaluationError> {
        self.evaluate_temporal_with_release_mode(
            product_plan,
            candidate_plan,
            baseline_plan,
            provider,
            HoldoutReleaseMode::ReplayCompatible,
        )
    }

    /// Release original holdout data only for a newly recorded consumption.
    /// The same live owner is checked before and after the provider callback.
    /// Durable completion recovery belongs to the readback execution entry.
    pub fn evaluate_original_temporal_comparison<P: FinalHoldoutProviderV1>(
        &mut self,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        provider: &mut P,
    ) -> Result<ProductTemporalEvaluationReceiptV1, ProductEvaluationError> {
        self.evaluate_temporal_with_release_mode(
            product_plan,
            candidate_plan,
            baseline_plan,
            provider,
            HoldoutReleaseMode::OriginalSingleConsumption,
        )
    }

    fn evaluate_temporal_with_release_mode<P: FinalHoldoutProviderV1>(
        &mut self,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        provider: &mut P,
        release_mode: HoldoutReleaseMode,
    ) -> Result<ProductTemporalEvaluationReceiptV1, ProductEvaluationError> {
        if matches!(
            product_plan.comparison_mode(),
            ProductComparisonModeV1::PairedOnPolicy(_)
        ) {
            return self.evaluate_paired_on_policy_comparison(
                product_plan,
                candidate_plan,
                baseline_plan,
                provider,
            );
        }
        product_plan.validate_integrity()?;
        if candidate_plan.plan_digest != product_plan.candidate_temporal_plan_digest
            || baseline_plan.plan_digest != product_plan.baseline_temporal_plan_digest
            || candidate_plan.plan_digest != candidate_plan.canonical_digest()?
            || baseline_plan.plan_digest != baseline_plan.canonical_digest()?
            || candidate_plan.objective_digest != product_plan.frozen_plan.objective_digest
            || baseline_plan.objective_digest != product_plan.frozen_plan.objective_digest
        {
            return Err(ProductEvaluationError::Binding("temporal execution plan"));
        }
        let manifest = provider.manifest_digest()?;
        if manifest.is_zero() || manifest != product_plan.frozen_plan.final_holdout_digest {
            return Err(ProductEvaluationError::Binding("final holdout manifest"));
        }

        let holdout = self.holdout.consume(&product_plan.frozen_plan)?;
        let mut inputs = match release_mode {
            HoldoutReleaseMode::ReplayCompatible => provider.release_after_consumption(&holdout)?,
            HoldoutReleaseMode::OriginalSingleConsumption => {
                // An existing durable consumption never authorizes a second
                // original release, including after an uncertain callback.
                match holdout.disposition {
                    HoldoutUseDispositionV1::Recorded => {}
                    HoldoutUseDispositionV1::IdempotentReplay => {
                        return Err(ProductEvaluationError::Binding(
                            "final holdout already consumed",
                        ));
                    }
                }
                holdout_release::release_original_holdout(
                    &mut self.holdout,
                    &product_plan.frozen_plan,
                    &holdout,
                    provider,
                )?
            }
        };
        validate_released_inputs(product_plan, &inputs)?;
        validate_comparable_observations(
            &inputs.candidate_observations,
            &inputs.baseline_observations,
        )?;
        normalize_unique_ids(&mut inputs.snapshot_ids)?;
        normalize_unique_ids(&mut inputs.future_window_ids)?;

        let candidate = evaluate_temporal_holdout(
            candidate_plan,
            &inputs.training,
            &inputs.targets,
            &inputs.candidate_observations,
            &inputs.assignments,
        )?;
        let baseline = evaluate_temporal_holdout(
            baseline_plan,
            &inputs.training,
            &inputs.targets,
            &inputs.baseline_observations,
            &inputs.assignments,
        )?;
        candidate.validate_integrity()?;
        baseline.validate_integrity()?;

        let metrics = derive_metric_gates(product_plan, &candidate.estimate, &baseline.estimate)?;
        let (estimate_receipt_digest, support_audit_digest, confidence_receipt_digest) =
            comparison_digests(&candidate, &baseline, &metrics);
        let execution_digest = execution_digest(
            &holdout,
            product_plan,
            &candidate,
            &baseline,
            &metrics,
            &inputs.snapshot_ids,
            &inputs.future_window_ids,
            estimate_receipt_digest,
            support_audit_digest,
            confidence_receipt_digest,
        );
        let mut receipt = ProductTemporalEvaluationReceiptV1 {
            holdout,
            product_plan: product_plan.clone(),
            candidate,
            baseline,
            metrics,
            estimate_receipt_digest,
            support_audit_digest,
            confidence_receipt_digest,
            snapshot_ids: inputs.snapshot_ids,
            future_window_ids: inputs.future_window_ids,
            execution_digest,
            authority: AuthorityPosture::DENY_ALL,
            receipt_seal: Digest32::ZERO,
            execution_evaluator: None,
            paired_input_digest: None,
        };
        receipt.receipt_seal = product_evaluation_seal(&receipt)?;
        Ok(receipt)
    }

    pub fn qualification_bundle(
        &self,
        temporal: &ProductTemporalEvaluationReceiptV1,
        context: &ProductQualificationContextV1,
    ) -> Result<IndependentEvaluationBundleV1, ProductEvaluationError> {
        if temporal
            .execution_evaluator
            .as_ref()
            .is_some_and(|evaluator| evaluator != &context.evaluator)
        {
            return Err(ProductEvaluationError::Binding("execution evaluator"));
        }
        temporal.validate_integrity()?;
        let frozen = &temporal.product_plan.frozen_plan;
        Ok(IndependentEvaluationBundleV1 {
            evaluation_id: frozen.plan_id.clone(),
            candidate_id: frozen.candidate_id.clone(),
            baseline_id: frozen.baseline_id.clone(),
            claim_scope: frozen.claim_scope,
            generator: context.generator.clone(),
            evaluator: context.evaluator.clone(),
            frozen_plan: frozen.clone(),
            holdout_use: temporal.holdout.use_receipt.clone(),
            objective_digest: frozen.objective_digest,
            dataset_digest: frozen.dataset_digest,
            estimand_digest: frozen.estimand_digest,
            estimate_receipt_digest: temporal.estimate_receipt_digest,
            support_audit_digest: temporal.support_audit_digest,
            confidence_receipt_digest: temporal.confidence_receipt_digest,
            retention_receipt_digests: context.retention_receipt_digests.clone(),
            unlearning_receipt_digest: context.unlearning_receipt_digest,
            snapshot_ids: temporal.snapshot_ids.clone(),
            future_window_ids: temporal.future_window_ids.clone(),
            family_alpha_ppm: frozen.family_alpha_ppm,
            simultaneous_comparisons: frozen.simultaneous_comparisons,
            metrics: temporal.metrics.clone(),
        })
    }

    /// Keep the existing V3 qualification evidence format and signed
    /// publication compatibility. The receipt seal binds the full decision.
    #[allow(clippy::too_many_arguments)]
    pub fn qualify_and_persist(
        &self,
        temporal: &ProductTemporalEvaluationReceiptV1,
        context: &ProductQualificationContextV1,
        evidence: &SignedEvaluationEvidenceV1,
        timing: ProductTimingEvidenceV1<'_>,
        verifier: &LearningEvidenceVerifierV1,
        now: u64,
        sink: &mut dyn ProductQualificationEvidenceSinkV1,
    ) -> Result<ProductQualificationReceiptV1, ProductEvaluationError> {
        self.qualify_with_format(
            temporal,
            context,
            evidence,
            timing,
            verifier,
            now,
            sink,
            ProductQualificationFormat::StableV3,
        )
    }

    /// Produce the original V4 qualification preimage, including all decision
    /// identities, disposition and failed metrics, through the same verifier
    /// and durable evidence sink. This does not grant selection authority.
    #[allow(clippy::too_many_arguments)]
    pub fn qualify_original_and_persist(
        &self,
        temporal: &ProductTemporalEvaluationReceiptV1,
        context: &ProductQualificationContextV1,
        evidence: &SignedEvaluationEvidenceV1,
        timing: ProductTimingEvidenceV1<'_>,
        verifier: &LearningEvidenceVerifierV1,
        now: u64,
        sink: &mut dyn ProductQualificationEvidenceSinkV1,
    ) -> Result<ProductQualificationReceiptV1, ProductEvaluationError> {
        self.qualify_with_format(
            temporal,
            context,
            evidence,
            timing,
            verifier,
            now,
            sink,
            ProductQualificationFormat::OriginalV4,
        )
    }

    #[allow(clippy::too_many_arguments)]
    fn qualify_with_format(
        &self,
        temporal: &ProductTemporalEvaluationReceiptV1,
        context: &ProductQualificationContextV1,
        evidence: &SignedEvaluationEvidenceV1,
        timing: ProductTimingEvidenceV1<'_>,
        verifier: &LearningEvidenceVerifierV1,
        now: u64,
        sink: &mut dyn ProductQualificationEvidenceSinkV1,
        format: ProductQualificationFormat,
    ) -> Result<ProductQualificationReceiptV1, ProductEvaluationError> {
        let bundle = self.qualification_bundle(temporal, context)?;
        let candidate_id = bundle.candidate_id.clone();
        let evaluator = bundle.evaluator.clone();
        let generator = bundle.generator.clone();
        let objective_digest = bundle.objective_digest;
        let dataset_digest = bundle.dataset_digest;
        let snapshot_ids = bundle.snapshot_ids.clone();
        let claim_scope = bundle.claim_scope;
        let roles = temporal.product_plan.metric_roles.clone();
        let decision = match timing {
            ProductTimingEvidenceV1::Qualification => {
                if bundle.claim_scope != EvaluationClaimScopeV1::Qualification {
                    return Err(ProductEvaluationError::Binding("qualification scope"));
                }
                decide_with_signed_evidence_v2(bundle, roles, evidence, verifier, now)?
            }
            ProductTimingEvidenceV1::SystemLongitudinal {
                timing,
                minimum_window_micros,
            } => {
                if bundle.claim_scope != EvaluationClaimScopeV1::SystemLongitudinal {
                    return Err(ProductEvaluationError::Binding("longitudinal scope"));
                }
                decide_with_signed_longitudinal_evidence_v3(
                    bundle,
                    roles,
                    evidence,
                    timing,
                    minimum_window_micros,
                    verifier,
                    now,
                )?
            }
        };
        let publication_digest = sink.persist(temporal.execution_digest, &decision)?;
        if publication_digest.is_zero() {
            return Err(ProductEvaluationError::Integrity("publication digest"));
        }
        let mut receipt = ProductQualificationReceiptV1 {
            temporal_execution_digest: temporal.execution_digest,
            candidate_id,
            evaluator,
            generator,
            objective_digest,
            dataset_digest,
            snapshot_ids,
            claim_scope,
            decision,
            publication_digest,
            evidence_digest: Digest32::ZERO,
            authority: AuthorityPosture::DENY_ALL,
            receipt_seal: Digest32::ZERO,
            format,
        };
        receipt.evidence_digest = product_qualification_evidence_digest(&receipt);
        receipt.receipt_seal = product_qualification_seal(&receipt);
        receipt.validate_integrity()?;
        Ok(receipt)
    }
}

fn product_qualification_evidence_digest(receipt: &ProductQualificationReceiptV1) -> Digest32 {
    Digest32::of_bytes(&product_qualification_commitment_bytes(receipt))
}

fn product_qualification_commitment_bytes(receipt: &ProductQualificationReceiptV1) -> Vec<u8> {
    let mut bytes = match receipt.format {
        ProductQualificationFormat::StableV3 => {
            b"hepta.intelligence-eval.product-qualification.v3".to_vec()
        }
        ProductQualificationFormat::OriginalV4 => {
            b"hepta.intelligence-eval.product-qualification.v4".to_vec()
        }
    };
    for digest in [
        receipt.temporal_execution_digest,
        receipt.objective_digest,
        receipt.dataset_digest,
        receipt.decision.decision.evidence_digest,
        receipt.decision.trust_digest,
        receipt.decision.authentication_digest,
        receipt.publication_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    if receipt.format == ProductQualificationFormat::OriginalV4 {
        // The evaluator evidence digest is opaque here. Bind the complete public
        // decision as well, so changing its disposition or lineage cannot preserve
        // a terminal receipt that downstream consumers treat as qualified.
        let decision = &receipt.decision.decision;
        for id in [
            &decision.evaluation_id,
            &decision.candidate_id,
            &decision.baseline_id,
        ] {
            push_id(&mut bytes, id);
        }
        bytes.push(match decision.disposition {
            IndependentEvaluationDispositionV1::EligibleForIndependentSelection => 0,
            IndependentEvaluationDispositionV1::Ineligible => 1,
            IndependentEvaluationDispositionV1::InsufficientEvidence => 2,
        });
        push_ids(&mut bytes, &decision.failed_metrics);
    }
    push_id(&mut bytes, &receipt.candidate_id);
    push_principal(&mut bytes, &receipt.evaluator);
    push_principal(&mut bytes, &receipt.generator);
    bytes.push(match receipt.claim_scope {
        EvaluationClaimScopeV1::Qualification => 0,
        EvaluationClaimScopeV1::SystemLongitudinal => 1,
    });
    push_ids(&mut bytes, &receipt.snapshot_ids);
    bytes.push(u8::from(receipt.authority.grants_any()));
    bytes.push(u8::from(receipt.decision.decision.authority.grants_any()));
    bytes
}

fn product_qualification_seal(receipt: &ProductQualificationReceiptV1) -> Digest32 {
    let mut bytes = b"hepta.intelligence-eval.product-qualification-receipt.v2".to_vec();
    bytes.extend_from_slice(product_qualification_evidence_digest(receipt).as_array());
    bytes.extend_from_slice(receipt.evidence_digest.as_array());
    // Keep the evidence digest stable for existing signed publications.
    let decision = &receipt.decision.decision;
    push_id(&mut bytes, &decision.evaluation_id);
    push_id(&mut bytes, &decision.candidate_id);
    push_id(&mut bytes, &decision.baseline_id);
    bytes.push(decision.disposition.tag());
    push_ids(&mut bytes, &decision.failed_metrics);
    Digest32::of_bytes(&bytes)
}

fn push_principal(bytes: &mut Vec<u8>, principal: &AuthenticatedPrincipalV1) {
    push_id(bytes, &principal.principal_id);
    bytes.extend_from_slice(principal.credential_chain_digest.as_array());
    bytes.extend_from_slice(principal.signing_key_digest.as_array());
    bytes.extend_from_slice(principal.scope_digest.as_array());
    for value in [
        principal.authority_epoch,
        principal.authenticated_at,
        principal.expires_at,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
}

fn validate_released_inputs(
    plan: &ProductFrozenEvaluationPlanV1,
    inputs: &TemporalComparisonInputsV1,
) -> Result<(), ProductEvaluationError> {
    let frozen = &plan.frozen_plan;
    if inputs.training.len() > MAX_TEMPORAL_ROWS || inputs.targets.len() > MAX_TEMPORAL_ROWS {
        return Err(TemporalEvaluationError::Fold(crate::TemporalFoldError::RowLimit).into());
    }
    if inputs.targets.is_empty()
        || inputs
            .targets
            .iter()
            .any(|target| target.window_id != frozen.final_holdout_window_id)
        || inputs.targets.len() != inputs.candidate_observations.len()
        || inputs.targets.len() != inputs.baseline_observations.len()
        || inputs.targets.len() != inputs.assignments.len()
    {
        return Err(ProductEvaluationError::Binding("released holdout cohort"));
    }
    let released = cohort_digest([
        inputs
            .training
            .iter()
            .map(|row| &row.principal_lineage)
            .collect(),
        inputs
            .training
            .iter()
            .map(|row| &row.episode_lineage)
            .collect(),
        inputs.training.iter().map(|row| &row.window_id).collect(),
        inputs
            .targets
            .iter()
            .map(|row| &row.principal_lineage)
            .collect(),
        inputs
            .targets
            .iter()
            .map(|row| &row.episode_lineage)
            .collect(),
        inputs.targets.iter().map(|row| &row.window_id).collect(),
    ]);
    if released != plan.final_cohort_digest {
        return Err(ProductEvaluationError::Binding(
            "frozen final holdout cohort",
        ));
    }
    Ok(())
}

fn validate_comparable_observations(
    candidate: &[OpeRow],
    baseline: &[OpeRow],
) -> Result<(), ProductEvaluationError> {
    if candidate.len() != baseline.len() {
        return Err(ProductEvaluationError::Binding("comparison cohort"));
    }
    let mut left: Vec<_> = candidate.iter().collect();
    let mut right: Vec<_> = baseline.iter().collect();
    left.sort_by(|a, b| a.decision_id.cmp(&b.decision_id));
    right.sort_by(|a, b| a.decision_id.cmp(&b.decision_id));
    for (left, right) in left.into_iter().zip(right) {
        if left.decision_id != right.decision_id
            || left.chosen_action != right.chosen_action
            || left.complete_candidates != right.complete_candidates
            || left.finalized_outcome != right.finalized_outcome
            || left.outcome_observed_at != right.outcome_observed_at
            || left.outcome_evidence != right.outcome_evidence
            || left.actions.len() != right.actions.len()
        {
            return Err(ProductEvaluationError::Binding("comparison outcomes"));
        }
        let mut left_actions: Vec<_> = left.actions.iter().collect();
        let mut right_actions: Vec<_> = right.actions.iter().collect();
        left_actions.sort_by(|a, b| a.action_id.cmp(&b.action_id));
        right_actions.sort_by(|a, b| a.action_id.cmp(&b.action_id));
        if left_actions
            .into_iter()
            .zip(right_actions)
            .any(|(left, right)| {
                left.action_id != right.action_id
                    || left.behavior_probability != right.behavior_probability
            })
        {
            return Err(ProductEvaluationError::Binding(
                "comparison behavior policy",
            ));
        }
    }
    Ok(())
}

fn derive_metric_gates(
    plan: &ProductFrozenEvaluationPlanV1,
    candidate: &ClusterOpeEstimate,
    baseline: &ClusterOpeEstimate,
) -> Result<Vec<MetricGateV1>, ProductEvaluationError> {
    candidate
        .validate_integrity()
        .map_err(TemporalEvaluationError::Confidence)?;
    baseline
        .validate_integrity()
        .map_err(TemporalEvaluationError::Confidence)?;
    if plan.metric_contracts.len() != plan.metric_sources.len() {
        return Err(ProductEvaluationError::Integrity("metric source coverage"));
    }
    let mut metrics = Vec::with_capacity(plan.metric_contracts.len());
    for (contract, source) in plan.metric_contracts.iter().zip(plan.metric_sources.iter()) {
        if contract.metric_id != source.metric_id {
            return Err(ProductEvaluationError::Integrity("metric source identity"));
        }
        let candidate_interval = select_interval(candidate, source.source);
        let baseline_interval = select_interval(baseline, source.source);
        let mut support = b"hepta.intelligence-eval.product-metric-support.v1".to_vec();
        push_id(&mut support, &contract.metric_id);
        support.push(source.source.tag());
        for digest in [
            candidate.point.evidence_digest,
            candidate.evidence_digest,
            baseline.point.evidence_digest,
            baseline.evidence_digest,
        ] {
            support.extend_from_slice(digest.as_array());
        }
        metrics.push(MetricGateV1 {
            metric_id: contract.metric_id.clone(),
            direction: contract.direction,
            candidate: EvaluationIntervalV1 {
                lower: candidate_interval.lower,
                upper: candidate_interval.upper,
            },
            baseline: EvaluationIntervalV1 {
                lower: baseline_interval.lower,
                upper: baseline_interval.upper,
            },
            safety_floor: contract.safety_floor,
            support_digest: Digest32::of_bytes(&support),
        });
    }
    Ok(metrics)
}

fn select_interval(estimate: &ClusterOpeEstimate, source: ProductMetricSourceV1) -> OpeInterval {
    match source {
        ProductMetricSourceV1::Ips => estimate.ips,
        ProductMetricSourceV1::Snips => estimate.snips,
        ProductMetricSourceV1::DoublyRobust => estimate.doubly_robust,
    }
}

fn comparison_digests(
    candidate: &TemporalEvaluationReceipt,
    baseline: &TemporalEvaluationReceipt,
    metrics: &[MetricGateV1],
) -> (Digest32, Digest32, Digest32) {
    let mut estimate = b"hepta.intelligence-eval.product-estimate-pair.v1".to_vec();
    estimate.extend_from_slice(candidate.evidence_digest.as_array());
    estimate.extend_from_slice(baseline.evidence_digest.as_array());
    let mut support = b"hepta.intelligence-eval.product-support-pair.v1".to_vec();
    support.extend_from_slice(candidate.estimate.point.evidence_digest.as_array());
    support.extend_from_slice(baseline.estimate.point.evidence_digest.as_array());
    for metric in metrics {
        support.extend_from_slice(metric.support_digest.as_array());
    }
    let mut confidence = b"hepta.intelligence-eval.product-confidence-pair.v1".to_vec();
    confidence.extend_from_slice(candidate.estimate.evidence_digest.as_array());
    confidence.extend_from_slice(baseline.estimate.evidence_digest.as_array());
    (
        Digest32::of_bytes(&estimate),
        Digest32::of_bytes(&support),
        Digest32::of_bytes(&confidence),
    )
}

#[allow(clippy::too_many_arguments)]
fn execution_digest(
    holdout: &FinalHoldoutJournalReceiptV1,
    plan: &ProductFrozenEvaluationPlanV1,
    candidate: &TemporalEvaluationReceipt,
    baseline: &TemporalEvaluationReceipt,
    metrics: &[MetricGateV1],
    snapshot_ids: &[StableId],
    future_window_ids: &[StableId],
    estimate_digest: Digest32,
    support_digest: Digest32,
    confidence_digest: Digest32,
) -> Digest32 {
    let mut bytes = match plan.comparison_mode() {
        ProductComparisonModeV1::SharedBehavior => {
            b"hepta.intelligence-eval.product-execution.v1".to_vec()
        }
        ProductComparisonModeV1::PairedOnPolicy(_) => {
            b"hepta.intelligence-eval.paired-on-policy-product-execution.v1".to_vec()
        }
    };
    for digest in [
        holdout.record_digest,
        holdout.use_receipt.use_digest,
        plan.frozen_plan.plan_digest,
        candidate.evidence_digest,
        baseline.evidence_digest,
        estimate_digest,
        support_digest,
        confidence_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for metric in metrics {
        push_id(&mut bytes, &metric.metric_id);
        bytes.extend_from_slice(metric.support_digest.as_array());
    }
    push_ids(&mut bytes, snapshot_ids);
    push_ids(&mut bytes, future_window_ids);
    Digest32::of_bytes(&bytes)
}

fn product_evaluation_seal(
    receipt: &ProductTemporalEvaluationReceiptV1,
) -> Result<Digest32, ProductEvaluationError> {
    paired::commitments::require_receipt_mode(&receipt.product_plan, receipt.paired_input_digest)?;
    let mut bytes = match receipt.product_plan.comparison_mode() {
        ProductComparisonModeV1::SharedBehavior => {
            b"hepta.intelligence-eval.product-evaluation-receipt.v1".to_vec()
        }
        ProductComparisonModeV1::PairedOnPolicy(_) => {
            let mut bytes =
                b"hepta.intelligence-eval.paired-on-policy-product-evaluation-receipt.v1".to_vec();
            bytes.extend_from_slice(
                receipt
                    .paired_input_digest
                    .ok_or(ProductEvaluationError::Integrity("paired input"))?
                    .as_array(),
            );
            bytes
        }
    };
    for digest in [
        receipt.holdout.record_digest,
        receipt.product_plan.frozen_plan.plan_digest,
        receipt.candidate.evidence_digest,
        receipt.baseline.evidence_digest,
        receipt.estimate_receipt_digest,
        receipt.support_audit_digest,
        receipt.confidence_receipt_digest,
        receipt.execution_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for metric in &receipt.metrics {
        push_metric(&mut bytes, metric);
    }
    push_ids(&mut bytes, &receipt.snapshot_ids);
    push_ids(&mut bytes, &receipt.future_window_ids);
    bytes.push(u8::from(receipt.authority.grants_any()));
    Ok(Digest32::of_bytes(&bytes))
}

fn product_plan_seal(
    plan: &ProductFrozenEvaluationPlanV1,
) -> Result<Digest32, ProductEvaluationError> {
    Ok(Digest32::of_bytes(&product_plan_commitment_bytes(plan)?))
}

fn product_plan_commitment_bytes(
    plan: &ProductFrozenEvaluationPlanV1,
) -> Result<Vec<u8>, ProductEvaluationError> {
    if let ProductComparisonModeV1::PairedOnPolicy(pairing) = plan.comparison_mode() {
        return paired::commitments::plan(plan, pairing);
    }
    let mut bytes = b"hepta.intelligence-eval.product-frozen-plan.v1".to_vec();
    for digest in [
        plan.frozen_plan.plan_digest,
        plan.frozen_plan.metric_contract_digest,
        plan.base_estimand_digest,
        plan.candidate_temporal_plan_digest,
        plan.baseline_temporal_plan_digest,
        plan.final_cohort_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for contract in &plan.metric_contracts {
        push_id(&mut bytes, &contract.metric_id);
        bytes.push(match contract.direction {
            EvaluationDirectionV1::Maximize => 0,
            EvaluationDirectionV1::Minimize => 1,
        });
        match contract.safety_floor {
            Some(value) => {
                bytes.push(1);
                bytes.extend_from_slice(&value.raw().to_be_bytes());
            }
            None => bytes.push(0),
        }
    }
    for role in &plan.metric_roles {
        push_id(&mut bytes, &role.metric_id);
        match role.role {
            MetricRoleV2::PrimarySuperiority {
                minimum_improvement,
            } => {
                bytes.push(0);
                bytes.extend_from_slice(&minimum_improvement.raw().to_be_bytes());
            }
            MetricRoleV2::NonInferiority { maximum_regression } => {
                bytes.push(1);
                bytes.extend_from_slice(&maximum_regression.raw().to_be_bytes());
            }
            MetricRoleV2::AbsoluteConstraint => bytes.push(2),
        }
    }
    for source in &plan.metric_sources {
        push_id(&mut bytes, &source.metric_id);
        bytes.push(source.source.tag());
    }
    Ok(bytes)
}

fn plan_estimand_commitment_bytes(
    plan: &ProductFrozenEvaluationPlanV1,
) -> Result<Vec<u8>, ProductEvaluationError> {
    match plan.comparison_mode() {
        ProductComparisonModeV1::SharedBehavior => product_estimand_commitment_bytes(
            plan.base_estimand_digest,
            plan.candidate_temporal_plan_digest,
            plan.baseline_temporal_plan_digest,
            &plan.metric_sources,
        ),
        ProductComparisonModeV1::PairedOnPolicy(_) => paired::commitments::estimand(plan),
    }
}

fn bound_estimand_digest(
    base: Digest32,
    candidate_plan: Digest32,
    baseline_plan: Digest32,
    sources: &[ProductMetricSourceContractV1],
) -> Result<Digest32, ProductEvaluationError> {
    Ok(Digest32::of_bytes(&product_estimand_commitment_bytes(
        base,
        candidate_plan,
        baseline_plan,
        sources,
    )?))
}

fn product_estimand_commitment_bytes(
    base: Digest32,
    candidate_plan: Digest32,
    baseline_plan: Digest32,
    sources: &[ProductMetricSourceContractV1],
) -> Result<Vec<u8>, ProductEvaluationError> {
    if base.is_zero() || candidate_plan.is_zero() || baseline_plan.is_zero() {
        return Err(ProductEvaluationError::Binding("estimand source"));
    }
    let mut bytes = b"hepta.intelligence-eval.product-estimand.v1".to_vec();
    for digest in [base, candidate_plan, baseline_plan] {
        bytes.extend_from_slice(digest.as_array());
    }
    for source in sources {
        push_id(&mut bytes, &source.metric_id);
        bytes.push(source.source.tag());
    }
    Ok(bytes)
}

fn normalize_unique_ids(values: &mut [StableId]) -> Result<(), ProductEvaluationError> {
    values.sort();
    if values.windows(2).any(|pair| pair[0] == pair[1]) {
        return Err(ProductEvaluationError::Binding(
            "duplicate evidence identity",
        ));
    }
    Ok(())
}

fn push_ids(bytes: &mut Vec<u8>, values: &[StableId]) {
    bytes.extend_from_slice(&(values.len() as u64).to_be_bytes());
    for value in values {
        push_id(bytes, value);
    }
}

fn push_metric(bytes: &mut Vec<u8>, metric: &MetricGateV1) {
    push_id(bytes, &metric.metric_id);
    bytes.push(match metric.direction {
        EvaluationDirectionV1::Maximize => 0,
        EvaluationDirectionV1::Minimize => 1,
    });
    for interval in [metric.candidate, metric.baseline] {
        bytes.extend_from_slice(&interval.lower.raw().to_be_bytes());
        bytes.extend_from_slice(&interval.upper.raw().to_be_bytes());
    }
    match metric.safety_floor {
        Some(value) => {
            bytes.push(1);
            bytes.extend_from_slice(&value.raw().to_be_bytes());
        }
        None => bytes.push(0),
    }
    bytes.extend_from_slice(metric.support_digest.as_array());
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(&(value.as_str().len() as u32).to_be_bytes());
    bytes.extend_from_slice(value.as_str().as_bytes());
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ProductEvaluationError {
    Binding(&'static str),
    Integrity(&'static str),
    Frozen(EvaluationClosureError),
    Temporal(TemporalEvaluationError),
    Holdout(FencedHoldoutError),
    Provider(ProductProviderErrorV1),
    Signed(SignedEvaluationError),
    Sink(ProductEvidenceSinkErrorV1),
}

impl fmt::Display for ProductEvaluationError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for ProductEvaluationError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Binding(_) | Self::Integrity(_) => None,
            Self::Frozen(error) => Some(error),
            Self::Temporal(error) => Some(error),
            Self::Holdout(error) => Some(error),
            Self::Provider(error) => Some(error),
            Self::Signed(error) => Some(error),
            Self::Sink(error) => Some(error),
        }
    }
}

impl From<EvaluationClosureError> for ProductEvaluationError {
    fn from(value: EvaluationClosureError) -> Self {
        Self::Frozen(value)
    }
}
impl From<TemporalEvaluationError> for ProductEvaluationError {
    fn from(value: TemporalEvaluationError) -> Self {
        Self::Temporal(value)
    }
}
impl From<FencedHoldoutError> for ProductEvaluationError {
    fn from(value: FencedHoldoutError) -> Self {
        Self::Holdout(value)
    }
}
impl From<ProductProviderErrorV1> for ProductEvaluationError {
    fn from(value: ProductProviderErrorV1) -> Self {
        Self::Provider(value)
    }
}
impl From<SignedEvaluationError> for ProductEvaluationError {
    fn from(value: SignedEvaluationError) -> Self {
        Self::Signed(value)
    }
}
impl From<ProductEvidenceSinkErrorV1> for ProductEvaluationError {
    fn from(value: ProductEvidenceSinkErrorV1) -> Self {
        Self::Sink(value)
    }
}

#[cfg(test)]
#[path = "product_runner_tests.rs"]
mod tests;

#[path = "product_execution.rs"]
pub(crate) mod execution;
#[path = "product_execution_codec.rs"]
mod execution_codec;

#[path = "product_holdout_release.rs"]
mod holdout_release;
pub use holdout_release::OriginalFinalHoldoutConsumptionV1;
#[path = "product_material_commitments.rs"]
mod material_commitments;
pub use material_commitments::OriginalProductQualificationCommitmentsV1;

#[path = "product_paired.rs"]
mod paired;
pub use paired::OnPolicyArmBindingV1;
pub use paired::OnPolicyArmProvenanceV1;
pub use paired::OnPolicyEvaluationArmInputsV1;
pub use paired::OnPolicyPairContractV1;
pub use paired::OnPolicyPairingContractV1;
pub use paired::OnPolicyTemporalComparisonInputsV1;
pub use paired::ProductComparisonModeV1;
pub use paired::freeze_paired_on_policy_product_evaluation_plan_v1;

#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
impl ProductEvaluationRunnerV1<crate::LockedFileFinalHoldoutCasStoreV1> {
    /// Borrow the same private owner to issue its managed observation reader.
    pub(crate) fn protected_observer_provider(
        &self,
        original_cas_path: &std::path::Path,
        original_witness_path: &std::path::Path,
        original_cut_path: &std::path::Path,
        registration: &crate::AuthenticatedPairedRegistrationV1,
    ) -> Result<
        crate::protected_paired_provider::ProtectedPairedObservationProviderV1,
        crate::ProductProviderErrorV1,
    > {
        self.holdout.protected_observer_provider(
            original_cas_path,
            original_witness_path,
            original_cut_path,
            registration,
        )
    }
}
