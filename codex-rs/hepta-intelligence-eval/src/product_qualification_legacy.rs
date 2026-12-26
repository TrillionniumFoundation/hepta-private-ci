//! Exact HPQPUB01-era execution readback. These types deliberately cannot be
//! passed to current evaluation, cohort, paired-comparison or consumption APIs.
//! The old complete plan fields and original signed bytes remain mandatory.
//! No provider, attestor, claim, completion or legacy publication is exposed.

use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::super::comparison_digests;
use super::super::execution::signing_payload;
use super::super::push_id;
use super::super::push_ids;
use super::super::push_metric;
use super::super::push_principal;
use super::super::select_interval;
use super::Reader;
use super::decode_envelope;
use super::decode_temporal;
use super::encode_temporal;
use super::invalid;
use super::put_id;
use crate::ClusterOpeEstimate;
use crate::CrossFoldPlanReceiptV1;
use crate::EvaluationClaimScopeV1;
use crate::EvaluationDirectionV1;
use crate::EvaluationIntervalV1;
use crate::FinalHoldoutCasAnchorV1;
use crate::FinalHoldoutJournalReceiptV1;
use crate::HoldoutUseDispositionV1;
use crate::IndependentEvaluationBundleV1;
use crate::LockedFileFinalHoldoutCasStoreV1;
use crate::LockedFileProductEvaluationExecutionStoreV1;
use crate::MAX_PRODUCT_EVALUATION_EXECUTION_BYTES_V1 as LIMIT;
use crate::MetricContractV1;
use crate::MetricGateV1;
use crate::MetricRoleContractV2;
use crate::MetricRoleV2;
use crate::ProductEvaluationError;
use crate::ProductEvaluationExecutionErrorV1;
use crate::ProductEvaluationExecutionKeyV1;
use crate::ProductEvaluationExecutionStateV1;
use crate::ProductEvaluationExecutionStoreErrorV1;
use crate::ProductEvaluationExecutionStoreV1;
use crate::ProductEvaluationRunnerV1;
use crate::ProductMetricSourceContractV1;
use crate::ProductQualificationContextV1;
use crate::SignedEvaluationDecisionV1;
use crate::SignedEvaluationError;
use crate::SignedEvaluationEvidenceV1;
use crate::TemporalEvaluationError;
use crate::TemporalEvaluationPlan;
use crate::TemporalEvaluationReceipt;

#[path = "product_qualification_legacy_material.rs"]
mod publication_material;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LegacyProductEvaluationPlanV1 {
    pub frozen_plan: CrossFoldPlanReceiptV1,
    pub metric_roles: Vec<MetricRoleContractV2>,
    pub metric_contracts: Vec<MetricContractV1>,
    pub metric_sources: Vec<ProductMetricSourceContractV1>,
    pub base_estimand_digest: Digest32,
    pub candidate_temporal_plan_digest: Digest32,
    pub baseline_temporal_plan_digest: Digest32,
    receipt_seal: Digest32,
}

impl LegacyProductEvaluationPlanV1 {
    /// Restore the exact old field contract for readback only. This is a binding
    /// calculation, not authentication and not a current evaluation plan.
    /// Authentication still requires the original completed execution signature.
    pub fn for_readback(
        frozen_plan: CrossFoldPlanReceiptV1,
        metric_roles: Vec<MetricRoleContractV2>,
        metric_contracts: Vec<MetricContractV1>,
        metric_sources: Vec<ProductMetricSourceContractV1>,
        base_estimand_digest: Digest32,
        candidate_temporal_plan_digest: Digest32,
        baseline_temporal_plan_digest: Digest32,
    ) -> Result<Self, ProductEvaluationError> {
        let mut plan = Self {
            frozen_plan,
            metric_roles,
            metric_contracts,
            metric_sources,
            base_estimand_digest,
            candidate_temporal_plan_digest,
            baseline_temporal_plan_digest,
            receipt_seal: Digest32::ZERO,
        };
        plan.receipt_seal = product_plan_seal(&plan)?;
        plan.validate_integrity()?;
        Ok(plan)
    }

    fn validate_integrity(&self) -> Result<(), ProductEvaluationError> {
        if self.receipt_seal != product_plan_seal(self)? {
            return Err(ProductEvaluationError::Integrity("product plan"));
        }
        let expected = bound_estimand_digest(
            self.base_estimand_digest,
            self.candidate_temporal_plan_digest,
            self.baseline_temporal_plan_digest,
            &self.metric_sources,
        )?;
        if self.frozen_plan.estimand_digest != expected {
            return Err(ProductEvaluationError::Binding("bound estimand"));
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct LegacyTemporalEvaluationReceiptV1 {
    pub holdout: FinalHoldoutJournalReceiptV1,
    pub product_plan: LegacyProductEvaluationPlanV1,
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
}

impl LegacyTemporalEvaluationReceiptV1 {
    fn validate_integrity(&self) -> Result<(), ProductEvaluationError> {
        self.product_plan.validate_integrity()?;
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
        let (estimate, support, confidence) =
            comparison_digests(&self.candidate, &self.baseline, &self.metrics);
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

pub struct LegacyProductEvaluationExecutionRequestV1<'a> {
    pub plan: &'a LegacyProductEvaluationPlanV1,
    pub candidate_plan: &'a TemporalEvaluationPlan,
    pub baseline_plan: &'a TemporalEvaluationPlan,
    pub evaluator: &'a AuthenticatedPrincipalV1,
    pub verifier: &'a LearningEvidenceVerifierV1,
}

/// Authenticated old bytes and old fields. There is no conversion to the
/// current sealed temporal receipt, and no cohort/comparison authorization.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LegacyProductEvaluationExecutionMaterialV1 {
    key: ProductEvaluationExecutionKeyV1,
    envelope: Vec<u8>,
    execution: LegacyTemporalEvaluationReceiptV1,
    anchor: FinalHoldoutCasAnchorV1,
}

impl LegacyProductEvaluationExecutionMaterialV1 {
    #[must_use]
    pub fn key(&self) -> &ProductEvaluationExecutionKeyV1 {
        &self.key
    }

    #[must_use]
    pub fn envelope(&self) -> &[u8] {
        &self.envelope
    }

    #[must_use]
    pub fn execution_digest(&self) -> Digest32 {
        self.execution.execution_digest
    }

    /// Unauthenticated bundle data still needs the original two signatures.
    /// It does not supply a current ProductTemporalEvaluationReceiptV1.
    pub fn qualification_bundle(
        &self,
        context: &ProductQualificationContextV1,
    ) -> Result<IndependentEvaluationBundleV1, ProductEvaluationError> {
        qualification_bundle(&self.execution, context)
    }
}

/// Derive only an old readback key. Current execution accepts a different plan
/// type and therefore cannot dispatch or complete work with this binding.
pub fn legacy_product_evaluation_execution_key_v1(
    plan: &LegacyProductEvaluationPlanV1,
    namespace: Digest32,
    evaluator: &AuthenticatedPrincipalV1,
) -> Result<ProductEvaluationExecutionKeyV1, ProductEvaluationError> {
    plan.validate_integrity()?;
    if namespace.is_zero() {
        return Err(ProductEvaluationError::Binding(
            "original execution namespace",
        ));
    }
    evaluator
        .validate(evaluator.authenticated_at)
        .map_err(|_| ProductEvaluationError::Binding("original execution evaluator"))?;
    let mut binding = b"hepta.intelligence-eval.execution-key.v1".to_vec();
    binding.extend_from_slice(namespace.as_array());
    binding.extend_from_slice(plan.receipt_seal.as_array());
    push_principal(&mut binding, evaluator);
    Ok(ProductEvaluationExecutionKeyV1 {
        plan_id: plan.frozen_plan.plan_id.clone(),
        binding_digest: Digest32::of_bytes(&binding),
    })
}

impl ProductEvaluationRunnerV1<LockedFileFinalHoldoutCasStoreV1> {
    /// Read only the original completed legacy execution through the same
    /// physical owners. Missing, Pending, stale, expired and corrupt stay errors.
    pub fn readback_legacy_temporal_comparison_material(
        &mut self,
        request: &LegacyProductEvaluationExecutionRequestV1<'_>,
        executions: &mut LockedFileProductEvaluationExecutionStoreV1,
    ) -> Result<LegacyProductEvaluationExecutionMaterialV1, ProductEvaluationExecutionErrorV1> {
        request.plan.validate_integrity()?;
        for (actual, expected) in [
            (
                request.candidate_plan,
                request.plan.candidate_temporal_plan_digest,
            ),
            (
                request.baseline_plan,
                request.plan.baseline_temporal_plan_digest,
            ),
        ] {
            if actual.plan_digest != expected
                || actual.plan_digest
                    != actual
                        .canonical_digest()
                        .map_err(ProductEvaluationError::from)?
                || actual.objective_digest != request.plan.frozen_plan.objective_digest
            {
                return Err(ProductEvaluationError::Binding("temporal execution plan").into());
            }
        }
        let (namespace, before) = self
            .holdout
            .read_consumption_for_execution(&request.plan.frozen_plan)
            .map_err(ProductEvaluationError::from)?;
        let consumed = before.ok_or(ProductEvaluationExecutionErrorV1::MissingExecution)?;
        let key =
            legacy_product_evaluation_execution_key_v1(request.plan, namespace, request.evaluator)?;
        let envelope = match executions.readback(&key)? {
            ProductEvaluationExecutionStateV1::Pending => {
                return Err(ProductEvaluationExecutionErrorV1::Pending);
            }
            ProductEvaluationExecutionStateV1::Completed(bytes) => bytes,
        };
        let (signed, body) = decode_envelope(&envelope)?;
        authenticate_legacy(
            request,
            &signed,
            &signing_payload(&key, body),
            legacy_time()?,
        )?;
        // Only authenticated original bytes can construct the private estimates.
        let mut execution = decode_execution(body, request.plan, &consumed)?;
        if execution.candidate.plan_digest != request.candidate_plan.plan_digest
            || execution.candidate.evaluation_id != request.candidate_plan.evaluation_id
            || execution.baseline.plan_digest != request.baseline_plan.plan_digest
            || execution.baseline.evaluation_id != request.baseline_plan.evaluation_id
        {
            return Err(ProductEvaluationError::Binding("restored temporal plans").into());
        }
        match executions.readback(&key)? {
            ProductEvaluationExecutionStateV1::Completed(bytes) if bytes == envelope => {}
            ProductEvaluationExecutionStateV1::Pending => {
                return Err(ProductEvaluationExecutionErrorV1::Pending);
            }
            ProductEvaluationExecutionStateV1::Completed(_) => {
                return Err(ProductEvaluationExecutionStoreErrorV1::Corrupt.into());
            }
        }
        let (_, after) = self
            .holdout
            .read_consumption_for_execution(&request.plan.frozen_plan)
            .map_err(ProductEvaluationError::from)?;
        if after.as_ref() != Some(&consumed) {
            return Err(ProductEvaluationError::Binding("current holdout consumption").into());
        }
        // No physical I/O follows the unchanged original signature's last check.
        authenticate_legacy(
            request,
            &signed,
            &signing_payload(&key, body),
            legacy_time()?,
        )?;
        execution.execution_evaluator = Some(request.evaluator.clone());
        Ok(LegacyProductEvaluationExecutionMaterialV1 {
            key,
            envelope,
            execution,
            anchor: self.holdout.anchor(),
        })
    }

    /// Pure current-time revalidation of the original legacy execution and the
    /// complete original Qualification signatures. It does not publish or grant.
    pub fn original_legacy_qualification_decision(
        &self,
        material: &LegacyProductEvaluationExecutionMaterialV1,
        context: &ProductQualificationContextV1,
        evidence: &SignedEvaluationEvidenceV1,
        verifier: &LearningEvidenceVerifierV1,
        now: u64,
    ) -> Result<SignedEvaluationDecisionV1, ProductEvaluationError> {
        if self.holdout.is_poisoned()
            || material.anchor != self.holdout.anchor()
            || material.execution.product_plan.frozen_plan.claim_scope
                != EvaluationClaimScopeV1::Qualification
        {
            return Err(ProductEvaluationError::Binding(
                "original qualification source",
            ));
        }
        let (signed, body) = decode_envelope(&material.envelope)?;
        let verified = verifier
            .verify(
                LearningEvidenceRoleV1::Evaluator,
                &signed,
                &signing_payload(&material.key, body),
                now,
            )
            .map_err(SignedEvaluationError::from)?;
        if verified.principal() != &context.evaluator
            || verified.objective_digest()
                != material.execution.product_plan.frozen_plan.objective_digest
        {
            return Err(ProductEvaluationError::Binding(
                "original qualification evaluator",
            ));
        }
        Ok(crate::decide_with_signed_evidence_v2(
            qualification_bundle(&material.execution, context)?,
            material.execution.product_plan.metric_roles.clone(),
            evidence,
            verifier,
            now,
        )?)
    }
}

fn authenticate_legacy(
    request: &LegacyProductEvaluationExecutionRequestV1<'_>,
    signed: &codex_hepta_learning_ledger::SignedLearningEvidenceV1,
    payload: &[u8],
    now: u64,
) -> Result<(), ProductEvaluationError> {
    let verified = request
        .verifier
        .verify(LearningEvidenceRoleV1::Evaluator, signed, payload, now)
        .map_err(SignedEvaluationError::from)?;
    if verified.principal() != request.evaluator
        || verified.objective_digest() != request.plan.frozen_plan.objective_digest
    {
        return Err(ProductEvaluationError::Binding(
            "original execution evaluator",
        ));
    }
    Ok(())
}

fn qualification_bundle(
    temporal: &LegacyTemporalEvaluationReceiptV1,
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

fn product_plan_seal(
    plan: &LegacyProductEvaluationPlanV1,
) -> Result<Digest32, ProductEvaluationError> {
    let mut bytes = b"hepta.intelligence-eval.product-frozen-plan.v1".to_vec();
    for digest in [
        plan.frozen_plan.plan_digest,
        plan.frozen_plan.metric_contract_digest,
        plan.base_estimand_digest,
        plan.candidate_temporal_plan_digest,
        plan.baseline_temporal_plan_digest,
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
    Ok(Digest32::of_bytes(&bytes))
}

fn bound_estimand_digest(
    base: Digest32,
    candidate_plan: Digest32,
    baseline_plan: Digest32,
    sources: &[ProductMetricSourceContractV1],
) -> Result<Digest32, ProductEvaluationError> {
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
    Ok(Digest32::of_bytes(&bytes))
}

fn derive_metric_gates(
    plan: &LegacyProductEvaluationPlanV1,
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
        let candidate_interval = select_interval(candidate, source.source)?;
        let baseline_interval = select_interval(baseline, source.source)?;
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

#[allow(clippy::too_many_arguments)]
fn execution_digest(
    holdout: &FinalHoldoutJournalReceiptV1,
    plan: &LegacyProductEvaluationPlanV1,
    candidate: &TemporalEvaluationReceipt,
    baseline: &TemporalEvaluationReceipt,
    metrics: &[MetricGateV1],
    snapshot_ids: &[StableId],
    future_window_ids: &[StableId],
    estimate_digest: Digest32,
    support_digest: Digest32,
    confidence_digest: Digest32,
) -> Digest32 {
    let mut bytes = b"hepta.intelligence-eval.product-execution.v1".to_vec();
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
    receipt: &LegacyTemporalEvaluationReceiptV1,
) -> Result<Digest32, ProductEvaluationError> {
    let mut bytes = b"hepta.intelligence-eval.product-evaluation-receipt.v1".to_vec();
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

fn decode_execution(
    bytes: &[u8],
    plan: &LegacyProductEvaluationPlanV1,
    holdout: &FinalHoldoutJournalReceiptV1,
) -> Result<LegacyTemporalEvaluationReceiptV1, ProductEvaluationError> {
    let mut reader = Reader::new(bytes)?;
    if reader.take(/*count*/ 8)? != b"HPEXR001"
        || reader.digest()? != plan.receipt_seal
        || reader.u64()? != holdout.sequence
        || reader.digest()? != holdout.record_digest
        || reader.digest()? != holdout.head_digest
        || reader.digest()? != holdout.use_receipt.use_digest
        || holdout.disposition != HoldoutUseDispositionV1::Recorded
        || holdout.authority.grants_any()
        || holdout.use_receipt.authority.grants_any()
    {
        return Err(invalid());
    }
    let candidate = decode_temporal(&mut reader)?;
    let baseline = decode_temporal(&mut reader)?;
    let metrics = derive_metric_gates(plan, &candidate.estimate, &baseline.estimate)?;
    let receipt = LegacyTemporalEvaluationReceiptV1 {
        holdout: holdout.clone(),
        product_plan: plan.clone(),
        candidate,
        baseline,
        metrics,
        snapshot_ids: reader.ids()?,
        future_window_ids: reader.ids()?,
        estimate_receipt_digest: reader.digest()?,
        support_audit_digest: reader.digest()?,
        confidence_receipt_digest: reader.digest()?,
        execution_digest: reader.digest()?,
        receipt_seal: reader.digest()?,
        authority: AuthorityPosture::DENY_ALL,
        execution_evaluator: None,
    };
    reader.finish()?;
    receipt.validate_integrity()?;
    // Require the unique encoding too; unsupported future encodings are refused.
    if encode_execution(&receipt)? != bytes {
        return Err(invalid());
    }
    Ok(receipt)
}

fn encode_execution(
    receipt: &LegacyTemporalEvaluationReceiptV1,
) -> Result<Vec<u8>, ProductEvaluationError> {
    receipt.validate_integrity()?;
    if receipt.authority.grants_any()
        || receipt.holdout.authority.grants_any()
        || receipt.holdout.use_receipt.authority.grants_any()
        || receipt.holdout.disposition != HoldoutUseDispositionV1::Recorded
    {
        return Err(invalid());
    }
    let mut bytes = b"HPEXR001".to_vec();
    bytes.extend_from_slice(receipt.product_plan.receipt_seal.as_array());
    bytes.extend_from_slice(&receipt.holdout.sequence.to_be_bytes());
    for digest in [
        receipt.holdout.record_digest,
        receipt.holdout.head_digest,
        receipt.holdout.use_receipt.use_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for temporal in [&receipt.candidate, &receipt.baseline] {
        encode_temporal(&mut bytes, temporal)?;
    }
    for ids in [&receipt.snapshot_ids, &receipt.future_window_ids] {
        if ids.len() > LIMIT / 3 {
            return Err(invalid());
        }
        bytes.extend_from_slice(&(ids.len() as u32).to_be_bytes());
        for id in ids {
            put_id(&mut bytes, id);
            if bytes.len() > LIMIT {
                return Err(invalid());
            }
        }
    }
    for digest in [
        receipt.estimate_receipt_digest,
        receipt.support_audit_digest,
        receipt.confidence_receipt_digest,
        receipt.execution_digest,
        receipt.receipt_seal,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    if bytes.len() > LIMIT {
        return Err(invalid());
    }
    Ok(bytes)
}

fn legacy_time() -> Result<u64, ProductEvaluationError> {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|time| time.as_secs())
        .map_err(|_| ProductEvaluationError::Binding("current legacy qualification clock"))
}

#[path = "product_qualification_retained_history.rs"]
mod retained_history;
pub use retained_history::HistoricalProductEvaluationRequestV1;
pub use retained_history::HistoricalProductNumericProfileV1;
pub use retained_history::HistoricalProductTemporalReceiptV1;
pub use retained_history::HistoricalProductQualificationReceiptV1;
pub use retained_history::HistoricalProductEvaluationInputsV1;
pub use retained_history::HistoricalProductEvaluationV2;
pub use retained_history::HistoricalProductTemporalEvaluationV2;
pub use retained_history::HistoricalProductQualificationSourceV1;
pub use retained_history::HistoricalProductQualificationV1;
pub use retained_history::HistoricalRetainedProductQualificationV1;

#[cfg(test)]
pub(crate) use retained_history::test_support as historical_test_support;
