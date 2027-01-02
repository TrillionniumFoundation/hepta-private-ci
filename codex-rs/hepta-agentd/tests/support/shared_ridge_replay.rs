//! One-hop source/row/native-fit/actual-owner regression; no external teacher claim.

use super::*;
use codex_hepta_agentd::AgentdSharedReplayHostV1;
use codex_hepta_agentd::NumericObservationRidgeProfileV1;
use codex_hepta_agentd::PreparedSharedRidgeInputV1;
use codex_hepta_agentd::SharedRidgeCandidateV1;
use codex_hepta_agentd::SharedRidgeCellErrorV1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_neuron::encode_cell_head_payload_v1;
use std::sync::Arc;

#[path = "shared_ridge_fixture.rs"]
mod fixture;
#[allow(dead_code, reason = "reuse the actual signed publication fixture")]
#[path = "terminal_publication_owner.rs"]
mod publication;

fn host(store: Arc<CognitiveStore>, current: &SharedExperienceUseV1) -> AgentdSharedReplayHostV1 {
    let SharedExperiencePurposeV1::Replay {
        parameter_scope, ..
    } = current.purpose()
    else {
        panic!("fixture requires Replay");
    };
    AgentdSharedReplayHostV1::new(
        store,
        current.consumer().clone(),
        parameter_scope.clone(),
        current.consumer().agent_id().clone(),
    )
    .unwrap()
}

async fn ridge_source(content: &serde_json::Value) -> Source {
    source_with_scope(
        "00000000-0000-4000-8000-000000000021",
        &content.to_string(),
        &fixture::profile().parameter_scope().unwrap(),
    )
    .await
}

async fn reopen(root: &tempfile::TempDir, current: &SharedExperienceUseV1) -> Arc<CognitiveStore> {
    let fleet = HeptaFleetRoot::parse(root.path().join("fleet").canonicalize().unwrap())
        .unwrap()
        .layout();
    Arc::new(
        CognitiveStore::open(&fleet.agent(current.owner_id()))
            .await
            .unwrap(),
    )
}

async fn prepare(
    host: &AgentdSharedReplayHostV1,
    experiment: &Experiment,
    current: &SharedExperienceUseV1,
) -> PreparedSharedRidgeInputV1 {
    host.prepare_ridge(
        current.policy_id(),
        &experiment.owner,
        &experiment.dataset,
        fixture::profile(),
        experiment.signed.clone(),
        /*now*/ 50,
    )
    .await
    .unwrap()
}

async fn fit(
    host: &AgentdSharedReplayHostV1,
    experiment: &Experiment,
    current: &SharedExperienceUseV1,
) -> SharedRidgeCandidateV1 {
    let prepared = prepare(host, experiment, current).await;
    let (state, plan) = fixture::plan(&prepared, &fixture::profile(), current);
    let scope = plan.update.scope.clone();
    let before = state.snapshot(&scope).unwrap();
    let candidate = host
        .fit_ridge(prepared, &experiment.owner, &state, plan, /*now*/ 50)
        .await
        .unwrap();
    assert_eq!(
        state.snapshot(&scope).unwrap(),
        before,
        "fitting never installs live weights"
    );
    candidate
}

fn publisher(
    candidate: &SharedRidgeCandidateV1,
) -> (
    publication::PublicationFixture,
    LearningArtifactOwnerService,
    LearningArtifactPublishRequestV1,
) {
    let fixture = publication::PublicationFixture::new(id("ridge-trainer"));
    let mut owner = LearningArtifactOwnerService::open(fixture.config.clone()).unwrap();
    let parent = fixture.parameter_request(
        &owner,
        candidate.pin().numerical.parent_manifest.manifest.clone(),
        encode_cell_head_payload_v1(&fixture::profile().prior_head().unwrap()),
        /*sequence*/ 1,
    );
    owner.publish(parent).unwrap();
    let request = fixture.parameter_request(
        &owner,
        fixture::child_manifest(candidate),
        candidate.payload().to_vec(),
        /*sequence*/ 2,
    );
    (fixture, owner, request)
}

#[tokio::test]
async fn actual_memory_rows_native_fit_publication_and_cold_use_close_on_revoke() {
    let mut body = fixture::content();
    body["observations"].as_array_mut().unwrap().reverse();
    let Source {
        _root,
        store,
        owner: memory_owner,
        current,
        ..
    } = ridge_source(&body).await;
    let experiment = Experiment::new_with_actions(&current, ["read", "abstain"]);
    let store = Arc::new(store);
    let first_host = host(store.clone(), &current);
    let candidate = fit(&first_host, &experiment, &current).await;
    let pin = candidate.restore_pin();
    let support: Digest32 = current.source_support_digest().as_str().parse().unwrap();
    let mut expected_sources = vec![
        support,
        experiment.dataset.snapshot.dataset_digest,
        candidate.pin().numerical.update.dataset_digest,
    ];
    expected_sources.sort_unstable();
    expected_sources.dedup();
    assert_eq!(candidate.pin().source_dataset_digests(), expected_sources);
    let (fixture, mut owner, request) = publisher(&candidate);
    let receipt = first_host
        .publish_ridge(&candidate, &experiment.owner, &mut owner, request.clone())
        .await
        .unwrap();
    assert_eq!(owner.registry().records().len(), 2);
    drop(owner);
    drop(first_host);
    drop(store);

    let store = reopen(&_root, &current).await;
    let current_host = host(store.clone(), &current);
    let mut config = fixture.config.clone();
    config.required_current_head = Some(request.signed_current_head.clone());
    let mut owner = LearningArtifactOwnerService::open(config.clone()).unwrap();
    let (snapshot, payload) = fixture.parameter_files(&owner, &request);
    let mut model = current_host
        .load_ridge(
            &pin,
            &experiment.owner,
            &owner,
            &request,
            snapshot,
            payload,
            /*now*/ 50,
        )
        .await
        .unwrap();
    let first = current_host
        .predict_ridge(
            &mut model,
            &experiment.owner,
            &owner,
            id("query-first"),
            &[-fixture::Q, 0, 0],
            /*now*/ 50,
        )
        .await
        .unwrap();
    let second = current_host
        .predict_ridge(
            &mut model,
            &experiment.owner,
            &owner,
            id("query-second"),
            &[fixture::Q, 0, 0],
            /*now*/ 50,
        )
        .await
        .unwrap();
    assert!(first.action_logits_q24[0] > first.action_logits_q24[1]);
    assert!(second.action_logits_q24[1] > second.action_logits_q24[0]);

    let mut changed = pin.clone();
    changed.profile = NumericObservationRidgeProfileV1::new(
        id("ridge-cell"),
        vec![id("y"), id("x"), id("z")],
        vec![id("read"), id("abstain")],
        /*regularization_q24*/ fixture::Q as u64,
    )
    .unwrap();
    let (snapshot, payload) = fixture.parameter_files(&owner, &request);
    assert!(
        current_host
            .load_ridge(
                &changed,
                &experiment.owner,
                &owner,
                &request,
                snapshot,
                payload,
                /*now*/ 50
            )
            .await
            .is_err()
    );
    let mut changed = pin.clone();
    changed.artifact.numerical.update.source_frontier = digest("unrelated-cold-frontier");
    let (snapshot, payload) = fixture.parameter_files(&owner, &request);
    assert!(matches!(
        current_host
            .load_ridge(
                &changed,
                &experiment.owner,
                &owner,
                &request,
                snapshot,
                payload,
                /*now*/ 50
            )
            .await,
        Err(SharedRidgeCellErrorV1::Binding(
            "cold source/row/Cell binding"
        ))
    ));
    let unchanged_registry = owner.registry().snapshot();
    store
        .revoke_shared_experience(&memory_owner, &current)
        .await
        .unwrap();
    assert!(
        current_host
            .predict_ridge(
                &mut model,
                &experiment.owner,
                &owner,
                id("revoked-query"),
                &[fixture::Q, 0, 0],
                /*now*/ 50
            )
            .await
            .is_err()
    );
    assert!(matches!(
        current_host
            .predict_ridge(
                &mut model,
                &experiment.owner,
                &owner,
                id("old-receipt-query"),
                &[fixture::Q, 0, 0],
                /*now*/ 50
            )
            .await,
        Err(SharedRidgeCellErrorV1::Binding("consumer closed"))
    ));
    assert_eq!(owner.registry().snapshot(), unchanged_registry);
    drop(current_host);
    drop(store);
    drop(owner);

    let store = reopen(&_root, &current).await;
    let recovered_host = host(store, &current);
    owner = LearningArtifactOwnerService::open(config).unwrap();
    let (snapshot, payload) = fixture.parameter_files(&owner, &request);
    assert!(
        recovered_host
            .load_ridge(
                &pin,
                &experiment.owner,
                &owner,
                &request,
                snapshot,
                payload,
                /*now*/ 50
            )
            .await
            .is_err()
    );
    let error = recovered_host
        .publish_ridge(&candidate, &experiment.owner, &mut owner, request.clone())
        .await
        .err()
        .unwrap();
    assert_eq!(error.acknowledged_publication_receipt(), Some(&receipt));
    assert_eq!(
        owner.acknowledged_publication_receipt(&request).unwrap(),
        Some(receipt)
    );
    assert_eq!(owner.registry().snapshot(), unchanged_registry);
}

#[tokio::test]
async fn retained_rows_and_fitted_candidate_cannot_cross_revoke_and_restart() {
    let Source {
        _root,
        store,
        owner: memory_owner,
        current,
        ..
    } = ridge_source(&fixture::content()).await;
    let experiment = Experiment::new_with_actions(&current, ["read", "abstain"]);
    let store = Arc::new(store);
    let first_host = host(store.clone(), &current);
    let candidate = fit(&first_host, &experiment, &current).await;
    let prepared = prepare(&first_host, &experiment, &current).await;
    let (state, plan) = fixture::plan(&prepared, &fixture::profile(), &current);
    let scope = plan.update.scope.clone();
    let state_before = state.snapshot(&scope).unwrap();
    let (_fixture, mut owner, request) = publisher(&candidate);
    let registry_before = owner.registry().snapshot();
    store
        .revoke_shared_experience(&memory_owner, &current)
        .await
        .unwrap();
    drop(first_host);
    drop(store);
    let host = host(reopen(&_root, &current).await, &current);
    assert!(
        host.fit_ridge(prepared, &experiment.owner, &state, plan, /*now*/ 50)
            .await
            .is_err()
    );
    let error = host
        .publish_ridge(&candidate, &experiment.owner, &mut owner, request)
        .await
        .err()
        .unwrap();
    assert!(error.acknowledged_publication_receipt().is_none());
    assert_eq!(state.snapshot(&scope).unwrap(), state_before);
    assert_eq!(owner.registry().snapshot(), registry_before);
}

#[tokio::test]
async fn exact_decision_row_membership_and_fixed_semantics_are_required() {
    let original = fixture::content();
    let mut missing = original.clone();
    missing["observations"].as_array_mut().unwrap().pop();
    let mut duplicate = original.clone();
    duplicate["observations"][1] = duplicate["observations"][0].clone();
    let mut extra = original.clone();
    extra["observations"]
        .as_array_mut()
        .unwrap()
        .push(serde_json::json!({
            "decision_record_id": "not-in-frozen-dataset", "features_q24": [0, 0, 0]
        }));
    let mut features = original.clone();
    features["feature_ids"].as_array_mut().unwrap().swap(0, 1);
    let mut actions = original.clone();
    actions["action_ids"].as_array_mut().unwrap().reverse();
    let mut targets = original.clone();
    targets["observations"][0]["targets_q24"] = serde_json::json!([0, fixture::Q]);
    for (label, body) in [
        ("missing", missing),
        ("duplicate", duplicate),
        ("extra", extra),
        ("features", features),
        ("actions", actions),
        ("supplied targets", targets),
    ] {
        let source = ridge_source(&body).await;
        let experiment = Experiment::new_with_actions(&source.current, ["read", "abstain"]);
        let host = host(Arc::new(source.store), &source.current);
        let before = experiment.owner.records().unwrap();
        assert!(
            host.prepare_ridge(
                source.current.policy_id(),
                &experiment.owner,
                &experiment.dataset,
                fixture::profile(),
                experiment.signed.clone(),
                /*now*/ 50
            )
            .await
            .is_err(),
            "{label}"
        );
        assert_eq!(experiment.owner.records().unwrap(), before);
    }
}

#[tokio::test]
async fn first_hop_rejects_declared_history_and_mismatched_parent_bytes() {
    let source = ridge_source(&fixture::content()).await;
    let experiment = Experiment::new_with_actions(&source.current, ["read", "abstain"]);
    let host = host(Arc::new(source.store), &source.current);
    let original = fixture::parent_manifest(&fixture::profile()).manifest;
    let mut inherited = original.clone();
    inherited.provenance_mode = ProvenanceModeV1::DatasetDerived;
    inherited.source_dataset_digests = vec![digest("previous-training-source")];
    let mut hidden_predecessor = original.clone();
    hidden_predecessor.predecessor_ids = vec![id("older-parent")];
    let mut other_bytes = original;
    other_bytes.bytes_digest = digest("caller-supplied-prior");
    for manifest in [inherited, hidden_predecessor, other_bytes] {
        let prepared = prepare(&host, &experiment, &source.current).await;
        let (state, mut plan) = fixture::plan(&prepared, &fixture::profile(), &source.current);
        plan.parent_manifest = validate_artifact_manifest_v2(manifest, /*now*/ 50).unwrap();
        let scope = plan.update.scope.clone();
        let before = state.snapshot(&scope).unwrap();
        assert!(matches!(
            host.fit_ridge(prepared, &experiment.owner, &state, plan, /*now*/ 50)
                .await,
            Err(SharedRidgeCellErrorV1::Binding("fixed initial parent"))
        ));
        assert_eq!(state.snapshot(&scope).unwrap(), before);
    }
}

#[tokio::test]
async fn replay_renewal_changes_row_provenance_without_renaming_original_samples() {
    let source = ridge_source(&fixture::content()).await;
    let mut experiment = Experiment::new_with_actions(&source.current, ["read", "abstain"]);
    let store = Arc::new(source.store);
    let host = host(store.clone(), &source.current);
    let first = fit(&host, &experiment, &source.current).await;
    let mut renewed_grant = source.grant.clone();
    renewed_grant.expires_at_unix_seconds -= 10;
    let renewed = store
        .grant_shared_experience(
            &source.owner,
            &renewed_grant,
            source.current.policy_revision(),
        )
        .await
        .unwrap();
    for signed in &mut experiment.signed {
        let record = experiment
            .records
            .iter()
            .find(|record| {
                matches!(
                    &record.event, LedgerEvent::AuthenticatedDecisionV2(decision)
                        if decision.record_id == signed.binding.decision_record_id
                )
            })
            .unwrap();
        signed.binding = DecisionReplayBindingV1::for_decision(
            &renewed,
            experiment.dataset.snapshot.dataset_digest,
            record,
        )
        .unwrap();
        signed.evidence = sign(
            experiment.owner.verifier(),
            "generator",
            LearningEvidenceRoleV1::Generator,
            &decision_replay_binding_payload_v1(&signed.binding).unwrap(),
        );
    }
    let second = fit(&host, &experiment, &renewed).await;
    assert_eq!(first.payload(), second.payload());
    assert_eq!(
        first.pin().numerical.update.dataset_digest,
        second.pin().numerical.update.dataset_digest
    );
    assert_ne!(
        first.pin().row_sources.row_manifest_digest(),
        second.pin().row_sources.row_manifest_digest()
    );
}

#[tokio::test]
async fn expired_relation_closes_consumer_before_inner_use_and_retains_historical_ack() {
    let source = ridge_source(&fixture::content()).await;
    let mut experiment = Experiment::new_with_actions(&source.current, ["read", "abstain"]);
    for signed in &mut experiment.signed {
        signed.evidence.expires_at = 60;
        signed.evidence.signature = SigningKey::from_bytes(&[1; 32])
            .sign(&signed.evidence.signing_bytes())
            .to_bytes();
    }
    let host = host(Arc::new(source.store), &source.current);
    let candidate = fit(&host, &experiment, &source.current).await;
    let (fixture, mut owner, request) = publisher(&candidate);
    let receipt = host
        .publish_ridge(&candidate, &experiment.owner, &mut owner, request.clone())
        .await
        .unwrap();
    let (snapshot, payload) = fixture.parameter_files(&owner, &request);
    let mut model = host
        .load_ridge(
            &candidate.restore_pin(),
            &experiment.owner,
            &owner,
            &request,
            snapshot,
            payload,
            /*now*/ 50,
        )
        .await
        .unwrap();
    experiment
        .owner
        .revalidate_dataset_snapshot(&experiment.dataset, /*now*/ 65)
        .unwrap();
    owner.current_registry_view(/*now*/ 65).unwrap();
    assert!(matches!(
        host.predict_ridge(
            &mut model,
            &experiment.owner,
            &owner,
            id("expired-query"),
            &[fixture::Q, 0, 0],
            /*now*/ 65
        )
        .await,
        Err(SharedRidgeCellErrorV1::Relation(_))
    ));
    assert!(matches!(
        host.predict_ridge(
            &mut model,
            &experiment.owner,
            &owner,
            id("old-clock-query"),
            &[fixture::Q, 0, 0],
            /*now*/ 50
        )
        .await,
        Err(SharedRidgeCellErrorV1::Binding("consumer closed"))
    ));
    let mut retry = request;
    retry.now = 65;
    let error = host
        .publish_ridge(&candidate, &experiment.owner, &mut owner, retry)
        .await
        .err()
        .unwrap();
    assert_eq!(error.acknowledged_publication_receipt(), Some(&receipt));
    assert_eq!(owner.registry().records().len(), 2);
}

#[tokio::test]
async fn valid_grant_cannot_target_another_cell_or_an_unrelated_owner_frontier() {
    let source = ridge_source(&fixture::content()).await;
    let experiment = Experiment::new_with_actions(&source.current, ["read", "abstain"]);
    let store = Arc::new(source.store);
    let host = host(store.clone(), &source.current);
    store
        .read_shared_experience(
            source.current.consumer(),
            source.current.policy_id(),
            source.current.purpose(),
        )
        .await
        .unwrap();
    let other_cell = NumericObservationRidgeProfileV1::new(
        id("other-cell"),
        vec![id("x"), id("y"), id("z")],
        vec![id("read"), id("abstain")],
        /*regularization_q24*/ fixture::Q as u64,
    )
    .unwrap();
    assert!(matches!(
        host.prepare_ridge(
            source.current.policy_id(),
            &experiment.owner,
            &experiment.dataset,
            other_cell,
            experiment.signed.clone(),
            /*now*/ 50
        )
        .await,
        Err(SharedRidgeCellErrorV1::Binding("Replay parameter target"))
    ));

    let prepared = prepare(&host, &experiment, &source.current).await;
    let (_, mut plan) = fixture::plan(&prepared, &fixture::profile(), &source.current);
    plan.update.source_frontier = digest("unrelated-owner-frontier");
    let mut state = codex_hepta_neuron::CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 1,
    )
    .unwrap();
    state
        .admit(
            plan.update.scope.clone(),
            &plan.definition,
            plan.update.source_frontier,
            /*writer_epoch*/ 1,
        )
        .unwrap();
    let scope = plan.update.scope.clone();
    let before = state.snapshot(&scope).unwrap();
    assert!(matches!(
        host.fit_ridge(prepared, &experiment.owner, &state, plan, /*now*/ 50)
            .await,
        Err(SharedRidgeCellErrorV1::Binding("Cell source frontier"))
    ));
    assert_eq!(state.snapshot(&scope).unwrap(), before);
}

#[tokio::test]
async fn shared_features_keep_action_contracts_and_replay_targets_distinct() {
    let original = fixture::profile();
    let other_actions = NumericObservationRidgeProfileV1::new(
        original.cell_id().clone(),
        original.feature_ids().to_vec(),
        vec![id("write"), id("abstain")],
        original.regularization_q24(),
    )
    .unwrap();
    let reversed_actions = NumericObservationRidgeProfileV1::new(
        original.cell_id().clone(),
        original.feature_ids().to_vec(),
        vec![id("abstain"), id("read")],
        original.regularization_q24(),
    )
    .unwrap();
    let reordered_features = NumericObservationRidgeProfileV1::new(
        original.cell_id().clone(),
        vec![id("y"), id("x"), id("z")],
        original.action_ids().to_vec(),
        original.regularization_q24(),
    )
    .unwrap();
    assert_ne!(
        original.encoder_digest(),
        reordered_features.encoder_digest()
    );
    let mut contracts = Vec::new();
    for (profile, choices) in [
        (original.clone(), ["read", "abstain"]),
        (other_actions.clone(), ["write", "abstain"]),
        (reversed_actions.clone(), ["read", "abstain"]),
    ] {
        assert_eq!(profile.encoder_digest(), original.encoder_digest());
        assert_eq!(
            profile.prior_head().unwrap(),
            original.prior_head().unwrap()
        );
        let mut body = fixture::content();
        body["action_ids"] = serde_json::json!(
            profile
                .action_ids()
                .iter()
                .map(StableId::as_str)
                .collect::<Vec<_>>()
        );
        let source = source_with_scope(
            "00000000-0000-4000-8000-000000000021",
            &body.to_string(),
            &profile.parameter_scope().unwrap(),
        )
        .await;
        let experiment =
            Experiment::new_with_candidates(&source.current, choices, profile.action_ids());
        let store = Arc::new(source.store);
        let host = host(store.clone(), &source.current);
        store
            .read_shared_experience(
                source.current.consumer(),
                source.current.policy_id(),
                source.current.purpose(),
            )
            .await
            .unwrap();
        let prepared = host
            .prepare_ridge(
                source.current.policy_id(),
                &experiment.owner,
                &experiment.dataset,
                profile.clone(),
                experiment.signed.clone(),
                /*now*/ 50,
            )
            .await
            .unwrap();
        let binding = prepared
            .input_binding(&fixture::definition(&profile))
            .unwrap();
        contracts.push(binding.credit_profile_digest);
        for other in [
            &original,
            &other_actions,
            &reversed_actions,
            &reordered_features,
        ] {
            if other == &profile {
                continue;
            }
            assert_ne!(
                other.parameter_scope().unwrap(),
                profile.parameter_scope().unwrap()
            );
            assert!(matches!(
                host.prepare_ridge(
                    source.current.policy_id(),
                    &experiment.owner,
                    &experiment.dataset,
                    other.clone(),
                    experiment.signed.clone(),
                    /*now*/ 50,
                )
                .await,
                Err(SharedRidgeCellErrorV1::Binding("Replay parameter target"))
            ));
        }
    }
    assert_eq!(
        contracts
            .iter()
            .collect::<std::collections::BTreeSet<_>>()
            .len(),
        3
    );
}

#[path = "shared_ridge_parent.rs"]
mod published_parent;
