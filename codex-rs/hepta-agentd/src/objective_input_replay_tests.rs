//! Real signed capture, explicit owner persistence, and current Replay permission.
use super::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::*;
use codex_hepta_paths::HeptaFleetRoot;
use crate::ObjectiveInputReplayErrorV1;

fn now_seconds() -> i64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_secs() as i64
}

fn consumer() -> FederationConsumerAccess {
    FederationConsumerAccess::new(
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13").unwrap(),
        Sha256Digest::for_bytes(b"objective-replay-workspace"),
    )
}

fn purpose() -> SharedExperiencePurposeV1 {
    SharedExperiencePurposeV1::Replay {
        parameter_scope: "objective-input.research".into(),
        artifact_consumer: consumer().agent_id().clone(),
    }
}

async fn grant(store: &CognitiveStore, owner: &CognitiveAccess, memory: &MemoryRevisionRecord,
    purpose: SharedExperiencePurposeV1) -> SharedExperienceUseV1 {
    store.grant_shared_experience(owner, &SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id.clone(), memory_revision: memory.id.revision,
        consumer: consumer(), purpose, expires_at_unix_seconds: now_seconds() + 3600,
    }, 0).await.unwrap()
}

#[tokio::test]
async fn objective_input_replay_keeps_real_provenance_and_current_explicit_permission() {
    enum Withdrawal { Grant, Memory }
    for withdrawal in [Withdrawal::Grant, Withdrawal::Memory] {
        let fixture = Fixture::with_profile(ServingProfile::Development).await;
        let identity = fixture.state.identity();
        let capture = Arc::new(AgentdObjectiveInputOwnerV1::new(identity.agent_id.clone(), 1,
            ObjectiveInputCapacityV1 { maximum_records:1, maximum_objective_bytes:1_048_576 }).unwrap());
        let (client, cancellation, task) = attach(&fixture, Arc::clone(&capture)).await;
        client.objective_start(request(&fixture, 1, &["read"])).await.unwrap();
        let observed = capture.get(&id("run.capture.1")).unwrap().unwrap();
        let store = CognitiveStore::open(&identity.layout).await.unwrap();
        let access = CognitiveAccess::agent_private(identity.agent_id.clone());
        let receiver = consumer();
        let receiver_access = CognitiveAccess::agent_private(receiver.agent_id().clone());
        assert!(observed.save_for_replay(&store, &receiver_access, now_seconds()).await.is_err());
        let saved = observed.save_for_replay(&store, &access, now_seconds()).await.unwrap();
        assert_eq!(saved.observation_digest(), observed.observation_digest());
        assert!(saved.memory().content.len() <= 64 * 1024);
        let expected_document: serde_json::Value = serde_json::from_str(&saved.memory().content).unwrap();
        assert_eq!(expected_document["semantic_bytes"],
            serde_json::to_value(&observed.record().objective_semantic_bytes).unwrap());
        assert_eq!(expected_document["protocol_bytes"],
            serde_json::to_value(&observed.record().objective_function_v1_bytes).unwrap());
        assert!(saved.admit_replay(&store, &receiver, &Sha256Digest::for_bytes(b"absent"), &purpose()).await.is_err());
        let recall = grant(&store, &access, saved.memory(), SharedExperiencePurposeV1::Recall).await;
        assert!(saved.admit_replay(&store, &receiver, recall.policy_id(), &SharedExperiencePurposeV1::Recall).await.is_err());
        let allowed = grant(&store, &access, saved.memory(), purpose()).await;

        // Even identical caller-authored JSON at another Memory identity cannot
        // replace the owner-produced saved observation capability.
        let copied = store.remember_memory(&access, &MemoryDraft {
            stable_key: "asserted.objective.copy".into(),
            revision: MemoryRevisionDraft {
                scope: CognitiveScope::AgentPrivate, content: saved.memory().content.clone(),
                verification: MemoryVerification::Verified, lifecycle: MemoryLifecycleState::Active,
                valid_from_unix_seconds: now_seconds(), valid_to_unix_seconds: None,
                citations: saved.memory().citations.clone(),
            },
        }).await.unwrap();
        let copied_grant = grant(&store, &access, &copied, purpose()).await;
        assert!(saved.admit_replay(&store, &receiver, copied_grant.policy_id(), &purpose()).await.is_err());
        store.close().await;
        let store = CognitiveStore::open(&identity.layout).await.unwrap();
        let clean_root = tempfile::tempdir().unwrap();
        let clean_layout = HeptaFleetRoot::parse(clean_root.path().to_path_buf()).unwrap().layout();
        let receiver_store = CognitiveStore::open(&clean_layout.agent(receiver.agent_id())).await.unwrap();
        assert!(receiver_store.latest_memory(&receiver_access, &saved.memory().id.memory_id).await.is_err());
        assert!(store.latest_memory(&receiver_access, &saved.memory().id.memory_id).await.is_err());
        let wrong_workspace = FederationConsumerAccess::new(receiver.agent_id().clone(),
            Sha256Digest::for_bytes(b"other-workspace"));
        assert!(saved.admit_replay(&store, &wrong_workspace, allowed.policy_id(), &purpose()).await.is_err());
        let wrong_purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope: "other-model".into(), artifact_consumer: receiver.agent_id().clone(),
        };
        assert!(saved.admit_replay(&store, &receiver, allowed.policy_id(), &wrong_purpose).await.is_err());
        let shared = saved.admit_replay(&store, &receiver, allowed.policy_id(), &purpose()).await.unwrap();
        assert!(!shared.binding_digest().is_zero());
        assert_eq!(shared.source_support_digest(), allowed.source_support_digest());
        assert_eq!(shared.authority(), AuthorityPosture::DENY_ALL);
        let exported = shared.read_observation(&store).await.unwrap();
        assert_eq!(exported, observed);
        assert!(shared.read_observation(&receiver_store).await.is_err());
        match withdrawal {
            Withdrawal::Grant => store.revoke_shared_experience(&access, &allowed).await.unwrap(),
            Withdrawal::Memory => {
                store.correct_memory(&access, &saved.memory().id.memory_id, saved.memory().id.revision,
                    &MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: format!("{} ", saved.memory().content),
                        verification: MemoryVerification::Verified, lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: now_seconds(), valid_to_unix_seconds: None,
                        citations: saved.memory().citations.clone(),
                    }).await.unwrap();
            }
        }
        assert!(saved.admit_replay(&store, &receiver, allowed.policy_id(), &purpose()).await.is_err());
        assert!(shared.read_observation(&store).await.is_err());
        assert_eq!(exported, observed); // Withdrawal cannot erase an earlier export.
        assert!(client.run_status("run.capture.1".to_string()).await.unwrap().is_some());
        cancellation.cancel();
        task.await.unwrap().unwrap();
    }
}

#[tokio::test]
async fn objective_input_replay_refuses_large_real_objective_without_affecting_run() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity();
    let capture = Arc::new(AgentdObjectiveInputOwnerV1::new(identity.agent_id.clone(), 1,
        ObjectiveInputCapacityV1 { maximum_records:1, maximum_objective_bytes:1_048_576 }).unwrap());
    let mut profile: serde_json::Value = serde_json::from_slice(&profile_json()).unwrap();
    let mut input = request(&fixture, 1, &["read"]);
    let mut source: serde_json::Value = serde_json::from_str(&input.body.source_envelope_json).unwrap();
    for index in 0..100 {
        let key = format!("bounded.constraint.{index}");
        profile["constraints"].as_array_mut().unwrap().push(json!({
            "sourceConstraintId":key, "expectedUnit":"micros", "class":"task",
            "axis":format!("bounded.axis.{index}"),
        }));
        source["structuredIntent"]["constraints"].as_array_mut().unwrap().push(json!({
            "constraintId":key,"unit":"micros","comparator":"le","boundQ32":5000,
            "evidenceSourceId":"observer.clock","terminal":false,
        }));
    }
    let parsed = decode_source_envelope_json_v1(&serde_json::to_vec(&source).unwrap()).unwrap();
    source["intentDigest"] = json!(canonical_objective_intent_digest_v1(&parsed).unwrap().to_string());
    input.body.source_envelope_json = serde_json::to_string(&source).unwrap();
    assert!(input.body.source_envelope_json.len() < 32 * 1024);
    sign_request(&fixture, &mut input);
    let (client, cancellation, task) = attach_with_profile(&fixture, Arc::clone(&capture),
        serde_json::to_vec(&profile).unwrap()).await;
    let outcome = client.objective_start(input).await.unwrap();
    assert!(matches!(outcome, ObjectiveStartOutcome::Admitted { receipt } if receipt.disposition == "compiled"));
    let observed = capture.get(&id("run.capture.1")).unwrap().unwrap();
    assert!(observed.record().objective_semantic_bytes.len() <= 256 * 1024);
    assert!(observed.record().objective_function_v1_bytes.len() <= 256 * 1024);
    let store = CognitiveStore::open(&identity.layout).await.unwrap();
    let access = CognitiveAccess::agent_private(identity.agent_id.clone());
    assert!(matches!(observed.save_for_replay(&store, &access, now_seconds()).await,
        Err(ObjectiveInputReplayErrorV1::MemoryBound)));
    assert!(client.run_status("run.capture.1".to_string()).await.unwrap().is_some());
    assert_eq!(capture.get(&id("run.capture.1")).unwrap(), Some(observed));
    cancellation.cancel();
    task.await.unwrap().unwrap();
}
