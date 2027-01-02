use super::*;
use pretty_assertions::assert_eq;

fn writer_bytes(writer: &mut LedgerWriter) -> std::io::Result<(Vec<u8>, Vec<u8>)> {
    let LedgerBackend::Durable(ledger) = &mut writer.backend else {
        return Err(std::io::Error::other("original durable fixture backend"));
    };
    Ok((ledger.bytes_for_test()?, writer.witness.bytes_for_test()?))
}

#[test]
fn signed_decision_requires_current_distribution_without_writes_after_expiry()
-> Result<(), Box<dyn std::error::Error>> {
    for now in [49, 50, 51] {
        let fixture = Fixture::new();
        let mut writer = fixture.writer_with_trust(activated_trust_until(
            /*expires_at*/ 50, /*now*/ 49,
        ));
        let request = decision();
        let payload = decision_signing_payload_v2(&request)?;
        let evidence = sign(
            writer.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &payload,
        );
        // The role credential and signature remain valid after the root-signed
        // distribution expires, so signature admission alone is insufficient.
        writer
            .verifier()
            .verify(LearningEvidenceRoleV1::Generator, &evidence, &payload, now)?;
        let before = writer_bytes(&mut writer)?;
        let frontier = writer.witness_frontier()?;
        let result = writer.append_decision(Digest32::ZERO, request, &evidence, now);
        if now == 49 {
            assert_eq!(result?.disposition, AppendDisposition::Appended);
            assert_eq!(writer.records()?.len(), 1);
            assert_eq!(writer.witness_frontier()?.anchor.sequence, 1);
        } else {
            assert!(matches!(
                result,
                Err(ProductionLedgerError::Binding(
                    "learning trust is not current"
                ))
            ));
            assert!(writer.records()?.is_empty());
            assert_eq!(writer.witness_frontier()?, frontier);
            assert_eq!(writer_bytes(&mut writer)?, before);
        }
    }
    Ok(())
}

#[test]
fn expired_evidence_preserves_its_typed_error_when_distribution_also_expires()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = decision();
    let payload = decision_signing_payload_v2(&request)?;
    let evidence = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &payload,
    );
    assert!(!writer.trust.is_current_at(/*now*/ 91));
    let before = writer_bytes(&mut writer)?;
    let frontier = writer.witness_frontier()?;
    assert!(matches!(
        writer.append_decision(Digest32::ZERO, request, &evidence, /*now*/ 91),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert!(writer.records()?.is_empty());
    assert_eq!(writer.witness_frontier()?, frontier);
    assert_eq!(writer_bytes(&mut writer)?, before);
    Ok(())
}
