use super::*;
use pretty_assertions::assert_eq;

fn original(writer: &mut LedgerWriter) -> TestResultPair {
    append_episode(writer, "recorded")?;
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("recorded-freeze"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("recorded-profile"),
    };
    let payload = dataset_freeze_signing_payload_v2(&writer.snapshot()?, &plan)?;
    let mut evidence = sign_current(
        writer,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &payload,
    );
    evidence.issued_at = 50;
    evidence.expires_at = 55;
    evidence.signature = SigningKey::from_bytes(&[seed("evaluator"); 32])
        .sign(&evidence.signing_bytes())
        .to_bytes();
    let receipt = writer.freeze_dataset(plan, &evidence, 50)?;
    Ok((receipt, evidence, payload))
}
type TestResultPair = Result<
    (DatasetSnapshotReceiptV3, SignedLearningEvidenceV1, Vec<u8>),
    Box<dyn std::error::Error>,
>;

#[test]
fn original_freeze_after_signature_expiry_still_requires_actual_prefix_and_current_owner()
-> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let (receipt, evidence, payload) = original(&mut writer)?;
    append_retrieval(&mut writer)?;
    assert_eq!(
        writer
            .verifier()
            .verify(LearningEvidenceRoleV1::Evaluator, &evidence, &payload, 60),
        Err(SignedEvidenceError::ValidityWindow)
    );
    let recorded = writer.verify_recorded_dataset_freeze_v1(&receipt, &evidence, 60)?;
    assert_eq!(recorded.receipt(), &receipt);
    assert_eq!(recorded.payload_digest(), Digest32::of_bytes(&payload));
    recorded.revalidate_current_owner(&writer, 60)?;
    recorded
        .current_source_cut_v1(&writer, 60)?
        .recheck_current_time(60)?;
    let mut changed = freeze_request(&receipt);
    changed.inclusion_policy_digest = digest("rehash-another-profile");
    let changed = crate::freeze_dataset_receipt_v3(changed, 60)?;
    assert!(matches!(
        writer.verify_recorded_dataset_freeze_v1(&changed, &evidence, 60),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::PayloadMismatch
        ))
    ));
    let unrelated = Fixture::new();
    let unrelated = unrelated.writer();
    assert!(
        unrelated
            .verify_recorded_dataset_freeze_v1(&receipt, &evidence, 60)
            .is_err()
    );
    rotate_objective(&mut writer, digest("different-current-objective"))?;
    assert!(matches!(
        recorded.revalidate_current_owner(&writer, 60),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::ContextMismatch
        ))
    ));
    assert!(matches!(
        recorded.current_source_cut_v1(&writer, 60),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::ContextMismatch
        ))
    ));
    Ok(())
}

#[test]
fn historical_freeze_cannot_hide_a_real_current_source_correction() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let (receipt, evidence, _) = original(&mut writer)?;
    let recorded = writer.verify_recorded_dataset_freeze_v1(&receipt, &evidence, 60)?;
    let mut changed = outcome(
        "recorded-correction",
        "corrected",
        Some("outcome-recorded"),
        42,
    );
    changed.episode_id = id("episode-recorded");
    let signed = sign_current(
        &writer,
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&changed),
    );
    writer.append_outcome(writer.snapshot()?.head_digest, changed, &signed, 60)?;
    assert!(matches!(
        recorded.revalidate_current_owner(&writer, 60),
        Err(ProductionLedgerError::Binding(
            "dataset source revoked, corrected or unavailable"
        ))
    ));
    assert!(matches!(
        recorded.current_source_cut_v1(&writer, 60),
        Err(ProductionLedgerError::Binding(
            "dataset source revoked, corrected or unavailable"
        ))
    ));
    assert!(
        writer
            .verify_recorded_dataset_freeze_v1(&receipt, &evidence, 60)
            .is_err()
    );
    Ok(())
}

#[test]
fn final_recorded_source_cut_refuses_actual_unacknowledged_backend_advance() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let (receipt, evidence, _) = original(&mut writer)?;
    let recorded = writer.verify_recorded_dataset_freeze_v1(&receipt, &evidence, 60)?;
    recorded
        .current_source_cut_v1(&writer, 60)?
        .recheck_current_time(60)?;
    let other = Fixture::new();
    let mut other_writer = other.writer();
    append_retrieval(&mut other_writer)?;
    let event = other_writer
        .records()?
        .pop()
        .ok_or("actual fixture event absent")?
        .event;
    let acknowledged = writer.witness_frontier()?;
    // Exercise the actual durable append, deliberately withholding the separate
    // witness ACK, as a process interruption between these two writes can do.
    let head = writer.snapshot()?.head_digest;
    let original_return = writer.backend.append(head, event)?;
    assert_eq!(writer.witness_frontier()?, acknowledged);
    assert_eq!(
        original_return.sequence.get(),
        acknowledged.anchor.sequence + 1
    );
    assert!(matches!(
        recorded.current_source_cut_v1(&writer, 60),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(writer.snapshot()?.head_digest, original_return.chain_digest);
    assert_eq!(writer.witness_frontier()?, acknowledged);
    Ok(())
}

#[test]
fn borrowed_recorded_source_cut_rechecks_current_trust_window_without_rehash() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let (receipt, evidence, _) = original(&mut writer)?;
    let recorded = writer.verify_recorded_dataset_freeze_v1(&receipt, &evidence, 60)?;
    let current = recorded.current_source_cut_v1(&writer, 60)?;
    // The root-signed activation ends at 90, before the leaf credential's 100.
    // Historical operation expiry at 55 is not current source authorization.
    current.recheck_current_time(90)?;
    receipt.producer.validate(91)?;
    // These APIs use an inclusive endpoint. Exercise its first rejected time;
    // no running host clock or production authority lifetime is changed.
    assert!(matches!(
        current.recheck_current_time(91),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::ValidityWindow
        ))
    ));
    Ok(())
}
