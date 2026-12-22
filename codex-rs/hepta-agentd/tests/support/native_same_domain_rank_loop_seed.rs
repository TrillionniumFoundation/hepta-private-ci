//! The existing historical fixture writer trains both real predecessor payloads.
//! No policy probability is supplied by this module to the evaluator.
use std::path::Path;

use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::TerminalSupportedCellProfileV1;
use codex_hepta_bellman_operator::fit_terminal_cell_from_owner_v1;
use codex_hepta_bellman_operator::freeze_supported_terminal_cells_from_owner_v1;
use codex_hepta_bellman_operator::freeze_terminal_cell_from_owner_v1;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use serde_json::json;

use super::TestResult;
use super::evaluation;
use super::evaluation_owners;
use super::host;
use super::registry;
use super::wire;
use super::wire::Wire;
use codex_hepta_agentd::CognitiveContextItem;
use codex_hepta_agentd::CognitiveRankEvaluationContextV1;
use codex_hepta_agentd::cognitive_action_id;
use codex_hepta_agentd::cognitive_rank_context_digest_v1;
use codex_hepta_agentd::cognitive_sensor_id;

fn append_phase(
    writer: &mut LedgerWriter,
    signing: &evaluation_owners::Signing,
    phase: usize,
    actions: &[StableId],
    items: &[CognitiveContextItem],
) -> TestResult<()> {
    let now = evaluation::clock()?.evidence_unix_micros();
    let mut predecessor = writer.snapshot()?.head_digest;
    for (index, action) in actions.iter().enumerate() {
        for replicate in 0..2 {
            let name = format!("same-domain-historical-{phase}-{index}-{replicate}");
            let mut decision = evaluation_owners::decision(&name)?;
            decision.candidate_ids = actions.to_vec();
            decision
                .candidate_ids
                .push(evaluation_owners::id("abstain")?);
            decision.completeness.candidate_count = decision.candidate_ids.len().try_into()?;
            decision.selected_candidate_id = action.clone();
            decision.completeness.candidates_digest =
                candidate_ids_digest_v2(&decision.candidate_ids);
            decision.completeness.canonical_order_digest =
                candidate_order_digest_v2(&decision.candidate_ids);
            decision.completeness.state_digest =
                Digest32::of_bytes(cognitive_sensor_id("kumquat")?.as_str().as_bytes());
            decision.support_digest =
                cognitive_rank_context_digest_v1(&[CognitiveRankEvaluationContextV1 {
                    decision_id: decision.record_id.clone(),
                    query: "kumquat".into(),
                    items: items.to_vec(),
                }])?;
            let evidence = signing.sign_at(
                LearningEvidenceRoleV1::Generator,
                &decision_signing_payload_v2(&decision)?,
                now,
            );
            let appended = writer.append_decision(predecessor, decision.clone(), &evidence, now)?;
            let value = if phase == 1 && index == 1 {
                FixedQ32::ONE
            } else {
                FixedQ32::ZERO
            };
            let outcome = AuthenticatedOutcomeV1 {
                record_id: evaluation_owners::id(&format!("{name}.outcome-record"))?,
                outcome_id: evaluation_owners::id(&format!("{name}.outcome"))?,
                episode_id: decision.episode_id,
                observer: signing.principals[1].clone(),
                observed_at: Some(now - 20_000),
                value: Some(value),
                unit_profile_digest: evaluation_owners::digest("ranked-memory-unit-profile"),
                support_digest: evaluation_owners::digest(&format!(
                    "{name}.historical-independent-label"
                )),
                watermark: OutcomeWatermarkV1 {
                    latest_observable_at: now - 10_000,
                    expected_delay_profile_digest: evaluation_owners::digest("ranked-memory-delay"),
                    terminality: OutcomeTerminalityV1::Terminal,
                    censoring_reason: None,
                    correction_predecessor: None,
                    finalized_at: Some(now - 5_000),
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
    let now = evaluation::clock()?.evidence_unix_micros();
    let plan = DatasetFreezePlanV2 {
        snapshot_id: evaluation_owners::id(&format!(
            "same-domain-historical-dataset-{generation}"
        ))?,
        objective_digest: evaluation_owners::digest("native-objective"),
        inclusion_policy_digest: evaluation_owners::digest(
            "original-query-memory-terminal-profile",
        ),
    };
    let signature = signing.sign_at(
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&writer.snapshot()?, &plan)?,
        now,
    );
    let dataset = writer.freeze_dataset(plan, &signature, now)?;
    let mut candidate_ids = actions.to_vec();
    candidate_ids.push(evaluation_owners::id("abstain")?);
    let profile = TerminalSupportedCellProfileV1 {
        cells: TerminalCellProfileV1 {
            artifact_id: evaluation_owners::id(&format!("same-domain-ranker-{generation}"))?,
            producer_id: evaluation_owners::id("same-domain-original-terminal-trainer")?,
            generation: Generation::new(generation)?,
            sensor_id: cognitive_sensor_id("kumquat")?,
            objective_digest: evaluation_owners::digest("native-objective"),
            run_snapshot_digest: evaluation_owners::digest("native-run-snapshot"),
            unit_profile_digest: evaluation_owners::digest("ranked-memory-unit-profile"),
            action_ids: actions.to_vec(),
            minimum_samples_per_action: 2,
        },
        candidate_ids,
    };
    let records_before = writer.snapshot()?;
    // Real original-owner controls: complete V1 still refuses to fit an
    // unobserved abstain cell; supported V1 cannot omit an observed action.
    let mut complete = profile.cells.clone();
    complete.action_ids = profile.candidate_ids.clone();
    let legacy = freeze_terminal_cell_from_owner_v1(writer, &dataset, complete, now)?;
    assert!(fit_terminal_cell_from_owner_v1(writer, legacy, now).is_err());
    let mut missing_observed = profile.clone();
    missing_observed.cells.action_ids.pop();
    assert!(
        freeze_supported_terminal_cells_from_owner_v1(writer, &dataset, missing_observed, now)
            .is_err()
    );
    let mut missing_abstain = profile.clone();
    missing_abstain.candidate_ids.pop();
    assert!(
        freeze_supported_terminal_cells_from_owner_v1(writer, &dataset, missing_abstain, now)
            .is_err()
    );
    let mut duplicate = profile.clone();
    duplicate
        .candidate_ids
        .push(duplicate.candidate_ids[0].clone());
    assert!(
        freeze_supported_terminal_cells_from_owner_v1(writer, &dataset, duplicate, now).is_err()
    );
    let mut changed_grammar = profile.clone();
    changed_grammar
        .candidate_ids
        .push(evaluation_owners::id("unobserved-other-candidate")?);
    assert!(
        freeze_supported_terminal_cells_from_owner_v1(writer, &dataset, changed_grammar, now)
            .is_err()
    );
    let mut insufficient = profile.clone();
    insufficient.cells.minimum_samples_per_action = 4096;
    let frozen =
        freeze_supported_terminal_cells_from_owner_v1(writer, &dataset, insufficient, now)?;
    assert!(fit_terminal_cell_from_owner_v1(writer, frozen, now).is_err());
    let frozen =
        freeze_supported_terminal_cells_from_owner_v1(writer, &dataset, profile.clone(), now)?;
    let artifact = fit_terminal_cell_from_owner_v1(writer, frozen, now)?;
    assert_eq!(
        artifact
            .cells
            .iter()
            .map(|cell| cell.action_id.clone())
            .collect::<Vec<_>>(),
        {
            let mut ids = actions.to_vec();
            ids.sort();
            ids
        }
    );
    let mut permuted = profile;
    permuted.candidate_ids.reverse();
    permuted.cells.action_ids.reverse();
    let reordered = freeze_supported_terminal_cells_from_owner_v1(writer, &dataset, permuted, now)?;
    assert_eq!(
        fit_terminal_cell_from_owner_v1(writer, reordered, now)?,
        artifact
    );
    assert_eq!(writer.snapshot()?, records_before);
    Ok((artifact, dataset))
}

pub(super) fn prepare(
    root: &Path,
    owner: AgentId,
    body_generation: u64,
    items: &[CognitiveContextItem],
) -> TestResult<host::PreparedRanker> {
    assert_eq!(body_generation, 3);
    assert_eq!(items.len(), 2);
    std::fs::create_dir(root)?;
    let actions = items
        .iter()
        .map(cognitive_action_id)
        .collect::<Result<Vec<_>, _>>()?;
    assert_ne!(actions[0], actions[1]);
    let now = evaluation::clock()?.evidence_unix_micros();
    let (mut writer, signing) =
        evaluation_owners::learning(&root.join("historical-training-owner"), now, 1_000)?;
    append_phase(&mut writer, &signing, 0, &actions, items)?;
    let (baseline, _) = fit(&writer, &signing, &actions, 2)?;
    append_phase(&mut writer, &signing, 1, &actions, items)?;
    let (seed, dataset) = fit(&writer, &signing, &actions, 3)?;
    let snapshot = writer.snapshot()?;
    assert_eq!(snapshot.records().len(), 16);
    drop(writer);
    let selected = evaluation::qualify(
        &root.join("seed-independent-evaluation"),
        &seed,
        &baseline,
        &dataset,
        &snapshot,
        "kumquat",
        items,
        1,
        &signing,
        false,
    )?;
    let publication = registry::publish_seed(root, &baseline, &seed)?;
    let ranker = registry::load(
        root,
        &publication,
        owner,
        body_generation,
        &selected.selected,
    )?;
    assert_eq!(ranker.metrics(), Default::default());
    let packet = json!({"schema":"qualification.original-same-domain-seed.v1","model":seed.wire(),"publication":publication.wire()});
    wire::save(&root.join("seed-original-model.json"), &packet)?;
    Ok(host::PreparedRanker {
        ranker,
        expected_order: vec![items[1].clone(), items[0].clone()],
        payload_digest: publication.pin.payload_digest,
    })
}

pub(super) fn read_seed(
    root: &Path,
) -> TestResult<(TabularOperatorArtifactV1, registry::Published)> {
    let bytes = std::fs::read(root.join("seed-original-model.json"))?;
    let packet = wire::read_pinned(
        &root.join("seed-original-model.json"),
        Digest32::of_bytes(&bytes),
    )?;
    let fields = wire::exact(&packet, &["schema", "model", "publication"])?;
    if fields["schema"] != "qualification.original-same-domain-seed.v1" {
        return Err("seed schema".into());
    }
    let model = TabularOperatorArtifactV1::read(&fields["model"])?;
    let publication = registry::Published::read(&fields["publication"])?;
    if codex_hepta_bellman_operator::encode_tabular_payload_v1(&model)?
        != std::fs::read(publication.payload(root))?
    {
        return Err("original seed payload changed".into());
    }
    if evaluation::pin(&model)? != publication.pin {
        return Err("original seed pin changed".into());
    }
    Ok((model, publication))
}
