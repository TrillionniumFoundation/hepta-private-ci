//! Static regression controls for exact historical Unlearning acknowledgement.
//! These controls are source/compile-only in the consolidation review.
use super::*;
use pretty_assertions::assert_eq;

fn unlearning_input(
    writer: &mut LedgerWriter,
) -> (
    Digest32,
    UnlearningLineageRequestV1,
    DatasetSnapshotReceiptV3,
    SignedLearningEvidenceV1,
) {
    let decision = decision();
    let evidence = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&decision)),
    );
    let first = must(writer.append_decision(Digest32::ZERO, decision, &evidence, /*now*/ 50));
    let observed = outcome(
        "retained-outcome",
        "retained-observation",
        /*predecessor*/ None,
        /*value*/ 100,
    );
    let evidence = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&observed),
    );
    let predecessor =
        must(writer.append_outcome(first.chain_digest, observed, &evidence, /*now*/ 50))
            .chain_digest;
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("retained-dataset"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("retained-policy"),
    };
    let evidence = sign(
        writer.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &must(dataset_freeze_signing_payload_v2(
            &must(writer.snapshot()),
            &plan,
        )),
    );
    let dataset = must(writer.freeze_dataset(plan, &evidence, /*now*/ 50));
    let request = UnlearningLineageRequestV1 {
        record_id: id("retained-unlearning"),
        lineage_id: id("retained-lineage"),
        source_record_id: id("retained-outcome"),
        dataset_snapshot_id: dataset.snapshot.snapshot_id.clone(),
        dataset_digest: dataset.snapshot.dataset_digest,
        artifact_id: id("retained-artifact"),
        reason_digest: digest("retained-reason"),
    };
    let evidence = sign(
        writer.verifier(),
        "privacy-owner",
        LearningEvidenceRoleV1::UnlearningAuthority,
        &unlearning_signing_payload_v1(&request),
    );
    (predecessor, request, dataset, evidence)
}

fn reference(writer: &LedgerWriter, record_id: &StableId) -> CommittedLearningAppendV1 {
    let records = must(writer.records());
    let record = must(
        records
            .iter()
            .find(|record| record.event.record_id() == record_id)
            .ok_or("retained unlearning control record missing"),
    );
    CommittedLearningAppendV1 {
        ledger_binding: writer.binding_digest(),
        record_id: record.event.record_id().clone(),
        event_digest: record.event_digest,
        predecessor_chain_digest: record.predecessor_chain_digest,
    }
}

fn reopen(fixture: &Fixture) -> LedgerWriter {
    let witness = must(LedgerWitnessStore::recover(
        fixture.file("witness"),
        binding(),
    ));
    let anchor = must(witness.frontier()).anchor;
    let ledger = must(DurableLedger::recover(
        fixture.file("ledger"),
        binding(),
        /*max_records*/ 64,
        LedgerRecovery::Acknowledged(anchor),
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

#[test]
fn committed_unlearning_replays_without_renewing_expired_evidence_or_distribution() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let (predecessor, request, dataset, evidence) = unlearning_input(&mut writer);
    let original = writer
        .append_unlearning(
            predecessor,
            request.clone(),
            &dataset,
            &evidence,
            /*now*/ 50,
        )
        .expect("original source acknowledgement");
    let expected = reference(&writer, &request.record_id);
    let snapshot = writer.snapshot().expect("original snapshot");
    let witness = writer.witness_frontier().expect("original witness");
    assert!(writer.ensure_current_trust(/*now*/ 91).is_err());
    assert!(
        writer
            .append_unlearning(
                predecessor,
                request.clone(),
                &dataset,
                &evidence,
                /*now*/ 91,
            )
            .is_err()
    );
    let retained = writer
        .read_committed_unlearning(&expected, &request, &dataset, &evidence)
        .expect("exact historical metadata");
    assert_eq!(retained.committed_append(), &expected);
    assert_eq!(retained.event_digest(), original.append.event_digest);
    assert_eq!(retained.source_event_digest(), original.source_event_digest);
    assert_eq!(retained.principal(), &principal("privacy-owner"));
    assert!(writer.reconcile_committed_append(&expected).is_err());
    let replay = writer
        .reconcile_committed_unlearning(&expected)
        .expect("existing Unlearning ACK only");
    assert_eq!(
        replay,
        UnlearningLineageReceiptV1 {
            append: AppendReceipt {
                disposition: AppendDisposition::IdempotentReplay,
                ..original.append
            },
            ..original
        }
    );
    assert!(
        writer
            .revalidate_dataset_snapshot(&dataset, /*now*/ 50)
            .is_err()
    );
    assert_eq!(writer.snapshot().expect("unchanged source"), snapshot);
    assert_eq!(
        writer.witness_frontier().expect("unchanged witness"),
        witness
    );
}

#[test]
fn committed_unlearning_ack_reopens_exact_tail_after_witness_lag() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let (predecessor, request, dataset, evidence) = unlearning_input(&mut writer);
    writer.witness.fail_next_advance_write_for_test();
    let append = match writer.append_unlearning(
        predecessor,
        request.clone(),
        &dataset,
        &evidence,
        /*now*/ 50,
    ) {
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { receipt, .. }) => receipt,
        result => panic!("expected original durable record and failed witness: {result:?}"),
    };
    let expected = reference(&writer, &request.record_id);
    let snapshot = writer
        .snapshot()
        .expect("committed source despite missing ACK");
    let length = fs::metadata(fixture.root.join("ledger"))
        .expect("ledger metadata")
        .len();
    assert!(matches!(
        writer.reconcile_committed_unlearning(&expected),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    drop(writer);
    let mut writer = reopen(&fixture);
    assert!(writer.ensure_current_trust(/*now*/ 91).is_err());
    let retained = writer
        .read_committed_unlearning(&expected, &request, &dataset, &evidence)
        .expect("exact tail history");
    let replay = writer
        .reconcile_committed_unlearning(retained.committed_append())
        .expect("repair only the retained witness ACK");
    assert_eq!(
        replay.append,
        AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            ..append
        }
    );
    assert_eq!(
        writer.witness_frontier().expect("witness").anchor,
        LedgerAnchor {
            sequence: replay.append.sequence.get(),
            chain_digest: replay.append.chain_digest,
        }
    );
    assert_eq!(writer.snapshot().expect("source unchanged"), snapshot);
    assert_eq!(
        fs::metadata(fixture.root.join("ledger"))
            .expect("ledger metadata")
            .len(),
        length
    );
    drop(writer);
    let mut writer = reopen(&fixture);
    assert_eq!(
        writer
            .reconcile_committed_unlearning(&expected)
            .expect("stable ACK"),
        replay
    );
}

#[test]
fn committed_unlearning_missing_wrong_kind_or_reference_mismatch_never_writes() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let (predecessor, request, dataset, evidence) = unlearning_input(&mut writer);
    writer
        .append_unlearning(
            predecessor,
            request.clone(),
            &dataset,
            &evidence,
            /*now*/ 50,
        )
        .expect("source append");
    let expected = reference(&writer, &request.record_id);
    let snapshot = writer.snapshot().expect("source snapshot");
    let witness = writer.witness_frontier().expect("witness snapshot");
    for wrong in [
        CommittedLearningAppendV1 {
            ledger_binding: digest("other-ledger"),
            ..expected.clone()
        },
        CommittedLearningAppendV1 {
            record_id: id("missing-record"),
            ..expected.clone()
        },
        CommittedLearningAppendV1 {
            event_digest: digest("other-event"),
            ..expected.clone()
        },
        CommittedLearningAppendV1 {
            predecessor_chain_digest: digest("other-parent"),
            ..expected
        },
        reference(&writer, &id("decision-record")),
    ] {
        assert!(writer.reconcile_committed_unlearning(&wrong).is_err());
        assert!(
            writer
                .read_committed_unlearning(&wrong, &request, &dataset, &evidence)
                .is_err()
        );
        assert_eq!(writer.snapshot().expect("unchanged source"), snapshot);
        assert_eq!(
            writer.witness_frontier().expect("unchanged witness"),
            witness
        );
    }
}

#[test]
fn retained_unlearning_context_requires_full_request_dataset_and_original_evidence() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let (predecessor, request, dataset, evidence) = unlearning_input(&mut writer);
    writer
        .append_unlearning(
            predecessor,
            request.clone(),
            &dataset,
            &evidence,
            /*now*/ 50,
        )
        .expect("source append");
    let expected = reference(&writer, &request.record_id);
    let snapshot = writer.snapshot().expect("source snapshot");
    let witness = writer.witness_frontier().expect("witness snapshot");
    for wrong in [
        UnlearningLineageRequestV1 {
            reason_digest: digest("other-reason"),
            ..request.clone()
        },
        UnlearningLineageRequestV1 {
            artifact_id: id("other-artifact"),
            ..request.clone()
        },
        UnlearningLineageRequestV1 {
            source_record_id: id("decision-record"),
            ..request.clone()
        },
        UnlearningLineageRequestV1 {
            lineage_id: id("other-lineage"),
            ..request.clone()
        },
    ] {
        assert!(
            writer
                .read_committed_unlearning(&expected, &wrong, &dataset, &evidence)
                .is_err()
        );
    }
    let mut wrong_evidence = evidence.clone();
    wrong_evidence.signature[0] ^= 1;
    assert!(
        writer
            .read_committed_unlearning(&expected, &request, &dataset, &wrong_evidence,)
            .is_err()
    );
    let mut wrong_dataset = dataset.clone();
    wrong_dataset.snapshot.dataset_digest = digest("other-dataset");
    assert!(
        writer
            .read_committed_unlearning(&expected, &request, &wrong_dataset, &evidence,)
            .is_err()
    );
    assert_eq!(writer.snapshot().expect("unchanged source"), snapshot);
    assert_eq!(
        writer.witness_frontier().expect("unchanged witness"),
        witness
    );
}

#[test]
fn retained_unlearning_metadata_does_not_grant_current_admission() {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let (predecessor, request, dataset, evidence) = unlearning_input(&mut writer);
    writer
        .append_unlearning(
            predecessor,
            request.clone(),
            &dataset,
            &evidence,
            /*now*/ 50,
        )
        .expect("original current source append");
    let expected = reference(&writer, &request.record_id);
    let snapshot = writer.snapshot().expect("original source");
    let witness = writer.witness_frontier().expect("original witness");
    let payload = unlearning_signing_payload_v1(&request);

    // The retained evidence was issued before this activation and is now also
    // tested after expiry. Neither point may mint a current-use token or append.
    for now in [evidence.issued_at, evidence.expires_at + 1] {
        assert!(matches!(
            writer.verifier().verify(
                LearningEvidenceRoleV1::UnlearningAuthority,
                &evidence,
                &payload,
                now,
            ),
            Err(crate::SignedEvidenceError::ValidityWindow)
        ));
        assert!(
            writer
                .preview_unlearning(predecessor, &request, &dataset, &evidence, now)
                .is_err()
        );
        assert!(
            writer
                .append_unlearning(predecessor, request.clone(), &dataset, &evidence, now,)
                .is_err()
        );
        let retained = writer
            .read_committed_unlearning(&expected, &request, &dataset, &evidence)
            .expect("exact retained metadata only");
        assert_eq!(retained.committed_append(), &expected);
        assert_eq!(retained.principal(), &principal("privacy-owner"));
        assert_eq!(writer.snapshot().expect("unchanged source"), snapshot);
        assert_eq!(
            writer.witness_frontier().expect("unchanged witness"),
            witness
        );
    }
}
