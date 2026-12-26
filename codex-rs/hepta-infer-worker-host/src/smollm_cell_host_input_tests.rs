//! Real protected-input decoding controls, not model or authority fixtures.
use super::*;
use pretty_assertions::assert_eq;
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;

fn protected(path: &Path, bytes: &[u8]) -> serde_json::Value {
    let mut file = std::fs::OpenOptions::new()
        .write(/*write*/ true)
        .create_new(/*create_new*/ true)
        .mode(/*mode*/ 0o600)
        .open(path)
        .unwrap();
    file.write_all(bytes).unwrap();
    file.sync_all().unwrap();
    serde_json::json!({
        "path": path,
        "sha256": Digest32::of_bytes(bytes).to_string()
    })
}

fn host_fixture() -> (tempfile::TempDir, serde_json::Value) {
    let directory = tempfile::tempdir().unwrap();
    let root = directory.path().canonicalize().unwrap();
    let runtime_snapshot = protected(
        &root.join("runtime.json"),
        b"explicit decoding-only runtime fixture",
    );
    let target_contract = protected(&root.join("target.json"), b"decoding-only contract");
    let wrapped_adapter = protected(&root.join("wrapped.json"), b"decoding-only adapter");
    let digest = Digest32::of_bytes(b"declared decoding-only identity").to_string();
    let owner = serde_json::json!({
        "schema": "hepta-smollm-cognitive-host-v2",
        "descriptor": {
            "path": root.join("descriptor"),
            "sha256": digest,
        },
        "worker": {
            "python": root.join("python"),
            "script": root.join("worker.py"),
            "materials": root.join("materials"),
            "run_directory": root.join("run"),
            "source_pins": {},
            "runtime_snapshot": runtime_snapshot,
            "target_contract": target_contract,
            "wrapped_adapter": wrapped_adapter,
            "contract_digest": digest,
            "adapter_digest": digest,
            "backbone_digest": digest,
            "tokenizer_digest": digest,
            "action_completions": {},
        },
        "worker_id": "runtime-host-test",
        "resource_grant": {
            "grant_id": "decoding-only-not-authorized",
            "authority_epoch": 1,
            "generation": 1,
            "expires_at_ms": 1,
            "revoked": false,
            "maximum_models": 1,
            "maximum_active_requests": 1,
            "maximum_memory_bytes": 8_u64 * 1024 * 1024 * 1024,
            "semantic_digest": digest,
        },
        "inference_journal": root.join("journal"),
        "inference_journal_capacity": 1,
        "final_use_authorizer_config": root.join("final-use"),
    });
    (directory, owner)
}

fn cell_fixture() -> (tempfile::TempDir, serde_json::Value) {
    let (directory, owner) = host_fixture();
    let root = directory.path().canonicalize().unwrap();
    let sidecar = protected(&root.join("sidecar.json"), b"decode-only sidecar snapshot");
    let dependency = protected(&root.join("dependency.bin"), b"decode-only TCD1 snapshot");
    let value = serde_json::json!({
        "schema": "hepta-smollm-cognitive-cell-host-v2",
        "owner": owner,
        "sidecar": sidecar,
        "dependency_closure": dependency,
        "dependency_closure_id": Digest32::from_array(/*bytes*/ [3; 32]).to_string(),
        "operation_id": "cell-input-decoding-only"
    });
    (directory, value)
}

#[test]
fn cell_v2_preserves_current_owner_and_all_independently_pinned_snapshots() {
    let (directory, value) = cell_fixture();
    let root = directory.path().canonicalize().unwrap();
    let raw = serde_json::to_vec(&value).unwrap();
    let path = root.join("cell.json");
    protected(&path, &raw);
    let inputs =
        load_smollm_cognitive_cell_host_inputs_v2(&path, Digest32::of_bytes(&raw)).unwrap();
    assert_eq!(
        inputs.owner.runtime_snapshot,
        b"explicit decoding-only runtime fixture"
    );
    assert_eq!(inputs.owner.owner.worker_id, "runtime-host-test");
    assert_eq!(inputs.cell.sidecar, b"decode-only sidecar snapshot");
    assert_eq!(inputs.cell.dependency_wire, b"decode-only TCD1 snapshot");
    assert_eq!(inputs.cell.operation_id, "cell-input-decoding-only");
    assert!(!root.join("journal").exists());
    assert!(!root.join("run").exists());
    assert!(!root.join("final-use").exists());
}

#[test]
fn cell_v2_rejects_legacy_owner_and_missing_changed_or_unknown_inputs() {
    for change in [
        "legacy-owner",
        "missing-runtime",
        "runtime-pin",
        "sidecar-pin",
        "dependency-pin",
        "zero-dependency-id",
        "empty-operation",
        "spaced-operation",
        "oversize-operation",
        "unknown-outer",
        "unknown-owner",
        "unknown-worker",
    ] {
        let (directory, mut value) = cell_fixture();
        match change {
            "legacy-owner" => {
                value["owner"]["schema"] = serde_json::json!("hepta-smollm-cognitive-host-v1")
            }
            "missing-runtime" => {
                value["owner"]["worker"]
                    .as_object_mut()
                    .unwrap()
                    .remove("runtime_snapshot");
            }
            "runtime-pin" => {
                value["owner"]["worker"]["runtime_snapshot"]["sha256"] =
                    serde_json::json!(Digest32::ZERO.to_string())
            }
            "sidecar-pin" => {
                value["sidecar"]["sha256"] =
                    serde_json::json!(Digest32::from_array(/*bytes*/ [9; 32]).to_string())
            }
            "dependency-pin" => {
                value["dependency_closure"]["sha256"] =
                    serde_json::json!(Digest32::from_array(/*bytes*/ [9; 32]).to_string())
            }
            "zero-dependency-id" => {
                value["dependency_closure_id"] = serde_json::json!(Digest32::ZERO.to_string())
            }
            "empty-operation" => value["operation_id"] = serde_json::json!(""),
            "spaced-operation" => value["operation_id"] = serde_json::json!("another operation"),
            "oversize-operation" => {
                value["operation_id"] = serde_json::json!("x".repeat(/*n*/ 129))
            }
            "unknown-outer" => value["accepted"] = serde_json::json!(true),
            "unknown-owner" => value["owner"]["accepted"] = serde_json::json!(true),
            "unknown-worker" => value["owner"]["worker"]["accepted"] = serde_json::json!(true),
            _ => unreachable!(),
        }
        let root = directory.path().canonicalize().unwrap();
        let raw = serde_json::to_vec(&value).unwrap();
        let path = root.join("cell.json");
        protected(&path, &raw);
        assert!(
            load_smollm_cognitive_cell_host_inputs_v2(&path, Digest32::of_bytes(&raw)).is_err(),
            "{change}"
        );
        assert!(!root.join("journal").exists());
        assert!(!root.join("run").exists());
    }
}

#[test]
fn cell_v2_does_not_admit_an_owner_file_or_a_duplicate_outer_schema() {
    let (directory, value) = cell_fixture();
    let owner = serde_json::to_vec(&value["owner"]).unwrap();
    let path = directory.path().canonicalize().unwrap().join("owner.json");
    protected(&path, &owner);
    assert!(load_smollm_cognitive_cell_host_inputs_v2(&path, Digest32::of_bytes(&owner)).is_err());
    let raw = serde_json::to_string(&value).unwrap();
    let duplicate = format!(
        "{{\"schema\":\"hepta-smollm-cognitive-cell-host-v2\",{}",
        &raw[1..]
    );
    let path = directory
        .path()
        .canonicalize()
        .unwrap()
        .join("duplicate.json");
    protected(&path, duplicate.as_bytes());
    assert!(
        load_smollm_cognitive_cell_host_inputs_v2(&path, Digest32::of_bytes(duplicate.as_bytes()))
            .is_err()
    );
}

#[test]
fn explicit_runtime_v2_decoder_keeps_legacy_v1_and_cell_schemas_separate() {
    let (directory, owner) = host_fixture();
    let root = directory.path().canonicalize().unwrap();
    let owner_raw = serde_json::to_vec(&owner).unwrap();
    let owner_path = root.join("standalone-v2.json");
    protected(&owner_path, &owner_raw);
    let inputs =
        load_smollm_cognitive_host_inputs_v2(&owner_path, Digest32::of_bytes(&owner_raw)).unwrap();
    assert_eq!(
        inputs.runtime_snapshot,
        b"explicit decoding-only runtime fixture"
    );
    assert_eq!(inputs.owner.worker_id, "runtime-host-test");
    assert!(
        super::super::load_smollm_cognitive_host_inputs_v1(
            &owner_path,
            Digest32::of_bytes(&owner_raw),
        )
        .is_err()
    );
    assert!(
        load_smollm_cognitive_cell_host_inputs_v2(&owner_path, Digest32::of_bytes(&owner_raw))
            .is_err()
    );

    let mut legacy = owner;
    legacy["schema"] = serde_json::json!("hepta-smollm-cognitive-host-v1");
    legacy["worker"]
        .as_object_mut()
        .unwrap()
        .remove("runtime_snapshot");
    let legacy_raw = serde_json::to_vec(&legacy).unwrap();
    let legacy_path = root.join("standalone-v1.json");
    protected(&legacy_path, &legacy_raw);
    assert!(
        super::super::load_smollm_cognitive_host_inputs_v1(
            &legacy_path,
            Digest32::of_bytes(&legacy_raw),
        )
        .is_ok()
    );
    assert!(
        load_smollm_cognitive_host_inputs_v2(&legacy_path, Digest32::of_bytes(&legacy_raw))
            .is_err()
    );
    assert!(!root.join("journal").exists());
    assert!(!root.join("run").exists());
    assert!(!root.join("final-use").exists());
}
