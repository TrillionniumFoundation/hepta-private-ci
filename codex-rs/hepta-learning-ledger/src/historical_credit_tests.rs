//! Credit receipts use the production durable owner and the existing test issuers.

use super::historical_append_tests::expected_history;
use super::historical_append_tests::persistent_state;
use super::historical_append_tests::reopen;
use super::*;
use pretty_assertions::assert_eq;

struct CreditIntent {
    predecessor: Digest32,
    batch: CreditAllocationBatchV1,
    evidence: SignedLearningEvidenceV1,
}

impl CreditIntent {
    fn append(
        &self,
        writer: &mut LedgerWriter,
        now: u64,
    ) -> Result<AppendReceipt, ProductionLedgerError> {
        writer.append_credit_batch(self.predecessor, self.batch.clone(), &self.evidence, now)
    }

    fn query(
        &self,
        writer: &LedgerWriter,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError> {
        writer.historical_credit_receipt(self.predecessor, &self.batch, &self.evidence)
    }
}

fn prepare_credit(writer: &mut LedgerWriter) -> CreditIntent {
    let decision = decision();
    let generator = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&decision)),
    );
    let first = must(writer.append_decision(Digest32::ZERO, decision, &generator, /*now*/ 50));
    let terminal = outcome(
        "credit-terminal",
        "outcome-2",
        /*predecessor*/ None,
        /*value*/ 120,
    );
    let observer = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&terminal),
    );
    let second =
        must(writer.append_outcome(first.chain_digest, terminal, &observer, /*now*/ 50));
    let batch = credit_batch();
    let finalized = must(finalize_credit_batch(batch.clone(), /*now*/ 50));
    let evidence = sign(
        writer.verifier(),
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&batch, finalized.batch_digest),
    );
    CreditIntent {
        predecessor: second.chain_digest,
        batch,
        evidence,
    }
}

#[test]
fn acknowledged_credit_reconciles_exact_original_without_writes() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = prepare_credit(&mut writer);
    let receipt = must(intent.append(&mut writer, /*now*/ 50));
    let expected = Some(expected_history(
        &writer,
        &receipt,
        HistoricalAppendStateV1::WitnessAcknowledged,
    ));
    let before = persistent_state(&mut writer);
    assert_eq!(must(intent.query(&writer)), expected);
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    assert_eq!(must(intent.query(&writer)), expected);
    assert_eq!(must(intent.query(&writer)), expected);
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn expired_or_revoked_allocator_does_not_erase_exact_history() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = prepare_credit(&mut writer);
    let receipt = must(intent.append(&mut writer, /*now*/ 50));
    let before = persistent_state(&mut writer);
    let expected = Some(expected_history(
        &writer,
        &receipt,
        HistoricalAppendStateV1::WitnessAcknowledged,
    ));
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
    must(writer.rotate_trust(&root, signed, /*now*/ 75));
    let finalized = must(finalize_credit_batch(intent.batch.clone(), /*now*/ 75));
    let rotated = sign(
        writer.verifier(),
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&intent.batch, finalized.batch_digest),
    );
    assert!(matches!(
        writer.append_credit_batch(
            intent.predecessor,
            intent.batch.clone(),
            &rotated,
            /*now*/ 75,
        ),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::Revoked
        ))
    ));
    assert_eq!(must(intent.query(&writer)), expected);
    assert!(matches!(
        intent.append(&mut writer, /*now*/ 101),
        Err(ProductionLedgerError::Causal(
            CausalV2Error::AuthenticationWindow
        ))
    ));
    assert_eq!(must(intent.query(&writer)), expected);
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_handles_absence_wrong_event_and_canonical_order() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let mut intent = prepare_credit(&mut writer);
    let original = persistent_state(&mut writer);
    assert_eq!(must(intent.query(&writer)), None);
    let mut wrong = intent.batch.clone();
    for record in ["decision-record", "credit-terminal"] {
        wrong.batch_id = id(record);
        assert!(matches!(
            writer.historical_credit_receipt(intent.predecessor, &wrong, &intent.evidence),
            Err(ProductionLedgerError::Binding("historical credit type"))
        ));
    }
    assert_eq!(persistent_state(&mut writer), original);
    let receipt = must(intent.append(&mut writer, /*now*/ 50));
    let before = persistent_state(&mut writer);
    intent.batch.allocations.reverse();
    assert_eq!(
        must(intent.query(&writer)),
        Some(expected_history(
            &writer,
            &receipt,
            HistoricalAppendStateV1::WitnessAcknowledged,
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_rejects_changed_original_identity_and_fields() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = prepare_credit(&mut writer);
    must(intent.append(&mut writer, /*now*/ 50));
    let before = persistent_state(&mut writer);
    assert!(
        writer
            .historical_credit_receipt(Digest32::ZERO, &intent.batch, &intent.evidence)
            .is_err()
    );
    let edits: &[fn(&mut CreditAllocationBatchV1)] = &[
        |b| b.episode_id = id("other-episode"),
        |b| b.outcome_id = id("other-outcome"),
        |b| b.allocator.principal_id = id("other-allocator"),
        |b| b.allocator.credential_chain_digest = digest("other-chain"),
        |b| b.allocator.signing_key_digest = digest("other-key"),
        |b| b.allocator.scope_digest = digest("other-scope"),
        |b| b.allocator.authority_epoch += 1,
        |b| b.allocator.authenticated_at += 1,
        |b| b.allocator.expires_at += 1,
        |b| b.support_digest = digest("other-support"),
        |b| b.finalized = false,
        |b| b.terminal_outcome = FixedQ32::from_raw(/*raw*/ 121),
        |b| b.allocations[0].target_id = id("other-artifact"),
        |b| b.allocations[0].target_id = id("artifact-b"),
        |b| b.allocations.clear(),
        |b| b.allocations = vec![b.allocations[0].clone(); 257],
        |b| {
            b.allocations[0].credit = FixedQ32::from_raw(/*raw*/ 61);
            b.allocations[1].credit = FixedQ32::from_raw(/*raw*/ 49);
        },
        |b| {
            b.allocations[0].credit = FixedQ32::from_raw(/*raw*/ 61);
            b.conservation_residual = FixedQ32::from_raw(/*raw*/ 9);
        },
    ];
    for edit in edits {
        let mut batch = intent.batch.clone();
        edit(&mut batch);
        assert!(
            writer
                .historical_credit_receipt(intent.predecessor, &batch, &intent.evidence)
                .is_err()
        );
    }
    let edits: &[fn(&mut SignedLearningEvidenceV1)] = &[
        |e| e.evidence_id = id("other-evidence"),
        |e| e.principal_id = id("other-principal"),
        |e| e.role = LearningEvidenceRoleV1::Observer,
        |e| e.trust_digest = digest("other-trust"),
        |e| e.scope_digest = digest("other-scope"),
        |e| e.objective_digest = digest("other-objective"),
        |e| e.authority_epoch += 1,
        |e| e.issued_at += 1,
        |e| e.expires_at += 1,
        |e| e.payload_digest = digest("other-payload"),
        |e| e.signature[0] ^= 1,
    ];
    for edit in edits {
        let mut evidence = intent.evidence.clone();
        edit(&mut evidence);
        assert!(
            writer
                .historical_credit_receipt(intent.predecessor, &intent.batch, &evidence)
                .is_err()
        );
    }
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_reports_committed_unacknowledged_without_advancing_witness() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = prepare_credit(&mut writer);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ true);
    let committed = match intent.append(&mut writer, /*now*/ 50) {
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
        other => panic!("expected witness failure after committing credit, got {other:?}"),
    };
    let poisoned = persistent_state(&mut writer);
    assert_eq!(poisoned.3, Err(DurableLedgerError::Poisoned));
    assert!(matches!(
        intent.query(&writer),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    assert_eq!(persistent_state(&mut writer), poisoned);
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    let before = persistent_state(&mut writer);
    assert_eq!(before.0, poisoned.0);
    assert_eq!(before.1, poisoned.1);
    assert_eq!(must(writer.witness_frontier()).anchor.sequence, 2);
    assert_eq!(must(writer.snapshot()).records().len(), 3);
    let expected = Some(expected_history(
        &writer,
        &committed,
        HistoricalAppendStateV1::LedgerCommittedUnacknowledged,
    ));
    assert_eq!(must(intent.query(&writer)), expected);
    assert_eq!(must(intent.query(&writer)), expected);
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_rejects_witness_rollback_and_poison() {
    let fixture = Fixture::new();
    let other = Fixture::new();
    let mut writer = fixture.writer();
    let intent = prepare_credit(&mut writer);
    must(intent.append(&mut writer, /*now*/ 50));
    // In this isolated test owner a fresh empty witness is three records
    // behind the live ledger. Neither its lookup nor a missing-ID lookup can
    // report an ordinary absence. The poisoned case uses real failed I/O above.
    writer.witness = must(LedgerWitnessStore::create(other.file("witness"), binding()));
    let before = persistent_state(&mut writer);
    assert!(matches!(
        intent.query(&writer),
        Err(ProductionLedgerError::WitnessLag)
    ));
    let mut absent = intent.batch.clone();
    absent.batch_id = id("missing-credit");
    assert!(matches!(
        writer.historical_credit_receipt(intent.predecessor, &absent, &intent.evidence),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(persistent_state(&mut writer), before);
}
