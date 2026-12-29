//! Train only the action with an independently observed actual native result.
//! The original complete read/abstain candidate set and signatures stay intact.
use std::fs::File;

use codex_hepta_agentd::*;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::TerminalCellSubsetProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;

use crate::TestResult;
use crate::host::DriverHost;
use crate::owners;
use crate::owners::digest;
use crate::owners::id;

#[path = "native_canonical_publication.rs"]
mod publication;

pub(super) struct Trained {
    pub candidate: Box<SharedTerminalCandidateV1>,
    pub model: SharedTerminalRuntimeModelV1,
}

pub(super) async fn train(host: &DriverHost) -> TestResult<Trained> {
    let SharedTerminalRuntimeReplyV1::Snapshot(before) = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::Snapshot)
        .await?
    else {
        return Err("before-training Snapshot".into());
    };
    let outcome = before
        .records()
        .iter()
        .find_map(|record| match &record.event {
            LedgerEvent::AuthenticatedOutcomeV2(value) => Some(value.clone()),
            _ => None,
        })
        .ok_or("actual native Outcome missing")?;
    assert_eq!(
        outcome.terminality,
        AuthenticatedOutcomeTerminality::Terminal
    );
    assert_eq!(outcome.value, Some(FixedQ32::ONE));
    let batch = CreditAllocationBatchV1 {
        batch_id: id("canonical.native.credit")?,
        episode_id: host.original.decision.episode_id.clone(),
        outcome_id: outcome.outcome_id.clone(),
        allocator: host.signing.principals[3].clone(),
        terminal_outcome: outcome.value.ok_or("terminal target missing")?,
        allocations: vec![CreditAllocationV1 {
            target_id: id("canonical.native.policy")?,
            credit: FixedQ32::ONE,
        }],
        conservation_residual: FixedQ32::ZERO,
        support_digest: digest("canonical.native.independent.credit"),
        finalized: true,
    };
    let credit = finalize_credit_batch(batch.clone(), owners::now_ms()?)?;
    let evidence = host.signing.sign(
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&batch, credit.batch_digest),
    )?;
    host.handle
        .call(SharedTerminalRuntimeRequestV1::Credit {
            ledger_binding_digest: digest("native-ledger-binding"),
            predecessor: before.head_digest,
            batch: Box::new(batch),
            evidence: Box::new(evidence),
        })
        .await?;
    let SharedTerminalRuntimeReplyV1::Snapshot(snapshot) = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::Snapshot)
        .await?
    else {
        return Err("freeze Snapshot".into());
    };
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("canonical.native.dataset")?,
        objective_digest: host.signing.verifier.objective_digest(),
        inclusion_policy_digest: digest("canonical.native.exact-output"),
    };
    let evidence = host.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan)?,
    )?;
    let SharedTerminalRuntimeReplyV1::Dataset(dataset) = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::Freeze {
            plan,
            evidence: Box::new(evidence),
        })
        .await?
    else {
        return Err("actual evaluator freeze".into());
    };
    let source = host
        .source
        .read_shared_experience(
            &FederationConsumerAccess::new(
                host.identity.agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&host.identity.workspace),
            ),
            &host.policy,
            &SharedExperiencePurposeV1::Replay {
                parameter_scope: "native.terminal".into(),
                artifact_consumer: host.identity.agent_id.clone(),
            },
        )
        .await?;
    let bindings = snapshot
        .records()
        .iter()
        .filter(|record| matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_)))
        .map(|record| {
            let binding = DecisionReplayBindingV1::for_decision(
                &source,
                dataset.snapshot.dataset_digest,
                record,
            )?;
            let evidence = host.signing.sign(
                LearningEvidenceRoleV1::Generator,
                &decision_replay_binding_payload_v1(&binding)?,
            )?;
            Ok(SignedDecisionReplayBindingV1 { binding, evidence })
        })
        .collect::<TestResult<Vec<_>>>()?;
    let profile = TerminalCellProfileV1 {
        artifact_id: id("canonical.native.model.v2")?,
        producer_id: id("native-cell-producer")?,
        generation: Generation::new(/*value*/ 2)?,
        sensor_id: id("canonical.trained-state")?,
        objective_digest: host.signing.verifier.objective_digest(),
        run_snapshot_digest: host.original.decision.run_snapshot_digest,
        unit_profile_digest: outcome.unit_profile_digest,
        action_ids: host.original.decision.candidate_ids.clone(),
        minimum_samples_per_action: 1,
    };
    let legacy = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::TrainBound {
            policy_id: host.policy.clone(),
            dataset: dataset.clone(),
            profile: profile.clone(),
            source_bindings: bindings.clone(),
        })
        .await;
    assert!(
        matches!(legacy, Err(SharedTerminalRuntimeErrorV1::Cell(_))),
        "legacy full coverage must not invent abstain targets"
    );
    for actions in [
        Vec::new(),
        vec![id("outside")?],
        vec![id("abstain")?],
        profile.action_ids.clone(),
    ] {
        let result = host
            .handle
            .call(SharedTerminalRuntimeRequestV1::TrainBoundSubset {
                policy_id: host.policy.clone(),
                dataset: dataset.clone(),
                profile: TerminalCellSubsetProfileV1 {
                    complete: profile.clone(),
                    trained_action_ids: actions,
                },
                source_bindings: bindings.clone(),
            })
            .await;
        assert!(result.is_err(), "invalid or unobserved subset cannot train");
    }
    let SharedTerminalRuntimeReplyV1::Candidate(candidate) = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::TrainBoundSubset {
            policy_id: host.policy.clone(),
            dataset,
            profile: TerminalCellSubsetProfileV1 {
                complete: profile,
                trained_action_ids: vec![id("read")?],
            },
            source_bindings: bindings,
        })
        .await?
    else {
        return Err("observed subset candidate".into());
    };
    assert_eq!(candidate.artifact().cells.len(), 1);
    assert_eq!(candidate.artifact().cells[0].action_id, id("read")?);
    assert_eq!(candidate.artifact().cells[0].mean_target, FixedQ32::ONE);
    let request = publication::publication_request(&candidate, owners::now_ms()?);
    let SharedTerminalRuntimeReplyV1::Publication(published) = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::Publish {
            candidate: candidate.clone(),
            request: Box::new(request),
        })
        .await?
    else {
        return Err("actual publication".into());
    };
    let root = host.root.path().join("artifacts");
    let snapshot = std::fs::read_dir(root.join("registries"))?
        .map(|entry| entry.map(|entry| entry.path()))
        .collect::<Result<Vec<_>, _>>()?
        .into_iter()
        .find(|path| {
            path.file_name().is_some_and(|name| {
                name.to_string_lossy()
                    .starts_with(&format!("{}-", published.receipt().registry_head_digest))
            })
        })
        .ok_or("published registry file")?;
    let payload = root.join("payloads").join(format!(
        "{}-{}.bin",
        candidate.artifact().artifact_id,
        Digest32::of_bytes(&encode_tabular_payload_v1(candidate.artifact())?)
    ));
    let SharedTerminalRuntimeReplyV1::Loaded(model) = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::Load {
            publication: published,
            snapshot: File::open(snapshot)?,
            payload: File::open(payload)?,
        })
        .await?
    else {
        return Err("native resident model".into());
    };
    assert!(matches!(
        host.handle
            .call(SharedTerminalRuntimeRequestV1::Predict {
                model: model.clone(),
                sensor: id("canonical.trained-state")?,
                action: id("abstain")?,
            })
            .await,
        Err(SharedTerminalRuntimeErrorV1::UncoveredCell { .. })
    ));
    let SharedTerminalRuntimeReplyV1::Prediction(prediction) = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::Predict {
            model: model.clone(),
            sensor: id("canonical.trained-state")?,
            action: id("read")?,
        })
        .await?
    else {
        return Err("current covered prediction".into());
    };
    assert_eq!(prediction.value, FixedQ32::ONE);
    assert!(prediction.learned && prediction.synthetic);
    assert_eq!(
        prediction.authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    Ok(Trained { candidate, model })
}
