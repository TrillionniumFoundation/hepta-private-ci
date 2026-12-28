//! Credit reconciliation uses the same durable files and qualification-only
//! signing fixtures as Decision and Outcome reconciliation.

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
    fn prepare(writer: &mut LedgerWriter) -> Self {
        let request = decision();
        let proof = sign(
            writer.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &must(decision_signing_payload_v2(&request)),
        );
        let first = must(writer.append_decision(Digest32::ZERO, request, &proof, 50));
        let reward = outcome("outcome-record-2", "outcome-2", None, 120);
        let observation = sign(
            writer.verifier(),
            "observer",
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&reward),
        );
        let last = must(writer.append_outcome(first.chain_digest, reward, &observation, 50));
        let mut batch = credit_batch();
        batch.allocations.reverse();
        let receipt = must(finalize_credit_batch(batch.clone(), 50));
        let evidence = sign(
            writer.verifier(),
            "allocator",
            LearningEvidenceRoleV1::CreditAllocator,
            &credit_batch_signing_payload_v2(&batch, receipt.batch_digest),
        );
        Self {
            predecessor: last.chain_digest,
            batch,
            evidence,
        }
    }

    fn append(
        &self,
        writer: &mut LedgerWriter,
        now: u64,
    ) -> Result<AppendReceipt, ProductionLedgerError> {
        writer.append_credit_batch(self.predecessor, self.batch.clone(), &self.evidence, now)
    }

    fn read(
        &self,
        writer: &LedgerWriter,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError> {
        writer.historical_credit_receipt(self.predecessor, &self.batch, &self.evidence)
    }

    fn check_ack(&self, writer: &mut LedgerWriter, original: &AppendReceipt) {
        let before = persistent_state(writer);
        let expected = expected_history(
            writer,
            original,
            HistoricalAppendStateV1::WitnessAcknowledged,
        );
        assert_eq!(must(self.read(writer)), Some(expected));
        assert_eq!(persistent_state(writer), before);
    }
}

#[test]
fn acknowledged_credit_reconciles_exact_original_without_writes() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = CreditIntent::prepare(&mut writer);
    let committed = must(intent.append(&mut writer, 50));
    intent.check_ack(&mut writer, &committed);
    let before = persistent_state(&mut writer);
    drop(writer);
    let mut recovered = reopen(&fixture, /*readonly_witness*/ false);
    intent.check_ack(&mut recovered, &committed);
    assert_eq!(persistent_state(&mut recovered), before);
}

#[test]
fn credit_history_handles_absence_wrong_event_and_canonical_order() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let mut intent = CreditIntent::prepare(&mut writer);
    let before = persistent_state(&mut writer);
    assert_eq!(must(intent.read(&writer)), None);
    let mut wrong = intent.batch.clone();
    wrong.batch_id = id("outcome-record-2");
    assert!(matches!(
        writer.historical_credit_receipt(intent.predecessor, &wrong, &intent.evidence),
        Err(ProductionLedgerError::Binding("historical Credit type"))
    ));
    assert_eq!(persistent_state(&mut writer), before);
    let committed = must(intent.append(&mut writer, 50));
    intent.batch.allocations.reverse();
    intent.check_ack(&mut writer, &committed);
    intent.batch.batch_id = id("different-credit-batch");
    let after = persistent_state(&mut writer);
    assert_eq!(must(intent.read(&writer)), None);
    assert_eq!(persistent_state(&mut writer), after);
}

#[test]
fn credit_history_rejects_changed_original_identity_and_fields() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = CreditIntent::prepare(&mut writer);
    let original = must(intent.append(&mut writer, 50));
    let before = persistent_state(&mut writer);
    assert!(
        writer
            .historical_credit_receipt(original.chain_digest, &intent.batch, &intent.evidence)
            .is_err()
    );
    let variants: &[fn(&mut CreditAllocationBatchV1)] = &[
        |b| b.episode_id = id("episode-b"),
        |b| b.outcome_id = id("outcome-b"),
        |b| b.allocator.principal_id = id("other"),
        |b| b.allocator.credential_chain_digest = digest("other-credential"),
        |b| b.allocator.signing_key_digest = digest("other-key"),
        |b| b.allocator.scope_digest = digest("other-scope"),
        |b| b.allocator.authority_epoch += 1,
        |b| b.allocator.authenticated_at += 1,
        |b| b.allocator.expires_at += 1,
        |b| b.allocations[0].target_id = id("artifact-z"),
        |b| b.allocations[0].credit = FixedQ32::from_raw(51),
        |b| b.conservation_residual = FixedQ32::from_raw(12),
        |b| {
            b.terminal_outcome = FixedQ32::from_raw(121);
            b.conservation_residual = FixedQ32::from_raw(11);
        },
        |b| {
            b.allocations[0].credit = FixedQ32::from_raw(51);
            b.allocations[1].credit = FixedQ32::from_raw(59);
        },
        |b| b.support_digest = digest("other-support"),
        |b| b.support_digest = Digest32::ZERO,
        |b| b.finalized = false,
        |b| b.allocations.clear(),
        |b| b.allocations[0].target_id = b.allocations[1].target_id.clone(),
        |b| b.allocations.resize(257, b.allocations[0].clone()),
    ];
    for (index, change) in variants.iter().enumerate() {
        let mut altered = intent.batch.clone();
        change(&mut altered);
        assert!(
            writer
                .historical_credit_receipt(intent.predecessor, &altered, &intent.evidence)
                .is_err(),
            "batch {index}"
        );
    }
    let evidence_changes: &[fn(&mut SignedLearningEvidenceV1)] = &[
        |e| e.role = LearningEvidenceRoleV1::Observer,
        |e| e.principal_id = id("other"),
        |e| e.payload_digest = digest("other-payload"),
        |e| e.trust_digest = digest("other-trust"),
        |e| e.signature[0] ^= 1,
        |e| e.evidence_id = id("later-observation"),
    ];
    for (index, change) in evidence_changes.iter().enumerate() {
        let mut evidence = intent.evidence.clone();
        change(&mut evidence);
        assert!(
            writer
                .historical_credit_receipt(intent.predecessor, &intent.batch, &evidence)
                .is_err(),
            "evidence {index}"
        );
    }
    assert_eq!(persistent_state(&mut writer), before);
    intent.check_ack(&mut writer, &original);
}

#[test]
fn expired_or_revoked_allocator_does_not_erase_exact_history() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = CreditIntent::prepare(&mut writer);
    let committed = must(intent.append(&mut writer, 50));
    let before = persistent_state(&mut writer);
    assert!(matches!(
        intent.append(&mut writer, 91),
        Err(ProductionLedgerError::Evidence(_))
    ));
    assert!(matches!(
        intent.append(&mut writer, 101),
        Err(ProductionLedgerError::Causal(
            CausalV2Error::AuthenticationWindow
        ))
    ));
    intent.check_ack(&mut writer, &committed);
    let root_key = trust_root_key();
    let root = LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: digest("scope"),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut revised = trust();
    for signer in &mut revised.signers {
        if signer.principal.principal_id == id("allocator") {
            signer.revoked_at = Some(60);
        }
    }
    let mut update = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("historical-credit-revocation"),
            generation: 2,
            effective_at: 70,
            trust: revised,
        },
        root_id: root.root_id.clone(),
        issued_at: 65,
        expires_at: 90,
        signature: [0; 64],
    };
    update.signature = root_key.sign(&must(update.signing_bytes())).to_bytes();
    must(writer.rotate_trust(&root, update, 75));
    let generation = writer.trust_generation();
    let trust_digest = writer.trust_distribution_digest();
    let credit = must(finalize_credit_batch(intent.batch.clone(), 75));
    let latest = sign(
        writer.verifier(),
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&intent.batch, credit.batch_digest),
    );
    assert!(matches!(
        writer.append_credit_batch(intent.predecessor, intent.batch.clone(), &latest, 75),
        Err(ProductionLedgerError::Evidence(_))
    ));
    intent.check_ack(&mut writer, &committed);
    assert_eq!(writer.trust_generation(), generation);
    assert_eq!(writer.trust_distribution_digest(), trust_digest);
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_reports_committed_unacknowledged_without_advancing_witness() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = CreditIntent::prepare(&mut writer);
    let acknowledged = must(writer.witness_frontier());
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ true);
    let committed = match intent.append(&mut writer, 50) {
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
        other => panic!("expected an unacknowledged durable append, got {other:?}"),
    };
    let poisoned = persistent_state(&mut writer);
    assert_eq!(poisoned.3, Err(DurableLedgerError::Poisoned));
    assert!(matches!(
        intent.read(&writer),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    assert_eq!(persistent_state(&mut writer), poisoned);
    drop(writer);
    for _ in 0..2 {
        let mut owner = reopen(&fixture, /*readonly_witness*/ false);
        let before = persistent_state(&mut owner);
        assert_eq!(before.0, poisoned.0);
        assert_eq!(before.1, poisoned.1);
        assert_eq!(before.3, Ok(acknowledged));
        let expected = expected_history(
            &owner,
            &committed,
            HistoricalAppendStateV1::LedgerCommittedUnacknowledged,
        );
        assert_eq!(must(intent.read(&owner)), Some(expected));
        assert_eq!(persistent_state(&mut owner), before);
    }
}

#[test]
fn credit_history_rejects_witness_rollback_and_poison() {
    let fixture = Fixture::new();
    let mut owner = fixture.writer();
    let intent = CreditIntent::prepare(&mut owner);
    let original = must(intent.append(&mut owner, 50));
    let initial = persistent_state(&mut owner);
    // Use a separate empty fixture with the same test binding. No persistent
    // file is truncated or restored by the query.
    let other = Fixture::new();
    let mut stale = other.writer();
    std::mem::swap(&mut owner.witness, &mut stale.witness);
    let before = persistent_state(&mut owner);
    assert!(matches!(
        intent.read(&owner),
        Err(ProductionLedgerError::WitnessLag)
    ));
    let mut absent = intent.batch.clone();
    absent.batch_id = id("not-in-ledger");
    assert!(matches!(
        owner.historical_credit_receipt(intent.predecessor, &absent, &intent.evidence),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(persistent_state(&mut owner), before);
    std::mem::swap(&mut owner.witness, &mut stale.witness);
    intent.check_ack(&mut owner, &original);
    assert_eq!(persistent_state(&mut owner), initial);
}
