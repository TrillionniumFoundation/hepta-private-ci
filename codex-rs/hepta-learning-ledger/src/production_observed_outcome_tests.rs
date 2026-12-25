//! The original read-only Observer preflight uses the same current
//! authorization and event preparation as the sole durable writer.
use super::*;
use pretty_assertions::assert_eq;

fn physical_bytes(writer: &mut LedgerWriter) -> [Vec<u8>; 2] {
    let LedgerBackend::Durable(ledger) = &mut writer.backend else {
        panic!("original durable fixture backend");
    };
    // Read the two original locked handles and restore each cursor. A second
    // path-opened handle cannot read through the Windows owner's file lock.
    [
        must(ledger.bytes_for_test()),
        must(writer.witness.bytes_for_test()),
    ]
}

fn append_original_decision(writer: &mut LedgerWriter) -> AppendReceipt {
    let request = decision();
    let signed = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&request)),
    );
    must(writer.append_decision(Digest32::ZERO, request, &signed, /*now*/ 50))
}

#[test]
fn original_observer_preflight_preserves_physical_ledger_and_independent_witness() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let decision = append_original_decision(&mut writer);
    let observed = outcome(
        "preflight-record",
        "preflight-outcome",
        /*predecessor*/ None,
        /*value*/ 100,
    );
    let signed = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&observed),
    );
    let snapshot = must(writer.snapshot());
    let witness = must(writer.witness_frontier());
    let physical = physical_bytes(&mut writer);
    must(writer.validate_observed_outcome(&observed, &signed, /*now*/ 50));
    assert_eq!(must(writer.snapshot()), snapshot);
    assert_eq!(must(writer.witness_frontier()), witness);
    assert_eq!(physical_bytes(&mut writer), physical);
    let appended = must(writer.append_outcome(
        decision.chain_digest,
        observed.clone(),
        &signed,
        /*now*/ 50,
    ));
    assert_eq!(must(writer.witness_frontier()).anchor.sequence, 2);
    assert_eq!(
        must(writer.witness_frontier()).anchor.chain_digest,
        appended.chain_digest
    );
    let completed = physical_bytes(&mut writer);
    must(writer.validate_observed_outcome(&observed, &signed, /*now*/ 50));
    assert_eq!(physical_bytes(&mut writer), completed);
}

#[test]
fn original_observer_preflight_rejects_missing_decision_and_unowned_correction() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let observed = outcome(
        "unowned-record",
        "unowned-outcome",
        /*predecessor*/ None,
        /*value*/ 100,
    );
    let signed = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&observed),
    );
    let empty = physical_bytes(&mut writer);
    assert!(matches!(
        writer.validate_observed_outcome(&observed, &signed, /*now*/ 50),
        Err(ProductionLedgerError::AuthenticatedDecisionRequired)
    ));
    assert_eq!(physical_bytes(&mut writer), empty);
    let decision = append_original_decision(&mut writer);
    let malformed = outcome(
        "unowned-correction-record",
        "unowned-correction-outcome",
        Some("never-accepted-original-outcome"),
        /*value*/ 120,
    );
    let malformed_signed = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&malformed),
    );
    must(writer.verifier().verify(
        LearningEvidenceRoleV1::Observer,
        &malformed_signed,
        &outcome_signing_payload_v2(&malformed),
        /*now*/ 50,
    ));
    let physical = physical_bytes(&mut writer);
    let snapshot = must(writer.snapshot());
    assert!(
        writer
            .validate_observed_outcome(&malformed, &malformed_signed, /*now*/ 50)
            .is_err()
    );
    assert!(
        writer
            .append_outcome(
                decision.chain_digest,
                malformed,
                &malformed_signed,
                /*now*/ 50,
            )
            .is_err()
    );
    assert_eq!(must(writer.snapshot()), snapshot);
    assert_eq!(physical_bytes(&mut writer), physical);
}

#[test]
fn original_observer_preflight_cannot_grant_append_after_root_distribution_expiry() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer_with_trust(activated_trust_until(
        /*expires_at*/ 55, /*now*/ 50,
    ));
    let decision = append_original_decision(&mut writer);
    let observed = outcome(
        "expiry-record",
        "expiry-outcome",
        /*predecessor*/ None,
        /*value*/ 100,
    );
    let payload = outcome_signing_payload_v2(&observed);
    let signed = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &payload,
    );
    must(writer.validate_observed_outcome(&observed, &signed, /*now*/ 50));
    let physical = physical_bytes(&mut writer);
    let snapshot = must(writer.snapshot());
    must(writer.verifier().verify(
        LearningEvidenceRoleV1::Observer,
        &signed,
        &payload,
        /*now*/ 55,
    ));
    assert!(matches!(
        writer.validate_observed_outcome(&observed, &signed, /*now*/ 55),
        Err(ProductionLedgerError::Binding(
            "learning trust is not current"
        ))
    ));
    assert!(matches!(
        writer.append_outcome(decision.chain_digest, observed, &signed, /*now*/ 55),
        Err(ProductionLedgerError::Binding(
            "learning trust is not current"
        ))
    ));
    assert_eq!(must(writer.snapshot()), snapshot);
    assert_eq!(physical_bytes(&mut writer), physical);
}

#[test]
fn original_observer_preflight_keeps_accepted_generator_history_without_renewal() {
    let fixture = Fixture::new();
    let root_key = trust_root_key();
    let root = LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: digest("scope"),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut original_trust = trust();
    let generator = original_trust
        .signers
        .iter_mut()
        .find(|entry| entry.principal.principal_id == id("generator"))
        .expect("actual original Generator");
    generator.principal.expires_at = 55;
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("short-generator-original-trust"),
            generation: 1,
            effective_at: 20,
            trust: original_trust,
        },
        root_id: root.root_id.clone(),
        issued_at: 15,
        expires_at: 90,
        signature: [0; 64],
    };
    distribution.signature = root_key
        .sign(&must(distribution.signing_bytes()))
        .to_bytes();
    let activated = must(activate_learning_trust(
        &root,
        distribution,
        /*previous*/ None,
        /*now*/ 50,
    ));
    let mut writer = fixture.writer_with_trust(activated);
    let request = decision();
    let payload = must(decision_signing_payload_v2(&request));
    let mut original_signature = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &payload,
    );
    original_signature.expires_at = 54;
    original_signature.signature = SigningKey::from_bytes(&[1; 32])
        .sign(&original_signature.signing_bytes())
        .to_bytes();
    let accepted = must(writer.append_decision(
        Digest32::ZERO,
        request,
        &original_signature,
        /*now*/ 50,
    ));
    assert!(
        writer
            .verifier()
            .verify(
                LearningEvidenceRoleV1::Generator,
                &original_signature,
                &payload,
                /*now*/ 60,
            )
            .is_err()
    );
    let observed = outcome(
        "later-observer-record",
        "later-observer-outcome",
        /*predecessor*/ None,
        /*value*/ 100,
    );
    let signed = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&observed),
    );
    let original_bytes = physical_bytes(&mut writer);
    must(writer.validate_observed_outcome(&observed, &signed, /*now*/ 60));
    assert_eq!(physical_bytes(&mut writer), original_bytes);
    must(writer.append_outcome(accepted.chain_digest, observed, &signed, /*now*/ 60));
    let snapshot = must(writer.snapshot());
    assert_eq!(snapshot.records().len(), 2);
    assert_eq!(snapshot.records()[0].chain_digest, accepted.chain_digest);
    assert_eq!(must(writer.witness_frontier()).anchor.sequence, 2);
}
