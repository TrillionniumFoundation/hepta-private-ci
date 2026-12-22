//! Real process A publishes three source-aware heads; process B restores them
//! from sidecars and runs the actual native Circuit and Automation owner.
//! The separate bootstrap is trusted test configuration, not sidecar authority.

use super::*;
use codex_hepta_agentd::read_shared_ridge_restore_v1;
use codex_hepta_agentd::write_shared_ridge_restore_v1;
use std::fs;
use std::fs::File;
use std::io::Write;
use std::mem::ManuallyDrop;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;

#[path = "shared_ridge_restore_circuit_trust.rs"]
mod bootstrap;
#[path = "shared_ridge_restore_circuit_consumer.rs"]
mod consumer;

const CHILD_NAME: &str = "ridge_circuit::fixture::restore_circuit::circuit_restore_process_child";
const OWNER: &str = "00000000-0000-4000-8000-000000000021";
const CONSUMER: &str = "00000000-0000-4000-8000-000000000022";

async fn publish(root: &Path, scenario: &str) {
    let heads = heads().await;
    let Automation { _root, store, .. } = Automation::new(&heads).await;
    store.close().await;
    drop(store);
    let automation_root = _root.keep();
    assert!(automation_root.starts_with(root));
    let directory = ManuallyDrop::new(Fixture {
        root: root.to_path_buf(),
    })
    .directory();
    let mut entries = Vec::new();
    for head in heads {
        let Head {
            root: memory_root,
            memory,
            current,
            experiment,
            profile,
            publication,
            artifacts,
            pin,
            request,
            ..
        } = head;
        let name = profile.cell_id().as_str();
        let sidecar = format!("{name}.restore");
        let staged = root.join(format!("{sidecar}.staged"));
        write_shared_ridge_restore_v1(
            fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&staged)
                .unwrap(),
            &pin,
            &request,
        )
        .unwrap();
        fs::rename(staged, root.join(&sidecar)).unwrap();
        let original =
            read_shared_ridge_restore_v1(File::open(root.join(&sidecar)).unwrap()).unwrap();
        assert_eq!(original.pin, pin);
        let withdrawal_file = format!("{name}.withdrawals");
        let withdrawal = write_dataset_withdrawal_snapshot_beneath(
            root,
            &withdrawal_file,
            artifacts.withdrawal_registry(),
            digest("circuit-restore-withdrawal-binding"),
        )
        .unwrap();
        sync_directory_handle(&directory).unwrap();
        let manifest = &request.admission.validated_manifest.manifest;
        let frontier = experiment.owner.witness_frontier().unwrap();
        let entry = serde_json::json!({
            "cell": name,
            "memory_root": memory_root.path().join("fleet").canonicalize().unwrap(),
            "ledger_root": experiment._files.root,
            "artifact_root": publication.directory.path(),
            "policy_id": current.policy_id().as_str(),
            "parameter_scope": profile.parameter_scope().unwrap(),
            "sidecar": sidecar,
            "sidecar_digest": Digest32::of_bytes(&fs::read(root.join(&sidecar)).unwrap()).to_string(),
            "payload_file": format!("{}-{}.bin", manifest.artifact_id, manifest.bytes_digest),
            "ledger_trust": bootstrap::capture(&experiment.owner),
            "ledger_sequence": frontier.anchor.sequence,
            "ledger_head": frontier.anchor.chain_digest.to_string(),
            "artifact_head": artifacts.registry().snapshot().head_digest.to_string(),
            "public_key": publication.config.trust.writer_signers[0].verifying_key.as_slice(),
            "writer_lease_signature": publication.config.writer_lease.signature.as_slice(),
            "withdrawal_file": withdrawal_file,
            "withdrawal": {
                "head": withdrawal.head_digest.to_string(),
                "file": withdrawal.file_digest.to_string(),
                "records": withdrawal.records,
                "bytes": withdrawal.encoded_bytes
            }
        });
        // B copies the original signed lease bytes. Its trusted fixture config
        // must exactly equal A's; no signer is used on B's recovery path.
        let reconstructed = consumer::trusted_owner_config(root, &entry);
        assert_eq!(reconstructed.trust, publication.config.trust);
        assert_eq!(reconstructed.writer_lease, publication.config.writer_lease);
        assert_eq!(
            reconstructed.storage_binding,
            publication.config.storage_binding
        );
        assert_eq!(artifacts.registry().records().len(), 2);
        assert!(
            artifacts
                .acknowledged_publication_receipt(&request)
                .unwrap()
                .is_some()
        );
        assert_eq!(Arc::strong_count(&memory), 1);
        drop(memory);
        drop(artifacts);
        let Experiment { _files, owner, .. } = experiment;
        drop(owner);
        assert!(_files.root.starts_with(root));
        std::mem::forget(_files);
        assert!(memory_root.keep().starts_with(root));
        assert!(publication.directory.keep().starts_with(root));
        entries.push(entry);
    }
    let bootstrap = serde_json::json!({
        "phase": "publish", "scenario": scenario, "process_a": std::process::id(),
        "automation_root": automation_root, "members": entries
    });
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join("circuit-bootstrap.json"))
        .unwrap();
    file.write_all(&serde_json::to_vec(&bootstrap).unwrap())
        .unwrap();
    file.sync_all().unwrap();
    sync_directory_handle(&directory).unwrap();
    println!(
        "CIRCUIT_RESTORE_PROCESS_EVIDENCE {}",
        serde_json::json!({
            "phase": "publish", "scenario": scenario, "pid": std::process::id(),
            "published_members": entries.len()
        })
    );
}

fn child(root: &Path, phase: &str, scenario: &str) -> serde_json::Value {
    let output = Command::new(std::env::current_exe().unwrap())
        .args(["--exact", CHILD_NAME, "--ignored", "--nocapture"])
        .env("HEPTA_CIRCUIT_RESTORE_ROOT", root)
        .env("HEPTA_CIRCUIT_RESTORE_PHASE", phase)
        .env("HEPTA_CIRCUIT_RESTORE_SCENARIO", scenario)
        .env("TMPDIR", root)
        .env("TMP", root)
        .env("TEMP", root)
        .output()
        .unwrap();
    let stdout = String::from_utf8(output.stdout).unwrap();
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        output.status.success(),
        "{phase}/{scenario}: {stdout}\n{stderr}"
    );
    let report = stdout
        .lines()
        .find_map(|line| {
            line.split_once("CIRCUIT_RESTORE_PROCESS_EVIDENCE ")
                .map(|(_, value)| value)
        })
        .expect("the actual child process must report its own outcome");
    serde_json::from_str(report).unwrap()
}

#[test]
fn separate_process_restore_composes_actual_source_circuit() {
    for scenario in ["live", "revoke_after_decide"] {
        let root = tempfile::tempdir().unwrap();
        let published = child(root.path(), "publish", scenario);
        let consumed = child(root.path(), "consume", scenario);
        assert_eq!(published["phase"], "publish");
        assert_eq!(consumed["phase"], "consume");
        assert_eq!(published["scenario"], scenario);
        assert_eq!(consumed["scenario"], scenario);
        assert_ne!(published["pid"], consumed["pid"]);
        assert_ne!(published["pid"], std::process::id());
        assert_ne!(consumed["pid"], std::process::id());
        assert_eq!(consumed["process_a"], published["pid"]);
        assert_eq!(published["published_members"], 3);
        assert_eq!(consumed["loaded_members"], 3);
        assert_eq!(consumed["advisory_returned"], scenario == "live");
        assert_eq!(
            consumed["b_successful_owner_requests"],
            serde_json::json!([0, 0, 0])
        );
        assert_eq!(consumed["ledger_and_artifacts_unchanged"], true);
        println!("CIRCUIT_RESTORE_PROCESS_EVIDENCE {published}");
        println!("CIRCUIT_RESTORE_PROCESS_EVIDENCE {consumed}");
    }
}

#[test]
#[ignore = "the parent supplies a dedicated independent-process fixture"]
fn circuit_restore_process_child() {
    let root = PathBuf::from(std::env::var_os("HEPTA_CIRCUIT_RESTORE_ROOT").unwrap());
    let phase = std::env::var("HEPTA_CIRCUIT_RESTORE_PHASE").unwrap();
    let scenario = std::env::var("HEPTA_CIRCUIT_RESTORE_SCENARIO").unwrap();
    tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .unwrap()
        .block_on(async {
            match phase.as_str() {
                "publish" => publish(&root, &scenario).await,
                "consume" => consumer::consume(&root, &scenario).await,
                _ => panic!("unknown process phase"),
            }
        });
}
