use super::*;
use pretty_assertions::assert_eq;

pub(super) fn protected(path: &Path, bytes: &[u8]) -> serde_json::Value {
    std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)
        .unwrap()
        .write_all(bytes)
        .unwrap();
    serde_json::json!({"path":path,"sha256":Digest32::of_bytes(bytes).to_string()})
}

pub(super) fn host_fixture() -> (tempfile::TempDir, serde_json::Value) {
    let directory = tempfile::tempdir().unwrap();
    let root = directory.path().canonicalize().unwrap();
    let target = protected(&root.join("target.json"), b"synthetic contract; no model");
    let wrapped = protected(&root.join("wrapped.json"), b"synthetic adapter metadata");
    let snapshot = protected(
        &root.join("runtime-snapshot.json"),
        b"explicit decoding-only runtime fixture",
    );
    let pin = Digest32::from_array([1; 32]).to_string();
    let owner = serde_json::json!({
        "schema":"hepta-smollm-cognitive-host-v2",
        "descriptor":{"path":root.join("descriptor"),"sha256":pin},
        "worker":{"python":root.join("python"),"script":root.join("worker.py"),
            "materials":root.join("materials"),"run_directory":root.join("run"),
            "source_pins":{},"runtime_snapshot":snapshot,"target_contract":target,"wrapped_adapter":wrapped,
            "contract_digest":pin,"adapter_digest":pin,"backbone_digest":pin,
            "tokenizer_digest":pin,"action_completions":{"native-answer-no":"no","native-answer-yes":"yes"}},
        "worker_id":"runtime-host-test","resource_grant":{"grant_id":"decode-only",
            "authority_epoch":1,"generation":1,"expires_at_ms":1000,"revoked":false,
            "maximum_models":1,"maximum_active_requests":1,"maximum_memory_bytes":1024,
            "semantic_digest":"not-an-authorized-grant"},
        "inference_journal":root.join("journal"),"inference_journal_capacity":1,
        "final_use_authorizer_config":root.join("final-use")});
    (directory, owner)
}

#[test]
fn runtime_v2_decoder_preserves_pinned_bytes_without_opening_inference_owners() {
    let (directory, value) = host_fixture();
    let path = directory.path().canonicalize().unwrap().join("owner.json");
    let raw = serde_json::to_vec(&value).unwrap();
    protected(&path, &raw);
    let inputs = load_smollm_cognitive_host_inputs_v2(&path, Digest32::of_bytes(&raw)).unwrap();
    assert_eq!(
        inputs.worker.runtime_snapshot,
        b"explicit decoding-only runtime fixture"
    );
    assert_eq!(inputs.worker_id, "runtime-host-test");
    assert!(!directory.path().join("journal").exists());
    assert!(!directory.path().join("run").exists());
}

#[test]
fn runtime_v2_decoder_refuses_legacy_missing_and_changed_snapshot_inputs() {
    for change in ["legacy-schema", "missing-snapshot", "wrong-snapshot-pin"] {
        let (directory, mut value) = host_fixture();
        match change {
            "legacy-schema" => {
                value["schema"] = serde_json::json!("hepta-smollm-cognitive-host-v1")
            }
            "missing-snapshot" => {
                value["worker"]
                    .as_object_mut()
                    .unwrap()
                    .remove("runtime_snapshot");
            }
            "wrong-snapshot-pin" => {
                value["worker"]["runtime_snapshot"]["sha256"] =
                    serde_json::json!(Digest32::from_array([9; 32]).to_string())
            }
            _ => unreachable!(),
        }
        let raw = serde_json::to_vec(&value).unwrap();
        let path = directory.path().canonicalize().unwrap().join("owner.json");
        protected(&path, &raw);
        assert!(
            load_smollm_cognitive_host_inputs_v2(&path, Digest32::of_bytes(&raw)).is_err(),
            "{change}"
        );
        assert!(!directory.path().join("journal").exists());
        assert!(!directory.path().join("run").exists());
    }
}
