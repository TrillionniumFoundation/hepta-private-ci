use super::*;
use pretty_assertions::assert_eq;

fn directory() -> Result<std::path::PathBuf> {
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)?
        .as_nanos();
    let path =
        std::env::temp_dir().join(format!("native-dual-study-{}-{nonce}", std::process::id()));
    fs::create_dir(&path)?;
    Ok(path)
}

#[test]
fn example_persists_cold_artifact_and_refuses_reused_holdout() -> Result<()> {
    let root = directory()?;
    let mut left = vec![0_i64; 65];
    left[0] = -Q;
    left[64] = -Q;
    let right: Vec<_> = left.iter().map(|x| -*x).collect();
    let mut input = json!({
        "profile":"native-dual-head-study-v1", "encoder_context":"analytic-owner",
        "source_context":"analytic-source", "input_width":65, "action_width":2,
        "parent_action_weights_q24":vec![0;130], "parent_action_bias_q24":[0,0],
        "ridge":2.0, "maximum_solver_payload_bytes":1048576,
        "maximum_solver_multiply_adds":100000000,
        "train":[{"id":"left","features_q24":left,"action":0},
                 {"id":"right","features_q24":right,"action":1}],
        "validation":[{"id":"heldout","features_q24":vec![Q/4;65],"action":1}]
    });
    let path = root.join("input.json");
    fs::write(&path, serde_json::to_vec(&input)?)?;
    let output = root.join("valid");
    run(&path, &output)?;
    let parent = CellHeadArtifactV1::from_bytes(&fs::read(output.join("PARENT.json"))?)?;
    let candidate = CellHeadArtifactV1::from_bytes(&fs::read(output.join("CANDIDATE.json"))?)?;
    assert_eq!(
        candidate.head().generation(),
        parent.head().generation().next()?
    );
    assert_eq!(&candidate.head().bias_q24()[..2], &[Q / 4, Q / 4]);
    let result: serde_json::Value = serde_json::from_slice(&fs::read(output.join("RESULT.json"))?)?;
    assert_eq!(
        (
            result["fit_count"].as_u64(),
            result["backward_calls"].as_u64()
        ),
        (Some(1), Some(0))
    );
    assert_eq!(result["usefulness_qualified"], json!(false));
    assert!(run(&path, &output).is_err());
    let mut mapping = input.clone();
    mapping["profile"] = json!("native-feature-map-only-v1");
    for split in ["train", "validation"] {
        for row in mapping[split].as_array_mut().expect("array") {
            row.as_object_mut().expect("row").remove("action");
        }
    }
    let mapping_path = root.join("mapping.json");
    fs::write(&mapping_path, serde_json::to_vec(&mapping)?)?;
    let mapped = root.join("mapped");
    run(&mapping_path, &mapped)?;
    let map: serde_json::Value = serde_json::from_slice(&fs::read(mapped.join("MAP.json"))?)?;
    assert_eq!(map["fit_count"], json!(0));
    assert!(!mapped.join("CANDIDATE.json").exists());
    mapping["profile"] = json!("native-dual-head-study-v1");
    fs::write(&mapping_path, serde_json::to_vec(&mapping)?)?;
    let missing = root.join("missing-label");
    assert!(run(&mapping_path, &missing).is_err());
    assert!(!missing.join("CANDIDATE.json").exists());
    input["validation"][0]["features_q24"] = input["train"][0]["features_q24"].clone();
    fs::write(&path, serde_json::to_vec(&input)?)?;
    let refused = root.join("overlap");
    let error = run(&path, &refused).expect_err("renamed training input must be refused");
    assert!(error.to_string().contains("SplitOverlap"));
    assert!(refused.join("CANDIDATE.json").exists());
    assert!(!refused.join("RESULT.json").exists());
    fs::remove_dir_all(root)?;
    Ok(())
}

#[test]
fn example_refuses_oversized_wire_before_creating_output() -> Result<()> {
    let root = directory()?;
    let path = root.join("oversized.json");
    let file = fs::File::create(&path)?;
    file.set_len(32 * 1024 * 1024 + 1)?;
    let output = root.join("output");
    assert!(run(&path, &output).is_err());
    assert!(!output.exists());
    fs::remove_dir_all(root)?;
    Ok(())
}
