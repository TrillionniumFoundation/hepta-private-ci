//! Production count admission and canonical boundary behavior.
use super::*;

fn boundary_batch(count: usize) -> CreditAllocationBatchV1 {
    let mut batch = credit_batch();
    batch.allocations = (0..count)
        .rev()
        .map(|index| CreditAllocationV1 {
            target_id: id(&format!("artifact-{index:03}")),
            credit: FixedQ32::from_raw(1),
        })
        .collect();
    batch.terminal_outcome = FixedQ32::from_raw(must(i64::try_from(count)));
    batch.conservation_residual = FixedQ32::ZERO;
    batch
}

#[test]
fn credit_cap_plus_one_precedes_allocator_validation_and_keeps_files_unchanged() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let before_frontier = must(writer.witness_frontier());
    let before_ledger = must(fs::read(fixture.root.join("ledger")));
    let before_witness = must(fs::read(fixture.root.join("witness")));
    let mut batch = boundary_batch(crate::causal_v2::MAX_CREDIT_ALLOCATIONS + 1);
    // Distinguishes early admission from the old allocator-first finalization.
    batch.allocator.expires_at = 49;
    let evidence = sign(
        writer.verifier(),
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        b"must-not-reach-evidence-validation",
    );
    assert!(matches!(
        writer.append_credit_batch(Digest32::ZERO, batch, &evidence, 50),
        Err(ProductionLedgerError::Causal(CausalV2Error::CreditLimit))
    ));
    assert!(must(writer.records()).is_empty());
    assert_eq!(must(writer.witness_frontier()), before_frontier);
    assert_eq!(must(fs::read(fixture.root.join("ledger"))), before_ledger);
    assert_eq!(must(fs::read(fixture.root.join("witness"))), before_witness);
}

#[test]
fn credit_exact_cap_preserves_canonical_digest_order_and_retry() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let request = decision();
    let evidence = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&request)),
    );
    let decision_receipt = must(writer.append_decision(Digest32::ZERO, request, &evidence, 50));
    let count = crate::causal_v2::MAX_CREDIT_ALLOCATIONS;
    let terminal = outcome(
        "outcome-record-cap",
        "outcome-2",
        None,
        must(i64::try_from(count)),
    );
    let evidence = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&terminal),
    );
    let outcome_receipt =
        must(writer.append_outcome(decision_receipt.chain_digest, terminal, &evidence, 50));
    let reverse = boundary_batch(count);
    let mut canonical = reverse.clone();
    canonical.allocations.reverse();
    let original_digest = must(finalize_credit_batch(reverse.clone(), 50)).batch_digest;
    assert_eq!(
        must(finalize_credit_batch(canonical.clone(), 50)).batch_digest,
        original_digest
    );
    let payload = credit_batch_signing_payload_v2(&reverse, original_digest);
    assert_eq!(
        credit_batch_signing_payload_v2(&canonical, original_digest),
        payload
    );
    let evidence = sign(
        writer.verifier(),
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        &payload,
    );
    let first =
        must(writer.append_credit_batch(outcome_receipt.chain_digest, reverse, &evidence, 50));
    let records = must(writer.records());
    let Some(last) = records.last() else {
        panic!("successful credit append must have a stored record");
    };
    let LedgerEvent::CreditBatchV2(stored) = &last.event else {
        panic!("last record must be the credit batch");
    };
    let actual_ids: Vec<_> = stored
        .allocations
        .iter()
        .map(|row| row.target_artifact_id.clone())
        .collect();
    let expected_ids: Vec<_> = canonical
        .allocations
        .iter()
        .map(|row| row.target_id.clone())
        .collect();
    assert_eq!(actual_ids, expected_ids);
    let frontier = must(writer.witness_frontier());
    let ledger_bytes = must(fs::read(fixture.root.join("ledger")));
    let witness_bytes = must(fs::read(fixture.root.join("witness")));
    let replay =
        must(writer.append_credit_batch(outcome_receipt.chain_digest, canonical, &evidence, 50));
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(replay.chain_digest, first.chain_digest);
    assert_eq!(must(writer.witness_frontier()), frontier);
    assert_eq!(must(fs::read(fixture.root.join("ledger"))), ledger_bytes);
    assert_eq!(must(fs::read(fixture.root.join("witness"))), witness_bytes);
}
