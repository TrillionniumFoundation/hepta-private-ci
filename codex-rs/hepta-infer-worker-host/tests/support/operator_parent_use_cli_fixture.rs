//! Original native CLI commands and retained result receipts.
use super::*;
use pretty_assertions::assert_eq;

pub(super) async fn call(
    executable: &Path,
    root: &Path,
    flag: &str,
    name: &str,
    request: &Value,
    expected: bool,
) -> OperatorResult<Value> {
    let path = root.join(format!("request-{name}.json"));
    fixture::persist(&path, &serde_json::to_vec(request)?)?;
    let output = invoke(executable, flag, &path).await?;
    fixture::persist(&root.join(format!("{name}.stdout")), &output.stdout)?;
    fixture::persist(&root.join(format!("{name}.stderr")), &output.stderr)?;
    assert_eq!(output.status.success(), expected, "actual CLI case {name}");
    if expected {
        return Ok(serde_json::from_slice(&output.stdout)?);
    }
    if let Some(dir) = request
        .get("parent")
        .unwrap_or(request)
        .get("output_root")
        .and_then(Value::as_str)
    {
        let path = Path::new(dir).join("result.json");
        if path.exists() {
            return Ok(serde_json::from_slice::<Value>(&fs::read(path)?)?["result"].clone());
        }
    }
    Ok(json!({"status":"refused before output creation"}))
}
pub(super) fn publication(
    config: &Value,
    bytes: &[u8],
    candidate: &[u8],
    root: &Path,
    executable: &Path,
) -> OperatorResult<Value> {
    Ok(json!({
        "schema":"hepta.operator.publish-completed-artifact.v1","original_run_root":config["run_root"],
        "output_root":root.join("publication"),"expected_original_config_sha256":Digest32::of_bytes(bytes).to_string(),
        "expected_candidate_sha256":Digest32::of_bytes(candidate).to_string(),
        "training_code_sha256":Digest32::of_bytes(&fs::read(executable)?).to_string(),
        "runtime_tuple_sha256":Digest32::of_bytes(b"same-user-actual-native-parentuse-cold-v1").to_string(),
        "device_profile_sha256":Digest32::of_bytes(b"host-declared-aarch64-not-attestation").to_string()
    }))
}
pub(super) fn parent(base: &Value, published: &Value, root: &Path, name: &str) -> Value {
    json!({
        "schema":"hepta.operator.read-current-parent.v1","original_run_root":base["original_run_root"],
        "output_root":root.join(format!("out-{name}")),
        "expected_original_config_sha256":base["expected_original_config_sha256"],
        "expected_candidate_sha256":base["expected_candidate_sha256"],
        "expected_publication_record_sha256":published["publication_record_sha256"],
        "required_current_head":published["required_current_head"],
        "selected_artifact_id":published["selected_artifact_id"],"selected_cell_id":published["selected_cell_id"],
        "selected_generation":published["selected_generation"],
        "successor_work_sha256":Digest32::of_bytes(b"fixed-parentuse-cold-next-work-no-fit-v1").to_string()
    })
}
pub(super) fn read_request(base: &Value, root: &Path, name: &str) -> Value {
    let mut value = base.clone();
    value["parent"]["output_root"] = json!(root.join(format!("out-{name}")));
    value
}
pub(super) async fn read(
    executable: &Path,
    root: &Path,
    base: &Value,
    name: &str,
    expected: bool,
) -> OperatorResult<Value> {
    call(
        executable,
        root,
        "--read-derived-parent",
        name,
        &read_request(base, root, name),
        expected,
    )
    .await
}
