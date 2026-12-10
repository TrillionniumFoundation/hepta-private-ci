//! Actual owner bridge regression using synthetic qualification signatures.

use super::*;
use codex_hepta_agentd::AgentdSharedReplayHostV1;
use codex_hepta_agentd::SharedTerminalCellError;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_types::Generation;
use std::sync::Arc;

#[path = "terminal_publication_owner.rs"]
mod publication;

#[tokio::test]
async fn bound_training_binds_full_relation_and_retains_ack_after_relation_expiry() {
    let source = source("00000000-0000-4000-8000-000000000021").await;
    let mut experiment = Experiment::new(&source.current);
    let mut request = decision();
    request.record_id = id("third.decision");
    request.episode_id = id("third.episode");
    request.selected_candidate_id = id("abstain");
    let evidence = sign(
        experiment.owner.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request).unwrap(),
    );
    let predecessor = experiment
        .owner
        .witness_frontier()
        .unwrap()
        .anchor
        .chain_digest;
    let appended = experiment
        .owner
        .append_decision(predecessor, request, &evidence, /*now*/ 50)
        .unwrap();
    let mut result = outcome(
        "third.result",
        "third.outcome",
        /*predecessor*/ None,
        /*value*/ 0,
    );
    result.episode_id = id("third.episode");
    let evidence = sign(
        experiment.owner.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&result),
    );
    experiment
        .owner
        .append_outcome(appended.chain_digest, result, &evidence, /*now*/ 50)
        .unwrap();
    let dataset = freeze(&experiment.owner, "bound.training.dataset");
    let records = experiment
        .owner
        .read_dataset_records(&dataset, /*now*/ 50)
        .unwrap();
    let mut bindings = Vec::new();
    for record in records {
        if !matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_)) {
            continue;
        }
        let binding = DecisionReplayBindingV1::for_decision(
            &source.current,
            dataset.snapshot.dataset_digest,
            record,
        )
        .unwrap();
        let mut evidence = sign(
            experiment.owner.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &decision_replay_binding_payload_v1(&binding).unwrap(),
        );
        evidence.expires_at = 60;
        evidence.signature = SigningKey::from_bytes(&[1; 32])
            .sign(&evidence.signing_bytes())
            .to_bytes();
        bindings.push(SignedDecisionReplayBindingV1 { binding, evidence });
    }
    let profile = TerminalCellProfileV1 {
        artifact_id: id("bound-terminal-artifact"),
        producer_id: id("bound-terminal-producer"),
        generation: Generation::new(/*value*/ 1).unwrap(),
        sensor_id: id("qualified-state"),
        objective_digest: digest("objective"),
        run_snapshot_digest: digest("run-snapshot"),
        unit_profile_digest: digest("reward-units"),
        action_ids: vec![id("read"), id("abstain")],
        minimum_samples_per_action: 1,
    };
    let host = AgentdSharedReplayHostV1::new(
        Arc::new(source.store),
        source.current.consumer().clone(),
        "terminal.qualification".into(),
        source.current.consumer().agent_id().clone(),
    )
    .unwrap();
    assert!(matches!(
        host.train(
            source.current.policy_id(),
            &experiment.owner,
            &dataset,
            profile.clone(),
            /*now*/ 50
        )
        .await,
        Err(SharedTerminalCellError::Binding("decision source support"))
    ));
    let candidate = host
        .train_bound(
            source.current.policy_id(),
            &experiment.owner,
            &dataset,
            profile.clone(),
            bindings.clone(),
            /*now*/ 50,
        )
        .await
        .unwrap();
    let mut alternate = bindings;
    for signed in &mut alternate {
        signed.evidence.expires_at = 70;
        signed.evidence.signature = SigningKey::from_bytes(&[1; 32])
            .sign(&signed.evidence.signing_bytes())
            .to_bytes();
    }
    let other = host
        .train_bound(
            source.current.policy_id(),
            &experiment.owner,
            &dataset,
            profile,
            alternate,
            /*now*/ 50,
        )
        .await
        .unwrap();
    assert_eq!(
        encode_tabular_payload_v1(candidate.artifact()).unwrap(),
        encode_tabular_payload_v1(other.artifact()).unwrap()
    );
    assert_ne!(
        candidate.source_use_digest(),
        other.source_use_digest(),
        "the publication lineage must retain the exact signed relation set"
    );
    let fixture = publication::PublicationFixture::new(candidate.artifact().producer_id.clone());
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).unwrap();
    let request = fixture.request(&owner, candidate.artifact(), candidate.source_use_digest());
    assert!(
        host.publish(other, &experiment.owner, &mut owner, request.clone())
            .await
            .is_err()
    );
    assert!(owner.registry().records().is_empty());
    let published = host
        .publish(
            candidate.clone(),
            &experiment.owner,
            &mut owner,
            request.clone(),
        )
        .await
        .unwrap();
    let late_load = host
        .publish(
            candidate.clone(),
            &experiment.owner,
            &mut owner,
            request.clone(),
        )
        .await
        .unwrap();
    let acknowledged = published.receipt().clone();
    let (snapshot, bytes) = fixture.files(&owner, candidate.artifact());
    let mut model = host
        .load_published(
            published,
            &experiment.owner,
            snapshot,
            bytes,
            &owner,
            /*now*/ 50,
        )
        .await
        .unwrap();
    host.predict_published(
        &mut model,
        &experiment.owner,
        &owner,
        &id("qualified-state"),
        &id("read"),
        /*now*/ 50,
    )
    .await
    .unwrap();
    experiment
        .owner
        .revalidate_dataset_snapshot(&dataset, /*now*/ 65)
        .unwrap();
    owner.current_registry_view(/*now*/ 65).unwrap();
    assert!(matches!(
        host.predict_published(
            &mut model,
            &experiment.owner,
            &owner,
            &id("qualified-state"),
            &id("read"),
            /*now*/ 65
        )
        .await,
        Err(SharedTerminalCellError::SourceRelation(_))
    ));
    assert!(
        host.predict_published(
            &mut model,
            &experiment.owner,
            &owner,
            &id("qualified-state"),
            &id("read"),
            /*now*/ 50
        )
        .await
        .is_err(),
        "a closed handle does not revive when an old clock value is supplied"
    );
    let (snapshot, bytes) = fixture.files(&owner, candidate.artifact());
    assert!(matches!(
        host.load_published(
            late_load,
            &experiment.owner,
            snapshot,
            bytes,
            &owner,
            /*now*/ 65
        )
        .await,
        Err(SharedTerminalCellError::SourceRelation(_))
    ));
    let mut retry = request.clone();
    retry.now = 65;
    let error = host
        .publish(
            candidate.clone(),
            &experiment.owner,
            &mut owner,
            retry.clone(),
        )
        .await
        .err()
        .unwrap();
    assert_eq!(
        error.acknowledged_publication_receipt(),
        Some(&acknowledged)
    );
    retry.operation_id = id("unknown-bound-publication");
    let error = host
        .publish(candidate, &experiment.owner, &mut owner, retry)
        .await
        .err()
        .unwrap();
    assert!(error.acknowledged_publication_receipt().is_none());
    assert_eq!(owner.registry().records().len(), 1);
}
