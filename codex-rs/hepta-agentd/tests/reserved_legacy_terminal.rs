//! The legacy constant-state Cell must reject complete or partial V3 sources.
#![cfg(unix)]

use codex_hepta_bellman_operator::*;
use codex_hepta_bellman_operator::authoritative as qualified;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Generation;

#[allow(dead_code, reason = "reuse the original durable owner fixture")]
#[path = "support/terminal_cell_owner.rs"]
mod ledger;
#[allow(
    dead_code,
    reason = "reserved fixture uses the existing typed row helpers"
)]
#[path = "support/cell_head_memory_source.rs"]
mod memory;
#[allow(dead_code, reason = "reserved fixture uses the existing result type")]
#[path = "support/cell_head_source_set_model_update.rs"]
mod numerical;
#[allow(dead_code, reason = "reuse the original reserved writer fixture")]
#[path = "support/reserved_replay.rs"]
mod reserved;
use ledger::digest;
use ledger::id;
use ledger::sign;
use numerical::TestResult;

fn append_legacy(owner: &mut LedgerWriter, action: &str) -> TestResult {
    let mut decision = ledger::decision();
    decision.record_id = id(&format!("legacy-{action}-decision"));
    decision.episode_id = id(&format!("legacy-{action}-episode"));
    decision.selected_candidate_id = id(action);
    let evidence = sign(
        owner.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision)?,
    );
    let predecessor = owner.snapshot()?.head_digest;
    let appended = owner.append_decision(predecessor, decision.clone(), &evidence, 50)?;
    let mut outcome = ledger::outcome(
        &format!("legacy-{action}-outcome"),
        &format!("legacy-{action}-outcome-id"),
        None,
        100,
    );
    outcome.episode_id = decision.episode_id;
    let evidence = sign(
        owner.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    owner.append_outcome(appended.chain_digest, outcome, &evidence, 50)?;
    Ok(())
}

fn profile() -> TestResult<TerminalCellProfileV1> {
    Ok(TerminalCellProfileV1 {
        artifact_id: id("legacy-terminal-cell"),
        producer_id: id("operator"),
        generation: Generation::new(1)?,
        sensor_id: id("fixed-state"),
        objective_digest: digest("objective"),
        run_snapshot_digest: digest("run-snapshot"),
        unit_profile_digest: digest("reward-units"),
        action_ids: vec![id("abstain"), id("read")],
        minimum_samples_per_action: 1,
    })
}

fn qualified_profile() -> TestResult<qualified::TerminalCellProfileV1> {
    let profile = profile()?;
    Ok(qualified::TerminalCellProfileV1 {
        artifact_id: profile.artifact_id,
        producer_id: profile.producer_id,
        generation: profile.generation,
        sensor_id: profile.sensor_id,
        objective_digest: profile.objective_digest,
        run_snapshot_digest: profile.run_snapshot_digest,
        unit_profile_digest: profile.unit_profile_digest,
        action_ids: profile.action_ids,
        minimum_samples_per_action: profile.minimum_samples_per_action,
    })
}

fn plan() -> DatasetFreezePlanV2 {
    DatasetFreezePlanV2 {
        snapshot_id: id("terminal-source-dataset"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("all-active"),
    }
}

#[test]
fn legacy_terminal_cell_refuses_mixed_reserved_sources_without_partial_training() -> TestResult {
    // A real signed legacy freeze still yields both action targets.
    let legacy_files = ledger::Fixture::new();
    let mut legacy = legacy_files.writer();
    append_legacy(&mut legacy, "read")?;
    append_legacy(&mut legacy, "abstain")?;
    let evidence = sign(
        legacy.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&legacy.snapshot()?, &plan())?,
    );
    let dataset = legacy.freeze_dataset(plan(), &evidence, 50)?;
    let frozen = freeze_terminal_cell_from_owner_v1(&legacy, &dataset, profile()?, 50)?;
    assert_eq!(frozen.sample_count(), 2);
    fit_terminal_cell_from_owner_v1(&legacy, frozen, 50)?;
    let qualified = qualified::freeze_terminal_cell_from_owner_v1(
        &legacy,
        &dataset,
        qualified_profile()?,
        /*now*/ 50,
    )?;
    assert_eq!(qualified.sample_count(), 2);

    // These exact same V2 targets coexist with a real original reservation,
    // V3 Decision and independently signed tag12 outcome in the owner.
    let mut reserved = reserved::ReservedFixture::new()?;
    append_legacy(&mut reserved.writer, "read")?;
    append_legacy(&mut reserved.writer, "abstain")?;
    let snapshot = reserved.writer.snapshot()?;
    let evidence = sign(
        reserved.writer.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &reserved_dataset_freeze_signing_payload_v1(&snapshot, &plan())?,
    );
    let receipt = reserved
        .writer
        .freeze_reserved_dataset_v1(plan(), &evidence, 50)?;
    assert_eq!(receipt.dataset.snapshot.source_record_digests.len(), 7);
    let before = (snapshot.clone(), reserved.writer.witness_frontier()?);
    assert!(matches!(
        freeze_terminal_cell_from_owner_v1(&reserved.writer, &receipt.dataset, profile()?, 50),
        Err(TerminalCellError::Unsupported(
            "reserved source requires reservation-aware Cell profile"
        ))
    ));
    assert!(matches!(
        qualified::freeze_terminal_cell_from_owner_v1(
            &reserved.writer,
            &receipt.dataset,
            qualified_profile()?,
            /*now*/ 50,
        ),
        Err(qualified::TerminalCellError::Unsupported(
            "reserved source requires reservation-aware Cell profile"
        ))
    ));

    // A self-consistent legacy envelope must also reject each reserved event
    // independently; it cannot avoid the guard by omitting the other ancestors.
    let legacy_sources: Vec<_> = snapshot
        .records()
        .iter()
        .filter(|record| {
            matches!(
                &record.event,
                LedgerEvent::AuthenticatedDecisionV2(_) | LedgerEvent::AuthenticatedOutcomeV2(_)
            )
        })
        .map(|record| record.event_digest)
        .collect();
    let reserved_sources: Vec<_> = snapshot
        .records()
        .iter()
        .filter(|record| {
            matches!(
                &record.event,
                LedgerEvent::AuthenticatedInputReservationV1(_)
                    | LedgerEvent::AuthenticatedDecisionV3(_)
                    | LedgerEvent::AuthenticatedReservedOutcomeV3(_)
            )
        })
        .map(|record| record.event_digest)
        .collect();
    assert_eq!(reserved_sources.len(), 3);
    let d = &receipt.dataset;
    for reserved_source in reserved_sources {
        let mut sources = legacy_sources.clone();
        sources.push(reserved_source);
        let partial = freeze_dataset_receipt_v3(
            DatasetFreezeRequestV1 {
                snapshot_id: d.snapshot.snapshot_id.clone(),
                producer: d.producer.clone(),
                ledger_head_digest: d.snapshot.ledger_head_digest,
                objective_digest: d.snapshot.objective_digest,
                eligible_frontier: d.snapshot.eligible_frontier,
                outcome_watermark: d.snapshot.outcome_watermark,
                correction_cut_digest: d.correction_cut_digest,
                revocation_cut_digest: d.revocation_cut_digest,
                inclusion_policy_digest: d.inclusion_policy_digest,
                source_record_digests: sources,
                pending_outcomes: d.snapshot.pending_outcomes,
                censored_outcomes: d.snapshot.censored_outcomes,
            },
            50,
        )?;
        reserved.writer.revalidate_dataset_snapshot(&partial, 50)?;
        assert!(matches!(
            freeze_terminal_cell_from_owner_v1(&reserved.writer, &partial, profile()?, 50),
            Err(TerminalCellError::Unsupported(
                "reserved source requires reservation-aware Cell profile"
            ))
        ));
        assert!(matches!(
            qualified::freeze_terminal_cell_from_owner_v1(
                &reserved.writer,
                &partial,
                qualified_profile()?,
                /*now*/ 50,
            ),
            Err(qualified::TerminalCellError::Unsupported(
                "reserved source requires reservation-aware Cell profile"
            ))
        ));
    }
    assert_eq!(
        (
            reserved.writer.snapshot()?,
            reserved.writer.witness_frontier()?
        ),
        before
    );
    Ok(())
}
