#![cfg(unix)]

//! Explicit real-backend transport experiment, never a default simulated pass.
//! The operator supplies exact frozen source/checkpoint/assets and a new output
//! directory. No task outcome or qualification threshold is inspected here.

use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::path::PathBuf;
use std::str::FromStr;
use std::time::Duration;

use codex_hepta_agentd::SoftwareInferenceRequestV1;
use codex_hepta_agentd::SoftwarePredictionProcessConfigV1;
use codex_hepta_agentd::SoftwarePredictionProcessV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct OriginalHostInputs {
    python: PathBuf,
    project_root: PathBuf,
    assets: PathBuf,
    assets_sha256: String,
    checkpoint: PathBuf,
    checkpoint_sha256: String,
    source_manifest: PathBuf,
    source_manifest_sha256: String,
    workload: PathBuf,
    workload_sha256: String,
    output: PathBuf,
}

fn pinned(path: &PathBuf, digest: &str) -> Result<Vec<u8>> {
    let bytes = std::fs::read(path)?;
    if bytes.len() > 1024 * 1024 || Digest32::of_bytes(&bytes) != Digest32::from_str(digest)? {
        return Err("actual host experiment original changed".into());
    }
    Ok(bytes)
}

#[test]
#[ignore = "requires exact original model weights and actual CPU forwards"]
fn actual_software_predictor_retains_signed_tensor_cost_and_cold_receipt() -> Result<()> {
    let config: OriginalHostInputs = serde_json::from_slice(&std::fs::read(std::env::var(
        "HEPTA_SOFTWARE_LIVE_CONFIG",
    )?)?)?;
    let source_manifest: BTreeMap<PathBuf, String> = serde_json::from_slice(&pinned(
        &config.source_manifest,
        &config.source_manifest_sha256,
    )?)?;
    let source_pins = source_manifest
        .into_iter()
        .map(|(path, value)| Ok((path, Digest32::from_str(&value)?)))
        .collect::<Result<BTreeMap<_, _>>>()?;
    let workload: serde_json::Value =
        serde_json::from_slice(&pinned(&config.workload, &config.workload_sha256)?)?;
    let mut request: SoftwareInferenceRequestV1 =
        serde_json::from_value(workload["episodes"][0]["public_request"].clone())?;
    request.request_id = "native-live-transport-original-0".into();
    let model = SoftwarePredictionProcessV1::new(SoftwarePredictionProcessConfigV1 {
        python: config.python,
        project_root: config.project_root,
        assets: config.assets,
        assets_digest: Digest32::from_str(&config.assets_sha256)?,
        checkpoint: config.checkpoint,
        checkpoint_digest: Digest32::from_str(&config.checkpoint_sha256)?,
        source_pins,
        maximum_elapsed: Duration::from_secs(600),
    })?;
    std::fs::create_dir(&config.output)?;
    let attempt = config.output.join("original-live-attempt");
    let prediction = model.predict_in_new_directory(request.clone(), &attempt)?;
    assert_eq!(prediction.cost().forward_passes, 2);
    assert_eq!(prediction.cost().assessments, 2);
    assert!(prediction.cost().input_tokens > 0);
    for activation in prediction.activations() {
        assert_eq!(activation.values().len(), 1024);
        assert!(activation.values().iter().all(|value| value.is_finite()));
        assert!(activation.values().iter().any(|value| *value < 0.0));
        let exact: Vec<u8> = activation
            .values()
            .iter()
            .flat_map(|value| value.to_le_bytes())
            .collect();
        assert_eq!(Digest32::of_bytes(&exact), activation.tensor_digest());
    }
    let original_terminal = std::fs::read(attempt.join("terminal.json"))?;
    let recovered = model.recover_completed(request.clone(), &attempt)?;
    assert_eq!(prediction.source_bytes(), recovered.source_bytes());
    assert_eq!(prediction.source_digest(), recovered.source_digest());
    assert_eq!(
        original_terminal,
        std::fs::read(attempt.join("terminal.json"))?
    );
    assert!(
        model
            .predict_in_new_directory(request.clone(), &attempt)
            .is_err()
    );
    request.request_id.push_str("-substituted");
    assert!(model.recover_completed(request, &attempt).is_err());
    let report = serde_json::json!({
        "schema":"hepta.native-software-transport-experiment.v1",
        "claim":"actual CPU model transport and exact cold receipt; no model quality or native action claim",
        "source_sha256":prediction.source_digest().to_string(),
        "checkpoint_sha256":prediction.checkpoint_digest().to_string(),
        "implementation_sha256":prediction.implementation_digest().to_string(),
        "encoder_identity":prediction.encoder(),
        "actual_cost":{"assessments":prediction.cost().assessments,
            "forward_passes":prediction.cost().forward_passes,"input_tokens":prediction.cost().input_tokens},
        "total_process_elapsed_ns":prediction.process_elapsed_nanos(),
        "service_seconds":prediction.measured_service_seconds(),
        "candidates":prediction.activations().iter().map(|activation|serde_json::json!({
            "id":activation.candidate_id(),"dimension":activation.values().len(),
            "tensor_f32le_sha256":activation.tensor_digest().to_string(),
            "feature_operation_id":activation.feature_operation_id(),
            "prediction_operation_id":activation.prediction_operation_id(),
            "estimated_success":activation.estimated_success()
        })).collect::<Vec<_>>(),
        "cold_recovery_exact":true,"repeated_attempt_refused":true,"request_substitution_refused":true,
        "actor_programs_executed":0,"new_independent_qualification_cases":0
    });
    std::fs::write(
        config.output.join("NATIVE_TRANSPORT_RESULT.json"),
        serde_json::to_vec_pretty(&report)?,
    )?;
    println!("{}", serde_json::to_string(&report)?);
    Ok(())
}
