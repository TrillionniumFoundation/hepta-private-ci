//! Actual control socket -> AuthBus -> durable ObjectiveStart capture.
//! Reuses the signed SQLite/fleet fixture, with explicit development dispatch.
use super::Fixture;
use crate::AgentdClient;
use crate::AgentdControlServer;
use crate::AgentdObjectiveInputOwnerV1;
use crate::AuthBusObjectiveBody;
use crate::AuthBusObjectiveIngress;
use crate::ObjectiveInputCapacityV1;
use crate::ObjectiveStartOutcome;
use crate::authbus_ingress::now_ms;
use crate::intuition_policy_serving::ServingProfile;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_objective::canonical_objective_intent_digest_v1;
use codex_hepta_objective::decode_source_envelope_json_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use serde_json::json;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use tokio_util::sync::CancellationToken;

#[path = "predecision_input_tests.rs"]
mod predecision;

#[path = "control_response_wait_tests.rs"]
mod response_wait;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn digit_digest(byte: char) -> String {
    byte.to_string().repeat(64)
}

fn resource(name: &str, class: &str, suffix: usize) -> serde_json::Value {
    json!({
        "constraintId": format!("resource.{name}.{suffix}"),
        "axis": format!("resource.{name}"),
        "class": class,
        "q32PerSourceUnit": 1,
        "evidenceSource": "profile.resource"
    })
}

pub(crate) fn profile_json() -> Vec<u8> {
    let risk = json!({
        "evidenceSource": "profile.risk",
        "class": "principal",
        "riskConstraintId": "risk.class",
        "riskAxis": "risk.value",
        "lowValueQ32": 0,
        "mediumValueQ32": 1,
        "highValueQ32": 2,
        "criticalValueQ32": 3,
        "rollbackConstraintId": "risk.rollback",
        "rollbackAxis": "risk.rollback.value",
        "rollbackNoneValueQ32": 0,
        "rollbackReversibleValueQ32": 1,
        "rollbackCompensatableValueQ32": 2,
        "rollbackIrreversibleValueQ32": 3,
        "compensationConstraintId": "risk.compensation",
        "compensationAxis": "risk.compensation.value",
        "compensationFalseValueQ32": 0,
        "compensationTrueValueQ32": 1,
        "abstentionConstraintId": "risk.abstention",
        "abstentionAxis": "risk.abstention.value",
        "abstentionRules": [{ "sourceRule": "ask", "valueQ32": 1 }]
    });
    serde_json::to_vec(&json!({
        "profileId": "objective.profile.production.v1",
        "profileRevision": 1,
        "expectedInputSchemaDigest": digit_digest('1'),
        "expectedNormalizationProfileDigest": digit_digest('2'),
        "principalScopeDigest": digit_digest('3'),
        "principalScope": "principal.production",
        "allowedLocales": ["en-US"],
        "maximumSourceAgeMicros": u64::MAX,
        "maximumFutureSkewMicros": 1000000,
        "deadlineRequired": true,
        "allowedTrustedSourceIdentities": ["issuer:test"],
        "constraints": [{
            "sourceConstraintId": "latency.ceiling",
            "expectedUnit": "micros",
            "class": "task",
            "axis": "latency.micros"
        }],
        "predicates": [{
            "sourcePredicateId": "task.success",
            "expectedUnit": "ratio",
            "axis": "task.success.ratio"
        }, { "sourcePredicateId": "task.terminal", "expectedUnit": "boolean", "axis": "task.terminal" }],
        "actions": [{
            "sourceActionClass": "read",
            "actionId": "action.read"
        }],
        "softDimensions": [{
            "sourceDimensionId": "quality",
            "expectedUnit": "ratio",
            "expectedDirection": "maximize",
            "dimension": "quality.ratio",
            "baselineWeightQ32": 2147483648_i64
        }],
        "evidenceRequirements": [{
            "sourceRequirementId": "evidence.quality",
            "axis": "evidence.confidence"
        }],
        "resources": {
            "timeMicros": resource("time", "task", 1),
            "tokenCount": resource("tokens", "task", 2),
            "computeMicros": resource("compute", "environment", 3),
            "memoryBytes": resource("memory", "environment", 4),
            "networkBytes": resource("network", "principal", 5),
            "externalEffectCount": resource("effects", "principal", 6)
        },
        "risk": risk
    }))
    .expect("profile json")
}

fn request(fixture: &Fixture, sequence: u64, actions: &[&str]) -> AuthBusObjectiveIngress {
    let mut request = unsigned_request(sequence, actions);
    sign_request(fixture, &mut request);
    request
}

pub(crate) fn unsigned_request(sequence: u64, actions: &[&str]) -> AuthBusObjectiveIngress {
    let mut source = json!({
        "requestId":format!("capture.{sequence}"),"principalScopeDigest":digit_digest('3'),
        "intentDigest":digit_digest('4'),"inputSchemaDigest":digit_digest('1'),
        "sourceTrustClass":"authorized_adapter","locale":"en-US",
        "observedAt":"1970-01-01T00:00:01Z","deadline":"9999-12-31T23:59:59Z",
        "structuredIntent":{
            "successPredicates":[{"predicateId":"task.success","unit":"ratio","comparator":"gte",
                "boundQ32":2147483648_i64,"evidenceSourceId":"observer.task","terminal":false}],
            "terminalConditions":[{"predicateId":"task.terminal","unit":"boolean","comparator":"eq",
                "boundQ32":4294967296_i64,"evidenceSourceId":"observer.task","terminal":true}],
            "legalActionClasses":actions,"forbiddenActionClasses":[],"confirmationActionClasses":[],
            "constraints":[{"constraintId":"latency.ceiling","unit":"micros","comparator":"lte",
                "boundQ32":5000,"evidenceSourceId":"observer.clock","terminal":false}],
            "softDimensions":[],"evidenceRequirements":[{"requirementId":"evidence.quality",
                "evidenceSourceId":"observer.evidence","minimumConfidencePpm":900000,"terminal":true}],
            "resources":{"timeMicros":10000,"tokenCount":1000,"computeMicros":50000,
                "memoryBytes":4096,"networkBytes":0,"externalEffectCount":0},
            "risk":{"riskClass":"low","abstentionRule":"ask","rollbackClass":"reversible","compensationRequired":false},
            "provenance":{"sourceDigest":digit_digest('5'),"normalizationProfileDigest":digit_digest('2')}
        }
    });
    let parsed = decode_source_envelope_json_v1(&serde_json::to_vec(&source).unwrap()).unwrap();
    source["intentDigest"] = json!(
        canonical_objective_intent_digest_v1(&parsed)
            .unwrap()
            .to_string()
    );
    AuthBusObjectiveIngress {
        issuer_id: "issuer:test".into(),
        key_epoch: 1,
        message_id: format!("objective:{sequence}"),
        sequence,
        expires_at_ms: now_ms().unwrap() + 60_000,
        signature_hex: String::new(),
        body: AuthBusObjectiveBody {
            frozen_credit_v1: None,
            spawn_generation: 1,
            run_id: format!("run.capture.{sequence}"),
            objective_revision: 1,
            source_envelope_json: serde_json::to_string(&source).unwrap(),
            runtime_body_digest: digest("runtime").to_string(),
            preference_state_digest: digest("preference").to_string(),
            model_tuple_digest: digest("model").to_string(),
            prompt_registry_digest: digest("prompt").to_string(),
            artifact_set_digest: digest("artifacts").to_string(),
            authority_epoch: 1,
        },
    }
}

fn sign_request(fixture: &Fixture, request: &mut AuthBusObjectiveIngress) {
    let identity = fixture.state.identity();
    let mut scope = b"hepta:agentd:signed-objective:v1\0".to_vec();
    scope.extend_from_slice(identity.agent_id.as_str().as_bytes());
    let claims = SignedMessageClaims {
        issuer_id: id(&request.issuer_id),
        key_epoch: Generation::new(request.key_epoch).unwrap(),
        message_id: id(&request.message_id),
        subject_id: id(identity.agent_id.as_str()),
        scope_digest: Digest32::of_bytes(&scope),
        payload_digest: Digest32::of_bytes(&serde_json::to_vec(&request.body).unwrap()),
        sequence: request.sequence,
        expires_at_ms: request.expires_at_ms,
    };
    request.signature_hex = fixture
        .key
        .sign(&claims.signing_bytes())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
}

async fn attach(
    fixture: &Fixture,
    owner: Arc<AgentdObjectiveInputOwnerV1>,
) -> (
    AgentdClient,
    CancellationToken,
    tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
) {
    attach_with_profile(fixture, owner, profile_json()).await
}

async fn attach_with_profile(
    fixture: &Fixture,
    owner: Arc<AgentdObjectiveInputOwnerV1>,
    profile: Vec<u8>,
) -> (
    AgentdClient,
    CancellationToken,
    tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
) {
    attach_with_wait(fixture, owner, profile, std::time::Duration::from_secs(2)).await
}

async fn attach_with_wait(
    fixture: &Fixture,
    owner: Arc<AgentdObjectiveInputOwnerV1>,
    profile: Vec<u8>,
    response_timeout: std::time::Duration,
) -> (
    AgentdClient,
    CancellationToken,
    tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
) {
    let identity = fixture.state.identity();
    let path = identity.home_root.join("objective-capture-profile.json");
    std::fs::write(&path, profile).unwrap();
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o600)).unwrap();
    let host = crate::objective_runtime::ObjectiveRuntimeHost::open(identity, &path).unwrap();
    assert!(fixture.state.objective_runtime.set(Arc::new(host)).is_ok());
    assert!(fixture.state.objective_input_owner.set(owner).is_ok());
    let cancellation = CancellationToken::new();
    let server = AgentdControlServer::bind(
        identity.control_socket.clone(),
        Arc::clone(&fixture.state),
        cancellation.clone(),
    )
    .await
    .unwrap()
    .with_response_timeout(response_timeout)
    .unwrap();
    let task = tokio::spawn(server.run());
    let client = AgentdClient::new(
        identity.control_socket.clone(),
        identity.agent_id.clone(),
        1,
    )
    .unwrap();
    (client, cancellation, task)
}

#[tokio::test]
async fn objective_input_capture_crosses_real_signed_control_and_refuses_forged_inputs() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let identity = fixture.state.identity();
    let owner = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            1,
            ObjectiveInputCapacityV1 {
                maximum_records: 2,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
    let valid = request(&fixture, 1, &["read"]);
    let first = client.objective_start(valid.clone()).await.unwrap();
    let ObjectiveStartOutcome::Admitted { receipt } = first else {
        panic!("compiled input");
    };
    assert_eq!(receipt.disposition, "compiled");
    let captured = owner.get(&id(&valid.body.run_id)).unwrap().unwrap();
    assert_eq!(captured.owner(), &identity.agent_id);
    assert_eq!(captured.generation(), identity.spawn_generation);
    assert_eq!(
        captured.record().snapshot.generation,
        fixture.state.current_generation().unwrap()
    );
    assert_ne!(captured.generation(), captured.record().snapshot.generation);
    assert_eq!(
        captured.record().authentication.signed_body_digest,
        Digest32::of_bytes(&serde_json::to_vec(&valid.body).unwrap())
    );
    assert_eq!(captured.record().runtime_body_digest, digest("runtime"));
    assert_eq!(captured.record().snapshot.run_id, id(&valid.body.run_id));
    assert_eq!(
        captured.record().snapshot.objective_digest,
        Digest32::of_bytes(&captured.record().objective_semantic_bytes)
    );
    assert_eq!(
        captured.record().objective_function_v1_digest,
        Digest32::of_bytes(&captured.record().objective_function_v1_bytes)
    );
    assert_eq!(
        captured.record_digest().to_string(),
        receipt.publication_digest
    );
    assert_eq!(captured.chain_digest().to_string(), receipt.chain_digest);
    assert_eq!(captured.authority(), AuthorityPosture::DENY_ALL);
    let replay = client.objective_start(valid).await.unwrap();
    assert!(matches!(replay, ObjectiveStartOutcome::Admitted { receipt } if receipt.idempotent));
    assert_eq!(
        owner.get(&id("run.capture.1")).unwrap(),
        Some(captured.clone())
    );

    let mut tampered = request(&fixture, 2, &["read"]);
    tampered.body.runtime_body_digest = digest("unsigned changed body").to_string();
    assert!(client.objective_start(tampered).await.is_err());
    assert!(owner.get(&id("run.capture.2")).unwrap().is_none());
    let mut wrong_generation = request(&fixture, 3, &["read"]);
    wrong_generation.body.spawn_generation = 2;
    assert!(client.objective_start(wrong_generation).await.is_err());
    assert!(owner.get(&id("run.capture.3")).unwrap().is_none());
    fixture.trust(/*revoked*/ true);
    assert!(
        client
            .objective_start(request(&fixture, 4, &["read"]))
            .await
            .is_err()
    );
    assert!(owner.get(&id("run.capture.4")).unwrap().is_none());
    assert_eq!(owner.get(&id("run.capture.1")).unwrap(), Some(captured));
    cancellation.cancel();
    task.await.unwrap().unwrap();
}

#[tokio::test]
async fn objective_input_capture_bounds_before_clone_and_preserves_durable_replay() {
    let fixture = Fixture::with_profile(ServingProfile::Development).await;
    let owner = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            fixture.state.identity().agent_id.clone(),
            1,
            ObjectiveInputCapacityV1 {
                maximum_records: 1,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
    client
        .objective_start(request(&fixture, 1, &[]))
        .await
        .unwrap();
    let first = owner.get(&id("run.capture.1")).unwrap().unwrap();
    let second = request(&fixture, 2, &["read"]);
    let outcome = client.objective_start(second.clone()).await.unwrap();
    assert!(
        matches!(outcome, ObjectiveStartOutcome::Admitted { receipt } if receipt.disposition == "compiled")
    );
    assert!(
        client
            .run_status(second.body.run_id.clone())
            .await
            .unwrap()
            .is_some()
    );
    assert_eq!(owner.capacity_refusals().unwrap(), 1);
    assert!(owner.get(&id("run.capture.2")).unwrap().is_none());
    assert_eq!(owner.take(&id("run.capture.1")).unwrap(), Some(first));
    let replay = client.objective_start(second).await.unwrap();
    assert!(matches!(replay, ObjectiveStartOutcome::Admitted { receipt } if receipt.idempotent));
    assert!(owner.get(&id("run.capture.2")).unwrap().is_some());
    cancellation.cancel();
    task.await.unwrap().unwrap();

    enum CaptureFault {
        Generation,
        Agent,
        Bytes,
    }
    for fault in [
        CaptureFault::Generation,
        CaptureFault::Agent,
        CaptureFault::Bytes,
    ] {
        let fixture = Fixture::with_profile(ServingProfile::Development).await;
        let identity = fixture.state.identity();
        let (agent, generation, maximum_objective_bytes) = match fault {
            CaptureFault::Generation => (identity.agent_id.clone(), 2, 1_048_576),
            CaptureFault::Agent => (
                codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")
                    .unwrap(),
                1,
                1_048_576,
            ),
            CaptureFault::Bytes => (identity.agent_id.clone(), 1, 1),
        };
        let owner = Arc::new(
            AgentdObjectiveInputOwnerV1::new(
                agent,
                generation,
                ObjectiveInputCapacityV1 {
                    maximum_records: 1,
                    maximum_objective_bytes,
                },
            )
            .unwrap(),
        );
        let (client, cancellation, task) = attach(&fixture, Arc::clone(&owner)).await;
        let result = client
            .objective_start(request(&fixture, 1, &["read"]))
            .await;
        match fault {
            CaptureFault::Bytes => {
                assert!(
                    matches!(result.unwrap(), ObjectiveStartOutcome::Admitted { receipt } if receipt.disposition == "compiled")
                );
                assert!(
                    client
                        .run_status("run.capture.1".to_string())
                        .await
                        .unwrap()
                        .is_some()
                );
                assert_eq!(owner.capacity_refusals().unwrap(), 1);
            }
            CaptureFault::Generation | CaptureFault::Agent => {
                let error = result.unwrap_err().to_string();
                assert!(error.contains("Agent or generation"), "{error}");
                assert_eq!(owner.capacity_refusals().unwrap(), 0);
            }
        }
        assert!(owner.get(&id("run.capture.1")).unwrap().is_none());
        cancellation.cancel();
        task.await.unwrap().unwrap();
    }
}

#[path = "objective_input_replay_tests.rs"]
mod replay;
