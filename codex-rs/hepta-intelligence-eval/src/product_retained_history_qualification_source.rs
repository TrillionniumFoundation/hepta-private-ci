//! Source and immutable operation binding for local qualification publication.

use super::*;

const OPERATION_DOMAIN: &[u8] = b"hepta.intelligence-eval.qualification-operation.v1\0";
const SOURCE_DOMAIN: &[u8] = b"hepta.intelligence-eval.qualification-source.v1\0";
const CONTRACT_DOMAIN: &[u8] = b"hepta.intelligence-eval.qualification-contract.v1\0";
const PUBLICATION_DOMAIN: &[u8] = b"hepta.intelligence-eval.qualification-publication.v1\0";
const PROFILE: &[u8] = b"temporal-result-v1;qualification-capsule-v1;publication-journal-v1";

pub(super) struct SourceSnapshot {
    pub(super) namespace: Digest32,
    pub(super) digest: Digest32,
    pub(super) result: HistoricalProductTemporalEvaluationV2,
}

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    pub(super) fn historical_qualification_source<A: HoldoutAnchorAuthorityV1>(
        &mut self,
        source: &mut HistoricalProductQualificationSourceV1<'_, A>,
    ) -> Result<SourceSnapshot, ProductInputRetentionErrorV1> {
        let result = self
            .read_historical_retained_temporal_comparison_v2(
                &HistoricalProductEvaluationRequestV1 {
                    product_plan: source.product_plan,
                    candidate_plan: source.candidate_plan,
                    baseline_plan: source.baseline_plan,
                    numeric_profile: source.numeric_profile,
                },
                source.retained_evaluation,
            )?
            .ok_or(ProductInputRetentionErrorV1::Binding(
                "complete retained temporal source",
            ))?;
        let temporal = result.receipt();
        // Limits only control encoding admission; they do not change its bytes.
        // E3 already authenticated this whole result under its own exact policy.
        let bytes = result_codec::encode(
            temporal,
            ResultCodecLimitsV1 {
                max_bytes: 16 * 1024 * 1024,
                metrics: 128,
                evaluation_rows: 16_384,
                snapshot_ids: temporal.snapshot_ids.len(),
                future_window_ids: temporal.future_window_ids.len(),
            },
        )?;
        let namespace = self.holdout.immutable_binding();
        let raw_inputs = result.raw_inputs_digest();
        let digest = Digest32::of_parts(&[
            SOURCE_DOMAIN,
            namespace.as_array(),
            raw_inputs.as_array(),
            &bytes,
        ]);
        Ok(SourceSnapshot {
            namespace,
            digest,
            result,
        })
    }
}

pub(super) fn operation_key(
    namespace: Digest32,
    operation: ProductQualificationOperationV1,
) -> Result<Digest32, ProductInputRetentionErrorV1> {
    if namespace.is_zero()
        || operation.publication_namespace.is_zero()
        || operation.operation_id.is_zero()
    {
        return Err(ProductInputRetentionErrorV1::Binding(
            "qualification operation identity",
        ));
    }
    // Source, capacities, time, signatures and trust never rename this key.
    Ok(Digest32::of_parts(&[
        OPERATION_DOMAIN,
        namespace.as_array(),
        operation.publication_namespace.as_array(),
        operation.operation_id.as_array(),
    ]))
}

pub(super) fn contract_digest(
    source: Digest32,
    policy: ProductQualificationPublicationPolicyV1,
) -> Digest32 {
    Digest32::of_parts(&[
        CONTRACT_DOMAIN,
        PROFILE,
        source.as_array(),
        policy.clock_profile.as_array(),
        &(policy.max_record_bytes as u64).to_be_bytes(),
        &(policy.retention_receipt_digests as u64).to_be_bytes(),
        &(policy.snapshot_ids as u64).to_be_bytes(),
    ])
}

pub(super) fn check_binding<A>(
    source: &SourceSnapshot,
    retained: &HistoricalProductQualificationV1<A>,
) -> Result<(), ProductInputRetentionErrorV1> {
    qualification_limits(retained.policy)?;
    if operation_key(source.namespace, retained.operation)? != retained.job
        || source.digest != retained.source_digest
        || contract_digest(source.digest, retained.policy) != retained.contract
    {
        return Err(ProductInputRetentionErrorV1::Binding(
            "qualification source and contract",
        ));
    }
    Ok(())
}

pub(super) fn publication_digest(
    job: Digest32,
    contract: Digest32,
    request: &StoredQualificationRequestV1,
    decision: &SignedEvaluationDecisionV1,
    limits: QualificationCodecLimitsV1,
) -> Result<Digest32, ProductInputRetentionErrorV1> {
    let bytes = qualification_codec::encode_request(request, decision, limits)?;
    let payload = Digest32::of_bytes(&bytes);
    Ok(Digest32::of_parts(&[
        PUBLICATION_DOMAIN,
        job.as_array(),
        contract.as_array(),
        payload.as_array(),
    ]))
}

pub(super) fn stored_timing(timing: &StoredQualificationTimingV1) -> ProductTimingEvidenceV1<'_> {
    match timing {
        StoredQualificationTimingV1::Qualification => ProductTimingEvidenceV1::Qualification,
        StoredQualificationTimingV1::SystemLongitudinal {
            timing,
            minimum_window_micros,
        } => ProductTimingEvidenceV1::SystemLongitudinal {
            timing,
            minimum_window_micros: *minimum_window_micros,
        },
    }
}
