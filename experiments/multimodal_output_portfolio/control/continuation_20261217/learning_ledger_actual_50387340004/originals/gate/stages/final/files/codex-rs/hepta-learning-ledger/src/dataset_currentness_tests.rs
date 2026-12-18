use super::*;
use pretty_assertions::assert_eq;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

struct PublishedEpisode {
    decision_receipt: AppendReceipt,
    outcome_receipt: AppendReceipt,
    observed: AuthenticatedOutcomeV1,
    outcome_evidence: SignedLearningEvidenceV1,
    plan: DatasetFreezePlanV2,
    freeze_evidence: SignedLearningEvidenceV1,
    dataset: DatasetSnapshotReceiptV3,
}

fn publish_terminal_episode(writer: &mut LedgerWriter) -> TestResult<PublishedEpisode> {
    let request = decision();
    let evidence = sign(
        writer.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request)?,
    );
    let decision_receipt =
        writer.append_decision(Digest32::ZERO, request, &evidence, /*now*/ 50)?;
    let observed = outcome(
        "terminal-record",
        "terminal",
        /*predecessor*/ None,
        /*value*/ 100,
    );
    let outcome_evidence = sign(
        writer.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&observed),
    );
    let outcome_receipt = writer.append_outcome(
        decision_receipt.chain_digest,
        observed.clone(),
        &outcome_evidence,
        /*now*/ 50,
    )?;
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("acknowledged-dataset"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("inclusion-policy"),
    };
    let freeze_evidence = sign(
        writer.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&writer.snapshot()?, &plan)?,
    );
    let dataset = writer.freeze_dataset(plan.clone(), &freeze_evidence, /*now*/ 50)?;
    Ok(PublishedEpisode {
        decision_receipt,
        outcome_receipt,
        observed,
        outcome_evidence,
        plan,
        freeze_evidence,
        dataset,
    })
}

// Retain real authenticated event bytes from the successful fixture, with the
// independently durable witness exactly one record behind. This is the state
// admitted by the existing recovery constructor after a lost acknowledgement.
fn recover_one_record_behind(
    fixture: &Fixture,
    snapshot: &LedgerSnapshot,
) -> TestResult<LedgerWriter> {
    const RECORD_LIMIT: usize = 64;
    let mut ledger = DurableLedger::create(fixture.file("ledger"), binding(), RECORD_LIMIT)?;
    let mut witness = LedgerWitnessStore::create(fixture.file("witness"), binding())?;
    for (index, record) in snapshot.records().iter().enumerate() {
        ledger.append(record.predecessor_chain_digest, record.event.clone())?;
        if index + 1 < snapshot.records().len() {
            let before = witness.frontier()?;
            witness.advance(before, frontier_from_records(ledger.records()?))?;
        }
    }
    let directory = fixture.directory();
    Ok(LedgerWriter::from_durable(
        ledger,
        witness,
        activated_trust(),
        &directory,
        &directory,
    )?)
}

#[test]
fn dataset_use_waits_for_exact_acknowledgement_and_recovers_without_reappend() -> TestResult {
    let source_fixture = Fixture::new();
    let mut source = source_fixture.writer();
    let episode = publish_terminal_episode(&mut source)?;
    let snapshot = source.snapshot()?;
    let recovery_fixture = Fixture::new();
    let mut recovered = recover_one_record_behind(&recovery_fixture, &snapshot)?;
    let before_witness = recovered.witness_frontier()?;
    assert_eq!(recovered.snapshot()?, snapshot);
    assert!(matches!(
        recovered.freeze_dataset(
            episode.plan.clone(),
            &episode.freeze_evidence,
            /*now*/ 50
        ),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert!(matches!(
        recovered.revalidate_dataset_snapshot(&episode.dataset, /*now*/ 50),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert!(matches!(
        recovered.read_dataset_records(&episode.dataset, /*now*/ 50),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(recovered.witness_frontier()?, before_witness);
    assert_eq!(recovered.snapshot()?, snapshot);

    let reconciled = recovered.append_outcome(
        episode.decision_receipt.chain_digest,
        episode.observed,
        &episode.outcome_evidence,
        /*now*/ 50,
    )?;
    assert_eq!(
        reconciled,
        AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            ..episode.outcome_receipt
        }
    );
    assert_eq!(recovered.snapshot()?, snapshot);
    assert_eq!(recovered.witness_frontier()?, source.witness_frontier()?);
    assert_eq!(
        recovered.freeze_dataset(episode.plan, &episode.freeze_evidence, /*now*/ 50)?,
        episode.dataset
    );
    recovered.revalidate_dataset_snapshot(&episode.dataset, /*now*/ 50)?;
    let materialized: Vec<_> = recovered
        .read_dataset_records(&episode.dataset, /*now*/ 50)?
        .into_iter()
        .cloned()
        .collect();
    assert_eq!(materialized.as_slice(), snapshot.records());
    Ok(())
}

#[test]
fn acknowledged_correction_still_invalidates_the_old_dataset_after_recovery() -> TestResult {
    let source_fixture = Fixture::new();
    let mut source = source_fixture.writer();
    let episode = publish_terminal_episode(&mut source)?;
    let corrected = outcome(
        "corrected-record",
        "corrected",
        Some("terminal"),
        /*value*/ 120,
    );
    let evidence = sign(
        source.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&corrected),
    );
    let corrected_receipt = source.append_outcome(
        episode.outcome_receipt.chain_digest,
        corrected.clone(),
        &evidence,
        /*now*/ 50,
    )?;
    let snapshot = source.snapshot()?;
    let recovery_fixture = Fixture::new();
    let mut recovered = recover_one_record_behind(&recovery_fixture, &snapshot)?;
    assert!(matches!(
        recovered.revalidate_dataset_snapshot(&episode.dataset, /*now*/ 50),
        Err(ProductionLedgerError::WitnessLag)
    ));
    let reconciled = recovered.append_outcome(
        episode.outcome_receipt.chain_digest,
        corrected,
        &evidence,
        /*now*/ 50,
    )?;
    assert_eq!(
        reconciled,
        AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            ..corrected_receipt
        }
    );
    assert_eq!(recovered.snapshot()?, snapshot);
    assert_eq!(recovered.witness_frontier()?, source.witness_frontier()?);
    assert!(matches!(
        recovered.revalidate_dataset_snapshot(&episode.dataset, /*now*/ 50),
        Err(ProductionLedgerError::Binding(
            "dataset source revoked, corrected or unavailable"
        ))
    ));
    assert!(matches!(
        recovered.read_dataset_records(&episode.dataset, /*now*/ 50),
        Err(ProductionLedgerError::Binding(
            "dataset source revoked, corrected or unavailable"
        ))
    ));
    Ok(())
}
