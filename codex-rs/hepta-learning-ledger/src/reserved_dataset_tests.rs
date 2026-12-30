//! Signed mixed-profile datasets replayed through the real durable ledger owner.

use super::*;
use pretty_assertions::assert_eq;

fn complete_reserved(writer: &mut LedgerWriter) -> ProductionReservedOutcomeV3 {
    let request = reserved_outcome(writer);
    let signed = sign_outcome(writer, &request);
    let predecessor = must(writer.snapshot()).head_digest;
    must(writer.append_reserved_outcome_v3(predecessor, request.clone(), &signed, /*now*/ 50));
    request
}

fn plan() -> DatasetFreezePlanV2 {
    DatasetFreezePlanV2 {
        snapshot_id: id("reserved-dataset"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("include-every-active-objective-row"),
    }
}

fn freeze_reserved(writer: &LedgerWriter) -> ReservedDatasetSnapshotReceiptV1 {
    let snapshot = must(writer.snapshot());
    let signed = sign(
        writer.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &must(reserved_dataset_freeze_signing_payload_v1(
            &snapshot,
            &plan(),
        )),
    );
    must(writer.freeze_reserved_dataset_v1(plan(), &signed, /*now*/ 50))
}

#[test]
fn reserved_dataset_mixed_profiles_keep_original_ancestors_and_cold_identity() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    complete_reserved(&mut writer);
    let mut other = decision();
    other.record_id = id("ordinary-decision");
    other.episode_id = id("ordinary-episode");
    let evidence = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&other)),
    );
    let head = must(writer.snapshot()).head_digest;
    let appended = must(writer.append_decision(head, other, &evidence, /*now*/ 50));
    let mut observed = outcome(
        "ordinary-outcome",
        "ordinary-outcome-id",
        /*predecessor*/ None,
        /*value*/ 80,
    );
    observed.episode_id = id("ordinary-episode");
    let signed = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&observed),
    );
    must(writer.append_outcome(appended.chain_digest, observed, &signed, /*now*/ 50));
    assert!(matches!(
        dataset_freeze_signing_payload_v2(&must(writer.snapshot()), &plan()),
        Err(ProductionLedgerError::Ledger(
            LedgerError::ReservedDecisionProfileRequired
        ))
    ));
    let receipt = freeze_reserved(&writer);
    let snapshot = must(writer.snapshot());
    let expected = snapshot.records().to_vec();
    assert_eq!(
        must(writer.read_reserved_dataset_records_v1(&receipt, /*now*/ 50))
            .into_iter()
            .cloned()
            .collect::<Vec<_>>(),
        expected
    );
    assert_eq!(receipt.dataset.snapshot.source_record_digests.len(), 5);
    assert_eq!(receipt.dataset.snapshot.pending_outcomes, 0);
    assert!(
        crate::verify_dataset_snapshot_receipt_against_ledger_v3(
            &receipt.dataset,
            &snapshot,
            /*now*/ 50
        )
        .is_err()
    );
    let before = persistent_state(&mut writer);
    must(writer.revalidate_reserved_dataset_v1(&receipt, /*now*/ 50));
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);
    let restored = reopen(&fixture, /*readonly_witness*/ false);
    assert_eq!(
        must(restored.read_reserved_dataset_records_v1(&receipt, /*now*/ 50))
            .into_iter()
            .cloned()
            .collect::<Vec<_>>(),
        expected
    );
}

#[test]
fn reserved_dataset_rejects_rehashed_omission_profile_and_original_head_forgery() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    complete_reserved(&mut writer);
    let receipt = freeze_reserved(&writer);
    let before = persistent_state(&mut writer);
    for change in 0..5 {
        let mut altered = receipt.clone();
        let d = &receipt.dataset;
        let mut request = DatasetFreezeRequestV1 {
            snapshot_id: d.snapshot.snapshot_id.clone(),
            producer: d.producer.clone(),
            ledger_head_digest: d.snapshot.ledger_head_digest,
            objective_digest: d.snapshot.objective_digest,
            eligible_frontier: d.snapshot.eligible_frontier,
            outcome_watermark: d.snapshot.outcome_watermark,
            correction_cut_digest: d.correction_cut_digest,
            revocation_cut_digest: d.revocation_cut_digest,
            inclusion_policy_digest: d.inclusion_policy_digest,
            source_record_digests: d.snapshot.source_record_digests.clone(),
            pending_outcomes: d.snapshot.pending_outcomes,
            censored_outcomes: d.snapshot.censored_outcomes,
        };
        match change {
            0 => {
                request.source_record_digests.pop();
            }
            1 => request.ledger_head_digest = digest("foreign-ledger-head"),
            2 => request.eligible_frontier -= 1,
            3 => request.correction_cut_digest = digest("forged-correction-cut"),
            4 => altered.inclusion_policy_digest = digest("different-policy"),
            _ => unreachable!(),
        }
        altered.dataset = must(freeze_dataset_receipt_v3(request, /*now*/ 50));
        must(verify_dataset_snapshot_receipt_v3(
            &altered.dataset,
            /*now*/ 50,
        ));
        assert!(
            writer
                .read_reserved_dataset_records_v1(&altered, /*now*/ 50)
                .is_err()
        );
        assert_eq!(persistent_state(&mut writer), before);
    }
    let mut forged = receipt;
    forged.freeze_evidence.signature[0] ^= 1;
    assert!(
        writer
            .read_reserved_dataset_records_v1(&forged, /*now*/ 50)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn reserved_dataset_allows_unrelated_append_but_rejects_correction_and_withdrawal() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = complete_reserved(&mut writer);
    let receipt = freeze_reserved(&writer);
    let unrelated = append_other_reservation(&mut writer);
    must(writer.revalidate_reserved_dataset_v1(&receipt, /*now*/ 50));
    let mut correction = request;
    correction.outcome = outcome(
        "revised",
        "revised-id",
        Some("reserved-outcome-id"),
        /*value*/ 190,
    );
    let signed = sign_outcome(&writer, &correction);
    let corrected = must(writer.append_reserved_outcome_v3(
        unrelated.chain_digest,
        correction,
        &signed,
        /*now*/ 50,
    ));
    assert!(
        writer
            .read_reserved_dataset_records_v1(&receipt, /*now*/ 50)
            .is_err()
    );
    let updated = freeze_reserved(&writer);
    assert_ne!(
        updated.dataset.correction_cut_digest,
        receipt.dataset.correction_cut_digest
    );
    assert_eq!(updated.dataset.snapshot.source_record_digests.len(), 3);
    let before = persistent_state(&mut writer);
    let current = must(writer.read_reserved_dataset_records_v1(&updated, /*now*/ 50));
    assert!(
        current
            .iter()
            .any(|r| r.event_digest == corrected.event_digest)
    );
    assert_eq!(persistent_state(&mut writer), before);
    must(writer.commit(
        corrected.chain_digest,
        LedgerEvent::Revocation(Revocation {
            record_id: id("withdraw-dataset-input"),
            target_record_id: id("reservation-record"),
            authority_id: id("revoker"),
            reason_digest: digest("withdraw"),
        }),
    ));
    let before = persistent_state(&mut writer);
    assert!(
        writer
            .revalidate_reserved_dataset_v1(&updated, /*now*/ 50)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);
    let mut restored = reopen(&fixture, /*readonly_witness*/ false);
    let before = persistent_state(&mut restored);
    assert!(
        restored
            .read_reserved_dataset_records_v1(&updated, /*now*/ 50)
            .is_err()
    );
    assert_eq!(persistent_state(&mut restored), before);
}

#[test]
fn reserved_dataset_requires_current_evaluator_signature_and_exact_freeze_head() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    complete_reserved(&mut writer);
    let receipt = freeze_reserved(&writer);
    let snapshot = must(writer.snapshot());
    let payload = must(reserved_dataset_freeze_signing_payload_v1(
        &snapshot,
        &plan(),
    ));
    let wrong_role = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &payload,
    );
    assert!(
        writer
            .freeze_reserved_dataset_v1(plan(), &wrong_role, /*now*/ 50)
            .is_err()
    );
    append_other_reservation(&mut writer);
    let before = persistent_state(&mut writer);
    assert!(
        writer
            .freeze_reserved_dataset_v1(plan(), &receipt.freeze_evidence, /*now*/ 50)
            .is_err()
    );
    must(writer.revalidate_reserved_dataset_v1(&receipt, /*now*/ 50));
    assert!(
        writer
            .revalidate_reserved_dataset_v1(&receipt, /*now*/ 91)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
    let mut revoked = trust();
    revoked.signers[3].revoked_at = Some(55);
    rotate_fixture_trust(&mut writer, revoked, /*generation*/ 2);
    assert!(
        writer
            .read_reserved_dataset_records_v1(&receipt, /*now*/ 60)
            .is_err()
    );
}

#[cfg(unix)]
#[test]
fn reserved_dataset_refuses_unacknowledged_owner_head() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = complete_reserved(&mut writer);
    let receipt = freeze_reserved(&writer);
    let mut next = request;
    next.outcome = outcome(
        "unacknowledged",
        "unacknowledged-id",
        Some("reserved-outcome-id"),
        /*value*/ 190,
    );
    let evidence = sign_outcome(&writer, &next);
    let predecessor = must(writer.snapshot()).head_digest;
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ true);
    assert!(matches!(
        writer.append_reserved_outcome_v3(predecessor, next, &evidence, /*now*/ 50),
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { .. })
    ));
    drop(writer);
    let mut restored = reopen(&fixture, /*readonly_witness*/ false);
    let before = persistent_state(&mut restored);
    assert!(matches!(
        restored.read_reserved_dataset_records_v1(&receipt, /*now*/ 50),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(persistent_state(&mut restored), before);
}
