//! A fresh process restores actual strict completion and ACK inside ParentUse.
//! It never calls read_current_replay_uses or reconstructs old SharedExperienceUse.
use super::operator_action_sample::OperatorResult;
use super::operator_artifact_cli::ArtifactCommandContextV1;
use super::operator_artifact_cli::pin;
use super::operator_artifact_cli::write_value;
use super::operator_artifact_owner::OperatorArtifactOwnerV1;
use super::operator_artifact_record::PublicationRecordV1;
use super::operator_original_training::OriginalOperatorTrainingV1;
use super::operator_parent_use_cli::ParentUseCommandV1;
use super::operator_parent_use_cli::budget;
use super::operator_parent_use_cli::host_error;
use super::operator_parent_use_cli::source_request;
use codex_hepta_agentd::CellHeadParentReadRequestV1;
use codex_hepta_agentd::CellHeadParentUseLeaseV1;
use codex_hepta_agentd::CellHeadParentUseOriginV1;
use codex_hepta_agentd::CellHeadPublicationErrorV1;
use codex_hepta_agentd::CompletedCellHeadPublicationV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;

pub(crate) async fn read(
    context: &ArtifactCommandContextV1,
    command: &ParentUseCommandV1,
    training: &mut OriginalOperatorTrainingV1,
    artifact: &OperatorArtifactOwnerV1,
    record: &PublicationRecordV1,
) -> OperatorResult<Value> {
    artifact.check()?;
    let origin_bytes = context
        .data
        .read_file("derived-parent-origin.json", 1_048_576)?;
    if Digest32::of_bytes(&origin_bytes) != pin(command.expected_origin_sha256.as_deref())? {
        return Err("original derived origin descriptor pin differs".into());
    }
    let origin: CellHeadParentUseOriginV1 = serde_json::from_slice(&origin_bytes)?;
    let request = source_request(command, training)?;
    let lease =
        CellHeadParentUseLeaseV1::new(StableId::new(&command.lease_id)?, command.lease_revision)?;
    let pins = super::operator_artifact_parent::pins(record)?;
    let selected = pins.artifact_id.clone();
    let original = record.decode(&artifact.authority, training.candidate.to_bytes()?)?;
    let source_before = training.owners.registry.frontier()?;
    let memory_before = training.owners.memory.current_anchor().await?;
    let status_before = artifact.owner.status(training.clock.now_unix_ms()? / 1000);
    let entered = training.owners.memory.with_parent_use(
        &origin, &request, &lease, budget(), |entry| {
            (|| -> Result<Value, CellHeadPublicationErrorV1> {
                let completed = CompletedCellHeadPublicationV1::read_completed_for_parent_use(
                    &mut training.journal, &training.route.request, pins, entry,
                )?;
                let binding = completed.binding().clone();
                let published = completed.read_current_publication_for_parent_use(
                    entry, &artifact.owner, &original, request.required_current_head, training.clock.as_ref(),
                )?;
                let (snapshot, payload) = artifact.files(
                    &selected, context.candidate_digest, training.clock.now_unix_ms()? / 1000,
                ).map_err(host_error)?;
                let mut shadow = published.load_shadow_for_parent_use(
                    entry, &artifact.owner, snapshot, payload, training.clock.as_ref(),
                )?;
                let attempt = shadow.with_derived_parent(
                    entry, &artifact.owner, training.clock.as_ref(),
                    &CellHeadParentReadRequestV1 {
                        artifact_digest: context.candidate_digest,
                        binding_digest: binding.binding_digest,
                        successor_work_digest: request.successor_work_digest,
                    },
                    |admission| write_value(&context.output, "derived-parent-admission.json",
                        &json!({"actual":format!("{admission:?}"),"fsync_before_callback":true})).map_err(host_error),
                    |parent| -> Result<Value, CellHeadPublicationErrorV1> {
                        let bytes = parent.artifact().to_bytes()
                            .map_err(|_| CellHeadPublicationErrorV1::Binding("derived parent encoding"))?;
                        Ok(json!({
                            "parent_sha256":Digest32::of_bytes(&bytes).to_string(),
                            "cell_id":parent.artifact().head().cell_id().as_str(),
                            "generation":parent.artifact().head().generation().get(),
                            "action_binding_sha256":parent.binding().binding_digest.to_string()
                        }))
                    },
                )?;
                write_value(&context.output, "derived-parent-boundary.json", &json!({
                    "actual_callback":format!("{:?}",attempt.outcome),
                    "source_postcheck":format!("{:?}",attempt.source_postcheck),
                    "artifact_postcheck":format!("{:?}",attempt.artifact_postcheck),
                    "elapsed_nanos":attempt.elapsed_nanos.to_string(),
                    "parent_reads":shadow.attempted_parent_reads(),
                    "candidate_adopted":attempt.candidate_adopted
                })).map_err(host_error)?;
                attempt.source_postcheck?; attempt.artifact_postcheck?; attempt.outcome
            })()
        },
    ).await;
    let boundary = match entered {
        Ok(boundary) => boundary,
        Err(error) => {
            write_value(
                &context.output,
                "parent-use-source-boundary.json",
                &json!({"entry_error":format!("{error:?}"),"callback_entered":false}),
            )?;
            return Err(error.into());
        }
    };
    write_value(
        &context.output,
        "parent-use-source-boundary.json",
        &json!({
            "actual_callback":format!("{:?}",boundary.outcome),
            "authority_postcheck":format!("{:?}",boundary.authority_postcheck),
            "current_postcheck":format!("{:?}",boundary.current_postcheck),
            "metadata_postcheck":format!("{:?}",boundary.metadata_postcheck)
        }),
    )?;
    let observed = boundary.outcome?;
    boundary.authority_postcheck?;
    boundary.current_postcheck?;
    boundary.metadata_postcheck?;
    let status_after = artifact.owner.status(training.clock.now_unix_ms()? / 1000);
    if status_before.successful_requests != status_after.successful_requests
        || status_before.terminal_replays != status_after.terminal_replays
        || source_before != training.owners.registry.frontier()?
        || memory_before != training.owners.memory.current_anchor().await?
        || context
            .data
            .read_file("derived-parent-origin.json", 1_048_576)?
            != origin_bytes
    {
        return Err("cold ParentUse mutated original publication/source or descriptor".into());
    }
    context.data.check()?;
    context.custody.check()?;
    artifact.check()?;
    Ok(json!({
        "schema":"hepta.operator.derived-parent.result.v1",
        "status":"original_published_parent_current_under_distinct_parent_use",
        "observed_parent":observed,"selected_artifact_id":selected.as_str(),
        "required_current_head":request.required_current_head.to_string(),
        "successor_work_sha256":request.successor_work_digest.to_string(),
        "current_parent_artifact_verified":true,"publication_requests_during_read":0,
        "terminal_publish_replays":0,"original_grants_renewed":false,"original_owner_initialized":false,
        "provider_calls":0,"training_calls":0,"old_shared_experience_use_reconstructed":false,
        "candidate_adopted":false,"evaluation":false,"independent_usefulness":false,"pouw":false,
        "scope":"exact parent read under new source purpose; original Artifact and recovery owner windows remain"
    }))
}
