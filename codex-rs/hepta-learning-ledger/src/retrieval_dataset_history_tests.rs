use super::*;
use crate::HistoricalRetrievalDatasetLineageV1;
use crate::MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1;
use crate::production::retrieval_dataset_lineage::historical as codec;
use pretty_assertions::assert_eq;

fn stored(fixture: &RelationFixture) -> (crate::RetrievalDatasetLineageReceiptV1, Vec<u8>) {
    let (receipt, evaluator) = freeze(fixture);
    let bytes = must(HistoricalRetrievalDatasetLineageV1::encode(
        &receipt,
        &evaluator,
        &[fixture.claims.request()],
    ));
    (receipt, bytes)
}

#[test]
fn canonical_history_reopens_both_owners_and_revalidates_complete_original_prefix() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let (receipt, bytes) = stored(&fixture);
    let first_digest = Digest32::of_bytes(&bytes);
    // A real later independent Decision/Outcome advances the learning tail but
    // is outside the original prefix. It must not invalidate its complete set.
    let _later = append_observation(&mut fixture, "historical-later");
    let fixture = fixture.reopen();
    let physical = fixture.bytes();
    let history = must(HistoricalRetrievalDatasetLineageV1::decode(&bytes));
    assert_eq!(must(history.to_bytes()), bytes);
    assert_eq!(history.lineage_digest(), receipt.lineage_digest());
    assert_eq!(Digest32::of_bytes(&must(history.to_bytes())), first_digest);
    let admitted = must(fixture.learning.admit_retrieval_dataset_lineage_history_v1(
        &fixture.retrieval,
        &history,
        50,
    ));
    assert_eq!(admitted.receipt(), &receipt);
    assert_eq!(admitted.receipt().dataset(), receipt.dataset());
    assert_eq!(admitted.dataset_records().len(), 2);
    assert_eq!(admitted.relations().len(), 1);
    assert_eq!(admitted.verified_at(), 50);
    assert_eq!(
        history.relation_requests()[0].outcome,
        &fixture.claims.outcome
    );
    assert_eq!(
        history.relation_requests()[0].outcome_evidence,
        &fixture.claims.outcome_evidence
    );
    assert_eq!(
        history.relation_requests()[0].relation_evidence,
        &fixture.claims.relation_evidence
    );
    assert_eq!(fixture.bytes(), physical);
}

#[test]
fn framing_rejects_corruption_trailing_truncation_oversize_and_noncanonical_claims() {
    let fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let (_, bytes) = stored(&fixture);
    let physical = fixture.bytes();
    let mut corrupted = bytes.clone();
    let middle = corrupted.len() / 2;
    corrupted[middle] ^= 1;
    assert!(HistoricalRetrievalDatasetLineageV1::decode(&corrupted).is_err());
    let mut trailing = bytes.clone();
    trailing.push(0);
    assert!(HistoricalRetrievalDatasetLineageV1::decode(&trailing).is_err());
    assert!(HistoricalRetrievalDatasetLineageV1::decode(&bytes[..bytes.len() - 1]).is_err());
    assert!(
        HistoricalRetrievalDatasetLineageV1::decode(&vec![
            0;
            MAX_RETRIEVAL_DATASET_HISTORY_BYTES_V1
                + 1
        ])
        .is_err()
    );
    let domain = b"hepta.learning-ledger.retrieval-dataset-history.v1\0";
    let header = domain.len() + 8;
    let payload = &bytes[header..bytes.len() - 32];
    let mut whitespace = payload.to_vec();
    whitespace.push(b' ');
    let mut unknown = payload[..payload.len() - 1].to_vec();
    unknown.extend_from_slice(b",\"invented_current\":true}");
    let changed_version = must(String::from_utf8(payload.to_vec()))
        .replacen("\"schema_version\":1", "\"schema_version\":2", 1)
        .into_bytes();
    for changed in [whitespace, unknown, changed_version] {
        let mut frame = domain.to_vec();
        frame.extend_from_slice(&(changed.len() as u64).to_be_bytes());
        frame.extend_from_slice(&changed);
        let digest = Digest32::of_bytes(&frame);
        frame.extend_from_slice(digest.as_array());
        assert!(HistoricalRetrievalDatasetLineageV1::decode(&frame).is_err());
    }
    assert_eq!(fixture.bytes(), physical);
}

#[test]
fn decoded_history_cannot_rebind_either_original_owner_or_outlive_current_evidence() {
    let fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let (_, bytes) = stored(&fixture);
    let fixture = fixture.reopen();
    let history = must(HistoricalRetrievalDatasetLineageV1::decode(&bytes));
    let other_files = Fixture::new();
    let other = owner_writer(&other_files, digest("foreign-historical-owner"), false);
    let physical = fixture.bytes();
    assert!(
        fixture
            .learning
            .admit_retrieval_dataset_lineage_history_v1(&other, &history, 50)
            .is_err()
    );
    assert!(
        other
            .admit_retrieval_dataset_lineage_history_v1(&fixture.retrieval, &history, 50)
            .is_err()
    );
    // The original evidence expires at 90; successfully decoding historical
    // bytes does not extend the activated trust/Evaluator/Observer lifetime.
    assert!(
        fixture
            .learning
            .admit_retrieval_dataset_lineage_history_v1(&fixture.retrieval, &history, 101)
            .is_err()
    );
    assert_eq!(fixture.bytes(), physical);
}

#[test]
fn historical_receipt_does_not_revive_a_revoked_assignment_after_reopen() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let (_, bytes) = stored(&fixture);
    let predecessor = must(fixture.retrieval.witness_frontier())
        .anchor
        .chain_digest;
    must(fixture.retrieval.commit(
        predecessor,
        LedgerEvent::Revocation(crate::Revocation {
            record_id: id("history-revoke-assignment"),
            target_record_id: fixture.assignment.record_id.clone(),
            authority_id: id("fixture-authority"),
            reason_digest: digest("history-withdrawal"),
        }),
    ));
    let fixture = fixture.reopen();
    let physical = fixture.bytes();
    let history = must(HistoricalRetrievalDatasetLineageV1::decode(&bytes));
    assert!(
        fixture
            .learning
            .admit_retrieval_dataset_lineage_history_v1(&fixture.retrieval, &history, 50)
            .is_err()
    );
    assert_eq!(fixture.bytes(), physical);
}

#[test]
fn signed_subset_is_not_the_complete_original_v3_dataset_at_its_frontier() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let second = append_observation(&mut fixture, "history-second");
    let (plan, evaluator) = signed_plan(&fixture.learning);
    let full = must(fixture.learning.freeze_retrieval_dataset_lineage_v1(
        &fixture.retrieval,
        plan,
        &evaluator,
        &[fixture.claims.request(), second.request()],
        50,
    ));
    let original = full.dataset();
    assert_eq!(original.snapshot.source_record_digests.len(), 4);
    let mut subset = vec![
        full.source_footprint()[0].decision.event_digest,
        full.source_footprint()[0].outcome.event_digest,
    ];
    subset.sort_unstable();
    // An actual authorized Evaluator can sign this internally consistent subset.
    // The admission boundary must still derive all records at the real prefix.
    let hostile = must(crate::freeze_dataset_receipt_v3(
        DatasetFreezeRequestV1 {
            snapshot_id: original.snapshot.snapshot_id.clone(),
            producer: original.producer.clone(),
            ledger_head_digest: original.snapshot.ledger_head_digest,
            objective_digest: original.snapshot.objective_digest,
            eligible_frontier: original.snapshot.eligible_frontier,
            outcome_watermark: original.snapshot.outcome_watermark,
            correction_cut_digest: original.correction_cut_digest,
            revocation_cut_digest: original.revocation_cut_digest,
            inclusion_policy_digest: original.inclusion_policy_digest,
            source_record_digests: subset,
            pending_outcomes: 0,
            censored_outcomes: 0,
        },
        50,
    ));
    let signed = sign(
        fixture.learning.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &codec::original_payload_for_test(&hostile),
    );
    let bytes = must(codec::substituted_claim_for_test(
        &full,
        hostile,
        &[0],
        &signed,
        &[fixture.claims.request()],
    ));
    let fixture = fixture.reopen();
    let physical = fixture.bytes();
    let history = must(HistoricalRetrievalDatasetLineageV1::decode(&bytes));
    assert!(matches!(
        fixture.learning.admit_retrieval_dataset_lineage_history_v1(
            &fixture.retrieval,
            &history,
            50
        ),
        Err(ProductionLedgerError::Dataset(
            crate::DatasetReceiptError::LedgerSourceSetMismatch
        ))
    ));
    assert_eq!(fixture.bytes(), physical);
}

#[test]
fn same_sequence_chain_is_not_a_proof_of_an_unseen_witness_transition() {
    let fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let (_, bytes) = stored(&fixture);
    let history = must(HistoricalRetrievalDatasetLineageV1::decode(&bytes));
    let altered = must(codec::altered_witness_for_test(&history));
    let altered = must(HistoricalRetrievalDatasetLineageV1::decode(&altered));
    let physical = fixture.bytes();
    assert!(matches!(
        fixture.learning.admit_retrieval_dataset_lineage_history_v1(
            &fixture.retrieval,
            &altered,
            50
        ),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(fixture.bytes(), physical);
}

#[test]
fn historical_admission_does_not_repair_a_failed_witness_append() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let (_, bytes) = stored(&fixture);
    let history = must(HistoricalRetrievalDatasetLineageV1::decode(&bytes));
    let LedgerWriter {
        backend,
        witness,
        trust,
        outcome_clock,
        procedure_profiles,
    } = fixture.learning;
    drop(witness);
    let mut witness = must(LedgerWitnessStore::recover(
        fixture.learning_files.file("witness"),
        binding(),
    ));
    // Recovery must first synchronize the real owner. Inject only the later append.
    witness.use_append_file_for_test(must(File::open(
        fixture.learning_files.root.join("witness"),
    )));
    fixture.learning = LedgerWriter {
        backend,
        trust,
        witness,
        outcome_clock,
        procedure_profiles,
    };
    let mut other = decision();
    other.record_id = id("unacknowledged-history-decision");
    other.episode_id = id("unacknowledged-history-episode");
    let signed = sign(
        fixture.learning.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&other)),
    );
    let predecessor = must(fixture.learning.witness_frontier())
        .anchor
        .chain_digest;
    assert!(matches!(
        fixture
            .learning
            .append_decision(predecessor, other, &signed, 50),
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { .. })
    ));
    let physical = fixture.bytes();
    assert!(matches!(
        fixture.learning.admit_retrieval_dataset_lineage_history_v1(
            &fixture.retrieval,
            &history,
            50
        ),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    let LedgerWriter {
        backend,
        witness,
        trust,
        outcome_clock,
        procedure_profiles,
    } = fixture.learning;
    drop(witness);
    let mut witness = must(LedgerWitnessStore::recover(
        fixture.learning_files.file("witness"),
        binding(),
    ));
    // Recovery must first synchronize the real owner. Inject only the later append.
    witness.use_append_file_for_test(must(File::open(
        fixture.learning_files.root.join("witness"),
    )));
    fixture.learning = LedgerWriter {
        backend,
        trust,
        witness,
        outcome_clock,
        procedure_profiles,
    };
    // The original writer accepts one committed but unwitnessed tail record.
    // Recovering its independently durable witness does not erase the older,
    // acknowledged source prefix, or repair the later failed acknowledgment.
    let acknowledged = must(fixture.learning.witness_frontier());
    let unacknowledged = must(fixture.learning.backend.frontier());
    assert_eq!(
        unacknowledged.anchor.sequence,
        acknowledged.anchor.sequence + 1
    );
    assert!(must(
        fixture
            .learning
            .witness
            .has_acknowledged_frontier(acknowledged)
    ));
    assert!(!must(
        fixture
            .learning
            .witness
            .has_acknowledged_frontier(unacknowledged)
    ));
    let admitted = must(fixture.learning.admit_retrieval_dataset_lineage_history_v1(
        &fixture.retrieval,
        &history,
        50,
    ));
    assert_eq!(
        admitted.receipt().lineage_digest(),
        history.lineage_digest()
    );
    assert_eq!(admitted.learning_witness(), acknowledged);
    // A new full-prefix freeze includes that unwitnessed Decision and must
    // still fail. Admitting old historical claims cannot promote the tail.
    let (plan, evidence) = signed_plan(&fixture.learning);
    assert!(matches!(
        fixture.learning.freeze_retrieval_dataset_lineage_v1(
            &fixture.retrieval,
            plan,
            &evidence,
            &[fixture.claims.request()],
            50,
        ),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(must(fixture.learning.witness_frontier()), acknowledged);
    assert_eq!(fixture.bytes(), physical);
}
