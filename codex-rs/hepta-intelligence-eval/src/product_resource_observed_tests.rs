use super::*;
use pretty_assertions::assert_eq;

#[test]
fn original_bundle_observation_profile_requires_its_own_attestation_and_reaches_canary() {
    let mut fixture = ResourceFixture::new();
    let temporal = fixture.produce().expect("real product resource producer");
    let (qualification, bundle, evidence) = fixture.qualify(&temporal);
    let original_resource_evidence = fixture.resource_evidence.clone();
    // The producer seals canonical metric order. The pre-freeze fixture order
    // remains a concrete mismatch at this exact observation boundary.
    assert!(matches!(
        crate::cell_split_resource_observation_signing_payload_v2(
            &temporal,
            &fixture.resources,
            &bundle,
            &fixture.original.roles,
            &fixture.timing,
            fixture.profile.minimum_future_window_micros,
        ),
        Err(crate::CellSplitEvaluationErrorV1::Binding(
            "sealed product bundle"
        ))
    ));
    let payload = crate::cell_split_resource_observation_signing_payload_v2(
        &temporal,
        &fixture.resources,
        &bundle,
        &temporal.product_plan.metric_roles,
        &fixture.timing,
        fixture.profile.minimum_future_window_micros,
    )
    .expect("exact product bundle observation payload");
    let observed_resource_evidence = fixture.sign(
        /*index*/ 3,
        LearningEvidenceRoleV1::Observer,
        &payload,
        /*issued_at*/ 96,
    );

    for (resource_evidence, expected_success) in [
        (&original_resource_evidence, false),
        (&observed_resource_evidence, true),
    ] {
        let result = crate::evaluate_cell_split_long_horizon_v1(
            CellSplitEvaluationRequestV1 {
                split: &fixture.split,
                profile: &fixture.profile,
                temporal: &temporal,
                qualification: &qualification,
                bundle: bundle.clone(),
                roles: temporal.product_plan.metric_roles.clone(),
                evidence: &evidence,
                timing: &fixture.timing,
                resources: &fixture.resources,
                resource_evidence,
            },
            &fixture.verifier,
            /*now_unix_micros*/ 110,
        );
        if expected_success {
            let receipt = result.expect("original V2 attestation profile");
            assert_eq!(
                receipt.disposition(),
                CellSplitEvaluationDispositionV1::EligibleForCanary
            );
            assert_eq!(
                receipt.publication_digest(),
                qualification.publication_digest
            );
            assert_eq!(
                receipt.binding().cost_receipt_digest,
                Digest32::of_bytes(&payload)
            );
            let mut bound = fixture.split.clone();
            receipt
                .bind_contract(&mut bound)
                .expect("complete split contract");
            assert_eq!(receipt.verify_contract(&bound), Ok(()));
        } else {
            assert!(matches!(
                result,
                Err(crate::CellSplitEvaluationErrorV1::Evidence(_))
            ));
        }
    }
    assert_eq!(fixture.original.provider.release_count, 1);
}
