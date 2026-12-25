//! Post-output dataset lineage and a genuinely new supported Cell candidate.
//! No unobserved abstain reward, deployment selection or external action is added.

use std::fs::File;

use anyhow::Result;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::TerminalSupportedCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use crate::CanonicalProviderOutputCaptureAttemptV1;
use crate::DecisionReplayBindingV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedDecisionReplayBindingV1;
use crate::decision_replay_binding_payload_v1;
use crate::intuition_policy::shared_terminal_runtime_tests::training::publication_request;

use super::fixture::LearningFixture;
use super::owner::original;

pub(super) async fn exercise(
    fixture: &LearningFixture,
    source: &SharedExperienceUseV1,
    retained: &CanonicalProviderOutputCaptureAttemptV1,
    append: &AppendReceipt,
) -> Result<()> {
    let decision = fixture
        .owners
        .original
        .get()
        .ok_or_else(|| anyhow::anyhow!("original product Decision"))?;
    let Reply::Snapshot(snapshot) = fixture.handle.call(Request::Snapshot).await? else {
        anyhow::bail!("original snapshot reply")
    };
    assert_eq!(snapshot.records().len(), 2);
    assert_eq!(snapshot.head_digest, append.chain_digest);
    assert_eq!(
        snapshot.records()[0].event_digest,
        retained.binding.output.original_policy.append.event_digest
    );
    assert_eq!(snapshot.records()[1].event_digest, append.event_digest);
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &snapshot.records()[1].event else {
        anyhow::bail!("original authenticated Outcome absent");
    };
    assert_eq!(
        outcome.support_digest,
        retained.binding.outcome_support_digest()?
    );
    assert_eq!(outcome.value, retained.intent.outcome.value);
    let plan = DatasetFreezePlanV2 {
        snapshot_id: StableId::new("canonical-post-output-dataset")?,
        objective_digest: decision.decision.objective_digest,
        inclusion_policy_digest: Digest32::of_bytes(
            b"qualification.one-actual-canonical-provider-outcome.v1",
        ),
    };
    let evidence = original(fixture.owners.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan)?,
    ))?;
    let Reply::Dataset(dataset) = fixture
        .handle
        .call(Request::Freeze {
            plan,
            evidence: Box::new(evidence),
        })
        .await?
    else {
        anyhow::bail!("actual dataset freeze reply")
    };
    let mut actual = dataset.snapshot.source_record_digests.clone();
    let mut expected = vec![
        retained.binding.output.original_policy.append.event_digest,
        append.event_digest,
    ];
    actual.sort();
    expected.sort();
    assert_eq!(actual, expected, "both exact post-output ledger records");
    let bindings = fixture
        .owners
        .learning
        .with_writer(|writer| -> Result<Vec<_>> {
            let records =
                writer.read_dataset_records(&dataset, crate::authbus_ingress::now_ms()?)?;
            records
                .into_iter()
                .filter(|record| matches!(&record.event, LedgerEvent::AuthenticatedDecisionV2(_)))
                .map(|record| {
                    let binding = DecisionReplayBindingV1::for_decision(
                        source,
                        dataset.snapshot.dataset_digest,
                        record,
                    )?;
                    assert_eq!(
                        binding.decision_event_digest,
                        retained.binding.output.original_policy.append.event_digest
                    );
                    assert_eq!(
                        binding.decision_support_digest,
                        decision.decision.support_digest
                    );
                    let evidence = original(fixture.owners.signing.sign(
                        LearningEvidenceRoleV1::Generator,
                        &decision_replay_binding_payload_v1(&binding)?,
                    ))?;
                    Ok(SignedDecisionReplayBindingV1 { binding, evidence })
                })
                .collect()
        })??;
    assert_eq!(bindings.len(), 1);
    let selected = decision.decision.selected_candidate_id.clone();
    let sensor = StableId::new("canonical-post-output-state")?;
    let cells = TerminalCellProfileV1 {
        artifact_id: StableId::new("canonical-post-output-terminal-candidate")?,
        producer_id: StableId::new("native-cell-producer")?,
        generation: Generation::new(1)?,
        sensor_id: sensor.clone(),
        objective_digest: decision.decision.objective_digest,
        run_snapshot_digest: decision.decision.run_snapshot_digest,
        unit_profile_digest: retained.intent.outcome.unit_profile_digest,
        action_ids: decision.decision.candidate_ids.clone(),
        minimum_samples_per_action: 1,
    };
    assert!(
        fixture
            .handle
            .call(Request::TrainBound {
                policy_id: source.policy_id().clone(),
                dataset: dataset.clone(),
                profile: cells.clone(),
                source_bindings: bindings.clone(),
            })
            .await
            .is_err(),
        "legacy full-coverage fit must refuse unobserved abstain"
    );
    let mut cells = cells;
    cells.action_ids = vec![selected.clone()];
    let profile = TerminalSupportedCellProfileV1 {
        cells,
        candidate_ids: decision.decision.candidate_ids.clone(),
    };
    let unobserved = decision
        .decision
        .candidate_ids
        .iter()
        .find(|candidate| *candidate != &selected)
        .cloned()
        .ok_or_else(|| anyhow::anyhow!("the original complete grammar must retain abstain"))?;
    let mut excluded = profile.clone();
    excluded.cells.action_ids = vec![unobserved];
    assert!(
        fixture
            .handle
            .call(Request::TrainSupportedBound {
                policy_id: source.policy_id().clone(),
                dataset: dataset.clone(),
                profile: excluded,
                source_bindings: bindings.clone(),
            })
            .await
            .is_err(),
        "supported fitting cannot drop the actually observed action"
    );
    let mut wrong_role = bindings.clone();
    wrong_role[0].evidence = original(fixture.owners.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &decision_replay_binding_payload_v1(&wrong_role[0].binding)?,
    ))?;
    assert!(
        fixture
            .handle
            .call(Request::TrainSupportedBound {
                policy_id: source.policy_id().clone(),
                dataset: dataset.clone(),
                profile: profile.clone(),
                source_bindings: wrong_role,
            })
            .await
            .is_err(),
        "only the original Generator may attest this dataset relation"
    );
    let Reply::Candidate(candidate) = fixture
        .handle
        .call(Request::TrainSupportedBound {
            policy_id: source.policy_id().clone(),
            dataset: dataset.clone(),
            profile,
            source_bindings: bindings,
        })
        .await?
    else {
        anyhow::bail!("actual supported candidate reply")
    };
    assert_eq!(candidate.dataset_receipt(), dataset.as_ref());
    let artifact = candidate.artifact();
    assert_eq!(artifact.dataset_digest, dataset.snapshot.dataset_digest);
    assert_eq!(artifact.cells.len(), 1);
    assert_eq!(artifact.cells[0].action_id, selected);
    assert_eq!(artifact.cells[0].sample_count, 1);
    assert_eq!(
        Some(artifact.cells[0].mean_target),
        retained.intent.outcome.value
    );
    assert_eq!(artifact.authority, AuthorityPosture::DENY_ALL);
    {
        let before = fixture
            .generation
            .calibration
            .lock()
            .map_err(|_| anyhow::anyhow!("pre-request calibration owner poisoned"))?;
        let before = before
            .as_ref()
            .ok_or_else(|| anyhow::anyhow!("original calibrated model"))?;
        assert_ne!(artifact.artifact_id, before.model.artifact_id);
        assert_ne!(artifact.dataset_digest, before.model.dataset_digest);
        assert_ne!(
            artifact.dataset_digest,
            before.values.pin().calibration_dataset_digest
        );
    }
    let request = publication_request(&candidate, crate::authbus_ingress::now_ms()?);
    assert_eq!(
        request
            .admission
            .validated_manifest
            .manifest
            .source_dataset_digests,
        vec![dataset.snapshot.dataset_digest],
    );
    assert!(
        request
            .admission
            .validated_manifest
            .manifest
            .lineage_digests
            .contains(&candidate.source_use_digest())
    );
    let Reply::Publication(publication) = fixture
        .handle
        .call(Request::Publish {
            candidate: candidate.clone(),
            request: Box::new(request),
        })
        .await?
    else {
        anyhow::bail!("actual artifact writer reply")
    };
    let acknowledged = publication.receipt().clone();
    let root = fixture.owners.root.path().join("artifacts");
    let registry = std::fs::read_dir(root.join("registries"))?
        .collect::<std::io::Result<Vec<_>>>()?
        .into_iter()
        .map(|entry| entry.path())
        .find(|path| {
            path.file_name().is_some_and(|name| {
                name.to_string_lossy()
                    .starts_with(&format!("{}-", acknowledged.registry_head_digest))
            })
        })
        .ok_or_else(|| anyhow::anyhow!("actual acknowledged registry snapshot absent"))?;
    let payload = root.join("payloads").join(format!(
        "{}-{}.bin",
        artifact.artifact_id,
        Digest32::of_bytes(&encode_tabular_payload_v1(artifact)?)
    ));
    let Reply::Loaded(model) = fixture
        .handle
        .call(Request::Load {
            publication,
            snapshot: File::open(registry)?,
            payload: File::open(payload)?,
        })
        .await?
    else {
        anyhow::bail!("actual published candidate load reply")
    };
    let Reply::Prediction(prediction) = fixture
        .handle
        .call(Request::Predict {
            model: model.clone(),
            sensor: sensor.clone(),
            action: selected.clone(),
        })
        .await?
    else {
        anyhow::bail!("actual read-only prediction reply")
    };
    assert_eq!(Some(prediction.value), retained.intent.outcome.value);
    assert_eq!(prediction.authority, AuthorityPosture::DENY_ALL);
    assert!(prediction.learned);
    assert!(!prediction.synthetic);
    fixture
        .base
        .agentd
        ._fixture
        .cognitive
        .revoke_shared_experience(
            &CognitiveAccess::agent_private(
                fixture
                    .base
                    .agentd
                    ._fixture
                    .state
                    .identity()
                    .agent_id
                    .clone(),
            ),
            source,
        )
        .await?;
    assert!(
        fixture
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor,
                action: selected,
            })
            .await
            .is_err(),
        "retired original Replay permission invalidates the loaded candidate"
    );
    let Reply::Snapshot(after) = fixture.handle.call(Request::Snapshot).await? else {
        anyhow::bail!("actual final Ledger snapshot")
    };
    assert_eq!(
        after.head_digest, append.chain_digest,
        "dataset, candidate publication and current-read failures append no second Outcome"
    );
    Ok(())
}
