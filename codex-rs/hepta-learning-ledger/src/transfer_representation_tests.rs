#![allow(clippy::expect_used, clippy::unwrap_used)]

use super::*;
use crate::DatasetFreezeRequestV1;
use crate::freeze_dataset_receipt_v3;

#[test]
fn checked_review_export_rejects_empty_multiple_and_unsupported_signer_roles() {
    let (root, signed) = super::unlearning_tests::fixture(4);
    for roles in [
        Vec::new(),
        vec![
            LearningEvidenceRoleV1::Generator,
            LearningEvidenceRoleV1::Observer,
        ],
        vec![LearningEvidenceRoleV1::CreditAllocator],
    ] {
        let mut unrepresentable = signed.clone();
        unrepresentable.distribution.trust.signers[0].roles = roles;
        assert!(ReviewTrustWireV1::try_from_native(&root, &unrepresentable).is_err());
    }
    assert!(ReviewTrustWireV1::try_from_native(&root, &signed).is_ok());
}

#[test]
fn checked_review_export_rejects_revocations_and_collapsed_root_binding_mismatches() {
    let (root, signed) = super::unlearning_tests::fixture(4);
    let mut revoked_root = root.clone();
    revoked_root.revoked_at = Some(60);
    assert!(ReviewTrustWireV1::try_from_native(&revoked_root, &signed).is_err());

    let mut revoked_signer = signed.clone();
    revoked_signer.distribution.trust.signers[0].revoked_at = Some(60);
    assert!(ReviewTrustWireV1::try_from_native(&root, &revoked_signer).is_err());

    let mut different_root_id = signed.clone();
    different_root_id.root_id = StableId::new("different-root").unwrap();
    assert!(ReviewTrustWireV1::try_from_native(&root, &different_root_id).is_err());

    let mut different_root_scope = root.clone();
    different_root_scope.scope_digest = Digest32::of_bytes(b"different-root-scope");
    assert!(ReviewTrustWireV1::try_from_native(&different_root_scope, &signed).is_err());
}

#[test]
fn checked_review_export_roundtrips_native_values_through_the_original_json_shape() {
    for count in [4, 5] {
        let (root, signed) = super::unlearning_tests::fixture(count);
        let wire = ReviewTrustWireV1::try_from_native(&root, &signed).unwrap();
        let bytes = serde_json::to_vec(&wire).unwrap();
        let decoded: ReviewTrustWireV1 = serde_json::from_slice(&bytes).unwrap();
        let (decoded_root, decoded_signed) = decoded.native().unwrap();
        assert_eq!(decoded_root, root);
        assert_eq!(decoded_signed, signed);
        assert_eq!(serde_json::to_vec(&decoded).unwrap(), bytes);

        let mut json = serde_json::to_value(&wire).unwrap();
        for signer in json["signers"].as_array().unwrap() {
            assert!(signer["role"].is_string());
            assert!(signer.get("roles").is_none());
        }
        json["signers"][0]["roles"] = serde_json::json!(["generator"]);
        assert!(serde_json::from_value::<ReviewTrustWireV1>(json).is_err());
    }
}

#[test]
fn review_dataset_json_roundtrip_preserves_the_non_authorizing_receipt() {
    let (_, signed) = super::unlearning_tests::fixture(4);
    let receipt = freeze_dataset_receipt_v3(
        DatasetFreezeRequestV1 {
            snapshot_id: StableId::new("review-wire-snapshot").unwrap(),
            producer: signed.distribution.trust.signers[0].principal.clone(),
            ledger_head_digest: Digest32::of_bytes(b"ledger-head"),
            objective_digest: signed.distribution.trust.objective_digest,
            eligible_frontier: 1,
            outcome_watermark: 1,
            correction_cut_digest: Digest32::of_bytes(b"correction-cut"),
            revocation_cut_digest: Digest32::of_bytes(b"revocation-cut"),
            inclusion_policy_digest: Digest32::of_bytes(b"inclusion-policy"),
            source_record_digests: vec![Digest32::of_bytes(b"source-record")],
            pending_outcomes: 0,
            censored_outcomes: 0,
        },
        50,
    )
    .unwrap();
    let wire = ReviewDatasetWireV1::from_native(&receipt);
    assert!(!wire.authority_grants_any);
    let bytes = serde_json::to_vec(&wire).unwrap();
    let mut decoded: ReviewDatasetWireV1 = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(decoded.native().unwrap(), receipt);
    decoded.authority_grants_any = true;
    assert!(decoded.native().is_err());
}

#[test]
fn public_evidence_export_keeps_the_historical_unsupported_role_rejection() {
    let (_, signed) = super::unlearning_tests::fixture(4);
    let evidence = SignedLearningEvidenceV1 {
        evidence_id: StableId::new("credit-evidence").unwrap(),
        principal_id: signed.distribution.trust.signers[0]
            .principal
            .principal_id
            .clone(),
        role: LearningEvidenceRoleV1::CreditAllocator,
        trust_digest: Digest32::of_bytes(b"trust"),
        scope_digest: signed.distribution.trust.scope_digest,
        objective_digest: signed.distribution.trust.objective_digest,
        authority_epoch: signed.distribution.trust.authority_epoch,
        issued_at: 50,
        expires_at: 100,
        payload_digest: Digest32::of_bytes(b"payload"),
        signature: [0; 64],
    };
    let wire = ReviewEvidenceWireV1::from_native(&evidence);
    assert_eq!(wire.role, "unsupported");
    assert!(wire.native().is_err());
}
