use super::*;

/// Signed host observation of one exact product evaluation and its resources.
///
/// The observer attests the measured resource receipt together with every
/// metric, metric role and observed window used by the sealed product runner.
/// Metric support digests retain their own estimator domains. They are not
/// replaced by, or required to equal, the resource receipt digest.
///
/// This V2 payload has a distinct signature domain: a signature over the older
/// standalone resource payload cannot be reused. Authentication establishes
/// the trusted observer's attestation; actual measurement, source ownership and
/// current host authorization remain the observer and durable owner's duties.
pub fn cell_split_resource_observation_signing_payload_v2(
    temporal: &ProductTemporalEvaluationReceiptV1,
    resources: &CellSplitResourceReceiptV1,
    bundle: &IndependentEvaluationBundleV1,
    roles: &[MetricRoleContractV2],
    timing: &LongitudinalTimeEvidenceV1,
    minimum_future_window_micros: u64,
) -> Result<Vec<u8>, CellSplitEvaluationErrorV1> {
    verify_product_bundle_binding(temporal, bundle, roles)?;
    let timing_payload =
        crate::future_window_signing_payload_v1(bundle, timing, minimum_future_window_micros)
            .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    if resources.split_id != bundle.candidate_id
        || resources.observed_window_digest != Digest32::of_bytes(&timing_payload)
    {
        return Err(CellSplitEvaluationErrorV1::Binding(
            "resource observation window",
        ));
    }
    let evaluation_payload = crate::longitudinal_evaluation_signing_payload_v3(
        bundle,
        roles,
        timing,
        minimum_future_window_micros,
    )
    .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    let resource_payload = resources.signing_payload();
    let mut bytes = b"hepta.learning.cell-split.resource-evaluation-observation.v2\0".to_vec();
    bytes.extend_from_slice(temporal.execution_digest.as_array());
    bytes.extend_from_slice(&(resource_payload.len() as u64).to_be_bytes());
    bytes.extend_from_slice(&resource_payload);
    bytes.extend_from_slice(&(evaluation_payload.len() as u64).to_be_bytes());
    bytes.extend_from_slice(&evaluation_payload);
    Ok(bytes)
}

fn verify_product_bundle_binding(
    temporal: &ProductTemporalEvaluationReceiptV1,
    bundle: &IndependentEvaluationBundleV1,
    roles: &[MetricRoleContractV2],
) -> Result<(), CellSplitEvaluationErrorV1> {
    temporal
        .validate_integrity()
        .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    let frozen = &temporal.product_plan.frozen_plan;
    if temporal.authority.grants_any()
        || bundle.evaluation_id != frozen.plan_id
        || bundle.candidate_id != frozen.candidate_id
        || bundle.baseline_id != frozen.baseline_id
        || bundle.claim_scope != frozen.claim_scope
        || bundle.frozen_plan != *frozen
        || bundle.holdout_use != temporal.holdout.use_receipt
        || bundle.objective_digest != frozen.objective_digest
        || bundle.dataset_digest != frozen.dataset_digest
        || bundle.estimand_digest != frozen.estimand_digest
        || bundle.estimate_receipt_digest != temporal.estimate_receipt_digest
        || bundle.support_audit_digest != temporal.support_audit_digest
        || bundle.confidence_receipt_digest != temporal.confidence_receipt_digest
        || bundle.snapshot_ids != temporal.snapshot_ids
        || bundle.future_window_ids != temporal.future_window_ids
        || bundle.family_alpha_ppm != frozen.family_alpha_ppm
        || bundle.simultaneous_comparisons != frozen.simultaneous_comparisons
        || bundle.metrics != temporal.metrics
        || roles != temporal.product_plan.metric_roles.as_slice()
    {
        return Err(CellSplitEvaluationErrorV1::Binding("sealed product bundle"));
    }
    Ok(())
}

/// Reuse the production estimator/holdout receipt and reverify all signatures
/// under the current host trust snapshot. No local sample counter can bypass
/// this entrypoint or manufacture an independent future-window observation.
pub fn evaluate_cell_split_long_horizon_v1(
    request: CellSplitEvaluationRequestV1<'_>,
    verifier: &LearningEvidenceVerifierV1,
    now_unix_micros: u64,
) -> Result<CellSplitLongHorizonEvaluationReceiptV1, CellSplitEvaluationErrorV1> {
    let split = request.split;
    split
        .validate_plan()
        .map_err(|_| CellSplitEvaluationErrorV1::Binding("split plan"))?;
    if request.resources.origin != CellSplitResourceEvidenceOriginV1::TargetHostMeasurement {
        return Err(CellSplitEvaluationErrorV1::Binding(
            "target-host resource origin",
        ));
    }
    request
        .temporal
        .validate_integrity()
        .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    request
        .qualification
        .validate_integrity()
        .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    let subject_digest = split
        .evaluation_subject_digest()
        .map_err(|_| CellSplitEvaluationErrorV1::Binding("split subject"))?;
    let estimand = cell_split_bound_estimand_digest_v1(split, request.profile)?;
    if request.temporal.product_plan.base_estimand_digest != estimand
        || request.temporal.execution_digest != request.qualification.temporal_execution_digest
        || request.bundle.claim_scope != EvaluationClaimScopeV1::SystemLongitudinal
        || request.qualification.claim_scope != EvaluationClaimScopeV1::SystemLongitudinal
        || request.bundle.candidate_id != split.split_id
        || request.bundle.evaluation_id != split.evaluation.evaluation_id
        || request.bundle.baseline_id != split.evaluation.no_change_baseline_id
        || request.bundle.generator.principal_id != split.proposer_id
        || request.bundle.evaluator.principal_id != split.evaluator_id
        || request.qualification.candidate_id != split.split_id
        || request.qualification.generator.principal_id != split.proposer_id
        || request.qualification.evaluator.principal_id != split.evaluator_id
        || request.qualification.objective_digest != request.bundle.objective_digest
        || request.qualification.dataset_digest != request.bundle.dataset_digest
        || request.qualification.generator != request.bundle.generator
        || request.qualification.evaluator != request.bundle.evaluator
        || request.qualification.snapshot_ids != request.temporal.snapshot_ids
        || request.bundle.metrics != request.temporal.metrics
        || request.bundle.frozen_plan != request.temporal.product_plan.frozen_plan
    {
        return Err(CellSplitEvaluationErrorV1::Binding("product evaluation"));
    }
    let metric = |id: &StableId| {
        request
            .bundle
            .metrics
            .iter()
            .find(|row| &row.metric_id == id)
            .ok_or(CellSplitEvaluationErrorV1::Binding("required metric"))
    };
    for (id, direction) in request.profile.metrics() {
        let row = metric(id)?;
        if row.direction != direction || row.support_digest.is_zero() {
            return Err(CellSplitEvaluationErrorV1::Binding(
                "metric direction or support",
            ));
        }
        if !request.roles.iter().any(|role| &role.metric_id == id) {
            return Err(CellSplitEvaluationErrorV1::Binding("metric role coverage"));
        }
    }
    if !request.roles.iter().any(|row| {
        row.metric_id == request.profile.utility
            && matches!(row.role, MetricRoleV2::PrimarySuperiority { .. })
    }) {
        return Err(CellSplitEvaluationErrorV1::Binding("utility superiority"));
    }
    let retention_support_digest = metric(&request.profile.retention)?.support_digest;
    let retention_digest = *request
        .bundle
        .retention_receipt_digests
        .first()
        .ok_or(CellSplitEvaluationErrorV1::Binding("retention receipt"))?;
    if retention_digest.is_zero() {
        return Err(CellSplitEvaluationErrorV1::Binding("retention receipt"));
    }
    let negative_transfer_digest = metric(&request.profile.negative_transfer)?.support_digest;
    request
        .resources
        .validate_for(split, request.timing)
        .map_err(CellSplitEvaluationErrorV1::Binding)?;
    let resource_payload = cell_split_resource_observation_signing_payload_v2(
        request.temporal,
        request.resources,
        &request.bundle,
        &request.roles,
        request.timing,
        request.profile.minimum_future_window_micros,
    )?;
    let cost_digest = Digest32::of_bytes(&resource_payload);
    let resource_observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            request.resource_evidence,
            &resource_payload,
            now_unix_micros,
        )
        .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    let generator = verifier
        .verify(
            LearningEvidenceRoleV1::Generator,
            &request.evidence.generator_plan,
            request.bundle.frozen_plan.plan_digest.as_array(),
            now_unix_micros,
        )
        .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    verify_verified_role_separation(&resource_observer, &generator, now_unix_micros)
        .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    let evaluation_payload = crate::longitudinal_evaluation_signing_payload_v3(
        &request.bundle,
        &request.roles,
        request.timing,
        request.profile.minimum_future_window_micros,
    )
    .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    let evaluator = verifier
        .verify(
            LearningEvidenceRoleV1::Evaluator,
            &request.evidence.evaluator_bundle,
            &evaluation_payload,
            now_unix_micros,
        )
        .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    verify_verified_role_separation(&resource_observer, &evaluator, now_unix_micros)
        .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    let timing_payload = crate::future_window_signing_payload_v1(
        &request.bundle,
        request.timing,
        request.profile.minimum_future_window_micros,
    )
    .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    let timing_observer = verifier
        .verify(
            LearningEvidenceRoleV1::Observer,
            &request.timing.observer,
            &timing_payload,
            now_unix_micros,
        )
        .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    verify_verified_role_separation(&resource_observer, &timing_observer, now_unix_micros)
        .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    let decision = decide_with_signed_longitudinal_evidence_v3(
        request.bundle.clone(),
        request.roles,
        request.evidence,
        request.timing,
        request.profile.minimum_future_window_micros,
        verifier,
        now_unix_micros,
    )
    .map_err(|error| CellSplitEvaluationErrorV1::Evidence(error.to_string()))?;
    if decision != request.qualification.decision {
        return Err(CellSplitEvaluationErrorV1::Binding(
            "qualification decision",
        ));
    }
    let mut receipt_bytes = b"hepta.learning.cell-split.evaluation-receipt.v1".to_vec();
    for digest in [
        subject_digest,
        estimand,
        decision.decision.evidence_digest,
        decision.authentication_digest,
        request.qualification.publication_digest,
        retention_digest,
        retention_support_digest,
        negative_transfer_digest,
        cost_digest,
    ] {
        receipt_bytes.extend_from_slice(digest.as_array());
    }
    receipt_bytes.extend_from_slice(&request.resource_evidence.signature);
    let binding = CellSplitEvaluationBindingV1 {
        no_change_baseline_id: request.bundle.baseline_id.clone(),
        evaluation_id: request.bundle.evaluation_id.clone(),
        evaluator_id: split.evaluator_id.clone(),
        evaluation_receipt_digest: Digest32::of_bytes(&receipt_bytes),
        retention_receipt_digest: retention_digest,
        negative_transfer_receipt_digest: negative_transfer_digest,
        cost_receipt_digest: cost_digest,
    };
    Ok(CellSplitLongHorizonEvaluationReceiptV1 {
        split_id: split.split_id.clone(),
        subject_digest,
        binding,
        decision,
        publication_digest: request.qualification.publication_digest,
        resource_authentication_digest: Digest32::of_bytes(
            &request.resource_evidence.signing_bytes(),
        ),
        metrics: request.bundle.metrics.clone(),
    })
}
