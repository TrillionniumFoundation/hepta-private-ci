//! Real durable credit appends and exact historical reconciliation.
//! Test signing keys come only from the existing production-owner fixture.

use super::*;
use pretty_assertions::assert_eq;

#[derive(Clone)]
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
    let evidence = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&decision)),
    );
    let decision =
        must(writer.append_decision(Digest32::ZERO, decision, &evidence, /*now*/ 50));
    let batch = credit_batch();
    let terminal = outcome(
        "credit-terminal-record",
        batch.outcome_id.as_str(),
        /*predecessor*/ None,
        batch.terminal_outcome.raw(),
    );
    let evidence = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&terminal),
    );
    let terminal =
        must(writer.append_outcome(decision.chain_digest, terminal, &evidence, /*now*/ 50));
    let finalized = must(finalize_credit_batch(batch.clone(), /*now*/ 50));
    let evidence = sign(
        writer.verifier(),
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&batch, finalized.batch_digest),
    );
    CreditIntent {
        predecessor: terminal.chain_digest,
        batch,
        evidence,
    }
}

enum WitnessAccess {
    ReadWrite,
    #[cfg(unix)]
    ReadOnly,
}

fn reopen(fixture: &Fixture, access: WitnessAccess) -> LedgerWriter {
    let file = match access {
        WitnessAccess::ReadWrite => fixture.file("witness"),
        #[cfg(unix)]
        WitnessAccess::ReadOnly => must(File::open(fixture.root.join("witness"))),
    };
    let witness = must(LedgerWitnessStore::recover(file, binding()));
    let frontier = must(witness.frontier());
    let ledger = must(DurableLedger::recover(
        fixture.file("ledger"),
        binding(),
        /*max_records*/ 64,
        LedgerRecovery::Acknowledged(frontier.anchor),
    ));
    let directory = fixture.directory();
    must(LedgerWriter::from_durable(
        ledger,
        witness,
        activated_trust(),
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
        panic!("credit history fixture requires the durable owner");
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
fn acknowledged_credit_reconciles_exact_original_without_writes() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = prepare_credit(&mut writer);
    let append = must(intent.append(&mut writer, /*now*/ 50));
    let before = persistent_state(&mut writer);
    let expected = expected_history(
        &writer,
        &append,
        HistoricalAppendStateV1::WitnessAcknowledged,
    );
    assert_eq!(must(intent.query(&writer)), Some(expected.clone()));
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);
    let mut writer = reopen(&fixture, WitnessAccess::ReadWrite);
    assert_eq!(persistent_state(&mut writer), before);
    for _ in 0..3 {
        assert_eq!(must(intent.query(&writer)), Some(expected.clone()));
    }
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn expired_or_revoked_allocator_does_not_erase_exact_history() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = prepare_credit(&mut writer);
    let append = must(intent.append(&mut writer, /*now*/ 50));
    let before = persistent_state(&mut writer);
    assert!(matches!(
        intent.append(&mut writer, /*now*/ 101),
        Err(ProductionLedgerError::Causal(
            CausalV2Error::AuthenticationWindow
        ))
    ));
    assert_eq!(
        must(intent.query(&writer)),
        Some(expected_history(
            &writer,
            &append,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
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
        if signer.principal.principal_id == id("allocator") {
            signer.revoked_at = Some(60);
        }
    }
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("historical-credit-revoked"),
            generation: 2,
            effective_at: 70,
            trust: revoked,
        },
        root_id: root.root_id.clone(),
        issued_at: 65,
        expires_at: 90,
        signature: [0; 64],
    };
    distribution.signature = root_key
        .sign(&must(distribution.signing_bytes()))
        .to_bytes();
    must(writer.rotate_trust(&root, distribution, /*now*/ 75));
    let finalized = must(finalize_credit_batch(intent.batch.clone(), /*now*/ 75));
    let mut fresh = intent.clone();
    fresh.evidence = sign(
        writer.verifier(),
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&intent.batch, finalized.batch_digest),
    );
    assert!(matches!(
        fresh.append(&mut writer, /*now*/ 75),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::Revoked
        ))
    ));
    assert_eq!(
        must(intent.query(&writer)),
        Some(expected_history(
            &writer,
            &append,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert!(fresh.query(&writer).is_err());
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_rejects_changed_original_identity_and_fields() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = prepare_credit(&mut writer);
    must(intent.append(&mut writer, /*now*/ 50));
    let before = persistent_state(&mut writer);
    let batch_edits: &[fn(&mut CreditAllocationBatchV1)] = &[
        |b| b.episode_id = id("other-episode"),
        |b| b.outcome_id = id("other-outcome"),
        |b| b.allocator.principal_id = id("other-allocator"),
        |b| b.allocator.credential_chain_digest = digest("other-credential"),
        |b| b.allocator.signing_key_digest = digest("other-key"),
        |b| b.allocator.scope_digest = digest("other-scope"),
        |b| b.allocator.authority_epoch += 1,
        |b| b.allocator.authenticated_at += 1,
        |b| b.allocator.expires_at += 1,
        |b| b.terminal_outcome = FixedQ32::from_raw(/*raw*/ 121),
        |b| b.allocations[0].target_id = id("other-target"),
        |b| b.allocations[0].credit = FixedQ32::from_raw(/*raw*/ 61),
        |b| b.conservation_residual = FixedQ32::from_raw(/*raw*/ 11),
        |b| b.support_digest = digest("other-support"),
        |b| b.finalized = false,
        |b| b.allocations.clear(),
        |b| b.allocations.push(b.allocations[0].clone()),
        |b| {
            b.allocations
                .resize(/*new_len*/ 257, b.allocations[0].clone())
        },
        |b| {
            b.allocations[0].credit = FixedQ32::from_raw(/*raw*/ 61);
            b.conservation_residual = FixedQ32::from_raw(/*raw*/ 9);
        },
    ];
    for edit in batch_edits {
        let mut changed = intent.clone();
        edit(&mut changed.batch);
        assert!(changed.query(&writer).is_err());
        assert_eq!(persistent_state(&mut writer), before);
    }
    let evidence_edits: &[fn(&mut SignedLearningEvidenceV1)] = &[
        |e| e.evidence_id = id("other-evidence"),
        |e| e.principal_id = id("other-principal"),
        |e| e.role = LearningEvidenceRoleV1::Generator,
        |e| e.trust_digest = digest("other-trust"),
        |e| e.scope_digest = digest("other-scope"),
        |e| e.objective_digest = digest("other-objective"),
        |e| e.authority_epoch += 1,
        |e| e.issued_at += 1,
        |e| e.expires_at += 1,
        |e| e.payload_digest = digest("other-payload"),
        |e| e.signature[0] ^= 1,
    ];
    for edit in evidence_edits {
        let mut changed = intent.clone();
        edit(&mut changed.evidence);
        assert!(changed.query(&writer).is_err());
        assert_eq!(persistent_state(&mut writer), before);
    }
    let mut resigned = intent.clone();
    resigned.evidence.evidence_id = id("valid-new-credit-evidence");
    resigned.evidence.signature = SigningKey::from_bytes(&[3; 32])
        .sign(&resigned.evidence.signing_bytes())
        .to_bytes();
    let finalized = must(finalize_credit_batch(intent.batch.clone(), /*now*/ 50));
    must(writer.verifier().verify(
        LearningEvidenceRoleV1::CreditAllocator,
        &resigned.evidence,
        &credit_batch_signing_payload_v2(&intent.batch, finalized.batch_digest),
        /*now*/ 50,
    ));
    assert!(resigned.query(&writer).is_err());
    assert_eq!(persistent_state(&mut writer), before);
}

#[cfg(unix)]
#[test]
fn credit_history_reports_committed_unacknowledged_without_advancing_witness() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = prepare_credit(&mut writer);
    drop(writer);
    let mut writer = reopen(&fixture, WitnessAccess::ReadOnly);
    let committed = match intent.append(&mut writer, /*now*/ 50) {
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
        other => panic!("read-only witness must fail after real credit commit: {other:?}"),
    };
    let poisoned = persistent_state(&mut writer);
    assert_eq!(poisoned.3, Err(DurableLedgerError::Poisoned));
    assert!(matches!(
        intent.query(&writer),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    assert_eq!(persistent_state(&mut writer), poisoned);
    drop(writer);
    let mut writer = reopen(&fixture, WitnessAccess::ReadWrite);
    let before = persistent_state(&mut writer);
    assert_eq!(
        (before.0.clone(), before.1.clone()),
        (poisoned.0, poisoned.1)
    );
    assert_eq!(
        must(intent.query(&writer)),
        Some(expected_history(
            &writer,
            &committed,
            HistoricalAppendStateV1::LedgerCommittedUnacknowledged,
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_rejects_witness_rollback() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let original_witness = persistent_state(&mut writer).1;
    let intent = prepare_credit(&mut writer);
    must(intent.append(&mut writer, /*now*/ 50));
    // Fault injection replaces only the witness with a real recovered prefix.
    // The learning ledger and the committed credit remain the actual owner data.
    must(fs::write(
        fixture.root.join("rolled-back-witness"),
        original_witness,
    ));
    writer.witness = must(LedgerWitnessStore::recover(
        fixture.file("rolled-back-witness"),
        binding(),
    ));
    let before = persistent_state(&mut writer);
    assert!(matches!(
        intent.query(&writer),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_handles_absence_wrong_event_and_canonical_order() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = prepare_credit(&mut writer);
    let append = must(intent.append(&mut writer, /*now*/ 50));
    let before = persistent_state(&mut writer);
    let mut absent = intent.clone();
    absent.batch.batch_id = id("never-committed-credit");
    assert_eq!(must(absent.query(&writer)), None);
    for record_id in ["decision-record", "credit-terminal-record"] {
        let mut wrong_type = intent.clone();
        wrong_type.batch.batch_id = id(record_id);
        assert!(wrong_type.query(&writer).is_err());
    }
    let mut wrong_predecessor = intent.clone();
    wrong_predecessor.predecessor = Digest32::ZERO;
    assert!(wrong_predecessor.query(&writer).is_err());
    let mut reordered = intent.clone();
    reordered.batch.allocations.reverse();
    assert_eq!(
        must(reordered.query(&writer)),
        Some(expected_history(
            &writer,
            &append,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    let replay = must(reordered.append(&mut writer, /*now*/ 50));
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(replay.chain_digest, append.chain_digest);
    assert_eq!(persistent_state(&mut writer), before);
}
