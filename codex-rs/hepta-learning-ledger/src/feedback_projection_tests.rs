use super::*;
use pretty_assertions::assert_eq;
use std::cell::Cell;
use std::convert::Infallible;

use crate::FeedbackProjectionError;
use crate::FeedbackReplayProfileV1;
use crate::TerminalFeedbackProjectionV1;

type Rows = Vec<(StableId, FixedQ32)>;

fn profile() -> FeedbackReplayProfileV1 {
    FeedbackReplayProfileV1 {
        maximum_records: 64,
        unit_profile_digest: digest("reward-units"),
        learning_rule_digest: digest("ordered-label-replay"),
        initial_state_digest: digest("empty-label-state"),
    }
}

fn rebuild(
    writer: &LedgerWriter,
    dataset: &DatasetSnapshotReceiptV3,
) -> TerminalFeedbackProjectionV1<Rows> {
    must(writer.rebuild_terminal_feedback_v1(
        dataset,
        profile(),
        /*now*/ 50,
        Vec::new(),
        |mut rows, sample| {
            rows.push((sample.decision.episode_id.clone(), sample.value));
            Ok::<_, Infallible>(rows)
        },
    ))
}

fn append_decision_without_outcome(writer: &mut LedgerWriter, name: &str) {
    let mut request = decision();
    request.record_id = id(&format!("decision-{name}"));
    request.episode_id = id(&format!("episode-{name}"));
    let evidence = sign_current(
        writer,
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&request)),
    );
    must(writer.append_decision(
        must(writer.snapshot()).head_digest,
        request,
        &evidence,
        /*now*/ 50,
    ));
}

fn feedback(name: &str, value: i64) -> AuthenticatedOutcomeV1 {
    let mut result = outcome(
        &format!("outcome-record-{name}"),
        &format!("outcome-{name}"),
        /*predecessor*/ None,
        value,
    );
    result.episode_id = id(&format!("episode-{name}"));
    result
}

fn append_feedback(
    writer: &mut LedgerWriter,
    predecessor: Digest32,
    observed: AuthenticatedOutcomeV1,
) -> Result<AppendReceipt, ProductionLedgerError> {
    let evidence = sign_current(
        writer,
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&observed),
    );
    writer.append_outcome(predecessor, observed, &evidence, /*now*/ 50)
}

fn recover(fixture: &Fixture, witness_file: File) -> LedgerWriter {
    let witness = must(LedgerWitnessStore::recover(witness_file, binding()));
    let minimum = must(witness.frontier()).anchor;
    let ledger = must(DurableLedger::recover(
        fixture.file("ledger"),
        binding(),
        /*max_records*/ 64,
        LedgerRecovery::Acknowledged(minimum),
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
fn cold_replay_preserves_order_and_duplicate_or_conflicting_feedback() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "z")?;
    append_episode(&mut writer, "a")?;
    let before = writer.snapshot()?;
    let predecessor = before
        .records()
        .last()
        .ok_or("empty")?
        .predecessor_chain_digest;
    assert_eq!(
        append_feedback(&mut writer, predecessor, feedback("a", /*value*/ 120))?.disposition,
        AppendDisposition::IdempotentReplay
    );
    assert!(append_feedback(&mut writer, predecessor, feedback("a", /*value*/ 121)).is_err());
    assert_eq!(writer.snapshot()?, before);
    let dataset = freeze_current(&writer)?;
    let projected = rebuild(&writer, &dataset);
    assert_eq!(
        projected.state,
        vec![
            (id("episode-z"), FixedQ32::from_raw(/*raw*/ 120)),
            (id("episode-a"), FixedQ32::from_raw(/*raw*/ 120))
        ]
    );
    drop(writer);
    let recovered = recover(&fixture, fixture.file("witness"));
    assert_eq!(rebuild(&recovered, &dataset), projected);
    Ok(())
}

#[test]
fn correction_rejects_old_cut_then_rebuilds_from_seed() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "a")?;
    append_episode(&mut writer, "b")?;
    let old = freeze_current(&writer)?;
    let mut corrected = feedback("a", /*value*/ 77);
    corrected.record_id = id("corrected-record");
    corrected.outcome_id = id("corrected-outcome");
    corrected.watermark.correction_predecessor = Some(id("outcome-a"));
    let head = writer.snapshot()?.head_digest;
    append_feedback(&mut writer, head, corrected)?;
    let calls = Cell::new(/*value*/ 0);
    assert!(
        writer
            .rebuild_terminal_feedback_v1(&old, profile(), /*now*/ 50, (), |_, _| {
                calls.set(calls.get() + 1);
                Ok::<_, Infallible>(())
            })
            .is_err()
    );
    assert_eq!(calls.get(), 0);
    let fresh = rebuild(&writer, &freeze_current(&writer)?);
    assert_eq!(
        fresh.state,
        vec![
            (id("episode-b"), FixedQ32::from_raw(/*raw*/ 120)),
            (id("episode-a"), FixedQ32::from_raw(/*raw*/ 77))
        ]
    );
    Ok(())
}

#[test]
fn unlearning_rejects_old_cut_and_removes_label_from_fresh_projection() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "a")?;
    append_episode(&mut writer, "b")?;
    let old = freeze_current(&writer)?;
    let request = UnlearningLineageRequestV1 {
        record_id: id("unlearning-record"),
        lineage_id: id("unlearning"),
        source_record_id: id("outcome-record-a"),
        dataset_snapshot_id: old.snapshot.snapshot_id.clone(),
        dataset_digest: old.snapshot.dataset_digest,
        artifact_id: id("artifact"),
        reason_digest: digest("withdrawal"),
    };
    let evidence = sign_current(
        &writer,
        "privacy-owner",
        LearningEvidenceRoleV1::UnlearningAuthority,
        &unlearning_signing_payload_v1(&request),
    );
    writer.append_unlearning(
        writer.snapshot()?.head_digest,
        request,
        &old,
        &evidence,
        /*now*/ 50,
    )?;
    assert!(
        writer
            .rebuild_terminal_feedback_v1(
                &old,
                profile(),
                /*now*/ 50,
                (),
                |_, _| Ok::<_, Infallible>(())
            )
            .is_err()
    );
    let fresh = rebuild(&writer, &freeze_current(&writer)?);
    assert_eq!(
        (fresh.state, fresh.pending_outcomes),
        (vec![(id("episode-b"), FixedQ32::from_raw(/*raw*/ 120))], 1)
    );
    Ok(())
}

#[test]
fn missing_pending_and_censored_outcomes_never_become_zero_labels() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "terminal")?;
    append_decision_without_outcome(&mut writer, "missing");
    for (name, terminality) in [
        ("pending", OutcomeTerminalityV1::Pending),
        ("censored", OutcomeTerminalityV1::Censored),
    ] {
        append_decision_without_outcome(&mut writer, name);
        let mut observed = feedback(name, /*value*/ 0);
        observed.observed_at = None;
        observed.value = None;
        observed.watermark.terminality = terminality;
        if terminality == OutcomeTerminalityV1::Pending {
            observed.watermark.finalized_at = None;
        } else {
            observed.watermark.censoring_reason = Some(id("missing-observation"));
        }
        let head = writer.snapshot()?.head_digest;
        append_feedback(&mut writer, head, observed)?;
    }
    let result = rebuild(&writer, &freeze_current(&writer)?);
    assert_eq!(
        (
            result.state,
            result.terminal_feedback,
            result.pending_outcomes,
            result.censored_outcomes
        ),
        (
            vec![(id("episode-terminal"), FixedQ32::from_raw(/*raw*/ 120))],
            1,
            2,
            1
        )
    );
    Ok(())
}

#[test]
fn all_preflight_failures_leave_callback_uninvoked() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "a")?;
    append_episode(&mut writer, "b")?;
    let dataset = freeze_current(&writer)?;
    let mut forged = freeze_request(&dataset);
    forged.pending_outcomes = 1;
    let forged = crate::freeze_dataset_receipt_v3(forged, /*now*/ 50)?;
    let mut bounded = profile();
    bounded.maximum_records = 3;
    let mut units = profile();
    units.unit_profile_digest = digest("different-units");
    for (cut, settings) in [(&forged, profile()), (&dataset, bounded), (&dataset, units)] {
        let calls = Cell::new(/*value*/ 0);
        assert!(
            writer
                .rebuild_terminal_feedback_v1(cut, settings, /*now*/ 50, (), |_, _| {
                    calls.set(calls.get() + 1);
                    Ok::<_, Infallible>(())
                })
                .is_err()
        );
        assert_eq!(calls.get(), 0);
    }
    append_decision_without_outcome(&mut writer, "other-unit");
    let mut observed = feedback("other-unit", /*value*/ 7);
    observed.unit_profile_digest = digest("other-unit");
    let head = writer.snapshot()?.head_digest;
    append_feedback(&mut writer, head, observed)?;
    let current = freeze_current(&writer)?;
    let calls = Cell::new(/*value*/ 0);
    assert!(
        writer
            .rebuild_terminal_feedback_v1(&current, profile(), /*now*/ 50, (), |_, _| {
                calls.set(calls.get() + 1);
                Ok::<_, Infallible>(())
            })
            .is_err()
    );
    assert_eq!(calls.get(), 0);
    rotate_objective(&mut writer, digest("new-objective"))?;
    assert!(
        writer
            .rebuild_terminal_feedback_v1(
                &dataset,
                profile(),
                /*now*/ 50,
                (),
                |_, _| Ok::<_, Infallible>(())
            )
            .is_err()
    );
    Ok(())
}

#[test]
fn callback_failure_publishes_no_projection_or_ledger_mutation() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "a")?;
    let dataset = freeze_current(&writer)?;
    let before = writer.snapshot()?;
    assert!(matches!(
        writer.rebuild_terminal_feedback_v1(
            &dataset,
            profile(),
            /*now*/ 50,
            (),
            |_, _| Err::<(), _>("numerical refusal")
        ),
        Err(FeedbackProjectionError::Callback("numerical refusal"))
    ));
    assert_eq!(writer.snapshot()?, before);
    assert_eq!(rebuild(&writer, &dataset).terminal_feedback, 1);
    Ok(())
}

#[test]
#[ignore = "subprocess crash helper; invoked by the parent control"]
fn feedback_projection_crash_child() {
    let fixture = Fixture {
        root: PathBuf::from(must(std::env::var("HEPTA_FEEDBACK_CRASH_ROOT"))),
    };
    let stage = must(std::env::var("HEPTA_FEEDBACK_CRASH_STAGE"));
    let witness = if stage == "witness" {
        must(File::open(fixture.root.join("witness")))
    } else {
        fixture.file("witness")
    };
    let mut writer = recover(&fixture, witness);
    let head = must(writer.snapshot()).head_digest;
    let result = append_feedback(&mut writer, head, feedback("late", /*value*/ 9));
    if stage == "witness" {
        assert!(matches!(
            result,
            Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { .. })
        ));
        std::process::exit(/*code*/ 43);
    }
    must(result);
    if stage == "callback" {
        let dataset = must(freeze_current(&writer));
        let _: Result<TerminalFeedbackProjectionV1<usize>, FeedbackProjectionError<Infallible>> =
            writer.rebuild_terminal_feedback_v1(
                &dataset,
                profile(),
                /*now*/ 50,
                /*initial_state*/ 0,
                |count, _| {
                    if count == 1 {
                        std::process::exit(/*code*/ 42);
                    }
                    Ok(count + 1)
                },
            );
    }
    std::process::exit(/*code*/ 41);
}

#[test]
fn real_process_exit_after_commit_or_during_callback_rebuilds_original_feedback() -> TestResult {
    crash_controls(&[("commit", 41), ("callback", 42)])
}

#[cfg(unix)]
#[test]
fn real_witness_write_failure_requires_original_event_reconciliation() -> TestResult {
    crash_controls(&[("witness", 43)])
}

fn crash_controls(stages: &[(&str, i32)]) -> TestResult {
    for (stage, expected_exit) in stages {
        let fixture = Fixture::new();
        let mut writer = fixture.writer();
        append_episode(&mut writer, "base")?;
        append_decision_without_outcome(&mut writer, "late");
        let old = freeze_current(&writer)?;
        let predecessor = writer.snapshot()?.head_digest;
        drop(writer);
        let output = Command::new(std::env::current_exe()?).args(["--exact", "production::tests::dataset_ledger_binding_tests::feedback_projection_tests::feedback_projection_crash_child", "--ignored", "--nocapture"])
            .env("HEPTA_FEEDBACK_CRASH_ROOT", &fixture.root).env("HEPTA_FEEDBACK_CRASH_STAGE", stage).output()?;
        assert_eq!(
            output.status.code(),
            Some(*expected_exit),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        let mut recovered = recover(&fixture, fixture.file("witness"));
        // A metadata-only receipt is not a signed issuance or a successful
        // freeze. Keep the original old-receipt refusal below as well.
        let metadata_current = if *stage == "witness" {
            freeze_dataset_from_ledger(
                &recovered.snapshot()?,
                DatasetFreezePlanV2 {
                    snapshot_id: old.snapshot.snapshot_id.clone(),
                    objective_digest: old.snapshot.objective_digest,
                    inclusion_policy_digest: old.inclusion_policy_digest,
                },
                old.producer.clone(),
                /*now*/ 50,
            )?
        } else {
            freeze_current(&recovered)?
        };
        if *stage == "witness" {
            assert!(matches!(
                freeze_current(&recovered),
                Err(ProductionLedgerError::WitnessLag)
            ));
            let calls = Cell::new(/*value*/ 0);
            assert!(matches!(
                recovered.rebuild_terminal_feedback_v1(
                    &old,
                    profile(),
                    /*now*/ 50,
                    (),
                    |_, _| {
                        calls.set(calls.get() + 1);
                        Ok::<_, Infallible>(())
                    }
                ),
                Err(FeedbackProjectionError::Ledger(
                    ProductionLedgerError::WitnessLag
                ))
            ));
            assert_eq!(calls.get(), 0);
            let calls = Cell::new(/*value*/ 0);
            assert!(matches!(
                recovered.rebuild_terminal_feedback_v1(
                    &metadata_current,
                    profile(),
                    /*now*/ 50,
                    (),
                    |_, _| {
                        calls.set(calls.get() + 1);
                        Ok::<_, Infallible>(())
                    }
                ),
                Err(FeedbackProjectionError::Ledger(
                    ProductionLedgerError::WitnessLag
                ))
            ));
            assert_eq!(calls.get(), 0);
        }
        assert_eq!(
            append_feedback(&mut recovered, predecessor, feedback("late", /*value*/ 9))?
                .disposition,
            AppendDisposition::IdempotentReplay
        );
        let current = freeze_current(&recovered)?;
        assert_eq!(current, metadata_current);
        assert!(
            recovered
                .rebuild_terminal_feedback_v1(
                    &old,
                    profile(),
                    /*now*/ 50,
                    (),
                    |_, _| Ok::<_, Infallible>(())
                )
                .is_err()
        );
        let projected = rebuild(&recovered, &current);
        assert_eq!(
            projected.state,
            vec![
                (id("episode-base"), FixedQ32::from_raw(/*raw*/ 120)),
                (id("episode-late"), FixedQ32::from_raw(/*raw*/ 9))
            ]
        );
        drop(recovered);
        let again = recover(&fixture, fixture.file("witness"));
        assert_eq!(rebuild(&again, &current), projected);
    }
    Ok(())
}
