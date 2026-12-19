use super::*;

struct Committed {
    writer: LedgerWriter,
    outcome: AuthenticatedOutcomeV1,
    evidence: SignedLearningEvidenceV1,
    predecessor: Digest32,
}

fn committed(fixture: &Fixture) -> Committed {
    let mut writer = fixture.writer();
    let decision = decision();
    let signature = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&decision)),
    );
    let append =
        must(writer.append_decision(Digest32::ZERO, decision, &signature, /*now*/ 50));
    let outcome = outcome(
        "outcome-record",
        "outcome",
        /*predecessor*/ None,
        /*value*/ 100,
    );
    let evidence = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    must(writer.append_outcome(
        append.chain_digest,
        outcome.clone(),
        &evidence,
        /*now*/ 50,
    ));
    Committed {
        writer,
        outcome,
        evidence,
        predecessor: append.chain_digest,
    }
}

fn reopen(fixture: &Fixture, read_only_witness: bool, recovery: LedgerRecovery) -> LedgerWriter {
    let ledger = must(DurableLedger::recover(
        fixture.file("ledger"),
        binding(),
        /*max_records*/ 64,
        recovery,
    ));
    let file = if read_only_witness {
        must(File::open(fixture.root.join("witness")))
    } else {
        fixture.file("witness")
    };
    let witness = must(LedgerWitnessStore::recover(file, binding()));
    must(LedgerWriter::from_durable(
        ledger,
        witness,
        activated_trust(),
        &fixture.directory(),
        &fixture.directory(),
    ))
}

#[test]
fn active_outcome_is_exact_and_corrections_survive_cold_reopen() {
    let fixture = Fixture::new();
    let mut chain = committed(&fixture);
    let original = must(
        chain
            .writer
            .read_active_authenticated_outcome(&chain.outcome.record_id, &chain.outcome.episode_id),
    )
    .clone();
    for (record, episode) in [
        ("missing", "episode"),
        ("decision-record", "episode"),
        ("outcome-record", "another-episode"),
    ] {
        assert!(
            chain
                .writer
                .read_active_authenticated_outcome(&id(record), &id(episode))
                .is_err()
        );
    }
    let next = outcome(
        "corrected-record",
        "corrected",
        Some("outcome"),
        /*value*/ -40,
    );
    let evidence = sign(
        chain.writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&next),
    );
    let append = must(chain.writer.append_outcome(
        original.chain_digest,
        next.clone(),
        &evidence,
        /*now*/ 50,
    ));
    assert!(
        chain
            .writer
            .read_active_authenticated_outcome(&chain.outcome.record_id, &id("episode"))
            .is_err()
    );
    let frontier = must(chain.writer.witness_frontier());
    drop(chain.writer);
    let writer = reopen(
        &fixture,
        /*read_only_witness*/ false,
        LedgerRecovery::Acknowledged(frontier.anchor),
    );
    let current = must(writer.read_active_authenticated_outcome(&next.record_id, &next.episode_id));
    assert_eq!(current.event_digest, append.event_digest);
    let historical =
        must(writer.historical_outcome_receipt(chain.predecessor, &chain.outcome, &chain.evidence))
            .expect("the original acknowledged fact remains in history");
    assert_eq!(
        historical.state,
        HistoricalAppendStateV1::WitnessAcknowledged
    );
    assert_eq!(historical.append.event_digest, original.event_digest);
}

#[test]
fn active_outcome_rejects_both_its_own_and_its_decisions_withdrawal() {
    for target in ["outcome-record", "decision-record"] {
        let fixture = Fixture::new();
        let mut chain = committed(&fixture);
        let snapshot = must(chain.writer.snapshot());
        let plan = DatasetFreezePlanV2 {
            snapshot_id: id("active-query-dataset"),
            objective_digest: digest("objective"),
            inclusion_policy_digest: digest("inclusion"),
        };
        let evidence = sign(
            chain.writer.verifier(),
            "evaluator",
            LearningEvidenceRoleV1::Evaluator,
            &must(dataset_freeze_signing_payload_v2(&snapshot, &plan)),
        );
        let dataset = must(chain.writer.freeze_dataset(plan, &evidence, /*now*/ 50));
        let withdrawal = UnlearningLineageRequestV1 {
            record_id: id("withdrawal-record"),
            lineage_id: id("withdrawal-lineage"),
            source_record_id: id(target),
            dataset_snapshot_id: dataset.snapshot.snapshot_id.clone(),
            dataset_digest: dataset.snapshot.dataset_digest,
            artifact_id: id("artifact"),
            reason_digest: digest("withdrawal"),
        };
        let evidence = sign(
            chain.writer.verifier(),
            "privacy-owner",
            LearningEvidenceRoleV1::UnlearningAuthority,
            &unlearning_signing_payload_v1(&withdrawal),
        );
        must(chain.writer.append_unlearning(
            snapshot.head_digest,
            withdrawal,
            &dataset,
            &evidence,
            /*now*/ 50,
        ));
        assert!(
            chain
                .writer
                .read_active_authenticated_outcome(&chain.outcome.record_id, &id("episode"))
                .is_err()
        );
        let historical = must(chain.writer.historical_outcome_receipt(
            chain.predecessor,
            &chain.outcome,
            &chain.evidence,
        ))
        .expect("withdrawal does not delete the historical ACK");
        assert_eq!(
            historical.state,
            HistoricalAppendStateV1::WitnessAcknowledged
        );
    }
}

#[test]
fn acknowledged_outcome_does_not_hide_an_unacknowledged_unrelated_tail() {
    let fixture = Fixture::new();
    let chain = committed(&fixture);
    let frontier = must(chain.writer.witness_frontier());
    drop(chain.writer);
    let mut writer = reopen(
        &fixture,
        /*read_only_witness*/ true,
        LedgerRecovery::Acknowledged(frontier.anchor),
    );
    let mut next = decision();
    next.record_id = id("unrelated-record");
    next.episode_id = id("unrelated-episode");
    let signature = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&next)),
    );
    assert!(matches!(
        writer.append_decision(
            frontier.anchor.chain_digest,
            next,
            &signature,
            /*now*/ 50
        ),
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { .. })
    ));
    assert!(
        writer
            .read_active_authenticated_outcome(&chain.outcome.record_id, &id("episode"))
            .is_err()
    );
    drop(writer);
    let writer = reopen(
        &fixture,
        /*read_only_witness*/ false,
        LedgerRecovery::Unacknowledged,
    );
    let ledger_bytes = must(fs::read(fixture.root.join("ledger")));
    let witness_bytes = must(fs::read(fixture.root.join("witness")));
    let historical =
        must(writer.historical_outcome_receipt(chain.predecessor, &chain.outcome, &chain.evidence))
            .expect("the old Outcome was acknowledged");
    assert_eq!(
        historical.state,
        HistoricalAppendStateV1::WitnessAcknowledged
    );
    assert!(matches!(
        writer.read_active_authenticated_outcome(&chain.outcome.record_id, &id("episode")),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(must(fs::read(fixture.root.join("ledger"))), ledger_bytes);
    assert_eq!(must(fs::read(fixture.root.join("witness"))), witness_bytes);
}
