//! True process-boundary recovery through the existing durable owners.
//! A creates signed fixture records and publishes. B only reopens and reads them.

use super::*;
use codex_hepta_agentd::AgentdSharedReplayHostV1;
use codex_hepta_agentd::MAX_SHARED_RIDGE_RESTORE_BYTES_V1;
use codex_hepta_agentd::NumericObservationRidgeProfileV1;
use codex_hepta_agentd::SharedRidgeCandidateV1;
use codex_hepta_agentd::SharedRidgeCellErrorV1;
use codex_hepta_agentd::decode_shared_ridge_restore_v1;
use codex_hepta_agentd::encode_shared_ridge_restore_v1;
use codex_hepta_agentd::read_shared_ridge_restore_v1;
use codex_hepta_agentd::write_shared_ridge_restore_v1;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::CellCandidateKindV1;
use codex_hepta_neuron::CellCandidateV1;
use codex_hepta_neuron::CellPartitionOwnerV1;
use codex_hepta_neuron::InhibitoryEdge;
use codex_hepta_neuron::encode_cell_head_payload_v1;
use std::fs;
use std::fs::File;
use std::mem::ManuallyDrop;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::sync::Arc;

#[path = "shared_ridge_fixture.rs"]
mod fixture;
#[path = "shared_ridge_restore_publish.rs"]
mod producer;
#[allow(dead_code, reason = "reuse the actual signed publication fixture")]
#[path = "terminal_publication_owner.rs"]
mod publication;

const OWNER_ID: &str = "00000000-0000-4000-8000-000000000021";
const CONSUMER_ID: &str = "00000000-0000-4000-8000-000000000022";

fn restore_host(store: Arc<CognitiveStore>) -> AgentdSharedReplayHostV1 {
    let consumer = AgentId::parse(CONSUMER_ID).unwrap();
    AgentdSharedReplayHostV1::new(
        store,
        FederationConsumerAccess::new(consumer.clone(), Sha256Digest::for_bytes(b"workspace")),
        fixture::profile().parameter_scope().unwrap(),
        consumer,
    )
    .unwrap()
}

fn owner_files(
    root: &Path,
    owner: &LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
) -> (File, File) {
    let receipt = owner.current_registry_view(/*now*/ 50).unwrap().receipt();
    let manifest = &request.admission.validated_manifest.manifest;
    (
        File::open(root.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        )))
        .unwrap(),
        File::open(root.join("payloads").join(format!(
            "{}-{}.bin",
            manifest.artifact_id, manifest.bytes_digest
        )))
        .unwrap(),
    )
}

async fn restore_process(root: &Path, scenario: &str) {
    let bootstrap: serde_json::Value =
        serde_json::from_slice(&fs::read(root.join("fixture-bootstrap.json")).unwrap()).unwrap();
    assert_ne!(
        bootstrap["process_a"].as_u64().unwrap(),
        u64::from(std::process::id())
    );
    assert_eq!(bootstrap["scenario"], scenario);
    let path = |name: &str| {
        let result = PathBuf::from(bootstrap[name].as_str().unwrap());
        assert!(result.is_absolute());
        assert!(
            result
                .canonicalize()
                .unwrap()
                .starts_with(root.canonicalize().unwrap())
        );
        result
    };
    let files = ManuallyDrop::new(Fixture {
        root: path("ledger_root"),
    });
    let witness =
        LedgerWitnessStore::recover(files.file("witness"), digest("production-ledger-binding"))
            .unwrap();
    let frontier = witness.frontier().unwrap();
    drop(witness);
    let ledger = files.recover_writer(/*limit*/ 64, frontier);
    assert_eq!(
        frontier.anchor.sequence,
        bootstrap["ledger_frontier"].as_u64().unwrap()
    );
    assert_eq!(
        frontier.anchor.chain_digest.to_string(),
        bootstrap["ledger_head"].as_str().unwrap()
    );

    let fleet = HeptaFleetRoot::parse(path("memory_root")).unwrap().layout();
    let store = Arc::new(
        CognitiveStore::open(&fleet.agent(&AgentId::parse(OWNER_ID).unwrap()))
            .await
            .unwrap(),
    );
    let host = restore_host(store);
    // Independent trusted fixture bootstrap, not claims extracted from the
    // envelope. It creates no publication and signs no Decision relation.
    let authority = publication::PublicationFixture::new(id("ridge-trainer"));
    let mut config = authority.config.clone();
    let artifact_root = path("artifact_root");
    config.root = artifact_root.clone();
    // This receipt is independent trusted test bootstrap, not restore-envelope
    // authority. Reuse the existing durable withdrawal snapshot codec.
    let withdrawal = &bootstrap["withdrawals"];
    config.withdrawal_registry = read_dataset_withdrawal_snapshot(
        File::open(root.join("withdrawals.snapshot")).unwrap(),
        DatasetWithdrawalSnapshotReceiptV1 {
            binding: digest("ridge-restore-withdrawal-binding"),
            scope_digest: config.trust.withdrawal_scope_digest,
            head_digest: withdrawal["head"].as_str().unwrap().parse().unwrap(),
            file_digest: withdrawal["file"].as_str().unwrap().parse().unwrap(),
            records: withdrawal["records"].as_u64().unwrap().try_into().unwrap(),
            encoded_bytes: withdrawal["bytes"].as_u64().unwrap().try_into().unwrap(),
        },
    )
    .unwrap();
    let owner = LearningArtifactOwnerService::open(config).unwrap();
    let initial_registry = owner.registry().snapshot();
    assert_eq!(
        initial_registry.head_digest.to_string(),
        bootstrap["artifact_head"].as_str().unwrap()
    );
    assert_eq!(owner.registry().records().len(), 2);
    let original =
        read_shared_ridge_restore_v1(File::open(root.join("restore.bin")).unwrap()).unwrap();
    let manifest = &original.pin.artifact.numerical;
    let payload_path = artifact_root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.update.proposal_id, manifest.head_digest
    ));
    let original_request = original
        .publication_request(&mut File::open(payload_path).unwrap())
        .unwrap();
    let ack = owner
        .acknowledged_publication_receipt(&original_request)
        .unwrap()
        .unwrap();
    let cases: &[(&str, u64, bool)] = if scenario == "live" {
        &[
            ("restore.bin", 50, true),
            ("changed-frontier.bin", 50, false),
            ("changed-request.bin", 50, false),
            ("changed-clock.bin", 50, true),
            ("changed-clock.bin", 91, false),
        ]
    } else {
        &[("restore.bin", 50, false)]
    };
    let mut accepted = 0;
    let mut rejected = 0;
    let mut outcomes = Vec::new();
    for &(envelope, now, expected) in cases {
        let (snapshot, payload) = owner_files(&artifact_root, &owner, &original_request);
        let result = host
            .load_ridge_from_restore_v1(
                File::open(root.join(envelope)).unwrap(),
                &ledger,
                &owner,
                snapshot,
                payload,
                now,
            )
            .await;
        if expected {
            let mut model = result.unwrap();
            let first = host
                .predict_ridge(
                    &mut model,
                    &ledger,
                    &owner,
                    id("restored-first"),
                    &[-fixture::Q, 0, 0],
                    now,
                )
                .await
                .unwrap();
            let second = host
                .predict_ridge(
                    &mut model,
                    &ledger,
                    &owner,
                    id("restored-second"),
                    &[fixture::Q, 0, 0],
                    now,
                )
                .await
                .unwrap();
            assert!(first.action_logits_q24[0] > first.action_logits_q24[1]);
            assert!(second.action_logits_q24[1] > second.action_logits_q24[0]);
            accepted += 1;
        } else {
            let error = result.err().expect("changed or revoked claims must fail");
            if envelope == "changed-frontier.bin" {
                assert!(matches!(
                    &error,
                    SharedRidgeCellErrorV1::Binding("cold source/row/Cell binding")
                ));
            }
            match scenario {
                "memory_revoked" => assert!(matches!(&error, SharedRidgeCellErrorV1::Replay(_))),
                "ledger_corrected" | "ledger_unlearned" => {
                    assert!(matches!(&error, SharedRidgeCellErrorV1::Ledger(_)))
                }
                "artifact_withdrawn" => {
                    assert!(matches!(&error, SharedRidgeCellErrorV1::Artifact(_)))
                }
                "live" => {}
                _ => panic!("unknown restore scenario"),
            }
            if envelope == "changed-request.bin" {
                assert!(matches!(&error, SharedRidgeCellErrorV1::Artifact(_)));
            }
            outcomes.push(
                serde_json::json!({"envelope": envelope, "now": now, "error": error.to_string()}),
            );
            rejected += 1;
        }
    }
    if scenario == "live" {
        let (snapshot, payload) = owner_files(&artifact_root, &owner, &original_request);
        drop(payload);
        let wrong_payload = snapshot.try_clone().unwrap();
        assert!(
            host.load_ridge_from_restore_v1(
                File::open(root.join("restore.bin")).unwrap(),
                &ledger,
                &owner,
                snapshot,
                wrong_payload,
                /*now*/ 50
            )
            .await
            .is_err()
        );
        let (snapshot, payload) = owner_files(&artifact_root, &owner, &original_request);
        drop(snapshot);
        let wrong_snapshot = payload.try_clone().unwrap();
        assert!(
            host.load_ridge_from_restore_v1(
                File::open(root.join("restore.bin")).unwrap(),
                &ledger,
                &owner,
                wrong_snapshot,
                payload,
                /*now*/ 50
            )
            .await
            .is_err()
        );
        rejected += 2;
    }
    assert_eq!(
        owner
            .acknowledged_publication_receipt(&original_request)
            .unwrap(),
        Some(ack)
    );
    assert_eq!(owner.registry().snapshot(), initial_registry);
    assert_eq!(owner.registry().records().len(), 2);
    assert_eq!(owner.status(/*now*/ 50).successful_requests, 0);
    assert_eq!(ledger.witness_frontier().unwrap(), frontier);
    assert_eq!(
        Digest32::of_bytes(&fs::read(root.join("restore.bin")).unwrap()).to_string(),
        bootstrap["envelope_digest"].as_str().unwrap()
    );
    println!(
        "RESTORE_PROCESS_EVIDENCE {}",
        serde_json::json!({
            "scenario": scenario, "process_a": bootstrap["process_a"],
            "process_b": std::process::id(), "accepted": accepted, "rejected": rejected,
            "historical_ack_retained": true, "artifact_records": owner.registry().records().len(),
            "b_successful_owner_requests": owner.status(/*now*/ 50).successful_requests,
            "ledger_frontier_unchanged": true,
            "b_refit": false, "b_relation_resign": false, "b_publish": false,
            "rejection_outcomes": outcomes
        })
    );
}

fn child(root: &Path, phase: &str, scenario: &str) -> String {
    let output = Command::new(std::env::current_exe().unwrap())
        .args([
            "--exact",
            "shared_ridge_restore::restore_process_child",
            "--ignored",
            "--nocapture",
        ])
        .env("HEPTA_RIDGE_RESTORE_ROOT", root)
        .env("HEPTA_RIDGE_RESTORE_PHASE", phase)
        .env("HEPTA_RIDGE_RESTORE_SCENARIO", scenario)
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
    stdout
}

#[test]
fn separate_process_restore_revalidates_original_durable_owners() {
    for scenario in [
        "live",
        "memory_revoked",
        "ledger_corrected",
        "ledger_unlearned",
        "artifact_withdrawn",
    ] {
        let directory = tempfile::tempdir().unwrap();
        child(directory.path(), "publish", scenario);
        let output = child(directory.path(), "restore", scenario);
        let evidence = output
            .lines()
            .find_map(|line| {
                line.split_once("RESTORE_PROCESS_EVIDENCE ")
                    .map(|(_, report)| report)
            })
            .expect("B must emit its actual process evidence");
        let report: serde_json::Value = serde_json::from_str(evidence).unwrap();
        assert_ne!(report["process_a"], report["process_b"]);
        assert_eq!(report["accepted"], if scenario == "live" { 2 } else { 0 });
        assert_eq!(report["rejected"], if scenario == "live" { 5 } else { 1 });
        println!("RESTORE_PROCESS_EVIDENCE {evidence}");
    }
}

#[test]
#[ignore = "only the parent test supplies the independent process fixture"]
fn restore_process_child() {
    let root = PathBuf::from(std::env::var_os("HEPTA_RIDGE_RESTORE_ROOT").unwrap());
    let phase = std::env::var("HEPTA_RIDGE_RESTORE_PHASE").unwrap();
    let scenario = std::env::var("HEPTA_RIDGE_RESTORE_SCENARIO").unwrap();
    tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .unwrap()
        .block_on(async {
            match phase.as_str() {
                "publish" => producer::publish_process(&root, &scenario).await,
                "restore" => restore_process(&root, &scenario).await,
                _ => panic!("unknown child phase"),
            }
        });
}
