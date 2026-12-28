//! Exact Credit recovery through real durable ledger and independent witness files.

use pretty_assertions::assert_eq;

use super::*;

fn credit_for_episode(episode: &Episode) -> CreditAllocationBatchV1 {
    CreditAllocationBatchV1 {
        batch_id: id("historical-credit"),
        episode_id: episode.outcome.episode_id.clone(),
        outcome_id: episode.outcome.outcome_id.clone(),
        allocator: principal("allocator"),
        terminal_outcome: FixedQ32::from_raw(/*raw*/ 100),
        allocations: vec![
            CreditAllocationV1 {
                target_id: id("artifact-a"),
                credit: FixedQ32::from_raw(/*raw*/ 60),
            },
            CreditAllocationV1 {
                target_id: id("artifact-b"),
                credit: FixedQ32::from_raw(/*raw*/ 30),
            },
        ],
        conservation_residual: FixedQ32::from_raw(/*raw*/ 10),
        support_digest: digest("historical-credit-support"),
        finalized: true,
    }
}

fn credit_evidence(
    writer: &LedgerWriter,
    batch: &CreditAllocationBatchV1,
) -> SignedLearningEvidenceV1 {
    let finalized = must(finalize_credit_batch(batch.clone(), /*now*/ 50));
    sign(
        writer.verifier(),
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(batch, finalized.batch_digest),
    )
}

#[test]
fn expired_credit_lost_ack_is_readonly_before_and_after_owner_reopen() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let batch = credit_for_episode(&episode);
    let evidence = credit_evidence(&writer, &batch);
    let committed = must(writer.append_credit_batch(
        episode.outcome_receipt.chain_digest,
        batch.clone(),
        &evidence,
        /*now*/ 50,
    ));
    let before = persistent_state(&mut writer);
    assert!(matches!(
        writer.append_credit_batch(
            episode.outcome_receipt.chain_digest,
            batch.clone(),
            &evidence,
            /*now*/ 91,
        ),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert_eq!(
        must(writer.historical_credit_receipt(
            episode.outcome_receipt.chain_digest,
            &batch,
            &evidence,
        )),
        Some(expected_history(
            &writer,
            &committed,
            HistoricalAppendStateV1::WitnessAcknowledged,
        )),
    );
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    for _ in 0..3 {
        assert_eq!(
            must(writer.historical_credit_receipt(
                episode.outcome_receipt.chain_digest,
                &batch,
                &evidence,
            )),
            Some(expected_history(
                &writer,
                &committed,
                HistoricalAppendStateV1::WitnessAcknowledged,
            )),
        );
    }
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn historical_credit_keeps_canonical_allocation_identity_and_rejects_changed_intents() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let batch = credit_for_episode(&episode);
    let evidence = credit_evidence(&writer, &batch);
    let committed = must(writer.append_credit_batch(
        episode.outcome_receipt.chain_digest,
        batch.clone(),
        &evidence,
        /*now*/ 50,
    ));
    let before = persistent_state(&mut writer);
    let mut reordered = batch.clone();
    reordered.allocations.reverse();
    assert_eq!(
        must(writer.historical_credit_receipt(
            episode.outcome_receipt.chain_digest,
            &reordered,
            &evidence,
        )),
        Some(expected_history(
            &writer,
            &committed,
            HistoricalAppendStateV1::WitnessAcknowledged,
        )),
    );
    let mut absent = batch.clone();
    absent.batch_id = id("never-committed-credit");
    assert_eq!(
        must(writer.historical_credit_receipt(Digest32::ZERO, &absent, &evidence)),
        None,
    );
    let mut wrong_type = batch.clone();
    wrong_type.batch_id = episode.decision.record_id.clone();
    assert!(
        writer
            .historical_credit_receipt(Digest32::ZERO, &wrong_type, &evidence)
            .is_err()
    );
    assert!(
        writer
            .historical_credit_receipt(Digest32::ZERO, &batch, &evidence)
            .is_err()
    );
    let mutations: [fn(&mut CreditAllocationBatchV1); 4] = [
        |batch: &mut CreditAllocationBatchV1| batch.support_digest = digest("changed-support"),
        |batch: &mut CreditAllocationBatchV1| batch.finalized = false,
        |batch: &mut CreditAllocationBatchV1| batch.allocator.authenticated_at += 1,
        |batch: &mut CreditAllocationBatchV1| {
            batch.allocations[0].credit = FixedQ32::from_raw(/*raw*/ 59);
            batch.conservation_residual = FixedQ32::from_raw(/*raw*/ 11);
        },
    ];
    for mutate in mutations {
        let mut changed = batch.clone();
        mutate(&mut changed);
        assert!(
            writer
                .historical_credit_receipt(
                    episode.outcome_receipt.chain_digest,
                    &changed,
                    &evidence,
                )
                .is_err()
        );
    }
    let mut forged = evidence.clone();
    forged.signature[0] ^= 1;
    assert!(
        writer
            .historical_credit_receipt(episode.outcome_receipt.chain_digest, &batch, &forged,)
            .is_err()
    );
    let mut resigned = evidence;
    resigned.evidence_id = id("new-credit-evidence");
    resigned.signature = SigningKey::from_bytes(&[seed("allocator"); 32])
        .sign(&resigned.signing_bytes())
        .to_bytes();
    assert!(
        writer
            .historical_credit_receipt(episode.outcome_receipt.chain_digest, &batch, &resigned,)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[cfg(unix)]
#[test]
fn historical_credit_preserves_unwitnessed_commit_after_reopen() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let batch = credit_for_episode(&episode);
    let evidence = credit_evidence(&writer, &batch);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ true);
    let committed = match writer.append_credit_batch(
        episode.outcome_receipt.chain_digest,
        batch.clone(),
        &evidence,
        /*now*/ 50,
    ) {
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
        other => panic!("readonly witness must fail after Credit commit: {other:?}"),
    };
    let poisoned = persistent_state(&mut writer);
    assert!(matches!(
        writer.historical_credit_receipt(episode.outcome_receipt.chain_digest, &batch, &evidence,),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    assert_eq!(persistent_state(&mut writer), poisoned);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    let before = persistent_state(&mut writer);
    assert_eq!(must(writer.witness_frontier()).anchor.sequence, 2);
    assert_eq!(must(writer.snapshot()).records().len(), 3);
    assert_eq!(
        must(writer.historical_credit_receipt(
            episode.outcome_receipt.chain_digest,
            &batch,
            &evidence,
        )),
        Some(expected_history(
            &writer,
            &committed,
            HistoricalAppendStateV1::LedgerCommittedUnacknowledged,
        )),
    );
    assert!(matches!(
        writer.append_credit_batch(
            episode.outcome_receipt.chain_digest,
            batch,
            &evidence,
            /*now*/ 91,
        ),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert_eq!(persistent_state(&mut writer), before);
    assert_eq!(before.0, poisoned.0);
    assert_eq!(before.1, poisoned.1);
}
