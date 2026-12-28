//! Original durable owner, test trust and original reservation; no real worker.

use super::*;
use crate::ReservedOutcomeBindingV1;
use pretty_assertions::assert_eq;

#[path = "reserved_dataset_tests.rs"]
mod reserved_dataset_tests;

fn reserved_outcome(writer: &mut LedgerWriter) -> ProductionReservedOutcomeV3 {
    let request = reserved_request(writer);
    let evidence = sign_reserved(writer, &request);
    must(writer.append_reserved_decision_v3(request, &evidence, /*now*/ 50));
    let snapshot = must(writer.snapshot());
    ProductionReservedOutcomeV3 {
        outcome: outcome(
            "reserved-outcome",
            "reserved-outcome-id",
            /*predecessor*/ None,
            /*value*/ 120,
        ),
        decision: must(ReservedOutcomeBindingV1::for_decision(must(
            snapshot.records().last().ok_or("appended Decision"),
        ))),
    }
}

fn sign_outcome(
    writer: &LedgerWriter,
    request: &ProductionReservedOutcomeV3,
) -> SignedLearningEvidenceV1 {
    sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &must(reserved_outcome_signing_payload_v3(request)),
    )
}

#[test]
fn reserved_outcome_keeps_ancestor_signature_profile_and_cold_identity() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = reserved_outcome(&mut writer);
    let predecessor = append_other_reservation(&mut writer).chain_digest;
    let evidence = sign_outcome(&writer, &request);
    let old_signature = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&request.outcome),
    );
    let before = persistent_state(&mut writer);
    assert!(matches!(
        writer.append_outcome(
            predecessor,
            request.outcome.clone(),
            &old_signature,
            /*now*/ 50
        ),
        Err(ProductionLedgerError::Ledger(
            LedgerError::ReservedDecisionProfileRequired
        ))
    ));
    assert!(matches!(
        writer.append_reserved_outcome_v3(
            predecessor,
            request.clone(),
            &old_signature,
            /*now*/ 50
        ),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert_eq!(persistent_state(&mut writer), before);
    let append = must(writer.append_reserved_outcome_v3(
        predecessor,
        request.clone(),
        &evidence,
        /*now*/ 50,
    ));
    let snapshot = must(writer.snapshot());
    let stored = must(snapshot.records().last().ok_or("appended outcome"));
    let LedgerEvent::AuthenticatedReservedOutcomeV3(value) = &stored.event else {
        panic!("reserved outcome must keep its V3 event");
    };
    assert_eq!(value.decision, request.decision);
    let checkpoint = must(crate::build_ledger_index_checkpoint(&snapshot));
    assert_eq!(
        checkpoint
            .lookup(&request.outcome.record_id)
            .map(|entry| entry.event_kind),
        Some(12)
    );
    drop(writer);
    let mut restored = reopen(&fixture, /*readonly_witness*/ false);
    assert_eq!(must(restored.snapshot()), snapshot);
    let before = persistent_state(&mut restored);
    assert_eq!(
        must(restored.append_reserved_outcome_v3(predecessor, request, &evidence, /*now*/ 50)),
        AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            ..append
        }
    );
    assert_eq!(persistent_state(&mut restored), before);
}

#[test]
fn reserved_outcome_rejects_resigned_foreign_identity_without_writes() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = reserved_outcome(&mut writer);
    let predecessor = must(writer.snapshot()).head_digest;
    let before = persistent_state(&mut writer);
    for change in 0..5 {
        let mut altered = request.clone();
        match change {
            0 => altered.decision.decision_record_id = id("other-decision"),
            1 => altered.decision.decision_sequence += 1,
            2 => altered.decision.decision_event_digest = digest("other-event"),
            3 => altered.decision.decision_chain_digest = digest("other-chain"),
            4 => altered.outcome.episode_id = id("other-episode"),
            _ => unreachable!(),
        }
        let signed = sign_outcome(&writer, &altered);
        assert!(
            writer
                .append_reserved_outcome_v3(predecessor, altered, &signed, /*now*/ 50)
                .is_err()
        );
        assert_eq!(persistent_state(&mut writer), before);
    }
}

#[test]
fn reserved_outcome_corrections_and_input_withdrawal_keep_original_lineage() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let mut pending = reserved_outcome(&mut writer);
    pending.outcome.observed_at = None;
    pending.outcome.value = None;
    pending.outcome.watermark.terminality = OutcomeTerminalityV1::Pending;
    pending.outcome.watermark.finalized_at = None;
    let predecessor = must(writer.snapshot()).head_digest;
    let signed = sign_outcome(&writer, &pending);
    let first = must(writer.append_reserved_outcome_v3(
        predecessor,
        pending.clone(),
        &signed,
        /*now*/ 50,
    ));
    let mut corrected = pending.clone();
    corrected.outcome = outcome(
        "corrected-reserved",
        "corrected-id",
        Some("reserved-outcome-id"),
        /*value*/ 180,
    );
    let evidence = sign_outcome(&writer, &corrected);
    let second = must(writer.append_reserved_outcome_v3(
        first.chain_digest,
        corrected.clone(),
        &evidence,
        /*now*/ 50,
    ));
    let snapshot = must(writer.snapshot());
    let replayed = must(LearningLedger::from_snapshot(snapshot));
    assert!(
        !replayed
            .active_records()
            .iter()
            .any(|r| r.event_digest == first.event_digest)
    );
    assert!(
        replayed
            .active_records()
            .iter()
            .any(|r| r.event_digest == second.event_digest)
    );
    let before = persistent_state(&mut writer);
    let mut stale = corrected;
    stale.outcome.record_id = id("stale-correction");
    stale.outcome.outcome_id = id("stale-correction-id");
    let evidence = sign_outcome(&writer, &stale);
    assert!(
        writer
            .append_reserved_outcome_v3(second.chain_digest, stale, &evidence, /*now*/ 50)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
    let revoked = must(writer.commit(
        second.chain_digest,
        LedgerEvent::Revocation(Revocation {
            record_id: id("withdraw-reserved-input"),
            target_record_id: id("reservation-record"),
            authority_id: id("revoker"),
            reason_digest: digest("withdraw"),
        }),
    ));
    let mut later = pending;
    later.outcome = outcome(
        "after-withdrawal",
        "after-withdrawal-id",
        Some("corrected-id"),
        /*value*/ 200,
    );
    let evidence = sign_outcome(&writer, &later);
    let before = persistent_state(&mut writer);
    assert!(
        writer
            .append_reserved_outcome_v3(revoked.chain_digest, later, &evidence, /*now*/ 50)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
    let restored = must(LearningLedger::from_snapshot(must(writer.snapshot())));
    assert!(
        !restored
            .active_records()
            .iter()
            .any(|r| matches!(&r.event, LedgerEvent::AuthenticatedReservedOutcomeV3(_)))
    );
}

#[test]
fn reserved_outcome_decoder_rejects_recursive_or_unrelated_nested_tags() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = reserved_outcome(&mut writer);
    let signed = sign_outcome(&writer, &request);
    let predecessor = must(writer.snapshot()).head_digest;
    must(writer.append_reserved_outcome_v3(predecessor, request, &signed, /*now*/ 50));
    let snapshot = must(writer.snapshot());
    let event = &must(snapshot.records().last().ok_or("outcome")).event;
    let encoded = crate::ledger::encode_event(event);
    assert_eq!(must(crate::durable_codec::decode_event(&encoded)), *event);
    let nested_tag = b"hepta.learning-ledger.event.v1".len() * 2 + 1 + 4;
    for tag in [7, 11, 12] {
        let mut altered = encoded.clone();
        altered[nested_tag] = tag;
        assert!(matches!(
            crate::durable_codec::decode_event(&altered),
            Err(DurableLedgerError::Corrupt)
        ));
    }
}
