//! Real native-millisecond Ledger observations, freeze and tabular fitting.
use super::*;
use codex_hepta_bellman_operator::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

pub(super) struct Models {
    pub writer: LedgerWriter,
    pub signing: evaluation_owners::Signing,
    pub baseline: TabularOperatorArtifactV1,
    pub candidate: TabularOperatorArtifactV1,
    pub dataset: DatasetSnapshotReceiptV3,
}

fn append_phase(
    writer: &mut LedgerWriter,
    signing: &evaluation_owners::Signing,
    phase: usize,
    actions: &[StableId],
    items: &[crate::CognitiveContextItem],
) -> TestResult<()> {
    let now = evaluation::clock()?.ledger_unix_millis();
    let mut predecessor = writer.snapshot()?.head_digest;
    for (index, action) in actions.iter().enumerate() {
        for replicate in 0..2 {
            let name = format!("startup-{phase}-{index}-{replicate}");
            let mut decision = evaluation_owners::decision(&name);
            decision.candidate_ids = actions.to_vec();
            decision.candidate_ids.push(id("abstain"));
            decision.completeness.candidate_count = decision.candidate_ids.len().try_into()?;
            decision.selected_candidate_id = action.clone();
            decision.completeness.candidates_digest =
                candidate_ids_digest_v2(&decision.candidate_ids);
            decision.completeness.canonical_order_digest =
                candidate_order_digest_v2(&decision.candidate_ids);
            decision.completeness.state_digest =
                Digest32::of_bytes(crate::cognitive_sensor_id("kumquat")?.as_str().as_bytes());
            decision.support_digest = crate::cognitive_rank_context_digest_v1(&[
                crate::CognitiveRankEvaluationContextV1 {
                    decision_id: decision.record_id.clone(),
                    query: "kumquat".into(),
                    items: items.to_vec(),
                },
            ])?;
            let evidence = signing.sign_at(
                LearningEvidenceRoleV1::Generator,
                &decision_signing_payload_v2(&decision)?,
                now,
            );
            let appended = writer.append_decision(predecessor, decision.clone(), &evidence, now)?;
            let outcome = AuthenticatedOutcomeV1 {
                record_id: id(&format!("{name}.outcome-record")),
                outcome_id: id(&format!("{name}.outcome")),
                episode_id: decision.episode_id,
                observer: signing.principals[1].clone(),
                observed_at: Some(now - 20),
                value: Some(if phase == 1 && index == 1 {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                }),
                unit_profile_digest: digest("ranked-memory-unit-profile"),
                support_digest: digest(&format!("{name}.independent-fixture-label")),
                watermark: OutcomeWatermarkV1 {
                    latest_observable_at: now - 10,
                    expected_delay_profile_digest: digest("ranked-memory-delay"),
                    terminality: OutcomeTerminalityV1::Terminal,
                    censoring_reason: None,
                    correction_predecessor: None,
                    finalized_at: Some(now - 5),
                },
            };
            let signed = signing.sign_at(
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&outcome),
                now,
            );
            predecessor = writer
                .append_outcome(appended.chain_digest, outcome, &signed, now)?
                .chain_digest;
        }
    }
    Ok(())
}

fn fit(
    writer: &LedgerWriter,
    signing: &evaluation_owners::Signing,
    actions: &[StableId],
    generation: u64,
) -> TestResult<(TabularOperatorArtifactV1, DatasetSnapshotReceiptV3)> {
    let now = evaluation::clock()?.ledger_unix_millis();
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id(&format!("startup.dataset-{generation}")),
        objective_digest: digest("native-objective"),
        inclusion_policy_digest: digest("startup-original-terminal-profile"),
    };
    let signed = signing.sign_at(
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&writer.snapshot()?, &plan)?,
        now,
    );
    let dataset = writer.freeze_dataset(plan, &signed, now)?;
    let mut candidates = actions.to_vec();
    candidates.push(id("abstain"));
    let profile = TerminalSupportedCellProfileV1 {
        cells: TerminalCellProfileV1 {
            artifact_id: id(&format!("startup.ranker-{generation}")),
            producer_id: id("process.producer"),
            generation: Generation::new(generation)?,
            sensor_id: crate::cognitive_sensor_id("kumquat")?,
            objective_digest: digest("native-objective"),
            run_snapshot_digest: digest("native-run-snapshot"),
            unit_profile_digest: digest("ranked-memory-unit-profile"),
            action_ids: actions.to_vec(),
            minimum_samples_per_action: 2,
        },
        candidate_ids: candidates,
    };
    let before = writer.snapshot()?;
    let frozen = freeze_supported_terminal_cells_from_owner_v1(writer, &dataset, profile, now)?;
    let model = fit_terminal_cell_from_owner_v1(writer, frozen, now)?;
    assert_eq!(writer.snapshot()?, before);
    Ok((model, dataset))
}

pub(super) fn prepare(path: &Path, items: &[crate::CognitiveContextItem]) -> TestResult<Models> {
    let actions = items
        .iter()
        .map(crate::cognitive_action_id)
        .collect::<Result<Vec<_>, _>>()?;
    let now = evaluation::clock()?.ledger_unix_millis();
    let (mut writer, signing) = evaluation_owners::learning(path, now, 1);
    append_phase(&mut writer, &signing, 0, &actions, items)?;
    let (baseline, _) = fit(&writer, &signing, &actions, 1)?;
    append_phase(&mut writer, &signing, 1, &actions, items)?;
    let (candidate, dataset) = fit(&writer, &signing, &actions, 2)?;
    assert_eq!(writer.snapshot()?.records().len(), 16);
    assert_ne!(baseline.artifact_digest, candidate.artifact_digest);
    Ok(Models {
        writer,
        signing,
        baseline,
        candidate,
        dataset,
    })
}
