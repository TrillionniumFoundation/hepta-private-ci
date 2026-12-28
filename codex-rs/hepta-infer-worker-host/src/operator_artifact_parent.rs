//! Recreate a parent only from the actual ACK under original live boundaries.
use super::operator_action_sample::OperatorResult;
use super::operator_artifact_cli::ArtifactCommandContextV1;
use super::operator_artifact_cli::ArtifactCommandV1;
use super::operator_artifact_cli::pin;
use super::operator_artifact_cli::write_value;
use super::operator_artifact_owner::OperatorArtifactOwnerV1;
use super::operator_artifact_record::PublicationRecordV1;
use super::operator_original_training::OriginalOperatorTrainingV1;
use codex_hepta_agentd::CellHeadParentReadRequestV1;
use codex_hepta_agentd::CellHeadPublicationErrorV1;
use codex_hepta_agentd::CellHeadPublicationPinsV1;
use codex_hepta_agentd::CellHeadPublicationSourceV1;
use codex_hepta_agentd::CompletedCellHeadPublicationV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;

pub(crate) fn pins(record: &PublicationRecordV1) -> OperatorResult<CellHeadPublicationPinsV1> {
    let manifest = record.manifest.decode()?.manifest;
    if manifest.predecessor_ids.len() != 1
        || record.ancestors.is_empty()
        || record.ancestors.len() > 64
    {
        return Err("publication needs the complete explicit predecessor closure".into());
    }
    Ok(CellHeadPublicationPinsV1 {
        artifact_id: manifest.artifact_id,
        predecessor_artifact_id: manifest.predecessor_ids[0].clone(),
        predecessor_closure: record
            .ancestors
            .iter()
            .map(super::operator_artifact_record::ManifestRecordV1::decode)
            .collect::<OperatorResult<Vec<_>>>()?,
        objective_class_digest: manifest.objective_class_digest,
        training_code_digest: manifest.training_code_digest,
        runtime_tuple_digest: manifest.runtime_tuple_digest,
        device_profile_digest: manifest.device_profile_digest,
    })
}
pub(crate) async fn read(
    context: &ArtifactCommandContextV1,
    request: &ArtifactCommandV1,
    training: &mut OriginalOperatorTrainingV1,
) -> OperatorResult<Value> {
    let record_bytes = context
        .data
        .read_file("original-publication.json", 1_048_576)?;
    let expected_record = pin(request.expected_publication_record_sha256.as_deref())?;
    if Digest32::of_bytes(&record_bytes) != expected_record {
        return Err("original signed publication record pin differs".into());
    }
    let record: PublicationRecordV1 = serde_json::from_slice(&record_bytes)?;
    let selected_id = StableId::new(
        request
            .selected_artifact_id
            .as_ref()
            .ok_or("missing selected artifact")?,
    )?;
    if record.original_config_sha256 != context.config_digest.to_string()
        || record.original_candidate_sha256 != context.candidate_digest.to_string()
        || record.manifest.decode()?.manifest.artifact_id != selected_id
        || Some(training.candidate.head().cell_id().as_str()) != request.selected_cell_id.as_deref()
        || Some(training.candidate.head().generation().get()) != request.selected_generation
    {
        return Err("explicit selected artifact, cell or generation differs".into());
    }
    let artifact = OperatorArtifactOwnerV1::reopen(
        &context.data,
        &context.custody,
        context.config_digest,
        training.clock.now_unix_ms()? / 1000,
    )?;
    let result = read_with_owner(
        context,
        training,
        &artifact,
        &record,
        pin(request.required_current_head.as_deref())?,
        pin(request.successor_work_sha256.as_deref())?,
        "cold",
    )
    .await?;
    if context
        .data
        .read_file("original-publication.json", 1_048_576)?
        != record_bytes
    {
        return Err("original publication descriptor changed during read".into());
    }
    Ok(result)
}

pub(crate) async fn read_with_owner(
    context: &ArtifactCommandContextV1,
    training: &mut OriginalOperatorTrainingV1,
    artifact: &OperatorArtifactOwnerV1,
    record: &PublicationRecordV1,
    current_pin: Digest32,
    work_pin: Digest32,
    label: &str,
) -> OperatorResult<Value> {
    artifact.check()?;
    let publication_pins = pins(record)?;
    let original = record.decode(&artifact.authority, training.candidate.to_bytes()?)?;
    let selected_artifact = publication_pins.artifact_id.clone();
    let owners = &training.owners;
    let registry_before = owners.registry.frontier()?;
    let memory_before = owners.memory.current_anchor().await?;
    let status_before = artifact.owner.status(training.clock.now_unix_ms()? / 1000);
    let actual = owners
        .memory
        .read_current_replay_uses(&owners.consumer, &training.target, &training.policy_ids)
        .await?;
    let entered=owners.memory.with_replay(&owners.consumer,&training.target,&training.rows,&actual,
        SharedReplayConsumerBudgetV1 { maximum_content_bytes:4*1_048_576,maximum_elapsed_micros:10_000_000 },
        |entry| Ok::<_,CellHeadTrainingErrorV1>((|| -> Result<Value,CellHeadPublicationErrorV1> {
            let mut source=CellHeadPublicationSourceV1 { journal:&mut training.journal,request:&training.route.request,replay:entry };
            let completed=CompletedCellHeadPublicationV1::read_completed(&mut source,publication_pins)?;
            let binding=completed.binding().clone();
            let published=completed.read_current_publication(&mut source,&artifact.owner,&original,current_pin,training.clock.as_ref())?;
            let (snapshot,payload)=artifact.files(&selected_artifact,context.candidate_digest,training.clock.now_unix_ms()?/1000)
                .map_err(host_error)?;
            let mut shadow=published.load_shadow(&mut source,&artifact.owner,snapshot,payload,training.clock.as_ref())?;
            let attempt=shadow.with_current_parent(&mut source,&artifact.owner,training.clock.as_ref(),
                &CellHeadParentReadRequestV1 { artifact_digest:context.candidate_digest,binding_digest:binding.binding_digest,successor_work_digest:work_pin },
                |admission| write_value(&context.output,&format!("{label}-parent-admission.json"),&json!({
                    "admission":format!("{admission:?}"),"fsync_before_callback":true
                })).map_err(host_error),
                |parent| -> Result<Value,CellHeadPublicationErrorV1> {
                    let bytes=parent.artifact().to_bytes().map_err(|_|CellHeadPublicationErrorV1::Binding("parent encoding"))?;
                    Ok(json!({"parent_sha256":Digest32::of_bytes(&bytes).to_string(),
                        "cell_id":parent.artifact().head().cell_id().as_str(),"generation":parent.artifact().head().generation().get(),
                        "action_binding_sha256":parent.binding().binding_digest.to_string()}))
                })?;
            write_value(&context.output,&format!("{label}-parent-boundary.json"),&json!({
                "callback":format!("{:?}",attempt.outcome),"source_postcheck":format!("{:?}",attempt.source_postcheck),
                "artifact_postcheck":format!("{:?}",attempt.artifact_postcheck),"elapsed_nanos":attempt.elapsed_nanos.to_string(),
                "parent_reads":shadow.attempted_parent_reads(),"candidate_adopted":attempt.candidate_adopted
            })).map_err(host_error)?;
            attempt.source_postcheck?;attempt.artifact_postcheck?;attempt.outcome
        })())).await;
    let boundary = match entered {
        Ok(value) => value,
        Err(error) => {
            write_value(
                &context.output,
                &format!("{label}-source-boundary.json"),
                &json!({"entry_error":format!("{error:?}"),"callback_entered":false}),
            )?;
            return Err(error.into());
        }
    };
    write_value(
        &context.output,
        &format!("{label}-source-boundary.json"),
        &json!({
            "callback":format!("{:?}",boundary.outcome),"memory_postcheck":format!("{:?}",boundary.source_postcheck),
            "actual_policy_ids":actual.iter().map(|u|u.policy_id().as_str()).collect::<Vec<_>>(),
            "actual_policy_revisions":actual.iter().map(codex_hepta_memory::SharedExperienceUseV1::policy_revision).collect::<Vec<_>>(),
            "actual_policy_expiries_unix_seconds":actual.iter().map(codex_hepta_memory::SharedExperienceUseV1::expires_at_unix_seconds).collect::<Vec<_>>()
        }),
    )?;
    let observed = boundary.outcome??;
    boundary.source_postcheck?;
    artifact.check()?;
    let status_after = artifact.owner.status(training.clock.now_unix_ms()? / 1000);
    if status_before.successful_requests != status_after.successful_requests
        || status_before.terminal_replays != status_after.terminal_replays
        || registry_before != owners.registry.frontier()?
        || memory_before != owners.memory.current_anchor().await?
    {
        return Err("parent restoration changed original publication or source frontier".into());
    }
    context.data.check()?;
    context.custody.check()?;
    Ok(
        json!({"schema":"hepta.operator.current-parent.result.v1","status":"original_published_parent_current_at_boundary",
        "observed_parent":observed,"selected_artifact_id":selected_artifact.as_str(),"required_current_head":current_pin.to_string(),
        "retained_minimum_head":artifact.original_required_head()?.to_string(),"successor_work_sha256":work_pin.to_string(),
        "publication_requests_during_read":0,"terminal_publish_replays":0,"original_grants_renewed":false,
        "original_owner_initialized":false,"provider_calls":0,"training_calls":0,"current_parent_artifact_verified":true,
        "candidate_adopted":false,"independent_usefulness":false,"pouw":false,
        "scope":"bounded current parent observation; no transferable capability, ModelUpdate, evaluation or adoption"}),
    )
}
fn host_error(error: Box<dyn std::error::Error + Send + Sync>) -> CellHeadPublicationErrorV1 {
    CellHeadPublicationErrorV1::HostIo(std::io::Error::other(error.to_string()))
}
