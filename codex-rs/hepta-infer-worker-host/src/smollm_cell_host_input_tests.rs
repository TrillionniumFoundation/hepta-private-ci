//! Real protected-input decoding controls, not model or authority fixtures.
use super::runtime_inputs::host_fixture;
use super::runtime_inputs::protected;
use super::*;
use pretty_assertions::assert_eq;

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
        "dependency_closure_id": Digest32::from_array([3; 32]).to_string(),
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
        inputs.owner.worker.runtime_snapshot,
        b"explicit decoding-only runtime fixture"
    );
    assert_eq!(inputs.owner.worker_id, "runtime-host-test");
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
                    serde_json::json!(Digest32::from_array([9; 32]).to_string())
            }
            "dependency-pin" => {
                value["dependency_closure"]["sha256"] =
                    serde_json::json!(Digest32::from_array([9; 32]).to_string())
            }
            "zero-dependency-id" => {
                value["dependency_closure_id"] = serde_json::json!(Digest32::ZERO.to_string())
            }
            "empty-operation" => value["operation_id"] = serde_json::json!(""),
            "spaced-operation" => value["operation_id"] = serde_json::json!("another operation"),
            "oversize-operation" => value["operation_id"] = serde_json::json!("x".repeat(129)),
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
