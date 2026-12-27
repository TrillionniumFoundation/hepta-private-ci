use super::*;
use crate::SignedEvidenceError;
use pretty_assertions::assert_eq;

fn activated_trust_until(expires_at: u64, now: u64) -> ActivatedLearningTrustV1 {
    let root_key = trust_root_key();
    let root = LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: digest("scope"),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("trust-distribution"),
            generation: 1,
            effective_at: 20,
            trust: trust(),
        },
        root_id: root.root_id.clone(),
        issued_at: 15,
        expires_at,
        signature: [0; 64],
    };
    signed.signature = root_key.sign(&must(signed.signing_bytes())).to_bytes();
    must(activate_learning_trust(&root, signed, None, now))
}

fn writer_with_trust(fixture: &Fixture, trust: ActivatedLearningTrustV1) -> LedgerWriter {
    let ledger = must(DurableLedger::create(fixture.file("ledger"), binding(), 64));
    let witness = must(LedgerWitnessStore::create(
        fixture.file("witness"),
        binding(),
    ));
    let ledger_directory = fixture.directory();
    let witness_directory = fixture.directory();
    must(LedgerWriter::from_durable(
        ledger,
        witness,
        trust,
        &ledger_directory,
        &witness_directory,
    ))
}

fn writer_file_bytes(
    writer: &mut LedgerWriter,
) -> Result<(Vec<u8>, Vec<u8>), ProductionLedgerError> {
    let LedgerBackend::Durable(ledger) = &mut writer.backend else {
        return Err(ProductionLedgerError::UnsupportedBackend);
    };
    Ok((
        ledger.bytes_for_test().map_err(DurableLedgerError::from)?,
        writer
            .witness
            .bytes_for_test()
            .map_err(DurableLedgerError::from)?,
    ))
}

#[test]
fn signed_decision_requires_current_distribution_without_writes_after_expiry()
-> Result<(), Box<dyn std::error::Error>> {
    for now in [49, 50, 51] {
        let fixture = Fixture::new();
        let mut writer = writer_with_trust(
            &fixture,
            activated_trust_until(/*expires_at*/ 50, /*now*/ 49),
        );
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
        LearningEvidenceVerifierV1::new(trust())?.verify(
            LearningEvidenceRoleV1::Generator,
            &evidence,
            &payload,
            now,
        )?;
        let before = writer_file_bytes(&mut writer)?;
        let frontier = writer.witness_frontier()?;
        let result = writer.append_decision(Digest32::ZERO, request, &evidence, now);
        if now == 49 {
            assert_eq!(result?.disposition, AppendDisposition::Appended);
            assert_eq!(writer.records()?.len(), 1);
            assert_eq!(writer.witness_frontier()?.anchor.sequence, 1);
        } else {
            assert!(matches!(
                writer.ensure_current_trust(now),
                Err(ProductionLedgerError::Binding(
                    "learning trust is not current"
                ))
            ));
            assert!(matches!(
                result,
                Err(ProductionLedgerError::Evidence(
                    SignedEvidenceError::ValidityWindow
                ))
            ));
            assert!(writer.records()?.is_empty());
            assert_eq!(writer.witness_frontier()?, frontier);
            assert_eq!(writer_file_bytes(&mut writer)?, before);
        }
    }
    Ok(())
}
