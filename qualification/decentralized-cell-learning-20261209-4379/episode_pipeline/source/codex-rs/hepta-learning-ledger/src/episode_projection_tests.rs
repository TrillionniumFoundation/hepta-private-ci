use super::*;
use crate::AuthenticatedOutcomeTerminality;
use pretty_assertions::assert_eq;

fn append_input(writer: &mut LedgerWriter, name: &str) -> TestResult {
    let mut request = decision();
    request.record_id = id(&format!("decision-{name}"));
    request.episode_id = id(&format!("episode-{name}"));
    request.selected_propensity = ProbabilityQ32::from_raw(17)?;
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

fn append_observed(writer: &mut LedgerWriter, observed: AuthenticatedOutcomeV1) -> TestResult {
    let evidence = sign_current(
        writer,
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&observed),
    );
    writer.append_outcome(
        writer.snapshot()?.head_digest,
        observed,
        &evidence,
        /*now*/ 50,
    )?;
    Ok(())
}

#[test]
fn owner_episode_keeps_unknown_states_and_exact_chosen_propensity() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "terminal")?;
    append_input(&mut writer, "missing")?;
    for (name, terminality) in [
        ("pending", OutcomeTerminalityV1::Pending),
        ("censored", OutcomeTerminalityV1::Censored),
    ] {
        append_input(&mut writer, name)?;
        let mut observed = outcome(
            &format!("record-{name}"),
            &format!("outcome-{name}"),
            /*predecessor*/ None,
            /*value*/ 0,
        );
        observed.episode_id = id(&format!("episode-{name}"));
        observed.value = None;
        observed.observed_at = None;
        observed.watermark.terminality = terminality;
        if terminality == OutcomeTerminalityV1::Pending {
            observed.watermark.finalized_at = None;
        } else {
            observed.watermark.censoring_reason = Some(id("not-observable"));
        }
        append_observed(&mut writer, observed)?;
    }
    let dataset = freeze_current(&writer)?;
    let projection = writer
        .rebuild_learning_episodes_v1(&dataset, /*maximum_records*/ 64, /*now*/ 50)?;
    projection.revalidate(&writer, /*now*/ 50)?;
    let rows = projection.episodes();
    assert_eq!(
        rows.iter()
            .map(crate::production::episode_projection::OwnerLearningEpisodeV1::terminal_value)
            .collect::<Vec<_>>(),
        vec![Some(FixedQ32::from_raw(120)), None, None, None]
    );
    assert_eq!(
        rows.iter()
            .map(|row| row
                .current_outcome()
                .map(|(outcome, _)| outcome.terminality))
            .collect::<Vec<_>>(),
        vec![
            Some(AuthenticatedOutcomeTerminality::Terminal),
            None,
            Some(AuthenticatedOutcomeTerminality::Pending),
            Some(AuthenticatedOutcomeTerminality::Censored)
        ]
    );
    assert_eq!(rows[1].teacher_decision().selected_propensity.raw(), 17);
    let (censored, _) = rows[3].current_outcome().ok_or("censored row missing")?;
    assert_eq!(censored.censoring_reason, Some(id("not-observable")));
    assert_eq!(projection.dataset(), &dataset);
    let records = writer.read_dataset_records(&dataset, /*now*/ 50)?;
    for row in rows {
        let original = records
            .iter()
            .find(|record| record.event_digest == row.decision_event_digest())
            .ok_or("original Decision missing")?;
        assert_eq!(
            &original.event,
            &LedgerEvent::AuthenticatedDecisionV2(row.teacher_decision().clone())
        );
        assert_eq!(
            row.input().candidate_ids,
            row.teacher_decision().candidate_ids.as_slice()
        );
    }
    Ok(())
}

#[test]
fn input_excludes_teacher_action_and_postdecision_support_commitments() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "terminal")?;
    for (name, action) in [("first", "action"), ("second", "abstain")] {
        let mut request = decision();
        request.record_id = id(&format!("decision-{name}"));
        request.episode_id = id(&format!("episode-{name}"));
        request.selected_candidate_id = id(action);
        request.support_digest = digest(&format!("post-decision-support-{name}"));
        let evidence = sign_current(
            &writer,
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
    }
    let projection = writer.rebuild_learning_episodes_v1(
        &freeze_current(&writer)?,
        /*maximum_records*/ 64,
        /*now*/ 50,
    )?;
    let rows = projection.episodes();
    assert_eq!(rows[1].input(), rows[2].input());
    assert_ne!(
        rows[1].teacher_decision().selected_candidate_id,
        rows[2].teacher_decision().selected_candidate_id
    );
    assert_ne!(
        rows[1].teacher_decision().support_digest,
        rows[2].teacher_decision().support_digest
    );
    assert_ne!(
        rows[1].decision_event_digest(),
        rows[2].decision_event_digest()
    );
    Ok(())
}

#[test]
fn correction_and_unlearning_rebuild_labels_without_rewriting_input() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "a")?;
    append_episode(&mut writer, "b")?;
    let old = writer.rebuild_learning_episodes_v1(
        &freeze_current(&writer)?,
        /*maximum_records*/ 64,
        /*now*/ 50,
    )?;
    let mut corrected = outcome(
        "corrected-record",
        "corrected-outcome",
        /*predecessor*/ Some("outcome-a"),
        /*value*/ 77,
    );
    corrected.episode_id = id("episode-a");
    append_observed(&mut writer, corrected)?;
    assert!(old.revalidate(&writer, /*now*/ 50).is_err());
    assert!(
        writer
            .rebuild_learning_episodes_v1(
                old.dataset(),
                /*maximum_records*/ 64,
                /*now*/ 50
            )
            .is_err()
    );
    let current = writer.rebuild_learning_episodes_v1(
        &freeze_current(&writer)?,
        /*maximum_records*/ 64,
        /*now*/ 50,
    )?;
    assert_eq!(current.episodes()[0].input(), old.episodes()[0].input());
    assert_eq!(
        current.episodes()[0].teacher_decision(),
        old.episodes()[0].teacher_decision()
    );
    assert_eq!(
        current
            .episodes()
            .iter()
            .map(crate::production::episode_projection::OwnerLearningEpisodeV1::terminal_value)
            .collect::<Vec<_>>(),
        vec![Some(FixedQ32::from_raw(77)), Some(FixedQ32::from_raw(120))]
    );
    assert_eq!(
        current.episodes()[0]
            .current_outcome()
            .ok_or("corrected row missing")?
            .0
            .correction_predecessor,
        Some(id("outcome-a"))
    );
    let request = UnlearningLineageRequestV1 {
        record_id: id("unlearning-record"),
        lineage_id: id("unlearning"),
        source_record_id: id("corrected-record"),
        dataset_snapshot_id: current.dataset().snapshot.snapshot_id.clone(),
        dataset_digest: current.dataset().snapshot.dataset_digest,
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
        current.dataset(),
        &evidence,
        /*now*/ 50,
    )?;
    assert!(current.revalidate(&writer, /*now*/ 50).is_err());
    let rebuilt = writer.rebuild_learning_episodes_v1(
        &freeze_current(&writer)?,
        /*maximum_records*/ 64,
        /*now*/ 50,
    )?;
    assert_eq!(rebuilt.episodes()[0].input(), old.episodes()[0].input());
    assert_eq!(
        rebuilt
            .episodes()
            .iter()
            .map(crate::production::episode_projection::OwnerLearningEpisodeV1::terminal_value)
            .collect::<Vec<_>>(),
        vec![None, Some(FixedQ32::from_raw(120))]
    );
    assert_eq!(rebuilt.episodes()[0].current_outcome(), None);
    Ok(())
}

#[test]
fn forged_cut_stale_frontier_and_wrong_objective_never_produce_current_episodes() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "a")?;
    let dataset = freeze_current(&writer)?;
    let mut forged = freeze_request(&dataset);
    forged.pending_outcomes = 1;
    let forged = crate::freeze_dataset_receipt_v3(forged, /*now*/ 50)?;
    assert!(
        writer
            .rebuild_learning_episodes_v1(&forged, /*maximum_records*/ 64, /*now*/ 50)
            .is_err()
    );
    assert!(
        writer
            .rebuild_learning_episodes_v1(&dataset, /*maximum_records*/ 1, /*now*/ 50)
            .is_err()
    );
    let projection = writer
        .rebuild_learning_episodes_v1(&dataset, /*maximum_records*/ 64, /*now*/ 50)?;
    append_retrieval(&mut writer)?;
    assert!(projection.revalidate(&writer, /*now*/ 50).is_err());
    let fresh = writer.rebuild_learning_episodes_v1(
        &freeze_current(&writer)?,
        /*maximum_records*/ 64,
        /*now*/ 50,
    )?;
    assert_eq!(fresh.episodes(), projection.episodes());
    rotate_objective(&mut writer, digest("next-objective"))?;
    assert!(fresh.revalidate(&writer, /*now*/ 50).is_err());
    assert!(
        writer
            .rebuild_learning_episodes_v1(
                fresh.dataset(),
                /*maximum_records*/ 64,
                /*now*/ 50
            )
            .is_err()
    );
    Ok(())
}
