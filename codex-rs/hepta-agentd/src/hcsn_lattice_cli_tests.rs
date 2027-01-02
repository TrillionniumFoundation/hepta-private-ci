//! Real ordinary-worker process; synthetic authority, actual HEAD bytes.
use std::path::Path;
use std::process::Stdio;
use std::time::Duration;

use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_learning_artifacts::*;
use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_types::Digest32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::Value;
use serde_json::json;
use tokio::process::Command;
use tokio::time::Instant;
use tokio::time::sleep;
use tokio::time::timeout;

use super::Fixture;
use super::WitnessMode;
use super::digest;
use super::id;
use super::support;

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn write(root: &Path, name: &str, value: Value) -> Value {
    let path = root.join(name);
    let bytes = serde_json::to_vec(&value).expect("JSON");
    std::fs::write(&path, &bytes).expect("fixture descriptor");
    json!({"path":path,"digest":Digest32::of_bytes(&bytes).to_string()})
}

fn pinned(path: &Path) -> Value {
    let path = path.canonicalize().expect("canonical immutable artifact");
    let bytes = std::fs::read(&path).expect("original immutable artifact");
    json!({"path":path,"digest":Digest32::of_bytes(&bytes).to_string()})
}

fn release(
    f: Fixture,
) -> (
    tempfile::TempDir,
    crate::AgentdIdentity,
    codex_hepta_fleet::FleetRegistry,
) {
    (f.root, f.identity, f.registry)
}

pub(super) fn artifact_descriptor(f: &Fixture, current: &SignedCurrentArtifactHeadV1) -> Value {
    let now = f.signing.now;
    let root = f.root.path().canonicalize().expect("canonical root");
    let owner = &f.owner.as_ref().expect("unstarted owner").artifacts;
    let withdrawal_path = root.join("withdrawals.snapshot");
    let receipt = write_dataset_withdrawal_snapshot(
        CreateOnlyArtifactFile::create(&withdrawal_path).expect("snapshot destination"),
        owner.withdrawal_registry(),
        digest("lattice-cli-withdrawal-storage"),
    )
    .expect("original withdrawal registry");
    let key = SigningKey::from_bytes(&[9; 32]);
    let key_digest = Digest32::of_bytes(&key.verifying_key().to_bytes());
    let mut lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("native-writer-lease"),
        producer_id: id("native-cell-producer"),
        registry_id: id("native-artifacts"),
        withdrawal_scope_digest: receipt.scope_digest,
        signer_id: id("native-artifact-authority"),
        signing_key_digest: key_digest,
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: now - 100,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
    let signer = json!({"signer_id":"native-artifact-authority",
        "verifying_key":hex(&key.verifying_key().to_bytes()),"minimum_authority_epoch":1,
        "maximum_authority_epoch":1,"valid_from":now-1_000,"expires_at":now+120_000,"revoked_at":null});
    let w = &current.witness;
    json!({
        "schema":"hepta.agentd.shared-artifact-owner.v1","agent_id":f.identity.agent_id.as_str(),
        "spawn_generation":f.identity.spawn_generation,"workspace":f.identity.workspace,
        "root":root.join("artifacts"),"storage_binding":digest("native-artifact-binding").to_string(),
        "trust":{"registry_id":"native-artifacts","withdrawal_scope_digest":receipt.scope_digest.to_string(),
            "minimum_registry_generation":1,"genesis_predecessor_head_digest":Digest32::ZERO.to_string(),
            "minimum_authority_epoch":1,"writer_signers":[signer],"head_signers":[signer]},
        "writer_lease":{"lease_id":"native-writer-lease","producer_id":"native-cell-producer",
            "registry_id":"native-artifacts","withdrawal_scope_digest":receipt.scope_digest.to_string(),
            "signer_id":"native-artifact-authority","signing_key_digest":key_digest.to_string(),
            "authority_epoch":1,"lease_generation":1,"issued_at":lease.issued_at,
            "expires_at":lease.expires_at,"signature":hex(&lease.signature)},
        "recovery":{"mode":"resume","current":{
            "withdrawal_scope_digest":current.withdrawal_scope_digest.to_string(),
            "binding":current.binding.to_string(),"signature":hex(&current.signature),
            "witness":{"registry_id":w.registry_id.to_string(),"generation":w.generation.get(),
                "head_digest":w.head_digest.to_string(),"predecessor_head_digest":w.predecessor_head_digest.to_string(),
                "authority_epoch":w.authority_epoch,"signer_id":w.signer_id.to_string(),
                "signing_key_digest":w.signing_key_digest.to_string(),"issued_at":w.issued_at,"expires_at":w.expires_at}}},
        "withdrawals":withdrawal_path,"withdrawal_receipt":{"binding":receipt.binding.to_string(),
            "scope_digest":receipt.scope_digest.to_string(),"head_digest":receipt.head_digest.to_string(),
            "file_digest":receipt.file_digest.to_string(),"records":receipt.records,"encoded_bytes":receipt.encoded_bytes}
    })
}

#[tokio::test]
async fn lattice_ordinary_cli_consumes_actual_registered_head_through_real_agentd() {
    // An external source-built executable is mandatory for this process test.
    let executable = std::env::var_os("HEPTA_TEST_LATTICE_WORKER_EXE")
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|| {
            if codex_utils_cargo_bin::runfiles_available() {
                codex_utils_cargo_bin::resolve_bazel_runfile(
                    Some("codex-rs/hepta-infer-worker-host"),
                    Path::new("hepta-infer-worker"),
                )
                .expect("declared source-built worker runfile")
            } else {
                codex_utils_cargo_bin::cargo_bin("hepta-infer-worker")
                    .expect("source-built worker binary")
            }
        });
    assert!(executable.is_absolute() && executable.is_file());
    let mut f = Fixture::starting(WitnessMode::Writable).await;
    let p = support::publish(&mut f, ArtifactKind::Model, |_| {});
    let root = f.root.path().canonicalize().expect("root");
    // Restore an already acknowledged store. A zero/zero value is not a
    // valid Acknowledged frontier, and query startup must not weaken recovery.
    let original = crate::intuition_policy::shared_terminal_runtime_tests::support::decision(
        "lattice-existing-history",
    );
    let evidence = f.signing.sign(
        codex_hepta_learning_ledger::LearningEvidenceRoleV1::Generator,
        &codex_hepta_learning_ledger::decision_signing_payload_v2(&original)
            .expect("original payload"),
    );
    let acknowledged = f
        .learning
        .with_writer(|writer| {
            writer.append_decision(
                Digest32::ZERO,
                original,
                &evidence,
                crate::authbus_ingress::now_ms().expect("native append clock"),
            )
        })
        .expect("same writer")
        .expect("original signed fixture history");
    let learning = crate::shared_terminal_process_ledger::tests::descriptor(
        &f,
        LedgerAnchor {
            sequence: acknowledged.sequence.get(),
            chain_digest: acknowledged.chain_digest,
        },
    );
    let artifacts = artifact_descriptor(&f, &p.current);
    let owner = write(
        &root,
        "shared-process.json",
        json!({
            "schema":"hepta.agentd.shared-terminal-process.v1",
            "agent_id":f.identity.agent_id.as_str(),"spawn_generation":f.identity.spawn_generation,
            "workspace":f.identity.workspace,"queue_capacity":1,"parameter_scope":"native.terminal",
            "learning":write(&root,"learning.json",learning),"artifacts":write(&root,"artifacts.json",artifacts),
            "intuition":{"policy_profile_digest":digest("native-policy-profile").to_string(),
                "policy_digest":digest("native-policy").to_string(),"policy_generation":1,
                "objective_class_digest":digest("native-objective-class").to_string(),
                "model_artifact_digest":digest("native-model").to_string(),
                "scorer_contract_digest":digest("native-scorer").to_string(),
                "calibration_artifact_digest":digest("native-calibration").to_string(),
                "ood_artifact_digest":digest("native-ood").to_string(),
                "risk_rule_digest":digest("native-risk-rule").to_string(),"rng_owner_digest":null}
        }),
    );
    let manifest_bytes =
        crate::encode_hcsn_lattice_manifest_v1(&p.manifest).expect("complete manifest JSON");
    assert_eq!(
        crate::decode_hcsn_lattice_manifest_v1(&manifest_bytes).expect("roundtrip"),
        p.manifest
    );
    let manifest_path = root.join("manifest.json");
    std::fs::write(&manifest_path, manifest_bytes).expect("selected manifest");
    let query = write(
        &root,
        "query.json",
        json!({
            "schema":"hepta.native-worker.hcsn-lattice-query.v1",
            "agent_id":f.identity.agent_id.as_str(),"spawn_generation":f.identity.spawn_generation,
            "owner":owner,"manifest":pinned(&manifest_path),"registry_snapshot":pinned(&p.snapshot),
            "payload":pinned(&p.payload),"startup_timeout_ms":20_000,"query_timeout_ms":5_000
        }),
    );
    let provider = wiremock::MockServer::start().await;
    std::fs::write(f.identity.home_root.join("config.toml"), format!(
        "model = \"lattice-query-unused-provider\"\napproval_policy = \"never\"\nsandbox_mode = \"read-only\"\nmodel_provider = \"lattice_fixture\"\n[model_providers.lattice_fixture]\nname = \"Unused lattice qualification provider\"\nbase_url = \"{}/v1\"\nwire_api = \"responses\"\nrequest_max_retries = 0\nstream_max_retries = 0\n", provider.uri(),
    )).expect("ordinary daemon config");
    let ledger_paths = [root.join("learning/ledger"), root.join("learning/witness")];
    let before = ledger_paths
        .each_ref()
        .map(|path| std::fs::read(path).expect("ledger"));
    // Release every fixture owner and lock before the real CLI cold acquisition.
    let (_root, identity, registry) = release(f);
    let mut child = Command::new(executable)
        .args([
            "--profile",
            "hcsn-lattice-query",
            "--query-config",
            query["path"].as_str().expect("path"),
            "--query-config-digest",
            query["digest"].as_str().expect("pin"),
            "--state",
            "3",
        ])
        .current_dir(&identity.workspace)
        .env(
            codex_hepta_paths::HEPTA_FLEET_ROOT_ENV,
            &identity.fleet_root,
        )
        .env(
            crate::config::HEPTA_AGENT_ID_ENV,
            identity.agent_id.as_str(),
        )
        .env(
            crate::config::HEPTA_AGENT_GENERATION_ENV,
            identity.spawn_generation.to_string(),
        )
        .env(crate::config::HEPTA_AGENT_HOME_ENV, &identity.home_root)
        .env(crate::config::HEPTA_AGENT_RUN_ROOT_ENV, &identity.run_root)
        .env("CODEX_HOME", &identity.home_root)
        .env(
            crate::config::HEPTA_COGNITIVE_RETRIEVAL_MODE_ENV,
            "compatibility",
        )
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true)
        .spawn()
        .expect("actual ordinary worker");
    let client = crate::AgentdClient::new(
        identity.control_socket.clone(),
        identity.agent_id.clone(),
        identity.spawn_generation,
    )
    .expect("client");
    let deadline = Instant::now() + Duration::from_secs(25);
    let mut promoted = false;
    loop {
        if child.try_wait().expect("worker status").is_some() {
            break;
        }
        assert!(Instant::now() < deadline, "actual worker did not finish");
        if let Ok(Ok(health)) = timeout(Duration::from_millis(250), client.health()).await
            && health.promotion_ready
            && !promoted
        {
            registry
                .compare_and_transition(
                    &identity.agent_id,
                    identity.spawn_generation,
                    AgentLifecycle::Running,
                )
                .expect("real readiness promotion");
            promoted = true;
        }
        sleep(Duration::from_millis(10)).await;
    }
    let output = timeout(Duration::from_secs(3), child.wait_with_output())
        .await
        .expect("finished worker")
        .expect("output");
    assert!(
        output.status.success(),
        "worker failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    assert!(promoted, "daemon must become promotion-ready before query");
    let output: Value = serde_json::from_slice(&output.stdout).expect("actual query result");
    assert_eq!(
        output["head_digest"],
        Digest32::of_bytes(support::HEAD).to_string()
    );
    assert_eq!(output["artifact_id"], p.manifest.artifact_id.as_str());
    assert_eq!(output["state"], 3);
    assert_eq!(output["belief"], json!([1, 2]));
    assert_eq!(output["action"], 2);
    assert_eq!(output["value"], json!([1965, 2240]));
    assert_eq!(output["expected_steps"], json!([195, 35]));
    assert_eq!(output["authority"], "deny_all");
    assert_eq!(
        ledger_paths
            .each_ref()
            .map(|path| std::fs::read(path).expect("unchanged ledger")),
        before
    );
    assert!(
        provider
            .received_requests()
            .await
            .expect("provider log")
            .is_empty()
    );
    println!(
        "actual ordinary lattice CLI: canonical HEAD, Rust exact CPU, same durable owner, no provider call, no ledger append"
    );
}

#[path = "hcsn_stopping_cli_tests.rs"]
mod stopping;

#[path = "hcsn_authored_stopping_cli_tests.rs"]
mod authored;
