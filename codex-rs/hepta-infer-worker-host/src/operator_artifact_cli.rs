//! Explicit publication and cold parent observation for the original local run.
//! Descriptive requests never replace original owners, grants, ACKs or floors.
use super::operator_action_sample::OperatorResult;
use super::operator_original_training::OriginalOperatorTrainingV1;
use super::operator_private_storage::PrivateOperatorDirectoryV1;
use super::operator_private_storage::read_private_config;
use super::operator_runtime_config::OperatorConfigV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use serde_json::Value;
use serde_json::json;
use std::path::Path;
use std::path::PathBuf;
use std::time::Instant;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ArtifactCommandV1 {
    pub schema: String,
    pub original_run_root: PathBuf,
    pub output_root: PathBuf,
    pub expected_original_config_sha256: String,
    pub expected_candidate_sha256: String,
    pub training_code_sha256: Option<String>,
    pub runtime_tuple_sha256: Option<String>,
    pub device_profile_sha256: Option<String>,
    pub expected_publication_record_sha256: Option<String>,
    pub required_current_head: Option<String>,
    pub selected_artifact_id: Option<String>,
    pub selected_cell_id: Option<String>,
    pub selected_generation: Option<u64>,
    pub successor_work_sha256: Option<String>,
}
pub(crate) struct ArtifactCommandContextV1 {
    pub config: OperatorConfigV1,
    pub original: Vec<u8>,
    pub data: PrivateOperatorDirectoryV1,
    pub custody: PrivateOperatorDirectoryV1,
    pub output: PrivateOperatorDirectoryV1,
    pub config_digest: Digest32,
    pub candidate_digest: Digest32,
}
pub(crate) fn pin(value: Option<&str>) -> OperatorResult<Digest32> {
    let value: Digest32 = value
        .ok_or("missing explicit Artifact command pin")?
        .parse()?;
    if value.is_zero() {
        return Err("Artifact command pin is empty".into());
    }
    Ok(value)
}
pub(crate) fn write_value(
    directory: &PrivateOperatorDirectoryV1,
    name: &str,
    value: &Value,
) -> OperatorResult<()> {
    directory.write_new(name, &serde_json::to_vec(value)?)
}
impl ArtifactCommandContextV1 {
    pub(crate) fn open(request: &ArtifactCommandV1, bytes: &[u8]) -> OperatorResult<Self> {
        if !request.original_run_root.is_absolute() || !request.output_root.is_absolute() {
            return Err("Artifact command roots must be absolute".into());
        }
        let data = PrivateOperatorDirectoryV1::open_existing(&request.original_run_root)?;
        let original = data.read_file("original-config.json", 1_048_576)?;
        let config_digest = pin(Some(&request.expected_original_config_sha256))?;
        let candidate_digest = pin(Some(&request.expected_candidate_sha256))?;
        if Digest32::of_bytes(&original) != config_digest {
            return Err("original configuration pin differs".into());
        }
        let config: OperatorConfigV1 = serde_json::from_slice(&original)?;
        config.native()?;
        if data.path() != config.run_root {
            return Err("original Artifact run was relocated".into());
        }
        let custody = PrivateOperatorDirectoryV1::open_existing(&config.custody_root)?;
        for root in [data.path(), custody.path()] {
            if request.output_root.starts_with(root) || root.starts_with(&request.output_root) {
                return Err("Artifact output overlaps original data or authority custody".into());
            }
        }
        let output = PrivateOperatorDirectoryV1::create(&request.output_root)?;
        output.write_new("original-command.json", bytes)?;
        Ok(Self {
            config,
            original,
            data,
            custody,
            output,
            config_digest,
            candidate_digest,
        })
    }
}
pub(crate) async fn execute(path: &Path, publish: bool) -> OperatorResult<Value> {
    let started = Instant::now();
    let bytes = read_private_config(path)?;
    let request: ArtifactCommandV1 = serde_json::from_slice(&bytes)?;
    let expected = if publish {
        "hepta.operator.publish-completed-artifact.v1"
    } else {
        "hepta.operator.read-current-parent.v1"
    };
    if request.schema != expected {
        return Err("Artifact command schema differs".into());
    }
    if publish {
        if request.expected_publication_record_sha256.is_some()
            || request.required_current_head.is_some()
            || request.selected_artifact_id.is_some()
            || request.selected_cell_id.is_some()
            || request.selected_generation.is_some()
            || request.successor_work_sha256.is_some()
        {
            return Err("fresh publication cannot select an existing parent".into());
        }
        pin(request.training_code_sha256.as_deref())?;
        pin(request.runtime_tuple_sha256.as_deref())?;
        pin(request.device_profile_sha256.as_deref())?;
    } else {
        if request.training_code_sha256.is_some()
            || request.runtime_tuple_sha256.is_some()
            || request.device_profile_sha256.is_some()
        {
            return Err("cold parent read cannot change original publication pins".into());
        }
        pin(request.expected_publication_record_sha256.as_deref())?;
        pin(request.required_current_head.as_deref())?;
        pin(request.successor_work_sha256.as_deref())?;
        if request.selected_artifact_id.is_none()
            || request.selected_cell_id.is_none()
            || request.selected_generation.is_none()
        {
            return Err("cold parent read requires explicit artifact, cell and generation".into());
        }
    }
    let context = ArtifactCommandContextV1::open(&request, &bytes)?;
    let result: OperatorResult<Value> = async {
        let mut training = OriginalOperatorTrainingV1::open(
            &context.config,
            &context.original,
            &context.data,
            &context.custody,
            context.candidate_digest,
        )
        .await?;
        let result = if publish {
            super::operator_artifact_publish::publish(&context, &request, &mut training).await
        } else {
            super::operator_artifact_parent::read(&context, &request, &mut training).await
        };
        training.owners.close().await;
        result
    }
    .await;
    let report = match &result {
        Ok(value) => value.clone(),
        Err(error) => json!({
            "schema":"hepta.operator.artifact-command.result.v1","status":"refused_or_unknown",
            "error":error.to_string(),"automatic_retry":false,"provider_calls":0,"training_calls":0,
            "original_grants_renewed":false,"candidate_adopted":false,"pouw":false
        }),
    };
    write_value(
        &context.output,
        "result.json",
        &json!({
            "result":report,"whole_through_boundary_receipt_elapsed_nanos":started.elapsed().as_nanos().to_string(),
            "time_scope":"entry through original state and boundary receipts; excludes final result write"
        }),
    )?;
    result
}
