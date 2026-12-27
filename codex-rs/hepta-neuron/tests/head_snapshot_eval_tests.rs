#[path = "../examples/support/head_snapshot.rs"]
mod snapshot;

use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const Q24: i64 = 1 << 24;

fn request() -> Result<Value> {
    let mut value = json!({
        "profile": "hepta.cell-head.snapshot-evaluation.request.v1",
        "feature_schema_digest": Digest32::of_bytes(b"features:x:y").to_string(),
        "normalization_digest": Digest32::of_bytes(b"identity").to_string(),
        "target_units_digest": Digest32::of_bytes(b"utility:q24").to_string(),
        "head": {
            "cell_id": "cell:snapshot", "generation": 1,
            "encoder_digest": Digest32::of_bytes(b"frozen-feature-driver").to_string(),
            "head_digest": "", "input_width": 2, "action_width": 2,
            "action_ids": ["action:z", "action:a"],
            "weights_q24": [-Q24/2, Q24/4, Q24/2, -(Q24/3), Q24/8, -Q24/16, 0, 0],
            "bias_q24": [1, -1, Q24/3, Q24/4], "abstain_threshold_q24": Q24/8,
        },
        "queries": [
            {"task_id":"task:z", "features_q24":[1,0], "feature_digest": canonical_shared_encoder_feature_digest_v1(&[1,0]).to_string()},
            {"task_id":"task:a", "features_q24":[-Q24,Q24/2], "feature_digest": canonical_shared_encoder_feature_digest_v1(&[-Q24,Q24/2]).to_string()},
        ],
    });
    bind_head(&mut value)?;
    Ok(value)
}

fn bind_head(value: &mut Value) -> Result<()> {
    let head = &value["head"];
    let digest = canonical_cell_head_digest_v1(
        &StableId::new(head["cell_id"].as_str().ok_or("cell_id")?)?,
        Generation::new(head["generation"].as_u64().ok_or("generation")?)?,
        head["encoder_digest"]
            .as_str()
            .ok_or("encoder_digest")?
            .parse()?,
        usize::try_from(head["input_width"].as_u64().ok_or("input_width")?)?,
        usize::try_from(head["action_width"].as_u64().ok_or("action_width")?)?,
        &serde_json::from_value::<Vec<i64>>(head["weights_q24"].clone())?,
        &serde_json::from_value::<Vec<i64>>(head["bias_q24"].clone())?,
        head["abstain_threshold_q24"].as_i64().ok_or("threshold")?,
    );
    value["head"]["head_digest"] = json!(digest.to_string());
    Ok(())
}

fn run(value: &Value) -> Result<Value> {
    snapshot::run(serde_json::to_vec(value)?.as_slice())
}

#[test]
fn immutable_snapshot_executes_all_channels_and_preserves_identity_order() -> Result<()> {
    let request = request()?;
    let bytes = serde_json::to_vec(&request)?;
    let mut output = snapshot::run(bytes.as_slice())?;
    assert!(output["evaluation_elapsed_nanos"].as_u64().is_some());
    output
        .as_object_mut()
        .ok_or("output")?
        .remove("evaluation_elapsed_nanos");
    // Independently framed SHA256 values and integer arithmetic, including the
    // bias-before-truncation case where each first action result is zero.
    assert_eq!(
        output,
        json!({
            "profile": "hepta.cell-head.snapshot-evaluation.v1",
            "request_digest": Digest32::of_bytes(&bytes).to_string(),
            "cell_id": "cell:snapshot", "generation": 1,
            "encoder_digest": request["head"]["encoder_digest"],
            "head_digest": "c3366a966945015e45879316954a816663f145c2dfa8ce75a7a68d10ee47042e",
            "input_width": 2, "action_width": 2, "action_ids": ["action:z", "action:a"],
            "feature_schema_digest": request["feature_schema_digest"],
            "normalization_digest": request["normalization_digest"],
            "target_units_digest": request["target_units_digest"],
            "feature_driver": "supplied_q24_features", "encoder_invocations": 2, "head_evaluations": 2,
            "queries": [
                {"task_id":"task:z", "input_digest":"7a36c9977a1e39f7dfc1bb7fc22fbd9d4131e4e26cbc7007d62ea8224608bb20", "feature_digest":"deb7d1ddf1ab4753a7a6dae194d2f7f1259eaf4d0e9e4cab02b9fb967afe17bc", "action_digest":"09d96c7ac5fc6726651144a6144980a67c767a9689c7b5677abc336095529575", "action_logits_q24":[0,0], "value_q24":5592405, "uncertainty_q24":4194304, "abstain":true},
                {"task_id":"task:a", "input_digest":"05500e9a050e2f226c92ce9779964ca02a777a62c57ce172424de635128b437f", "feature_digest":"2df25ec046d76cc740f4d21fc6b50ff10e6d7408ed065c504bf98ae7c8d358e0", "action_digest":"e9226afde39f4acf305f70f486915841caafd3b98933f30b0dc687b129d435bd", "action_logits_q24":[10485761,-11184811], "value_q24":2970965, "uncertainty_q24":4194304, "abstain":true},
            ],
        })
    );
    Ok(())
}

#[test]
fn changed_head_features_and_semantics_fail_closed() -> Result<()> {
    let original = request()?;
    for (pointer, value) in [
        ("/head/bias_q24/0", json!(2)),
        ("/head/generation", json!(0)),
        ("/head/action_ids/1", json!("action:z")),
        ("/head/action_width", json!(1)),
        ("/queries/1/task_id", json!("task:z")),
        ("/queries/0/task_id", json!("")),
        ("/queries/0/features_q24", json!([1])),
        ("/queries/0/features_q24/0", json!(8 * Q24 + 1)),
        (
            "/queries/0/feature_digest",
            json!(Digest32::of_bytes(b"substitute").to_string()),
        ),
        ("/feature_schema_digest", json!(Digest32::ZERO.to_string())),
        ("/normalization_digest", json!("invalid")),
        ("/target_units_digest", json!(Digest32::ZERO.to_string())),
        ("/profile", json!("unknown-profile")),
    ] {
        let mut changed = original.clone();
        *changed.pointer_mut(pointer).ok_or("fixture pointer")? = value;
        assert!(run(&changed).is_err(), "accepted changed {pointer}");
    }
    Ok(())
}

#[test]
fn invalid_native_outputs_are_rejected_without_partial_success() -> Result<()> {
    for (bias_index, bias) in [(3, -1), (0, 8 * Q24)] {
        let mut changed = request()?;
        changed["head"]["bias_q24"][bias_index] = json!(bias);
        bind_head(&mut changed)?;
        assert!(run(&changed).is_err());
    }
    Ok(())
}

#[test]
fn strict_json_byte_limit_and_query_limit_are_enforced() -> Result<()> {
    let original = request()?;
    for pointer in ["", "/head", "/queries/0"] {
        let mut changed = original.clone();
        changed.pointer_mut(pointer).ok_or("fixture pointer")?["unexpected"] = json!(true);
        assert!(run(&changed).is_err());
    }
    for queries in [vec![], vec![original["queries"][0].clone(); 4097]] {
        let mut changed = original.clone();
        changed["queries"] = json!(queries);
        assert!(run(&changed).is_err());
    }
    assert!(snapshot::run(std::io::repeat(b' ')).is_err());
    Ok(())
}

struct TemporaryDirectory(PathBuf);

impl TemporaryDirectory {
    fn new() -> Result<Self> {
        static NEXT: AtomicU64 = AtomicU64::new(0);
        let name = format!(
            "hepta-head-snapshot-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        );
        let path = std::env::temp_dir().join(name);
        std::fs::create_dir(&path)?;
        Ok(Self(path))
    }
}

impl Drop for TemporaryDirectory {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

#[test]
fn regular_request_file_preserves_original_bytes_and_rejects_directories() -> Result<()> {
    let directory = TemporaryDirectory::new()?;
    let path = directory.0.join("request.json");
    let mut bytes = serde_json::to_vec_pretty(&request()?)?;
    bytes.push(b'\n');
    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)?;
    file.write_all(&bytes)?;
    drop(file);
    let output = snapshot::run_file(&path)?;
    assert_eq!(
        output["request_digest"],
        json!(Digest32::of_bytes(&bytes).to_string())
    );
    assert!(snapshot::run_file(&directory.0).is_err());
    #[cfg(unix)]
    {
        let link = directory.0.join("link.json");
        std::os::unix::fs::symlink(&path, &link)?;
        assert!(snapshot::run_file(&link).is_err());
    }
    Ok(())
}
