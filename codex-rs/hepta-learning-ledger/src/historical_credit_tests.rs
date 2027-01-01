//! Existing test roles, real owner appends, real durable files and witness.
//! No external adoption, fresh evidence or authority follows from history.

use super::*;
use pretty_assertions::assert_eq;

const ADMITTED: u64 = 50;

struct Intent {
    predecessor: Digest32,
    batch: CreditAllocationBatchV1,
    evidence: SignedLearningEvidenceV1,
}

impl Intent {
    fn read(
        &self,
        owner: &LedgerWriter,
    ) -> Result<Option<HistoricalAppendReceiptV1>, ProductionLedgerError> {
        owner.historical_credit_receipt(self.predecessor, &self.batch, &self.evidence)
    }

    fn write(
        &self,
        owner: &mut LedgerWriter,
        now: u64,
    ) -> Result<AppendReceipt, ProductionLedgerError> {
        owner.append_credit_batch(self.predecessor, self.batch.clone(), &self.evidence, now)
    }
}

fn allocation_signature(
    owner: &LedgerWriter,
    batch: &CreditAllocationBatchV1,
    now: u64,
) -> SignedLearningEvidenceV1 {
    let canonical = must(finalize_credit_batch(batch.clone(), now));
    assert!(!canonical.authority.grants_any());
    sign(
        owner.verifier(),
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(batch, canonical.batch_digest),
    )
}

fn admitted_outcome(owner: &mut LedgerWriter) -> Intent {
    let episode = append_episode(owner);
    let batch = credit_batch();
    let corrected = outcome(
        "outcome-record-2",
        batch.outcome_id.as_str(),
        Some(episode.outcome.outcome_id.as_str()),
        batch.terminal_outcome.raw(),
    );
    let observer = sign(
        owner.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&corrected),
    );
    let receipt = must(owner.append_outcome(
        episode.outcome_receipt.chain_digest,
        corrected,
        &observer,
        ADMITTED,
    ));
    let evidence = allocation_signature(owner, &batch, ADMITTED);
    Intent {
        predecessor: receipt.chain_digest,
        batch,
        evidence,
    }
}

#[test]
fn acknowledged_credit_reconciles_exact_original_without_writes() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = admitted_outcome(&mut writer);
    let append = must(intent.write(&mut writer, ADMITTED));
    assert_eq!(append.disposition, AppendDisposition::Appended);
    let before = persistent_state(&mut writer);
    let expected = expected_history(
        &writer,
        &append,
        HistoricalAppendStateV1::WitnessAcknowledged,
    );
    assert_eq!(must(intent.read(&writer)).as_ref(), Some(&expected));
    assert_eq!(persistent_state(&mut writer), before);
    drop(writer);

    let mut recovered = reopen(&fixture, /*readonly_witness*/ false);
    assert_eq!(persistent_state(&mut recovered), before);
    let trust = recovered.trust_distribution_digest();
    for _ in 0..3 {
        assert_eq!(must(intent.read(&recovered)).as_ref(), Some(&expected));
    }
    assert_eq!(recovered.trust_distribution_digest(), trust);
    assert_eq!(persistent_state(&mut recovered), before);
}

#[test]
fn expired_or_revoked_allocator_does_not_erase_exact_history() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = admitted_outcome(&mut writer);
    let append = must(intent.write(&mut writer, ADMITTED));
    let before = persistent_state(&mut writer);
    let expected = expected_history(
        &writer,
        &append,
        HistoricalAppendStateV1::WitnessAcknowledged,
    );
    assert_eq!(must(intent.read(&writer)).as_ref(), Some(&expected));
    drop(writer);

    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    let root_key = trust_root_key();
    let root = LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: digest("scope"),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut next = trust();
    for signer in &mut next.signers {
        if signer.principal.principal_id == intent.batch.allocator.principal_id {
            signer.revoked_at = Some(60);
        }
    }
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("allocator-revoked"),
            generation: 2,
            effective_at: 70,
            trust: next,
        },
        root_id: root.root_id.clone(),
        issued_at: 65,
        expires_at: 90,
        signature: [0; 64],
    };
    signed.signature = root_key.sign(&must(signed.signing_bytes())).to_bytes();
    let current = must(writer.rotate_trust(&root, signed, /*now*/ 75));
    let fresh = allocation_signature(&writer, &intent.batch, /*now*/ 75);
    assert!(matches!(
        writer.append_credit_batch(
            intent.predecessor,
            intent.batch.clone(),
            &fresh,
            /*now*/ 75
        ),
        Err(ProductionLedgerError::Evidence(
            SignedEvidenceError::Revoked
        ))
    ));
    assert!(
        writer
            .historical_credit_receipt(intent.predecessor, &intent.batch, &fresh)
            .is_err()
    );
    assert_eq!(must(intent.read(&writer)).as_ref(), Some(&expected));
    let expired = intent.batch.allocator.expires_at + 1;
    assert!(matches!(
        intent.write(&mut writer, expired),
        Err(ProductionLedgerError::Causal(
            CausalV2Error::AuthenticationWindow
        ))
    ));
    assert_eq!(must(intent.read(&writer)).as_ref(), Some(&expected));
    assert_eq!(writer.trust_distribution_digest(), current);
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_handles_absence_wrong_event_and_canonical_order() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let mut intent = admitted_outcome(&mut writer);
    let before = persistent_state(&mut writer);
    assert_eq!(must(intent.read(&writer)), None);
    let mut different_kind = intent.batch.clone();
    different_kind.batch_id = id("outcome-record-2");
    assert!(matches!(
        writer.historical_credit_receipt(intent.predecessor, &different_kind, &intent.evidence),
        Err(ProductionLedgerError::Binding("historical credit type"))
    ));
    assert_eq!(persistent_state(&mut writer), before);
    let append = must(intent.write(&mut writer, ADMITTED));
    let after = persistent_state(&mut writer);
    intent.batch.allocations.reverse();
    assert_eq!(
        must(intent.read(&writer)),
        Some(expected_history(
            &writer,
            &append,
            HistoricalAppendStateV1::WitnessAcknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), after);
}

#[test]
fn credit_history_rejects_changed_original_identity_and_fields() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = admitted_outcome(&mut writer);
    must(intent.write(&mut writer, ADMITTED));
    let before = persistent_state(&mut writer);
    assert!(
        writer
            .historical_credit_receipt(Digest32::ZERO, &intent.batch, &intent.evidence)
            .is_err()
    );
    let variants: &[fn(&mut CreditAllocationBatchV1)] = &[
        |b| b.episode_id = id("another-episode"),
        |b| b.outcome_id = id("another-outcome"),
        |b| b.allocator.principal_id = id("other-allocator"),
        |b| b.allocator.credential_chain_digest = digest("different-credential"),
        |b| b.allocator.signing_key_digest = digest("different-identity"),
        |b| b.allocator.scope_digest = digest("different-scope"),
        |b| b.allocator.authority_epoch += 1,
        |b| b.allocator.authenticated_at += 1,
        |b| b.allocator.expires_at += 1,
        |b| b.support_digest = digest("other-support"),
        |b| b.terminal_outcome = FixedQ32::ZERO,
        |b| b.conservation_residual = FixedQ32::ZERO,
        |b| b.finalized = false,
        |b| b.allocations[0].target_id = id("other-artifact"),
        |b| b.allocations[0].credit = FixedQ32::ZERO,
        |b| b.allocations[0].target_id = b.allocations[1].target_id.clone(),
        |b| b.allocations.clear(),
        |b| {
            b.allocations
                .resize(/*new_len*/ 257, b.allocations[0].clone())
        },
        |b| {
            b.allocations[0].credit = FixedQ32::from_raw(50);
            b.allocations[1].credit = FixedQ32::from_raw(60);
        },
    ];
    for change in variants {
        let mut batch = intent.batch.clone();
        change(&mut batch);
        assert!(
            writer
                .historical_credit_receipt(intent.predecessor, &batch, &intent.evidence)
                .is_err()
        );
    }
    let mut other = intent.evidence.clone();
    other.evidence_id = id("another-attestation");
    assert!(
        writer
            .historical_credit_receipt(intent.predecessor, &intent.batch, &other)
            .is_err()
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_reports_committed_unacknowledged_without_advancing_witness() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let intent = admitted_outcome(&mut writer);
    let witness_before = must(writer.witness_frontier());
    drop(writer);
    let mut writer = reopen(&fixture, /*readonly_witness*/ true);
    let append = match intent.write(&mut writer, ADMITTED) {
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
        other => panic!("read-only witness must leave a committed credit: {other:?}"),
    };
    let poisoned = persistent_state(&mut writer);
    assert!(matches!(
        intent.read(&writer),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    assert_eq!(persistent_state(&mut writer), poisoned);
    drop(writer);

    let mut writer = reopen(&fixture, /*readonly_witness*/ false);
    let before = persistent_state(&mut writer);
    assert_eq!(before.0, poisoned.0);
    assert_eq!(before.1, poisoned.1);
    assert_eq!(must(writer.witness_frontier()), witness_before);
    assert_eq!(
        must(intent.read(&writer)),
        Some(expected_history(
            &writer,
            &append,
            HistoricalAppendStateV1::LedgerCommittedUnacknowledged
        ))
    );
    assert_eq!(persistent_state(&mut writer), before);
}

#[test]
fn credit_history_requires_the_existing_owner_witness_cut() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let old = must(writer.witness_frontier());
    let intent = admitted_outcome(&mut writer);
    must(intent.write(&mut writer, ADMITTED));
    let before = persistent_state(&mut writer);
    let current = must(writer.witness_frontier());
    let records = must(writer.records());
    assert!(matches!(
        validate_witness_state(&records, current, old),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(must(validate_witness_state(&records, current, current)), 0);
    assert_eq!(persistent_state(&mut writer), before);
}

#[path = "historical_credit_main_tests.rs"]
mod current_main;
