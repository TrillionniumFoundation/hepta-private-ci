//! Real durable files and the existing signed-trust qualification fixture.
//! Keys in this test module are not production issuer material.

use super::*;
use pretty_assertions::assert_eq;

#[path = "input_reservation_writer_tests.rs"]
mod input_reservation_writer_tests;

#[path = "historical_retrieval_tests.rs"]
mod historical_retrieval_tests;

struct Episode {
    decision: ProductionDecisionV2,
    decision_evidence: SignedLearningEvidenceV1,
    decision_receipt: AppendReceipt,
    outcome: AuthenticatedOutcomeV1,
    outcome_evidence: SignedLearningEvidenceV1,
    outcome_receipt: AppendReceipt,
}

fn append_episode(writer: &mut LedgerWriter) -> Episode {
    let decision = decision();
    let decision_evidence = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&decision)),
    );
    let decision_receipt = must(writer.append_decision(
        Digest32::ZERO,
        decision.clone(),
        &decision_evidence,
        /*now*/ 50,
    ));
    let outcome = outcome(
        "historical-outcome-record",
        "historical-outcome",
        /*predecessor*/ None,
        /*value*/ 100,
    );
    let outcome_evidence = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    let outcome_receipt = must(writer.append_outcome(
        decision_receipt.chain_digest,
        outcome.clone(),
        &outcome_evidence,
        /*now*/ 50,
    ));
    Episode {
        decision,
        decision_evidence,
        decision_receipt,
        outcome,
        outcome_evidence,
        outcome_receipt,
    }
}

fn reopen(fixture: &Fixture, readonly_witness: bool) -> LedgerWriter {
    let mut witness = must(LedgerWitnessStore::recover(
        fixture.file("witness"),
        binding(),
    ));
    if readonly_witness {
        // Recovery must synchronize the owner before read-only historical use.
        // A real read-only handle still refuses any later attempted append.
        witness.use_append_file_for_test(must(File::open(fixture.root.join("witness"))));
    }
    let frontier = must(witness.frontier());
    let ledger = must(DurableLedger::recover(
        fixture.file("ledger"),
        binding(),
        /*max_records*/ 64,
        if frontier.anchor.sequence == 0 {
            LedgerRecovery::Unacknowledged
        } else {
            LedgerRecovery::Acknowledged(frontier.anchor)
        },
    ));
    let directory = fixture.directory();
    must(LedgerWriter::from_durable(
        ledger,
        witness,
        activated_trust_until(/*expires_at*/ 100, /*now*/ 50),
        &directory,
        &directory,
    ))
}

type PersistentState = (
    Vec<u8>,
    Vec<u8>,
    LedgerSnapshot,
    Result<LedgerWitnessFrontier, DurableLedgerError>,
);

fn persistent_state(writer: &mut LedgerWriter) -> PersistentState {
    let LedgerBackend::Durable(ledger) = &mut writer.backend else {
        panic!("historical append fixture must use the durable ledger");
    };
    (
        must(ledger.bytes_for_test()),
        must(writer.witness.bytes_for_test()),
        must(writer.snapshot()),
        writer.witness.frontier(),
    )
}

fn expected_history(
    writer: &LedgerWriter,
    append: &AppendReceipt,
    state: HistoricalAppendStateV1,
) -> HistoricalAppendReceiptV1 {
    let mut append = append.clone();
    append.disposition = AppendDisposition::IdempotentReplay;
    HistoricalAppendReceiptV1 {
        state,
        ledger_binding_digest: binding(),
        append,
        witness: must(writer.witness_frontier()),
    }
}

#[test]
fn expired_lost_ack_reads_exact_history_before_and_after_owner_reopen() {
    let fixture = Fixture::new();
    // Keep the trust distribution current while the original evidence expires.
    let mut writer = fixture.writer_with_trust(activated_trust_until(
        /*expires_at*/ 100, /*now*/ 50,
    ));
    let episode = append_episode(&mut writer);
    let before = persistent_state(&mut writer);
    let retry = must(writer.append_decision(
        Digest32::ZERO,
        episode.decision.clone(),
        &episode.decision_evidence,
        /*now*/ 50,
    ));
    assert_eq!(retry.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(persistent_state(&mut writer), before);
    // The normal append remains current-authority admission. Its expired retry
    // cannot reach the backend's idempotency branch.
    assert!(matches!(
        writer.append_decision(
            Digest32::ZERO,
            episode.decision.clone(),
            &episode.decision_evidence,
            /*now*/ 91
        ),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert!(matches!(
        writer.append_outcome(
            episode.decision_receipt.chain_digest,
            episode.outcome.clone(),
            &episode.outcome_evidence,
            /*now*/ 91
        ),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert_eq!(
        must(writer.historical_decision_receipt(
            Digest32::ZERO,
            &episode.decision,
            &episode.decision_evidence
        )),
        Some(expected_history(
            &writer,
            &episode.decision_receipt,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(
        must(writer.historical_outcome_receipt(
            episode.decision_receipt.chain_digest,
            &episode.outcome,
            &episode.outcome_evidence
        )),
        Some(expected_history(
            &writer,
            &episode.outcome_receipt,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    assert_eq!(persistent_state(&mut writer), before);
    for _ in 0..3 {
        assert_eq!(
            must(writer.historical_decision_receipt(
                Digest32::ZERO,
                &episode.decision,
                &episode.decision_evidence
            )),
            Some(expected_history(
                &writer,
                &episode.decision_receipt,
                HistoricalAppendStateV1::WitnessAcknowledged
            ))
        );
        assert_eq!(
            must(writer.historical_outcome_receipt(
                episode.decision_receipt.chain_digest,
                &episode.outcome,
                &episode.outcome_evidence
            )),
            Some(expected_history(
                &writer,
                &episode.outcome_receipt,
                HistoricalAppendStateV1::WitnessAcknowledged
            ))
        );
    }
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn absent_conflicting_and_canonical_permutation_requests_follow_existing_identity() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let before = persistent_state(&mut writer);
    let mut absent = episode.decision.clone();
    absent.record_id = id("not-committed");
    assert_eq!(
        must(writer.historical_decision_receipt(
            Digest32::ZERO,
            &absent,
            &episode.decision_evidence
        )),
        None
    );
    let mut absent_outcome = episode.outcome.clone();
    absent_outcome.record_id = id("not-committed-outcome");
    assert_eq!(
        must(writer.historical_outcome_receipt(
            episode.decision_receipt.chain_digest,
            &absent_outcome,
            &episode.outcome_evidence
        )),
        None
    );
    let mut reordered = episode.decision.clone();
    reordered.candidate_ids.reverse();
    assert_eq!(
        must(decision_signing_payload_v2(&reordered)),
        must(decision_signing_payload_v2(&episode.decision))
    );
    assert_eq!(
        must(writer.historical_decision_receipt(
            Digest32::ZERO,
            &reordered,
            &episode.decision_evidence
        )),
        must(writer.historical_decision_receipt(
            Digest32::ZERO,
            &episode.decision,
            &episode.decision_evidence
        ))
    );
    let retry = must(writer.append_decision(
        Digest32::ZERO,
        reordered,
        &episode.decision_evidence,
        /*now*/ 50,
    ));
    assert_eq!(retry.disposition, AppendDisposition::IdempotentReplay);
    let mut payload = episode.decision.clone();
    payload.support_digest = digest("substituted-support");
    assert!(
        writer
            .historical_decision_receipt(Digest32::ZERO, &payload, &episode.decision_evidence)
            .is_err()
    );
    let mut outcome_payload = episode.outcome.clone();
    outcome_payload.observer.expires_at += 1;
    assert!(
        writer
            .historical_outcome_receipt(
                episode.decision_receipt.chain_digest,
                &outcome_payload,
                &episode.outcome_evidence
            )
            .is_err()
    );
    assert!(
        writer
            .historical_decision_receipt(
                digest("wrong-predecessor"),
                &episode.decision,
                &episode.decision_evidence
            )
            .is_err()
    );
    assert!(
        writer
            .historical_outcome_receipt(Digest32::ZERO, &episode.outcome, &episode.outcome_evidence)
            .is_err()
    );
    let mut wrong_type = episode.decision.clone();
    wrong_type.record_id = episode.outcome.record_id.clone();
    assert!(
        writer
            .historical_decision_receipt(
                episode.decision_receipt.chain_digest,
                &wrong_type,
                &episode.decision_evidence
            )
            .is_err()
    );
    let mut wrong_type = episode.outcome.clone();
    wrong_type.record_id = episode.decision.record_id.clone();
    assert!(
        writer
            .historical_outcome_receipt(Digest32::ZERO, &wrong_type, &episode.outcome_evidence)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn all_evidence_dimensions_and_even_valid_resigning_must_match_original_commitment() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let before = persistent_state(&mut writer);
    let edits: &[fn(&mut SignedLearningEvidenceV1)] = &[
        |e| e.evidence_id = id("different-evidence"),
        |e| e.principal_id = id("different-principal"),
        |e| e.role = LearningEvidenceRoleV1::CreditAllocator,
        |e| e.trust_digest = digest("different-trust"),
        |e| e.scope_digest = digest("different-scope"),
        |e| e.objective_digest = digest("different-objective"),
        |e| e.authority_epoch += 1,
        |e| e.issued_at += 1,
        |e| e.expires_at += 1,
        |e| e.payload_digest = digest("different-payload"),
        |e| e.signature[0] ^= 1,
    ];
    for edit in edits {
        let mut decision_evidence = episode.decision_evidence.clone();
        edit(&mut decision_evidence);
        assert!(
            writer
                .historical_decision_receipt(Digest32::ZERO, &episode.decision, &decision_evidence)
                .is_err()
        );
        let mut outcome_evidence = episode.outcome_evidence.clone();
        edit(&mut outcome_evidence);
        assert!(
            writer
                .historical_outcome_receipt(
                    episode.decision_receipt.chain_digest,
                    &episode.outcome,
                    &outcome_evidence
                )
                .is_err()
        );
    }
    let mut resigned = episode.decision_evidence.clone();
    resigned.evidence_id = id("valid-new-signature");
    resigned.signature = SigningKey::from_bytes(&[1; 32])
        .sign(&resigned.signing_bytes())
        .to_bytes();
    must(writer.verifier().verify(
        LearningEvidenceRoleV1::Generator,
        &resigned,
        &must(decision_signing_payload_v2(&episode.decision)),
        /*now*/ 50,
    ));
    assert!(
        writer
            .historical_decision_receipt(Digest32::ZERO, &episode.decision, &resigned)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[cfg(unix)]
#[test]
fn poisoned_witness_is_unreadable_and_reopen_keeps_last_commit_unacknowledged() {
    let fixture = Fixture::new();
    // Keep the trust distribution current while the original evidence expires.
    let mut writer = fixture.writer_with_trust(activated_trust_until(
        /*expires_at*/ 100, /*now*/ 50,
    ));
    let decision = decision();
    let evidence = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&decision)),
    );
    let acknowledged =
        must(writer.append_decision(Digest32::ZERO, decision.clone(), &evidence, /*now*/ 50));
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ true);
    let outcome = outcome(
        "unacknowledged-outcome-record",
        "unacknowledged-outcome",
        /*predecessor*/ None,
        /*value*/ 1,
    );
    let outcome_evidence = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    let committed = match writer.append_outcome(
        acknowledged.chain_digest,
        outcome.clone(),
        &outcome_evidence,
        /*now*/ 50,
    ) {
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
        other => panic!("readonly witness must fail after ledger commit: {other:?}"),
    };
    let poisoned = persistent_state(&mut writer);
    assert_eq!(poisoned.3, Err(DurableLedgerError::Poisoned));
    assert!(matches!(
        writer.historical_outcome_receipt(acknowledged.chain_digest, &outcome, &outcome_evidence),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    assert!(matches!(
        writer.historical_decision_receipt(Digest32::ZERO, &decision, &evidence),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    assert_eq!(persistent_state(&mut writer), poisoned);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    let before = persistent_state(&mut writer);
    assert_eq!(must(writer.witness_frontier()).anchor.sequence, 1);
    assert_eq!(must(writer.snapshot()).records().len(), 2);
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("wait-for-witness"),
        objective_digest: writer.verifier().objective_digest(),
        inclusion_policy_digest: digest("policy"),
    };
    assert!(matches!(
        writer.freeze_dataset(plan, &outcome_evidence, /*now*/ 50),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(
        must(writer.historical_decision_receipt(Digest32::ZERO, &decision, &evidence)),
        Some(expected_history(
            &writer,
            &acknowledged,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(
        must(writer.historical_outcome_receipt(
            acknowledged.chain_digest,
            &outcome,
            &outcome_evidence
        )),
        Some(expected_history(
            &writer,
            &committed,
            HistoricalAppendStateV1::LedgerCommittedUnacknowledged
        ))
    );
    assert!(matches!(
        writer.append_outcome(
            acknowledged.chain_digest,
            outcome,
            &outcome_evidence,
            /*now*/ 91
        ),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert_eq!(persistent_state(&mut writer), before);
    assert_eq!(before.0, poisoned.0);
    assert_eq!(before.1, poisoned.1);
}

#[test]
fn source_withdrawal_and_signer_revocation_preserve_only_exact_historical_facts() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("historical-dataset"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("all-eligible"),
    };
    let freeze_evidence = sign(
        writer.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &must(dataset_freeze_signing_payload_v2(
            &must(writer.snapshot()),
            &plan,
        )),
    );
    let dataset = must(writer.freeze_dataset(plan, &freeze_evidence, /*now*/ 50));
    let withdrawal = UnlearningLineageRequestV1 {
        record_id: id("historical-withdrawal"),
        lineage_id: id("historical-withdrawal-lineage"),
        source_record_id: episode.outcome.record_id.clone(),
        dataset_snapshot_id: dataset.snapshot.snapshot_id.clone(),
        dataset_digest: dataset.snapshot.dataset_digest,
        artifact_id: id("historical-artifact"),
        reason_digest: digest("source-withdrawn"),
    };
    let evidence = sign(
        writer.verifier(),
        "privacy-owner",
        LearningEvidenceRoleV1::UnlearningAuthority,
        &unlearning_signing_payload_v1(&withdrawal),
    );
    must(writer.append_unlearning(
        episode.outcome_receipt.chain_digest,
        withdrawal,
        &dataset,
        &evidence,
        /*now*/ 50,
    ));
    assert!(writer.read_dataset_records(&dataset, /*now*/ 50).is_err());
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
        if matches!(
            signer.principal.principal_id.as_str(),
            "generator" | "observer"
        ) {
            signer.revoked_at = Some(60);
        }
    }
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("historical-revoked-signers"),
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
    must(writer.rotate_trust(&root, signed, /*now*/ 75));
    let fresh = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&episode.decision)),
    );
    assert!(matches!(
        writer.append_decision(
            Digest32::ZERO,
            episode.decision.clone(),
            &fresh,
            /*now*/ 75
        ),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::Revoked
        ))
    ));
    let before = persistent_state(&mut writer);
    assert_eq!(
        must(writer.historical_decision_receipt(
            Digest32::ZERO,
            &episode.decision,
            &episode.decision_evidence
        )),
        Some(expected_history(
            &writer,
            &episode.decision_receipt,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(
        must(writer.historical_outcome_receipt(
            episode.decision_receipt.chain_digest,
            &episode.outcome,
            &episode.outcome_evidence
        )),
        Some(expected_history(
            &writer,
            &episode.outcome_receipt,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert!(
        writer
            .historical_decision_receipt(Digest32::ZERO, &episode.decision, &fresh)
            .is_err()
    );
    assert!(writer.read_dataset_records(&dataset, /*now*/ 75).is_err());
    assert_eq!(persistent_state(&mut writer), before);
}

#[path = "historical_credit_tests.rs"]
mod historical_credit_tests;

fn historical_credit_inputs(
    writer: &LedgerWriter,
    episode: &Episode,
) -> (CreditAllocationBatchV1, SignedLearningEvidenceV1) {
    let mut batch = credit_batch();
    batch.outcome_id = episode.outcome.outcome_id.clone();
    batch.terminal_outcome = must(episode.outcome.value.ok_or("terminal fixture"));
    batch.allocations[1].credit = FixedQ32::from_raw(/*raw*/ 30);
    let canonical = must(finalize_credit_batch(batch.clone(), /*now*/ 50));
    let evidence = sign(
        writer.verifier(),
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&batch, canonical.batch_digest),
    );
    (batch, evidence)
}

#[test]
fn historical_credit_survives_expiry_and_cold_owner_reopen_without_writes() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let (batch, evidence) = historical_credit_inputs(&writer, &episode);
    let predecessor = episode.outcome_receipt.chain_digest;
    let absent = persistent_state(&mut writer);
    assert_eq!(
        must(writer.historical_credit_batch_receipt(predecessor, &batch, &evidence)),
        None
    );
    assert_eq!(persistent_state(&mut writer), absent);
    let appended =
        must(writer.append_credit_batch(predecessor, batch.clone(), &evidence, /*now*/ 50));
    let expected = expected_history(
        &writer,
        &appended,
        HistoricalAppendStateV1::WitnessAcknowledged,
    );
    let before = persistent_state(&mut writer);
    assert!(matches!(
        writer.append_credit_batch(predecessor, batch.clone(), &evidence, /*now*/ 101),
        Err(ProductionLedgerError::Causal(
            CausalV2Error::AuthenticationWindow
        ))
    ));
    assert_eq!(
        must(writer.historical_credit_batch_receipt(predecessor, &batch, &evidence)),
        Some(expected.clone())
    );
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    assert_eq!(persistent_state(&mut writer), before);
    assert_eq!(
        must(writer.historical_credit_batch_receipt(predecessor, &batch, &evidence)),
        Some(expected)
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn historical_credit_preserves_canonical_order_and_complete_original_evidence() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let (batch, evidence) = historical_credit_inputs(&writer, &episode);
    let predecessor = episode.outcome_receipt.chain_digest;
    let appended =
        must(writer.append_credit_batch(predecessor, batch.clone(), &evidence, /*now*/ 50));
    let before = persistent_state(&mut writer);
    let expected = expected_history(
        &writer,
        &appended,
        HistoricalAppendStateV1::WitnessAcknowledged,
    );
    let mut permuted = batch.clone();
    permuted.allocations.reverse();
    assert_eq!(
        must(writer.historical_credit_batch_receipt(predecessor, &permuted, &evidence)),
        Some(expected)
    );
    assert!(
        writer
            .historical_credit_batch_receipt(digest("different-predecessor"), &batch, &evidence)
            .is_err()
    );
    let mut changed = batch.clone();
    changed.allocator.expires_at += 1;
    assert!(
        writer
            .historical_credit_batch_receipt(predecessor, &changed, &evidence)
            .is_err()
    );
    changed = batch.clone();
    changed.allocations[0].credit = FixedQ32::from_raw(/*raw*/ 61);
    changed.allocations[1].credit = FixedQ32::from_raw(/*raw*/ 29);
    assert!(
        writer
            .historical_credit_batch_receipt(predecessor, &changed, &evidence)
            .is_err()
    );
    let mut altered_evidence = evidence.clone();
    altered_evidence.signature[0] ^= 1;
    assert!(
        writer
            .historical_credit_batch_receipt(predecessor, &batch, &altered_evidence)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[cfg(unix)]
#[test]
fn historical_credit_keeps_post_commit_witness_failure_unacknowledged_after_reopen() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let (batch, evidence) = historical_credit_inputs(&writer, &episode);
    let predecessor = episode.outcome_receipt.chain_digest;
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ true);
    let committed =
        match writer.append_credit_batch(predecessor, batch.clone(), &evidence, /*now*/ 50) {
            Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
            other => panic!("readonly witness must refuse after credit commit: {other:?}"),
        };
    let poisoned = persistent_state(&mut writer);
    assert!(matches!(
        writer.historical_credit_batch_receipt(predecessor, &batch, &evidence),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    assert_eq!(persistent_state(&mut writer), poisoned);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    let before = persistent_state(&mut writer);
    assert_eq!(must(writer.witness_frontier()).anchor.sequence, 2);
    assert_eq!(must(writer.snapshot()).records().len(), 3);
    assert_eq!(
        must(writer.historical_credit_batch_receipt(predecessor, &batch, &evidence)),
        Some(expected_history(
            &writer,
            &committed,
            HistoricalAppendStateV1::LedgerCommittedUnacknowledged,
        ))
    );
    assert!(matches!(
        writer.append_credit_batch(predecessor, batch, &evidence, /*now*/ 101),
        Err(ProductionLedgerError::Causal(
            CausalV2Error::AuthenticationWindow
        ))
    ));
    assert_eq!(persistent_state(&mut writer), before);
    assert_eq!(before.0, poisoned.0);
    assert_eq!(before.1, poisoned.1);
}

#[test]
fn intelligence_binding_checks_every_original_relation_without_writes()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let decision = &episode.decision;
    let before = persistent_state(&mut writer);
    writer.verify_active_intelligence_decision_binding(
        &decision.record_id,
        &decision.episode_id,
        decision.run_snapshot_digest,
        &decision.selected_candidate_id,
        decision.support_digest,
    )?;
    writer.verify_recorded_intelligence_decision_binding(
        &decision.record_id,
        &decision.episode_id,
        decision.run_snapshot_digest,
        &decision.selected_candidate_id,
        decision.support_digest,
    )?;
    let mut variants = Vec::new();
    for field in 0..5 {
        let mut wrong = decision.clone();
        match field {
            0 => wrong.record_id = id("different-decision"),
            1 => wrong.episode_id = id("different-episode"),
            2 => wrong.run_snapshot_digest = digest("different-snapshot"),
            3 => wrong.selected_candidate_id = id("different-selection"),
            _ => wrong.support_digest = digest("different-decision-support"),
        }
        variants.push(wrong);
    }
    for wrong in variants {
        assert!(matches!(
            writer.verify_active_intelligence_decision_binding(
                &wrong.record_id,
                &wrong.episode_id,
                wrong.run_snapshot_digest,
                &wrong.selected_candidate_id,
                wrong.support_digest,
            ),
            Err(ProductionLedgerError::Binding(_))
        ));
        assert!(matches!(
            writer.verify_recorded_intelligence_decision_binding(
                &wrong.record_id,
                &wrong.episode_id,
                wrong.run_snapshot_digest,
                &wrong.selected_candidate_id,
                wrong.support_digest,
            ),
            Err(ProductionLedgerError::Binding(_))
        ));
    }
    assert_eq!(persistent_state(&mut writer), before);
    Ok(())
}

#[test]
fn withdrawn_decision_keeps_historical_binding_without_current_admission()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let episode = append_episode(&mut writer);
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("intelligence-binding-dataset"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("all-eligible"),
    };
    let evidence = sign(
        writer.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&writer.snapshot()?, &plan)?,
    );
    let dataset = writer.freeze_dataset(plan, &evidence, /*now*/ 50)?;
    assert!(
        dataset
            .snapshot
            .source_record_digests
            .contains(&episode.decision_receipt.event_digest)
    );
    let request = UnlearningLineageRequestV1 {
        record_id: id("intelligence-decision-withdrawal"),
        lineage_id: id("intelligence-decision-lineage"),
        source_record_id: episode.decision.record_id.clone(),
        dataset_snapshot_id: dataset.snapshot.snapshot_id.clone(),
        dataset_digest: dataset.snapshot.dataset_digest,
        artifact_id: id("intelligence-artifact"),
        reason_digest: digest("decision-withdrawn"),
    };
    let evidence = sign(
        writer.verifier(),
        "privacy-owner",
        LearningEvidenceRoleV1::UnlearningAuthority,
        &unlearning_signing_payload_v1(&request),
    );
    writer.append_unlearning(
        episode.outcome_receipt.chain_digest,
        request,
        &dataset,
        &evidence,
        /*now*/ 50,
    )?;
    let before = persistent_state(&mut writer);
    let decision = &episode.decision;
    assert!(matches!(
        writer.verify_active_intelligence_decision_binding(
            &decision.record_id,
            &decision.episode_id,
            decision.run_snapshot_digest,
            &decision.selected_candidate_id,
            decision.support_digest,
        ),
        Err(ProductionLedgerError::Binding(_))
    ));
    writer.verify_recorded_intelligence_decision_binding(
        &decision.record_id,
        &decision.episode_id,
        decision.run_snapshot_digest,
        &decision.selected_candidate_id,
        decision.support_digest,
    )?;
    assert_eq!(persistent_state(&mut writer), before);
    Ok(())
}
