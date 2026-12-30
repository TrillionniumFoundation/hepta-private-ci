//! Retained terminal-identity cases from the ordinary owner-service branch.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn retained_terminal_identity_variants_preserve_exact_ack_and_current_head() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("service");
    let request = publish_request(&service);
    let receipt = service.publish(request.clone()).fixture("publish");
    let mut changed_payload = request.clone();
    changed_payload.payload[0] ^= 1;
    let mut changed_size = request.clone();
    changed_size.payload.push(0);
    let mut changed_manifest = request.clone();
    changed_manifest
        .admission
        .validated_manifest
        .manifest
        .runtime_tuple_digest = digest("other");
    let mut changed_head = request.clone();
    changed_head.signed_current_head.witness.head_digest = digest("other-head");
    changed_head.signed_current_head.signature = key()
        .sign(&changed_head.signed_current_head.signing_bytes())
        .to_bytes();
    let mut changed_signature = request.clone();
    changed_signature.signed_current_head.signature[0] ^= 1;
    let mut changed_witness = request.clone();
    changed_witness.signed_current_head.witness.expires_at += 1;
    changed_witness.signed_current_head.signature = key()
        .sign(&changed_witness.signed_current_head.signing_bytes())
        .to_bytes();
    for changed in [
        changed_payload,
        changed_size,
        changed_manifest,
        changed_head,
        changed_signature,
        changed_witness,
    ] {
        assert!(service.acknowledged_publication_receipt(&changed).is_err());
        assert!(service.publish(changed).is_err());
        assert_eq!(
            service.registry().snapshot().head_digest,
            receipt.registry_head_digest
        );
        assert!(service.recovery_required().is_none());
        assert_eq!(
            service
                .publish(request.clone())
                .fixture("exact retry after rejection"),
            receipt
        );
    }
    assert_eq!(
        service
            .current_registry_view(/*now*/ 20)
            .fixture("current head after rejected identity variants")
            .receipt()
            .head_digest,
        receipt.registry_head_digest
    );
}
