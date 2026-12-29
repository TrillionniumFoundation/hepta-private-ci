//! Actual typed owner chain; all identities and records remain test fixtures.

use std::fs::File;

use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_artifacts as artifacts;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SourceDraft;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use crate::DecisionReplayBindingV1;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalCellError;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1 as Recovery;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedDecisionReplayBindingV1;
use crate::decision_replay_binding_payload_v1;

use super::support::Fixture;
use super::support::WitnessMode;
use super::support::decision;
use super::support::digest;
use super::support::id;

enum PredictionCoverage {
    Legacy,
    BoundSuccessor,
}

#[tokio::test]
async fn native_original_sink_to_bound_training_publication_load_and_current_use() {
    exercise_terminal_runtime(PredictionCoverage::Legacy).await;
}

#[tokio::test]
async fn native_bound_prediction_consumes_successor_and_rejects_identity_substitution() {
    exercise_terminal_runtime(PredictionCoverage::BoundSuccessor).await;
}

async fn exercise_terminal_runtime(coverage: PredictionCoverage) {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let access = CognitiveAccess::agent_private(fixture.source.owner_agent_id().clone());
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let seconds = i64::try_from(now / 1_000).expect("Unix seconds");
    let citation = fixture
        .source
        .append_source(
            &access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: "native.qualification.observations".into(),
                content: b"qualification observations for fixed terminal actions".to_vec(),
                observed_at_unix_seconds: seconds,
            },
        )
        .await
        .expect("source");
    let memory = fixture
        .source
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "native.qualification.replay".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: "qualification observations for fixed terminal actions".into(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: seconds,
                    valid_to_unix_seconds: None,
                    citations: vec![citation],
                },
            },
        )
        .await
        .expect("Memory");
    let grant = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id,
        memory_revision: memory.id.revision,
        consumer: FederationConsumerAccess::new(
            fixture.identity.agent_id.clone(),
            codex_hepta_memory::workspace_binding_digest(&fixture.identity.workspace),
        ),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: "native.terminal".into(),
            artifact_consumer: fixture.identity.agent_id.clone(),
        },
        expires_at_unix_seconds: seconds + 3_600,
    };
    let first_revision = 0;
    let source = fixture
        .source
        .grant_shared_experience(&access, &grant, first_revision)
        .await
        .expect("explicit fixture Replay grant");
    let mut predecessor = Digest32::ZERO;
    for (name, selected, value) in [
        ("native-read", "read", FixedQ32::ONE),
        ("native-abstain", "abstain", FixedQ32::ZERO),
    ] {
        let mut request = decision(name);
        request.selected_candidate_id = id(selected);
        let evidence = fixture.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&request).expect("payload"),
        );
        let appended = fixture
            .learning
            .append_decision(
                predecessor,
                request.clone(),
                evidence,
                crate::authbus_ingress::now_ms().expect("clock"),
            )
            .expect("original production sink");
        let outcome = AuthenticatedOutcomeV1 {
            record_id: id(&format!("{name}.outcome-record")),
            outcome_id: id(&format!("{name}.outcome")),
            episode_id: request.episode_id,
            observer: fixture.signing.principals[1].clone(),
            observed_at: Some(now - 20),
            value: Some(value),
            unit_profile_digest: digest("native-reward-units"),
            support_digest: digest("native-observation-support"),
            watermark: OutcomeWatermarkV1 {
                latest_observable_at: now - 10,
                expected_delay_profile_digest: digest("native-delay-profile"),
                terminality: OutcomeTerminalityV1::Terminal,
                censoring_reason: None,
                correction_predecessor: None,
                finalized_at: Some(now - 5),
            },
        };
        let evidence = fixture.signing.sign(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&outcome),
        );
        let Reply::Append(receipt) = fixture
            .handle
            .call(Request::Outcome {
                predecessor: appended.chain_digest,
                outcome: Box::new(outcome),
                evidence: Box::new(evidence),
            })
            .await
            .expect("native Outcome")
        else {
            panic!("expected append")
        };
        predecessor = receipt.chain_digest;
    }
    let Reply::Snapshot(snapshot) = fixture
        .handle
        .call(Request::Snapshot)
        .await
        .expect("snapshot")
    else {
        panic!("expected snapshot")
    };
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("native-frozen-dataset"),
        objective_digest: digest("native-objective"),
        inclusion_policy_digest: digest("native-qualified-terminal-episodes"),
    };
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan).expect("freeze payload"),
    );
    let Reply::Dataset(dataset) = fixture
        .handle
        .call(Request::Freeze {
            plan,
            evidence: Box::new(evidence),
        })
        .await
        .expect("native freeze")
    else {
        panic!("expected dataset")
    };
    let bindings = fixture
        .learning
        .with_writer(|writer| {
            writer
                .read_dataset_records(&dataset, crate::authbus_ingress::now_ms().expect("clock"))
                .expect("current records")
                .into_iter()
                .filter(|record| matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_)))
                .map(|record| {
                    let binding = DecisionReplayBindingV1::for_decision(
                        &source,
                        dataset.snapshot.dataset_digest,
                        record,
                    )
                    .expect("exact original relation");
                    assert_ne!(
                        binding.decision_support_digest,
                        binding.source_support_digest
                    );
                    let evidence = fixture.signing.sign(
                        LearningEvidenceRoleV1::Generator,
                        &decision_replay_binding_payload_v1(&binding).expect("relation payload"),
                    );
                    SignedDecisionReplayBindingV1 { binding, evidence }
                })
                .collect::<Vec<_>>()
        })
        .expect("one shared owner");
    let profile = TerminalCellProfileV1 {
        artifact_id: id("native-trained-terminal"),
        producer_id: id("native-cell-producer"),
        generation: Generation::new(1).expect("generation"),
        sensor_id: id("native-qualified-state"),
        objective_digest: digest("native-objective"),
        run_snapshot_digest: digest("native-run-snapshot"),
        unit_profile_digest: digest("native-reward-units"),
        action_ids: vec![id("read"), id("abstain")],
        minimum_samples_per_action: 1,
    };
    assert!(matches!(
        fixture
            .handle
            .call(Request::Train {
                policy_id: source.policy_id().clone(),
                dataset: dataset.clone(),
                profile: profile.clone(),
            })
            .await,
        Err(Error::Cell(SharedTerminalCellError::Binding(
            "decision source support"
        )))
    ));
    let Reply::Candidate(candidate) = fixture
        .handle
        .call(Request::TrainBound {
            policy_id: source.policy_id().clone(),
            dataset: dataset.clone(),
            profile: profile.clone(),
            source_bindings: bindings.clone(),
        })
        .await
        .expect("native bound training")
    else {
        panic!("expected candidate")
    };
    let (request, first_registry) = publication_request(
        &candidate,
        artifacts::ArtifactRegistry::new(),
        Generation::new(1).expect("registry generation"),
        Vec::new(),
        crate::authbus_ingress::now_ms().expect("clock"),
    );
    let Reply::Publication(published) = fixture
        .handle
        .call(Request::Publish {
            candidate: candidate.clone(),
            request: Box::new(request.clone()),
        })
        .await
        .expect("actual durable publication")
    else {
        panic!("expected publication")
    };
    let acknowledged = published.receipt().clone();
    let root = fixture.root.path().join("artifacts");
    let snapshot = std::fs::read_dir(root.join("registries"))
        .expect("registry directory")
        .map(|entry| entry.expect("registry entry").path())
        .find(|path| {
            path.file_name()
                .expect("registry file")
                .to_string_lossy()
                .starts_with(&format!("{}-", acknowledged.registry_head_digest))
        })
        .expect("published registry bytes");
    let payload = root.join("payloads").join(format!(
        "{}-{}.bin",
        candidate.artifact().artifact_id,
        Digest32::of_bytes(&encode_tabular_payload_v1(candidate.artifact()).expect("payload"))
    ));
    let Reply::Loaded(model) = fixture
        .handle
        .call(Request::Load {
            publication: published,
            snapshot: File::open(snapshot).expect("snapshot"),
            payload: File::open(payload).expect("payload"),
        })
        .await
        .expect("owner-pinned native load")
    else {
        panic!("expected loaded model")
    };
    let Reply::Prediction(prediction) = fixture
        .handle
        .call(Request::Predict {
            model: model.clone(),
            sensor: id("native-qualified-state"),
            action: id("read"),
        })
        .await
        .expect("native prediction")
    else {
        panic!("expected prediction")
    };
    assert_eq!(prediction.value, FixedQ32::ONE);
    assert_eq!(
        prediction.authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );

    if matches!(coverage, PredictionCoverage::BoundSuccessor) {
        let first_pin = candidate.model_pin();
        let Reply::BoundPrediction(bound) = fixture
            .handle
            .call(Request::PredictBound {
                model: model.clone(),
                expected: first_pin.clone(),
                sensor: id("native-qualified-state"),
                action: id("read"),
            })
            .await
            .expect("exact generation-one prediction")
        else {
            panic!("expected bound prediction")
        };
        assert_eq!(
            bound,
            crate::SharedTerminalBoundPredictionV1 {
                model: first_pin.clone(),
                prediction: prediction.clone(),
            }
        );

        println!(
            "HEPTA_BOUND_OBSERVATION {}",
            serde_json::json!({
                "event": "generation_one_prediction", "result": bound_record(&bound)
            })
        );

        // Refit the same real frozen owner records as generation two. This
        // exercises version consumption, not a claim of numerical improvement.
        let mut next_profile = profile;
        next_profile.artifact_id = id("native-trained-terminal-next");
        next_profile.generation = Generation::new(2).expect("next generation");
        let Reply::Candidate(next_candidate) = fixture
            .handle
            .call(Request::TrainBound {
                policy_id: source.policy_id().clone(),
                dataset,
                profile: next_profile,
                source_bindings: bindings,
            })
            .await
            .expect("owner generation-two candidate")
        else {
            panic!("expected next candidate")
        };
        let expected = next_candidate.model_pin();
        let (next_request, _) = publication_request(
            &next_candidate,
            first_registry,
            Generation::new(2).expect("next registry generation"),
            vec![candidate.artifact().artifact_id.clone()],
            crate::authbus_ingress::now_ms().expect("clock"),
        );
        let mut substituted = Vec::new();
        let mut wrong = expected.clone();
        wrong.artifact_id = first_pin.artifact_id;
        substituted.push(("artifact_id", wrong));
        let mut wrong = expected.clone();
        wrong.payload.generation = Generation::new(1).expect("old generation");
        substituted.push(("generation", wrong));
        let mut wrong = expected.clone();
        wrong.payload.payload_digest = digest("wrong-payload");
        substituted.push(("payload_digest", wrong));
        let mut wrong = expected.clone();
        wrong.payload.artifact_digest = digest("wrong-artifact");
        substituted.push(("artifact_digest", wrong));
        let mut wrong = expected.clone();
        wrong.payload.objective_digest = digest("wrong-objective");
        substituted.push(("objective_digest", wrong));
        let mut wrong = expected.clone();
        wrong.payload.dataset_digest = digest("wrong-dataset");
        substituted.push(("dataset_digest", wrong));
        let mut wrong = expected.clone();
        wrong.payload.sensor_core_digest = digest("wrong-sensor");
        substituted.push(("sensor_core_digest", wrong));
        let mut wrong = expected.clone();
        wrong.payload.training_profile_digest = digest("wrong-profile");
        substituted.push(("training_profile_digest", wrong));
        let mut wrong = expected.clone();
        wrong.source_use_digest = digest("wrong-replay-use");
        substituted.push(("source_use_digest", wrong));

        for (field, wrong) in substituted {
            // Reconcile the same actual publication and reopen its original
            // immutable bytes after the previous rejected slot was destroyed.
            let Reply::Publication(published) = fixture
                .handle
                .call(Request::Publish {
                    candidate: next_candidate.clone(),
                    request: Box::new(next_request.clone()),
                })
                .await
                .expect("actual next publication or historical ACK")
            else {
                panic!("expected next publication")
            };
            let next_snapshot = std::fs::read_dir(root.join("registries"))
                .expect("registry directory")
                .map(|entry| entry.expect("entry").path())
                .find(|path| {
                    path.file_name()
                        .expect("file")
                        .to_string_lossy()
                        .starts_with(&format!("{}-", published.receipt().registry_head_digest))
                })
                .expect("next registry bytes");
            let next_payload = root.join("payloads").join(format!(
                "{}-{}.bin",
                expected.artifact_id, expected.payload.payload_digest
            ));
            let Reply::Loaded(next_model) = fixture
                .handle
                .call(Request::Load {
                    publication: published,
                    snapshot: File::open(next_snapshot).expect("next snapshot"),
                    payload: File::open(next_payload).expect("next payload"),
                })
                .await
                .expect("actual next model load")
            else {
                panic!("expected next loaded model")
            };
            let Reply::BoundPrediction(bound) = fixture
                .handle
                .call(Request::PredictBound {
                    model: next_model.clone(),
                    expected: expected.clone(),
                    sensor: id("native-qualified-state"),
                    action: id("read"),
                })
                .await
                .expect("exact generation-two prediction")
            else {
                panic!("expected next bound prediction")
            };
            assert_eq!(bound.model, expected);
            let mut expected_prediction = prediction.clone();
            expected_prediction.artifact_id = expected.artifact_id.clone();
            assert_eq!(bound.prediction, expected_prediction);
            println!(
                "HEPTA_BOUND_OBSERVATION {}",
                serde_json::json!({
                    "event": "generation_two_prediction", "case": field,
                    "result": bound_record(&bound)
                })
            );
            assert!(matches!(
                fixture
                    .handle
                    .call(Request::PredictBound {
                        model: next_model.clone(),
                        expected: wrong,
                        sensor: id("native-qualified-state"),
                        action: id("read"),
                    })
                    .await,
                Err(Error::Cell(SharedTerminalCellError::Binding(
                    "expected terminal model"
                )))
            ));
            assert!(matches!(
                fixture
                    .handle
                    .call(Request::PredictBound {
                        model: next_model,
                        expected: expected.clone(),
                        sensor: id("native-qualified-state"),
                        action: id("read"),
                    })
                    .await,
                Err(Error::Binding("model is not resident"))
            ));
            println!(
                "HEPTA_BOUND_OBSERVATION {}",
                serde_json::json!({
                    "event": "pin_substitution_rejected", "field": field,
                    "rejection": "expected terminal model",
                    "correct_pin_retry": "model is not resident"
                })
            );
        }
    }
    let mut other = Fixture::new(WitnessMode::Writable).await;
    other.state.mark_app_server_ready().expect("other ready");
    let other_task = other.start();
    assert!(matches!(
        other
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: id("native-qualified-state"),
                action: id("read"),
            })
            .await,
        Err(Error::Binding("model runtime owner"))
    ));
    other.cancellation.cancel();
    other_task
        .await
        .expect("other join")
        .expect("other shutdown");
    fixture
        .source
        .revoke_shared_experience(&access, &source)
        .await
        .expect("source owner revocation");
    assert!(
        fixture
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: id("native-qualified-state"),
                action: id("read"),
            })
            .await
            .is_err()
    );
    // A failed current-use check destroys the owner-resident model. A clone of
    // the opaque handle cannot retain or revive the invalidated cache.
    assert!(matches!(
        fixture
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: id("native-qualified-state"),
                action: id("read"),
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    let error = fixture
        .handle
        .call(Request::Publish {
            candidate,
            request: Box::new(request),
        })
        .await
        .err()
        .expect("revoked source cannot issue a new usable handle");
    let Some(Recovery::PublicationAcknowledged(receipt)) = error.recovery() else {
        panic!("lost reply retains historical ACK after source revocation")
    };
    assert_eq!(receipt, acknowledged);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    assert!(matches!(
        fixture
            .handle
            .call(Request::Predict {
                model,
                sensor: id("native-qualified-state"),
                action: id("read"),
            })
            .await,
        Err(Error::Closed)
    ));
}

fn bound_record(bound: &crate::SharedTerminalBoundPredictionV1) -> serde_json::Value {
    let model = &bound.model;
    let prediction = &bound.prediction;
    serde_json::json!({
        "artifact_id": model.artifact_id.to_string(),
        "payload_digest": model.payload.payload_digest.to_string(),
        "artifact_digest": model.payload.artifact_digest.to_string(),
        "objective_digest": model.payload.objective_digest.to_string(),
        "dataset_digest": model.payload.dataset_digest.to_string(),
        "sensor_core_digest": model.payload.sensor_core_digest.to_string(),
        "training_profile_digest": model.payload.training_profile_digest.to_string(),
        "generation": model.payload.generation.get(),
        "source_use_digest": model.source_use_digest.to_string(),
        "prediction": {
            "artifact_id": prediction.artifact_id.to_string(),
            "sensor_id": prediction.sensor_id.to_string(),
            "action_id": prediction.action_id.to_string(),
            "value_raw_q32": prediction.value.raw(),
            "cell_evidence_digest": prediction.cell_evidence_digest.to_string(),
            "learned": prediction.learned,
            "synthetic": prediction.synthetic,
            "authority_grants_any": prediction.authority.grants_any()
        }
    })
}

// Independent fixture head authority computes the declared registry projection.
// The real service must verify this request against its own durable registry.
fn publication_request(
    candidate: &SharedTerminalCandidateV1,
    registry: artifacts::ArtifactRegistry,
    head_generation: Generation,
    predecessor_ids: Vec<StableId>,
    now: u64,
) -> (
    artifacts::LearningArtifactPublishRequestV1,
    artifacts::ArtifactRegistry,
) {
    let artifact = candidate.artifact();
    let payload = encode_tabular_payload_v1(artifact).expect("payload");
    let withdrawals =
        artifacts::DatasetWithdrawalRegistry::new_scoped(artifacts::DatasetWithdrawalScopeV1 {
            authority_domain_id: id("native-dataset-authority"),
            registry_id: id("native-withdrawals"),
            scope_id: id("native-scope"),
        });
    let predecessor = registry.snapshot().head_digest;
    let admission = artifacts::admit_manifest_at_withdrawal_head_v3(
        &withdrawals,
        withdrawals.head_digest(),
        artifacts::LearningArtifactManifestV2 {
            artifact_id: artifact.artifact_id.clone(),
            kind: artifacts::ArtifactKind::Policy,
            generation: artifact.generation,
            provenance_mode: artifacts::ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: vec![artifact.dataset_digest],
            lineage_digests: vec![
                artifact.artifact_digest,
                artifact.sensor_core_digest,
                artifact.training_profile_digest,
                candidate.source_use_digest(),
            ],
            rollback_predecessor: predecessor_ids.first().cloned(),
            predecessor_ids,
            bytes_digest: Digest32::of_bytes(&payload),
            encoded_size_bytes: payload.len() as u64,
            training_code_digest: digest("native-test-terminal-code"),
            runtime_tuple_digest: digest("native-test-runtime"),
            device_profile_digest: digest("native-test-host"),
            objective_class_digest: artifact.objective_digest,
            compatibility_digest: artifact.training_profile_digest,
            schema_profile_digest: digest("tabular-payload-v1"),
            normalization_digest: digest("q32-units"),
            producer_id: artifact.producer_id.clone(),
            created_at: now,
            expires_at: now + 10_000,
        },
        now,
    )
    .expect("manifest admission");
    let operation_id = id(&format!("native-publish-terminal:{}", artifact.artifact_id));
    let preview = artifacts::ArtifactPublicationTransactionV1::begin(
        operation_id.clone(),
        admission.clone(),
        &withdrawals,
        &registry,
        predecessor,
        now,
    )
    .expect("preview");
    let value = &admission.validated_manifest.manifest;
    let mut staged = registry;
    staged
        .append(artifacts::ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: artifacts::ArtifactManifest {
                artifact_id: value.artifact_id.clone(),
                kind: value.kind,
                generation: value.generation,
                predecessor_id: value.predecessor_ids.first().cloned(),
                content_digest: value.bytes_digest,
                objective_digest: value.objective_class_digest,
                support_digest: admission.validated_manifest.manifest_digest,
                producer_id: value.producer_id.clone(),
                compatibility_digest: value.compatibility_digest,
                encoded_size_bytes: value.encoded_size_bytes,
            },
        })
        .expect("independent registry projection");
    let key = SigningKey::from_bytes(&[9; 32]);
    let mut head = artifacts::SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: withdrawals.scope_digest().expect("scope"),
        binding: digest("native-artifact-binding"),
        witness: artifacts::RegistryHeadWitnessV1 {
            registry_id: id("native-artifacts"),
            generation: head_generation,
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("native-artifact-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: now,
            expires_at: now + 10_000,
        },
        signature: [0; 64],
    };
    head.signature = key.sign(&head.signing_bytes()).to_bytes();
    (
        artifacts::LearningArtifactPublishRequestV1 {
            operation_id,
            admission,
            payload,
            signed_current_head: head,
            expected_registry_predecessor_head: predecessor,
            now,
        },
        staged,
    )
}
