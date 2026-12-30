//! Binds resource observations to the exact authenticated future windows.
#![cfg(test)]
use super::*;
use crate::CellSplitEvaluationErrorV1;
use pretty_assertions::assert_eq;

#[test]
fn product_resource_rejects_a_resigned_window_with_original_resource_observations() {
    let mutations: [fn(&mut LongitudinalTimeEvidenceV1); 2] = [
        |timing| timing.windows[0].observed_source_cut = digest("replacement-window-source-cut"),
        |timing| timing.windows[0].starts_unix_micros += 1,
    ];
    for mutate_window in mutations {
        let mut fixture = ResourceFixture::new();
        let temporal = fixture.produce().expect("public resource producer");
        let (qualification, bundle, evidence) = fixture.qualify(&temporal);
        let accepted = fixture
            .evaluate(&temporal, &qualification, bundle, &evidence)
            .expect("original authenticated windows");
        assert_eq!(
            accepted.disposition(),
            CellSplitEvaluationDispositionV1::EligibleForCanary
        );
        let original_resource_payload = fixture.resources.signing_payload();
        let original_resource_evidence_bytes = fixture.resource_evidence.signing_bytes();
        let original_resource_signature = fixture.resource_evidence.signature;
        let original_window_digest = fixture.resources.observed_window_digest;
        let original_store = fixture.store.0.lock().expect("holdout store").clone();
        assert_eq!(fixture.original.provider.release_count, 1);

        mutate_window(&mut fixture.timing);
        let replacement_window_payload = cell_split_product_window_signing_payload_v1(
            &fixture.plan,
            &fixture.timing,
            fixture.profile.minimum_future_window_micros,
        )
        .expect("valid replacement window shape");
        assert_ne!(
            original_window_digest,
            Digest32::of_bytes(&replacement_window_payload)
        );
        // Re-sign only timing and its evaluation. Keep the resource observer's
        // original bytes, digest, and signature unchanged.
        fixture.timing.observer = fixture.sign(
            /*index*/ 2,
            LearningEvidenceRoleV1::Observer,
            &replacement_window_payload,
            /*issued_at*/ 95,
        );
        assert!(
            fixture
                .verifier
                .verify(
                    LearningEvidenceRoleV1::Observer,
                    &fixture.timing.observer,
                    &replacement_window_payload,
                    /*now*/ 110,
                )
                .is_ok()
        );
        assert!(
            fixture
                .resources
                .validate_for(&fixture.split, &fixture.timing)
                .is_ok()
        );
        assert!(temporal.validate_integrity().is_ok());
        let (qualification, bundle, evidence) = fixture.qualify(&temporal);
        assert!(qualification.validate_integrity().is_ok());
        assert_eq!(
            fixture.evaluate(&temporal, &qualification, bundle, &evidence),
            Err(CellSplitEvaluationErrorV1::Binding(
                "resource observation window"
            )),
        );
        assert_eq!(
            fixture.resources.signing_payload(),
            original_resource_payload
        );
        assert_eq!(
            fixture.resource_evidence.signing_bytes(),
            original_resource_evidence_bytes
        );
        assert_eq!(
            fixture.resource_evidence.signature,
            original_resource_signature
        );
        assert_eq!(
            fixture.resources.observed_window_digest,
            original_window_digest
        );
        assert_eq!(fixture.original.provider.release_count, 1);
        assert_eq!(
            *fixture.store.0.lock().expect("holdout store"),
            original_store
        );
    }
}
