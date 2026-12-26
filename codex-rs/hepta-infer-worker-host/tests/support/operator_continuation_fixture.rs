//! Continued native CLI fixture helpers. No owner or current capability is reconstructed.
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
    assert_eq!(output.status.success(), expected, "CLI case {name}");
    if expected {
        return Ok(serde_json::from_slice(&output.stdout)?);
    }
    let output_root = request
        .get("current")
        .unwrap_or(request)
        .get("output_root")
        .and_then(Value::as_str);
    if let Some(path) = output_root {
        let path = Path::new(path).join("result.json");
        if path.exists() {
            return Ok(serde_json::from_slice::<Value>(&fs::read(path)?)?["result"].clone());
        }
    }
    Ok(json!({"status":"refused before output creation"}))
}
pub(super) fn publication(
    config: &Value,
    config_bytes: &[u8],
    candidate: &[u8],
    root: &Path,
    name: &str,
    code: Digest32,
) -> Value {
    json!({"schema":"hepta.operator.publish-completed-artifact.v1","original_run_root":config["run_root"],
        "output_root":root.join(name),"expected_original_config_sha256":Digest32::of_bytes(config_bytes).to_string(),
        "expected_candidate_sha256":Digest32::of_bytes(candidate).to_string(),"training_code_sha256":code.to_string(),
        "runtime_tuple_sha256":Digest32::of_bytes(b"actual-mac-native-same-family-continuation-v1").to_string(),
        "device_profile_sha256":Digest32::of_bytes(b"same-user-aarch64-host-declared-no-attestation").to_string()})
}
pub(super) fn selection(base: &Value, published: &Value) -> Value {
    json!({"original_run_root":base["original_run_root"],"expected_original_config_sha256":base["expected_original_config_sha256"],
        "expected_parent_sha256":base["expected_candidate_sha256"],"expected_publication_record_sha256":published["publication_record_sha256"],
        "required_current_head":published["required_current_head"],"selected_artifact_id":published["selected_artifact_id"],
        "selected_cell_id":published["selected_cell_id"],"selected_generation":published["selected_generation"]})
}
pub(super) fn cold(
    base: &Value,
    published: &Value,
    original_parent: &Value,
    root: &Path,
    name: &str,
) -> Value {
    let schema = "hepta.operator.read-continued-parent.v1";
    let mut parent = original_parent.clone();
    parent["required_current_head"] = published["required_current_head"].clone();
    json!({"schema":schema,"parent":parent,"current":{
        "schema":schema,"original_run_root":base["original_run_root"],"output_root":root.join(format!("continued-{name}")),
        "expected_original_config_sha256":base["expected_original_config_sha256"],"expected_candidate_sha256":base["expected_candidate_sha256"],
        "expected_publication_record_sha256":published["publication_record_sha256"],"required_current_head":published["required_current_head"],
        "selected_artifact_id":published["selected_artifact_id"],"selected_cell_id":published["selected_cell_id"],
        "selected_generation":published["selected_generation"],
        "successor_work_sha256":Digest32::of_bytes(b"frozen-independent-cold-gen3-work-v1").to_string()}})
}
pub(super) async fn read(
    executable: &Path,
    root: &Path,
    base: &Value,
    published: &Value,
    parent: &Value,
    name: &str,
    expected: bool,
) -> OperatorResult<Value> {
    call(
        executable,
        root,
        "--read-continued-parent",
        name,
        &cold(base, published, parent, root, name),
        expected,
    )
    .await
}
pub(super) async fn revoke(
    config: &Value,
    bytes: &[u8],
    candidate: Digest32,
) -> OperatorResult<()> {
    let decoded: OperatorConfigV1 = serde_json::from_value(config.clone())?;
    let data = PrivateOperatorDirectoryV1::open_existing(&decoded.run_root)?;
    let custody = PrivateOperatorDirectoryV1::open_existing(&decoded.custody_root)?;
    let original =
        OriginalOperatorTrainingV1::open(&decoded, bytes, &data, &custody, candidate).await?;
    let uses = original
        .owners
        .memory
        .read_current_replay_uses(
            &original.owners.consumer,
            &original.target,
            &original.policy_ids,
        )
        .await?;
    original
        .owners
        .memory
        .revoke_shared_experience(&original.owners.access, &uses[0])
        .await?;
    original.owners.close().await;
    Ok(())
}
