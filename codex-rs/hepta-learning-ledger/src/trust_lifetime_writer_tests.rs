//! A live leaf cannot reopen writes after its activated distribution expires.

use super::*;
use crate::SignedEvidenceError;
use pretty_assertions::assert_eq;

#[test]
fn original_writer_rejects_fresh_evidence_after_distribution_expiry_without_writes() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer(); // activates at50, distribution expires90
    let request = decision();
    let payload = must(decision_signing_payload_v2(&request));
    let mut signed = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &payload,
    );
    signed.issued_at = 95;
    signed.expires_at = 100;
    signed.signature = SigningKey::from_bytes(&[seed("generator"); 32])
        .sign(&signed.signing_bytes())
        .to_bytes();
    let bare = must(LearningEvidenceVerifierV1::new(trust()));
    must(bare.verify(
        LearningEvidenceRoleV1::Generator,
        &signed,
        &payload,
        /*now*/ 95,
    ));
    let before = (must(writer.snapshot()), must(writer.witness_frontier()));
    assert!(matches!(
        writer.append_decision(before.0.head_digest, request, &signed, /*now*/ 95),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::ValidityWindow
        ))
    ));
    assert_eq!(
        (must(writer.snapshot()), must(writer.witness_frontier())),
        before
    );
}
