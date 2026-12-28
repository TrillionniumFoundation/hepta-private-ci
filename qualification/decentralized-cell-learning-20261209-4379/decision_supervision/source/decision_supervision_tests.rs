use super::*;
use pretty_assertions::assert_eq;

fn append_only_decision(writer: &mut LedgerWriter, name: &str, action: &str) -> TestResult {
    let mut request = decision();
    request.record_id = id(&format!("decision-{name}"));
    request.episode_id = id(&format!("episode-{name}"));
    request.objective_digest = writer.verifier().objective_digest();
    request.selected_candidate_id = id(action);
    request.selected_propensity = ProbabilityQ32::from_raw(17)?;
    request.support_digest = digest(&format!("postdecision-support-{name}"));
    let evidence = sign_current(
        writer,
        "generator",
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request)?,
    );
    writer.append_decision(
        writer.snapshot()?.head_digest,
        request,
        &evidence,
        /*now*/ 50,
    )?;
    Ok(())
}

#[test]
fn decision_supervision_reads_before_any_outcome_without_faking_reward_receipt() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_only_decision(&mut writer, "z-first", "action")?;
    append_only_decision(&mut writer, "a-second", "abstain")?;
    assert!(matches!(
        freeze_current(&writer),
        Err(ProductionLedgerError::OutcomeWatermarkRequired)
    ));
    let projection = writer.read_current_learning_decisions_v1(/*maximum_records*/ 64)?;
    projection.revalidate(&writer)?;
    let records = writer.records()?;
    assert_eq!(records.len(), 2);
    assert_eq!(
        projection
            .decisions()
            .iter()
            .map(OwnerLearningDecisionV1::decision_event_digest)
            .collect::<Vec<_>>(),
        records
            .iter()
            .map(|record| record.event_digest)
            .collect::<Vec<_>>()
    );
    for (row, original) in projection.decisions().iter().zip(&records) {
        assert_eq!(
            original.event,
            LedgerEvent::AuthenticatedDecisionV2(row.teacher_decision().clone())
        );
        assert_eq!(row.teacher_decision().selected_propensity.raw(), 17);
    }
    Ok(())
}

#[test]
fn decision_supervision_keeps_teacher_action_and_support_out_of_input() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_only_decision(&mut writer, "left", "action")?;
    append_only_decision(&mut writer, "right", "abstain")?;
    let projection = writer.read_current_learning_decisions_v1(/*maximum_records*/ 64)?;
    let rows = projection.decisions();
    assert_eq!(rows[0].input(), rows[1].input());
    assert_ne!(rows[0].teacher_decision(), rows[1].teacher_decision());
    assert_ne!(
        rows[0].decision_event_digest(),
        rows[1].decision_event_digest()
    );
    Ok(())
}

#[test]
fn decision_supervision_invalidates_after_append_and_trust_rotation() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_only_decision(&mut writer, "a", "action")?;
    let old = writer.read_current_learning_decisions_v1(/*maximum_records*/ 64)?;
    append_retrieval(&mut writer)?;
    assert!(old.revalidate(&writer).is_err());
    let refreshed = writer.read_current_learning_decisions_v1(/*maximum_records*/ 64)?;
    assert_eq!(old.decisions(), refreshed.decisions());
    let same_objective = writer.verifier().objective_digest();
    rotate_objective(&mut writer, same_objective)?;
    assert!(refreshed.revalidate(&writer).is_err());
    let current = writer.read_current_learning_decisions_v1(/*maximum_records*/ 64)?;
    current.revalidate(&writer)?;
    assert_eq!(current.decisions(), old.decisions());
    rotate_objective(&mut writer, digest("different-objective"))?;
    assert!(current.revalidate(&writer).is_err());
    assert!(
        writer
            .read_current_learning_decisions_v1(/*maximum_records*/ 64)
            .is_err()
    );
    Ok(())
}

#[test]
fn decision_supervision_rebuild_omits_decision_revoked_by_original_owner() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    // This independent test uses an actual terminal fixture only so the
    // existing reward-dataset unlearning API can exercise its own contract.
    append_episode(&mut writer, "observed")?;
    append_only_decision(&mut writer, "unobserved", "action")?;
    let old = writer.read_current_learning_decisions_v1(/*maximum_records*/ 64)?;
    let dataset = freeze_current(&writer)?;
    let request = UnlearningLineageRequestV1 {
        record_id: id("decision-withdrawal-record"),
        lineage_id: id("decision-withdrawal"),
        source_record_id: id("decision-observed"),
        dataset_snapshot_id: dataset.snapshot.snapshot_id.clone(),
        dataset_digest: dataset.snapshot.dataset_digest,
        artifact_id: id("withdrawn-artifact"),
        reason_digest: digest("source-withdrawn"),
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
        &dataset,
        &evidence,
        /*now*/ 50,
    )?;
    assert!(old.revalidate(&writer).is_err());
    let current = writer.read_current_learning_decisions_v1(/*maximum_records*/ 64)?;
    current.revalidate(&writer)?;
    assert_eq!(current.decisions(), &old.decisions()[1..]);
    Ok(())
}

#[test]
fn decision_supervision_bounds_the_complete_ledger_instead_of_truncating() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    assert!(
        writer
            .read_current_learning_decisions_v1(/*maximum_records*/ 2)
            .is_err()
    );
    append_only_decision(&mut writer, "a", "action")?;
    append_only_decision(&mut writer, "b", "abstain")?;
    let bounded = writer.read_current_learning_decisions_v1(/*maximum_records*/ 2)?;
    assert_eq!(bounded.decisions().len(), 2);
    append_retrieval(&mut writer)?;
    assert!(bounded.revalidate(&writer).is_err());
    assert!(
        writer
            .read_current_learning_decisions_v1(/*maximum_records*/ 2)
            .is_err()
    );
    let complete = writer.read_current_learning_decisions_v1(/*maximum_records*/ 3)?;
    assert_eq!(complete.decisions(), bounded.decisions());
    Ok(())
}
