#![cfg(unix)]
//! Reuse one already retained synthetic candidate; never start a provider.

use std::fs;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::process::Output;
use std::time::Duration;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use tokio::process::Command;
use tokio::time::timeout;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
const FILES: [(&str, &[u8]); 4] = [
    (
        "candidate-artifact.json",
        include_bytes!("fixtures/operator_candidate_prediction/candidate-artifact.json"),
    ),
    (
        "parent-artifact.json",
        include_bytes!("fixtures/operator_candidate_prediction/parent-artifact.json"),
    ),
    (
        "original-config.json",
        include_bytes!("fixtures/operator_candidate_prediction/original-config.json"),
    ),
    (
        "result.json",
        include_bytes!("fixtures/operator_candidate_prediction/result.json"),
    ),
];
const CANDIDATE: &str = "10b17ffaa25088dbb610bd91d4e942af6755470c6fa2b743e5e1e16e06b91f50";

fn private_dir(path: &Path) -> TestResult<()> {
    fs::create_dir(path)?;
    fs::set_permissions(path, fs::Permissions::from_mode(0o700))?;
    Ok(())
}

fn write_new(path: &Path, bytes: &[u8]) -> TestResult<()> {
    use std::io::Write;
    let mut file = fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}

fn install(path: &Path, changed_config: Option<&[u8]>) -> TestResult<()> {
    private_dir(path)?;
    for (name, original) in FILES {
        let bytes = if name == "original-config.json" {
            changed_config.unwrap_or(original)
        } else {
            original
        };
        write_new(&path.join(name), bytes)?;
    }
    Ok(())
}

async fn invoke(root: &Path, name: &str, request: &Value) -> TestResult<Output> {
    let path = root.join(format!("{name}.json"));
    write_new(&path, &serde_json::to_vec(request)?)?;
    let executable = codex_utils_cargo_bin::cargo_bin("hepta-operator-self-imitation")?;
    let output = timeout(
        Duration::from_secs(30),
        Command::new(executable)
            .arg("--predict-candidate")
            .arg(&path)
            .kill_on_drop(true)
            .output(),
    )
    .await??;
    write_new(&root.join(format!("{name}.stdout")), &output.stdout)?;
    write_new(&root.join(format!("{name}.stderr")), &output.stderr)?;
    Ok(output)
}

#[tokio::test]
async fn retained_candidate_predicts_exact_numbers_without_provider_or_adoption() -> TestResult<()>
{
    let temporary = tempfile::tempdir()?;
    fs::set_permissions(temporary.path(), fs::Permissions::from_mode(0o700))?;
    let parent = temporary.path().canonicalize()?;
    let root = if let Some(path) = std::env::var_os("HEPTA_OPERATOR_PREDICTION_TEST_ARTIFACT_ROOT")
    {
        let root = std::path::PathBuf::from(path);
        if !root.is_absolute() {
            return Err("artifact root must be absolute".into());
        }
        private_dir(&root)?;
        root
    } else {
        let root = parent.join("qualification");
        private_dir(&root)?;
        root
    };
    let original = root.join("original");
    install(&original, /*changed_config*/ None)?;
    let config: Value = serde_json::from_slice(FILES[2].1)?;
    let requests: Vec<_> = config["tasks"]
        .as_array()
        .ok_or("task array")?
        .iter()
        .map(|task| {
            task["request_canonical_json"]
                .as_str()
                .map(str::to_owned)
                .ok_or("canonical request")
        })
        .collect::<Result<_, _>>()?;
    let request = json!({
        "schema":"hepta.operator.candidate-prediction.v1", "original_run_root":original,
        "output_root":root.join("success"), "expected_candidate_sha256":CANDIDATE,
        "expected_original_config_sha256":Digest32::of_bytes(FILES[2].1).to_string(),
        "requests_canonical_json":requests
    });
    let success = invoke(&root, "success-request", &request).await?;
    assert!(
        success.status.success(),
        "{}",
        String::from_utf8_lossy(&success.stderr)
    );
    let summary: Value = serde_json::from_slice(&success.stdout)?;
    assert_eq!(summary["status"], "completed");
    assert_eq!(summary["predictions"], 6);
    assert_eq!(summary["provider_calls"], 0);
    assert_eq!(summary["training_calls"], 0);
    assert_eq!(summary["candidate_adopted"], false);
    assert_eq!(summary["authority"], "DENY_ALL");
    let actual: Vec<Value> =
        serde_json::from_slice(&fs::read(root.join("success/predictions.json"))?)?;
    let expected: Vec<Value> = serde_json::from_slice(include_bytes!(
        "fixtures/operator_candidate_prediction/expected-predictions.json"
    ))?;
    assert_eq!(actual.len(), expected.len());
    for (actual, expected) in actual.iter().zip(expected) {
        assert_eq!(actual["request_id"], expected["request_id"]);
        assert_eq!(actual["features"]["values_q24"], expected["input_q24"]);
        assert_eq!(
            actual["prediction"]["action_logits_q24"],
            expected["logits_q24"]
        );
        for field in ["value_q24", "uncertainty_q24", "abstain"] {
            assert_eq!(actual["prediction"][field], expected[field]);
        }
        assert_eq!(
            actual["prediction"]["unique_argmax_if_not_abstaining"],
            expected["selected"]
        );
        assert_eq!(actual["prediction"]["effect_dispatched"], false);
        assert_eq!(actual["encoder_owner_attempts"], 1);
        assert_eq!(actual["head_attempts"], 1);
        assert_eq!(actual["authority_is_deny_all"], true);
    }
    let binding: Value = serde_json::from_slice(&fs::read(root.join("success/binding.json"))?)?;
    assert_eq!(binding["head_generation"], 2);
    assert_eq!(binding["feature_generation"], 2);
    assert_eq!(binding["ordered_candidates"], json!(["route:a", "route:b"]));
    let retained = fs::read(root.join("success/result.json"))?;
    assert!(
        !invoke(&root, "same-output-request", &request)
            .await?
            .status
            .success()
    );
    assert_eq!(fs::read(root.join("success/result.json"))?, retained);

    let custody = root.join("authority-custody");
    private_dir(&custody)?;
    let mut custody_config = config.clone();
    custody_config["custody_root"] = json!(custody);
    let custody_config_bytes = serde_json::to_vec(&custody_config)?;
    let custody_source = root.join("custody-source");
    install(&custody_source, Some(&custody_config_bytes))?;
    let mut overlap = request.clone();
    overlap["original_run_root"] = json!(custody_source);
    overlap["output_root"] = json!(custody.join("must-not-create"));
    overlap["expected_original_config_sha256"] =
        json!(Digest32::of_bytes(&custody_config_bytes).to_string());
    assert!(
        !invoke(&root, "custody-overlap-request", &overlap)
            .await?
            .status
            .success()
    );
    assert!(!custody.join("must-not-create").exists());
    assert_eq!(fs::read_dir(&custody)?.count(), 0);

    let mut wrong = request.clone();
    wrong["output_root"] = json!(root.join("wrong-pin"));
    wrong["expected_candidate_sha256"] = json!(Digest32::of_bytes(b"other candidate").to_string());
    assert!(
        !invoke(&root, "wrong-pin-request", &wrong)
            .await?
            .status
            .success()
    );

    let mut changed = config.clone();
    changed["ordered_candidates"][0]["meaning"] = json!("a different action meaning");
    let changed_bytes = serde_json::to_vec(&changed)?;
    let changed_root = root.join("changed-interpretation");
    install(&changed_root, Some(&changed_bytes))?;
    let mut meaning = request.clone();
    meaning["output_root"] = json!(root.join("wrong-meaning"));
    meaning["original_run_root"] = json!(changed_root);
    meaning["expected_original_config_sha256"] =
        json!(Digest32::of_bytes(&changed_bytes).to_string());
    assert!(
        !invoke(&root, "wrong-meaning-request", &meaning)
            .await?
            .status
            .success()
    );

    let mut alias: Value = serde_json::from_str(&requests[0])?;
    alias[1] = json!("operator-fixture-distinct-id-same-q24");
    let mut duplicate = request.clone();
    duplicate["output_root"] = json!(root.join("duplicate-input"));
    duplicate["requests_canonical_json"] = json!([requests[0], serde_json::to_string(&alias)?]);
    assert!(
        !invoke(&root, "duplicate-input-request", &duplicate)
            .await?
            .status
            .success()
    );
    for name in ["wrong-pin", "wrong-meaning", "duplicate-input"] {
        let report: Value =
            serde_json::from_slice(&fs::read(root.join(name).join("result.json"))?)?;
        assert_eq!(report["result"]["status"], "refused_or_unknown");
        assert_eq!(report["result"]["executed_readout_attempts"], 0);
        assert!(!root.join(name).join("admitted-00.json").exists());
    }
    for (name, bytes) in FILES {
        assert_eq!(fs::read(original.join(name))?, bytes);
    }
    Ok(())
}
