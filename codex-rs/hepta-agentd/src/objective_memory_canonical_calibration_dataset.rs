//! Separate real Ledger owners for explicit qualification targets.
//! These labelled records exercise the public loaders; they do not certify
//! empirical user usefulness or reuse the canonical run's production writer.
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::TerminalSupportedCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_bellman_operator::fit_terminal_cell_from_owner_v1;
use codex_hepta_bellman_operator::freeze_supported_terminal_cells_from_owner_v1;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::path::Path;

use super::TestResult;
use super::artifacts::model_pin;
use super::evaluation::clock;
use super::signing;
use crate::CognitiveContextItem;
use crate::CognitiveRankEvaluationContextV1;
use crate::cognitive_action_id;
use crate::cognitive_rank_context_digest_v1;
use crate::cognitive_sensor_id;

pub(super) struct DatasetOwner {
    pub writer: LedgerWriter,
    pub receipt: DatasetSnapshotReceiptV3,
    pub snapshot: LedgerSnapshot,
}

// This is the independent fixture's Decision snapshot, explicitly bound to the
// complete supplied signed-run snapshot. It is not a reconstructed run receipt.
fn fixture_snapshot(record: &RunStartRecordV1) -> Digest32 {
    let snapshot = &record.snapshot;
    let mut bytes = b"qualification.canonical-memory-source-snapshot.v1\0".to_vec();
    bytes.extend_from_slice(&(snapshot.run_id.as_str().len() as u64).to_be_bytes());
    bytes.extend_from_slice(snapshot.run_id.as_str().as_bytes());
    for digest in [
        snapshot.objective_digest,
        snapshot.hard_constraint_digest,
        snapshot.preference_state_digest,
        snapshot.model_tuple_digest,
        snapshot.prompt_registry_digest,
        snapshot.artifact_set_digest,
        snapshot.fence_digest,
        record.runtime_body_digest,
        record.admission.intent_digest,
        record.objective_function_v1_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&snapshot.authority_epoch.to_be_bytes());
    bytes.extend_from_slice(&snapshot.generation.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

#[allow(clippy::too_many_arguments)]
pub(super) fn fit(
    root: &Path,
    name: &str,
    record: &RunStartRecordV1,
    query: &str,
    items: &[CognitiveContextItem],
    targets: &[FixedQ32],
    generation: u64,
) -> TestResult<(TabularOperatorArtifactV1, DatasetOwner)> {
    if items.len() != 2
        || targets.len() != items.len()
        || record.snapshot.objective_digest.is_zero()
        || record.admission.intent_digest.is_zero()
        || record.objective_function_v1_digest.is_zero()
    {
        return Err("qualification requires two exact items and the original signed task".into());
    }
    let objective = record.snapshot.objective_digest;
    let scope = record.authentication.scope_digest;
    let run_snapshot = fixture_snapshot(record);
    let sensor = cognitive_sensor_id(query)?;
    let actions = items
        .iter()
        .map(cognitive_action_id)
        .collect::<Result<Vec<_>, _>>()?;
    if actions[0] == actions[1] {
        return Err("duplicate exact Memory action".into());
    }
    let (mut writer, signing) =
        signing::learning(root, clock()?.ledger_unix_millis(), scope, objective);
    let mut predecessor = writer.snapshot()?.head_digest;
    for (index, action) in actions.iter().enumerate() {
        for replicate in 0..2 {
            let now = clock()?.ledger_unix_millis();
            let key = format!("{name}.training-{index}-{replicate}");
            let mut decision = signing::decision(&key, objective, run_snapshot);
            decision.candidate_ids = actions.clone();
            decision.candidate_ids.push(signing::id("abstain"));
            decision.selected_candidate_id = action.clone();
            decision.completeness.candidate_count = decision.candidate_ids.len().try_into()?;
            decision.completeness.candidates_digest =
                candidate_ids_digest_v2(&decision.candidate_ids);
            decision.completeness.canonical_order_digest =
                candidate_order_digest_v2(&decision.candidate_ids);
            decision.completeness.state_digest = Digest32::of_bytes(sensor.as_str().as_bytes());
            decision.support_digest =
                cognitive_rank_context_digest_v1(&[CognitiveRankEvaluationContextV1 {
                    decision_id: decision.record_id.clone(),
                    query: query.to_owned(),
                    items: items.to_vec(),
                }])?;
            let evidence = signing.sign_at(
                LearningEvidenceRoleV1::Generator,
                &decision_signing_payload_v2(&decision)?,
                now,
            );
            let appended = writer.append_decision(predecessor, decision.clone(), &evidence, now)?;
            let outcome = AuthenticatedOutcomeV1 {
                record_id: signing::id(&format!("{key}.outcome-record")),
                outcome_id: signing::id(&format!("{key}.outcome")),
                episode_id: decision.episode_id,
                observer: signing.principals[1].clone(),
                observed_at: Some(now.checked_sub(20).ok_or("fixture observation clock")?),
                value: Some(targets[index]),
                unit_profile_digest: signing::digest(
                    "qualification.explicit-memory-target.units.v1",
                ),
                support_digest: signing::digest(&format!("{key}.explicit-functional-label")),
                watermark: OutcomeWatermarkV1 {
                    latest_observable_at: now.checked_sub(10).ok_or("fixture watermark clock")?,
                    expected_delay_profile_digest: signing::digest(
                        "qualification.explicit-memory-target.delay.v1",
                    ),
                    terminality: OutcomeTerminalityV1::Terminal,
                    censoring_reason: None,
                    correction_predecessor: None,
                    finalized_at: Some(now.checked_sub(5).ok_or("fixture finalization clock")?),
                },
            };
            let evidence = signing.sign_at(
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&outcome),
                now,
            );
            predecessor = writer
                .append_outcome(appended.chain_digest, outcome, &evidence, now)?
                .chain_digest;
        }
    }
    let now = clock()?.ledger_unix_millis();
    let plan = DatasetFreezePlanV2 {
        snapshot_id: signing::id(&format!("{name}.dataset")),
        objective_digest: objective,
        inclusion_policy_digest: signing::digest("qualification.exact-memory-labelled-records.v1"),
    };
    let evidence = signing.sign_at(
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&writer.snapshot()?, &plan)?,
        now,
    );
    let receipt = writer.freeze_dataset(plan, &evidence, now)?;
    let mut candidate_ids = actions.clone();
    candidate_ids.push(signing::id("abstain"));
    let profile = TerminalSupportedCellProfileV1 {
        cells: TerminalCellProfileV1 {
            artifact_id: signing::id(name),
            producer_id: signing::id("canonical-memory-functional-trainer"),
            generation: Generation::new(generation)?,
            sensor_id: sensor.clone(),
            objective_digest: objective,
            run_snapshot_digest: run_snapshot,
            unit_profile_digest: signing::digest("qualification.explicit-memory-target.units.v1"),
            action_ids: actions.clone(),
            minimum_samples_per_action: 2,
        },
        candidate_ids,
    };
    let snapshot = writer.snapshot()?;
    assert_eq!(snapshot.records().len(), 8);
    let frozen = freeze_supported_terminal_cells_from_owner_v1(
        &writer,
        &receipt,
        profile,
        clock()?.ledger_unix_millis(),
    )?;
    let model = fit_terminal_cell_from_owner_v1(&writer, frozen, clock()?.ledger_unix_millis())?;
    assert_eq!(model.dataset_digest, receipt.snapshot.dataset_digest);
    assert_eq!(writer.snapshot()?, snapshot);
    let loaded = LoadedTabularOperatorV1::from_pinned_payload(
        &encode_tabular_payload_v1(&model)?,
        &model_pin(&model)?,
    )?;
    for (action, expected) in actions.iter().zip(targets) {
        assert_eq!(loaded.predict(&sensor, action)?.value, *expected);
    }
    assert!(loaded.predict(&sensor, &signing::id("abstain")).is_err());
    Ok((
        model,
        DatasetOwner {
            writer,
            receipt,
            snapshot,
        },
    ))
}
