//! Explicit two-batch continuation commands. JSON selects original state; it creates no capability.
use super::operator_action_sample::OperatorResult;
use super::operator_artifact_cli::ArtifactCommandContextV1;
use super::operator_artifact_cli::ArtifactCommandV1;
use super::operator_artifact_cli::pin;
use super::operator_artifact_cli::write_value;
use super::operator_original_training::OriginalOperatorTrainingV1;
use super::operator_parent_selection::OperatorParentSelectionV1;
use super::operator_parent_selection::SelectedOperatorParentV1;
use super::operator_private_storage::read_private_config;
use super::operator_runtime_config::OperatorConfigV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use serde_json::Value;
use serde_json::json;
use std::path::Path;
use std::path::PathBuf;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ContinueCommandV1 {
    schema: String,
    fresh_config_path: PathBuf,
    expected_fresh_config_sha256: String,
    parent: OperatorParentSelectionV1,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ContinuedArtifactCommandV1 {
    schema: String,
    pub current: ArtifactCommandV1,
    pub parent: OperatorParentSelectionV1,
}
pub(crate) async fn train(path: &Path) -> OperatorResult<Value> {
    let bytes = read_private_config(path)?;
    let request: ContinueCommandV1 = serde_json::from_slice(&bytes)?;
    if request.schema != "hepta.operator.continue-current-cell.v1"
        || !request.fresh_config_path.is_absolute()
    {
        return Err("continuation command schema or path differs".into());
    }
    let original = read_private_config(&request.fresh_config_path)?;
    if Digest32::of_bytes(&original) != pin(Some(&request.expected_fresh_config_sha256))? {
        return Err("fresh continuation configuration pin differs".into());
    }
    let config: OperatorConfigV1 = serde_json::from_slice(&original)?;
    config.native()?;
    // execute_selected reads these exact bytes once again and pins its durable scope.
    // Supply the checked original digest so a configuration race cannot select another run.
    super::operator_runtime::execute_selected(
        &request.fresh_config_path,
        Some(request.parent),
        Some(Digest32::of_bytes(&original)),
    )
    .await
}
pub(crate) async fn artifact(path: &Path, publish: bool) -> OperatorResult<Value> {
    let started = std::time::Instant::now();
    let bytes = read_private_config(path)?;
    let command: ContinuedArtifactCommandV1 = serde_json::from_slice(&bytes)?;
    let expected = if publish {
        "hepta.operator.publish-continued-artifact.v1"
    } else {
        "hepta.operator.read-continued-parent.v1"
    };
    if command.schema != expected || command.current.schema != expected {
        return Err("continued Artifact command schema differs".into());
    }
    if publish {
        if command.current.expected_publication_record_sha256.is_some()
            || command.current.required_current_head.is_some()
            || command.current.selected_artifact_id.is_some()
            || command.current.selected_cell_id.is_some()
            || command.current.selected_generation.is_some()
            || command.current.successor_work_sha256.is_some()
        {
            return Err("new continued publication cannot select its own existing ACK".into());
        }
        pin(command.current.training_code_sha256.as_deref())?;
        pin(command.current.runtime_tuple_sha256.as_deref())?;
        pin(command.current.device_profile_sha256.as_deref())?;
    } else {
        if command.current.training_code_sha256.is_some()
            || command.current.runtime_tuple_sha256.is_some()
            || command.current.device_profile_sha256.is_some()
        {
            return Err("continued read cannot issue new publication pins".into());
        }
        if pin(command.current.required_current_head.as_deref())? != command.parent.current_pin()? {
            return Err(
                "old and new selected models require one explicit registry boundary".into(),
            );
        }
        pin(command
            .current
            .expected_publication_record_sha256
            .as_deref())?;
        pin(command.current.successor_work_sha256.as_deref())?;
    }
    let context = ArtifactCommandContextV1::open(&command.current, &bytes)?;
    let result: OperatorResult<Value> = async {
        let mut original: OperatorParentSelectionV1 =
            serde_json::from_slice(&context.data.read_file("continuation-parent.json", 16_384)?)?;
        if publish && original.required_current_head != command.parent.required_current_head {
            return Err("continued publication changed the fit's original parent boundary".into());
        }
        // The original model selection stays fixed; a read explicitly supplies a
        // newer registry boundary without electing a different model.
        original.required_current_head = command.parent.required_current_head.clone();
        if serde_json::to_vec(&original)? != serde_json::to_vec(&command.parent)? {
            return Err("continued parent selection differs from original recorded fit".into());
        }
        let mut fresh = OriginalOperatorTrainingV1::open(
            &context.config,
            &context.original,
            &context.data,
            &context.custody,
            context.candidate_digest,
        )
        .await?;
        let work = fresh.use_digest;
        let selected = SelectedOperatorParentV1::open(
            &command.parent,
            &context.output.path().join("original-parent"),
            work,
        )
        .await;
        let mut selected = match selected {
            Ok(value) => value,
            Err(error) => {
                fresh.owners.close().await;
                return Err(error);
            }
        };
        let result: OperatorResult<Value> = async {
            selected.require_successor(&context.config)?;
            if selected.artifact.authority.producer_id
                != fresh.route.owners.training_owner_id.as_str()
                || fresh.inputs.parent != selected.training.candidate
                || fresh.candidate.head().generation()
                    != fresh.inputs.parent.head().generation().next()?
            {
                return Err(
                    "continued completion is not the original producer's exact next generation"
                        .into(),
                );
            }
            if publish {
                super::operator_continued_publication::publish(
                    &context,
                    &command.current,
                    &mut fresh,
                    &mut selected,
                )
                .await
            } else {
                super::operator_continued_parent::read(
                    &context,
                    &command.current,
                    &mut fresh,
                    &mut selected,
                )
                .await
            }
        }
        .await;
        selected.close().await;
        fresh.owners.close().await;
        result
    }
    .await;
    write_value(
        &context.output,
        "result.json",
        &json!({
            "result":match &result { Ok(value)=>value.clone(),Err(error)=>json!({"status":"refused_or_unknown","error":error.to_string(),
                "automatic_retry":false,"provider_calls":0,"training_calls":0,"original_grants_renewed":false,"candidate_adopted":false,"pouw":false})},
            "whole_through_boundary_receipt_elapsed_nanos":started.elapsed().as_nanos().to_string(),
            "time_scope":"entry through actual boundary receipts; excludes final result write"
        }),
    )?;
    result
}
