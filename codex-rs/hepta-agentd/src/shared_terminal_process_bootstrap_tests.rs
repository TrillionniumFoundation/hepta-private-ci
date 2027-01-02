//! Real local stores and the original owner, with synthetic credentials only.
use super::*;
use crate::AgentdState;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Signing;
use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;
use crate::intuition_policy::shared_terminal_runtime_tests::support::decision;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;
use crate::load_shared_terminal_process_bootstrap_v1 as load;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_types::Digest32;
use serde_json::json;
use std::sync::Arc;
use tokio_util::sync::CancellationToken;

struct Inputs {
    _root: tempfile::TempDir,
    config: AgentdConfig,
    registry: FleetRegistry,
    foreign: Arc<CognitiveStore>,
    path: PathBuf,
    pin: Digest32,
    expected: LedgerSnapshot,
    signing: Signing,
}

fn release(
    f: Fixture,
) -> (
    tempfile::TempDir,
    AgentdConfig,
    FleetRegistry,
    Arc<CognitiveStore>,
    Signing,
) {
    (f.root, f.config, f.registry, f.source, f.signing)
}

async fn inputs() -> Inputs {
    let f = Fixture::new(WitnessMode::Writable).await;
    let root = f.root.path().canonicalize().expect("root");
    let original = decision("process-bootstrap-original");
    let evidence = f.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&original).expect("original payload"),
    );
    let acknowledged = f
        .learning
        .with_writer(|writer| {
            writer.append_decision(Digest32::ZERO, original, &evidence, f.signing.now)
        })
        .expect("sink")
        .expect("original signed Decision");
    let learning = crate::shared_terminal_process_ledger::tests::descriptor(
        &f,
        LedgerAnchor {
            sequence: acknowledged.sequence.get(),
            chain_digest: acknowledged.chain_digest,
        },
    );
    let artifacts = crate::shared_terminal_process_artifacts::tests::descriptor(
        &root,
        &f.identity,
        f.signing.now,
    );
    let expected = f
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("sink")
        .expect("snapshot");
    let write = |name: &str, value: serde_json::Value| {
        let path = root.join(name);
        let bytes = serde_json::to_vec(&value).expect("JSON");
        std::fs::write(&path, &bytes).expect("descriptor");
        json!({"path":path,"digest":Digest32::of_bytes(&bytes).to_string()})
    };
    let value = json!({
        "schema":"hepta.agentd.shared-terminal-process.v1",
        "agent_id":f.identity.agent_id.as_str(),"spawn_generation":f.identity.spawn_generation,
        "workspace":f.identity.workspace,"queue_capacity":1,"parameter_scope":"native.terminal",
        "learning":write("learning.json", learning),"artifacts":write("artifacts.json",artifacts),
        "intuition":{"policy_profile_digest":digest("native-policy-profile").to_string(),
            "policy_digest":digest("native-policy").to_string(),"policy_generation":1,
            "objective_class_digest":digest("native-objective-class").to_string(),
            "model_artifact_digest":digest("native-model").to_string(),
            "scorer_contract_digest":digest("native-scorer").to_string(),
            "calibration_artifact_digest":digest("native-calibration").to_string(),
            "ood_artifact_digest":digest("native-ood").to_string(),
            "risk_rule_digest":digest("native-risk-rule").to_string(),"rng_owner_digest":null}
    });
    let bytes = serde_json::to_vec(&value).expect("common JSON");
    let path = root.join("shared-process.json");
    std::fs::write(&path, &bytes).expect("common descriptor");
    let (root, mut config, registry, foreign, signing) = release(f);
    config.intuition_policy_host = None; // Drop the original fixture's last writer Arc.
    Inputs {
        _root: root,
        config,
        registry,
        foreign,
        path,
        pin: Digest32::of_bytes(&bytes),
        expected,
        signing,
    }
}

#[tokio::test]
async fn activated_handle_uses_the_real_local_owner_and_retains_readiness_gate() {
    let Inputs {
        _root,
        config,
        registry,
        path,
        pin,
        expected,
        ..
    } = inputs().await;
    let identity = config.identity().clone();
    let (bootstrap, activation) = load(&path, pin, &identity).expect("restore owners");
    let mut config = config
        .with_shared_terminal_process_bootstrap(bootstrap)
        .expect("composition");
    assert!(
        load(&path, pin, &identity).is_err(),
        "same durable writer is fenced"
    );
    let bootstrap = config
        .take_shared_terminal_process_bootstrap()
        .expect("once");
    assert!(config.take_shared_terminal_process_bootstrap().is_none());
    let state = Arc::new(AgentdState::new(identity.clone(), registry, 16).expect("state"));
    state
        .intuition_policy
        .set(config.intuition_policy_host().expect("same host"))
        .map_err(|_| ())
        .expect("attach host");
    let memory = Arc::new(
        CognitiveStore::open(&identity.layout)
            .await
            .expect("local Memory"),
    );
    state
        .attach_cognitive_store(Arc::clone(&memory))
        .expect("same live Memory");
    let owner = bootstrap
        .compose(memory, &identity)
        .expect("compose actual owner");
    let handle = activation.wait().await.expect("actual handle");
    let cancellation = CancellationToken::new();
    let task = tokio::spawn(owner.run(Arc::clone(&state), cancellation.clone()));
    assert!(matches!(
        handle.call(Request::Snapshot).await,
        Err(crate::SharedTerminalRuntimeErrorV1::NotReady)
    ));
    state.mark_runtime_prerequisites_ready().expect("stores");
    state.refresh_generation().expect("generation");
    state.mark_app_server_ready().expect("test readiness");
    let Reply::Snapshot(snapshot) = handle.call(Request::Snapshot).await.expect("snapshot") else {
        panic!("unexpected reply");
    };
    assert_eq!(*snapshot, expected);
    cancellation.cancel();
    task.await.expect("join").expect("clean owner exit");
    assert!(matches!(
        handle.call(Request::Snapshot).await,
        Err(crate::SharedTerminalRuntimeErrorV1::Closed)
    ));
}

#[tokio::test]
async fn wrong_memory_owner_and_changed_generation_cannot_activate() {
    let Inputs {
        _root,
        config,
        foreign,
        path,
        pin,
        ..
    } = inputs().await;
    let identity = config.identity().clone();
    let (bootstrap, activation) = load(&path, pin, &identity).expect("restore owners");
    let mut changed = identity.clone();
    changed.spawn_generation += 1;
    assert!(bootstrap.require_identity(&changed).is_err());
    assert!(bootstrap.compose(foreign, &identity).is_err());
    assert!(activation.wait().await.is_err());
}

#[tokio::test]
async fn descriptor_bounds_and_existing_learning_composition_fail_closed() {
    let Inputs {
        _root,
        mut config,
        path,
        pin,
        ..
    } = inputs().await;
    let identity = config.identity().clone();
    let bytes = std::fs::read(&path).expect("original descriptor");
    let value: serde_json::Value = serde_json::from_slice(&bytes).expect("JSON");
    for variant in 0..3 {
        let mut invalid = value.clone();
        match variant {
            0 => invalid["queue_capacity"] = json!(65),
            1 => invalid["spawn_generation"] = json!(2),
            2 => invalid["intuition"]["unrecognized_authority"] = json!(true),
            _ => unreachable!(),
        }
        let changed = serde_json::to_vec(&invalid).expect("JSON");
        std::fs::write(&path, &changed).expect("invalid descriptor");
        assert!(load(&path, Digest32::of_bytes(&changed), &identity).is_err());
    }
    std::fs::write(&path, &bytes).expect("restore descriptor");
    assert!(load(&path, digest("wrong pin"), &identity).is_err());
    let (bootstrap, activation) = load(&path, pin, &identity).expect("original descriptor");
    config.intuition_policy_host = Some(Arc::clone(&bootstrap.host));
    assert!(
        config
            .with_shared_terminal_process_bootstrap(bootstrap)
            .is_err()
    );
    assert!(activation.wait().await.is_err());
}

#[path = "shared_terminal_retrieval_learning_tests.rs"]
mod retrieval_learning;
