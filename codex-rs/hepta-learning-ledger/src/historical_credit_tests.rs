use super::*;
use pretty_assertions::assert_eq;

const ADMITTED_AT: u64 = 50;
const EXPIRED_AT: u64 = 101;
const TERMINAL_REWARD: i64 = 100;
const PRIMARY_CREDIT: i64 = 40;

fn credit_intent(
    writer: &LedgerWriter,
    episode: &Episode,
) -> (CreditAllocationBatchV1, SignedLearningEvidenceV1) {
    let mut batch = credit_batch();
    batch.outcome_id = episode.outcome.outcome_id.clone();
    batch.terminal_outcome = FixedQ32::from_raw(TERMINAL_REWARD);
    batch.allocations[0].credit = FixedQ32::from_raw(PRIMARY_CREDIT);
    let finalized = must(finalize_credit_batch(batch.clone(), ADMITTED_AT));
    let evidence = sign(
        writer.verifier(),
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&batch, finalized.batch_digest),
    );
    (batch, evidence)
}

fn append_credit(
    writer: &mut LedgerWriter,
    episode: &Episode,
) -> (
    CreditAllocationBatchV1,
    SignedLearningEvidenceV1,
    AppendReceipt,
) {
    let (batch, evidence) = credit_intent(writer, episode);
    let receipt = must(writer.append_credit_batch(
        episode.outcome_receipt.chain_digest,
        batch.clone(),
        &evidence,
        ADMITTED_AT,
    ));
    (batch, evidence, receipt)
}

#[test]
fn acknowledged_credit_reconciles_after_expiry_and_owner_reopen_without_writes() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let (batch, evidence, receipt) = append_credit(&mut writer, &episode);
    let before = persistent_state(&mut writer);
    assert!(matches!(
        writer.append_credit_batch(
            episode.outcome_receipt.chain_digest,
            batch.clone(),
            &evidence,
            EXPIRED_AT
        ),
        Err(ProductionLedgerError::Causal(
            CausalV2Error::AuthenticationWindow
        ))
    ));
    let expected = Some(expected_history(
        &writer,
        &receipt,
        HistoricalAppendStateV1::WitnessAcknowledged,
    ));
    assert_eq!(
        must(writer.historical_credit_receipt(
            episode.outcome_receipt.chain_digest,
            &batch,
            &evidence
        )),
        expected
    );
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);
    let readonly_witness = true;
    let mut writer = reopen(&fixture, readonly_witness);
    for _ in 0..3 {
        assert_eq!(
            must(writer.historical_credit_receipt(
                episode.outcome_receipt.chain_digest,
                &batch,
                &evidence
            )),
            expected
        );
    }
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_handles_absence_wrong_event_and_canonical_order() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let (batch, evidence, receipt) = append_credit(&mut writer, &episode);
    let before = persistent_state(&mut writer);
    let mut absent = batch.clone();
    absent.batch_id = id("absent-credit");
    assert_eq!(
        must(writer.historical_credit_receipt(
            episode.outcome_receipt.chain_digest,
            &absent,
            &evidence
        )),
        None
    );
    let mut wrong_type = batch.clone();
    wrong_type.batch_id = episode.outcome.record_id.clone();
    assert!(matches!(
        writer.historical_credit_receipt(
            episode.outcome_receipt.chain_digest,
            &wrong_type,
            &evidence
        ),
        Err(ProductionLedgerError::Binding("historical credit type"))
    ));
    let mut reordered = batch.clone();
    reordered.allocations.reverse();
    assert_eq!(
        must(writer.historical_credit_receipt(
            episode.outcome_receipt.chain_digest,
            &reordered,
            &evidence
        )),
        Some(expected_history(
            &writer,
            &receipt,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert!(
        writer
            .historical_credit_receipt(Digest32::ZERO, &batch, &evidence)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_rejects_changed_batch_identity_structure_and_conservation() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let (batch, evidence, _) = append_credit(&mut writer, &episode);
    let before = persistent_state(&mut writer);
    let edits: &[fn(&mut CreditAllocationBatchV1)] = &[
        |value| value.episode_id = id("different-episode"),
        |value| value.outcome_id = id("different-outcome"),
        |value| value.allocator.principal_id = id("different-allocator"),
        |value| value.allocator.credential_chain_digest = digest("different-credential"),
        |value| value.allocator.signing_key_digest = digest("different-key"),
        |value| value.allocator.scope_digest = digest("different-scope"),
        |value| value.allocator.authority_epoch += 1,
        |value| value.allocator.authenticated_at += 1,
        |value| value.allocator.expires_at += 1,
        |value| value.terminal_outcome = FixedQ32::ZERO,
        |value| value.allocations[0].target_id = id("different-target"),
        |value| value.allocations[0].credit = FixedQ32::ZERO,
        |value| value.conservation_residual = FixedQ32::ZERO,
        |value| value.support_digest = digest("different-support"),
        |value| value.support_digest = Digest32::ZERO,
        |value| value.finalized = false,
        |value| value.allocations.clear(),
        |value| value.allocations.push(value.allocations[0].clone()),
        |value| value.allocations.resize(257, value.allocations[0].clone()),
        |value| {
            let transferred = value.allocations[0].credit;
            value.allocations[0].credit = value.allocations[1].credit;
            value.allocations[1].credit = transferred;
        },
    ];
    for edit in edits {
        let mut changed = batch.clone();
        edit(&mut changed);
        assert!(
            writer
                .historical_credit_receipt(
                    episode.outcome_receipt.chain_digest,
                    &changed,
                    &evidence
                )
                .is_err()
        );
    }
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_requires_original_evidence_even_when_resigning_is_valid() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let (batch, evidence, _) = append_credit(&mut writer, &episode);
    let before = persistent_state(&mut writer);
    let edits: &[fn(&mut SignedLearningEvidenceV1)] = &[
        |value| value.evidence_id = id("different-evidence"),
        |value| value.principal_id = id("different-principal"),
        |value| value.role = LearningEvidenceRoleV1::Observer,
        |value| value.trust_digest = digest("different-trust"),
        |value| value.scope_digest = digest("different-scope"),
        |value| value.objective_digest = digest("different-objective"),
        |value| value.authority_epoch += 1,
        |value| value.issued_at += 1,
        |value| value.expires_at += 1,
        |value| value.payload_digest = digest("different-payload"),
        |value| value.signature[0] ^= 1,
    ];
    for edit in edits {
        let mut changed = evidence.clone();
        edit(&mut changed);
        assert!(
            writer
                .historical_credit_receipt(episode.outcome_receipt.chain_digest, &batch, &changed)
                .is_err()
        );
    }
    let mut resigned = evidence;
    resigned.evidence_id = id("valid-new-credit-signature");
    resigned.signature = SigningKey::from_bytes(&[3; 32])
        .sign(&resigned.signing_bytes())
        .to_bytes();
    let finalized = must(finalize_credit_batch(batch.clone(), ADMITTED_AT));
    must(writer.verifier().verify(
        LearningEvidenceRoleV1::CreditAllocator,
        &resigned,
        &credit_batch_signing_payload_v2(&batch, finalized.batch_digest),
        ADMITTED_AT,
    ));
    assert!(
        writer
            .historical_credit_receipt(episode.outcome_receipt.chain_digest, &batch, &resigned)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[cfg(unix)]
#[test]
fn credit_history_preserves_unacknowledged_commit_and_rejects_poisoned_witness() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let (batch, evidence) = credit_intent(&writer, &episode);
    drop(writer);
    let readonly_witness = true;
    let mut writer = reopen(&fixture, readonly_witness);
    let committed = match writer.append_credit_batch(
        episode.outcome_receipt.chain_digest,
        batch.clone(),
        &evidence,
        ADMITTED_AT,
    ) {
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
        other => panic!("readonly witness must fail after credit commit: {other:?}"),
    };
    let poisoned = persistent_state(&mut writer);
    assert_eq!(poisoned.3, Err(DurableLedgerError::Poisoned));
    assert!(matches!(
        writer.historical_credit_receipt(episode.outcome_receipt.chain_digest, &batch, &evidence),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    assert_eq!(persistent_state(&mut writer), poisoned);
    drop(writer);
    let readonly_witness = false;
    let mut writer = reopen(&fixture, readonly_witness);
    let before = persistent_state(&mut writer);
    assert_eq!(
        must(writer.historical_credit_receipt(
            episode.outcome_receipt.chain_digest,
            &batch,
            &evidence
        )),
        Some(expected_history(
            &writer,
            &committed,
            HistoricalAppendStateV1::LedgerCommittedUnacknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
    assert_eq!((before.0, before.1), (poisoned.0, poisoned.1));
}

#[test]
fn revoked_allocator_can_read_original_credit_but_cannot_admit_a_new_write() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let (batch, evidence, receipt) = append_credit(&mut writer, &episode);
    let root_key = trust_root_key();
    let root = LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: digest("scope"),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut revoked = trust();
    for signer in &mut revoked.signers {
        if signer.principal.principal_id.as_str() == "allocator" {
            signer.revoked_at = Some(60);
        }
    }
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("historical-revoked-allocator"),
            generation: 2,
            effective_at: 70,
            trust: revoked,
        },
        root_id: root.root_id.clone(),
        issued_at: 65,
        expires_at: 90,
        signature: [0; 64],
    };
    signed.signature = root_key.sign(&must(signed.signing_bytes())).to_bytes();
    let after_revocation = 75;
    must(writer.rotate_trust(&root, signed, after_revocation));
    let (current_batch, current_evidence) = credit_intent(&writer, &episode);
    assert!(matches!(
        writer.append_credit_batch(
            episode.outcome_receipt.chain_digest,
            current_batch,
            &current_evidence,
            after_revocation,
        ),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::Revoked
        ))
    ));
    let before = persistent_state(&mut writer);
    assert_eq!(
        must(writer.historical_credit_receipt(
            episode.outcome_receipt.chain_digest,
            &batch,
            &evidence
        )),
        Some(expected_history(
            &writer,
            &receipt,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert!(
        writer
            .historical_credit_receipt(
                episode.outcome_receipt.chain_digest,
                &batch,
                &current_evidence
            )
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_rejects_witness_frontier_rollback_without_repairing_it() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let initial_witness = must(writer.witness.bytes_for_test());
    let episode = append_episode(&mut writer);
    let (batch, evidence, _) = append_credit(&mut writer, &episode);
    must(fs::write(
        fixture.root.join("stale-witness"),
        initial_witness,
    ));
    writer.witness = must(LedgerWitnessStore::recover(
        fixture.file("stale-witness"),
        binding(),
    ));
    let before = persistent_state(&mut writer);
    assert!(
        writer
            .historical_credit_receipt(episode.outcome_receipt.chain_digest, &batch, &evidence)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
}
