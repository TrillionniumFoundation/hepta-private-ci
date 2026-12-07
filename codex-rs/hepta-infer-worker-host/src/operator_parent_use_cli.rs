//! Explicit same-user ParentUse issuance and cold use. A decoded descriptor is
//! never a lease. Only the original source registry can authorize this purpose.
use super::operator_action_sample::OperatorResult;
use super::operator_artifact_cli::ArtifactCommandContextV1;
use super::operator_artifact_cli::ArtifactCommandV1;
use super::operator_artifact_cli::pin;
use super::operator_artifact_cli::write_value;
use super::operator_artifact_owner::OperatorArtifactOwnerV1;
use super::operator_artifact_record::PublicationRecordV1;
use super::operator_original_training::OriginalOperatorTrainingV1;
use super::operator_private_storage::read_private_config;
use codex_hepta_agentd::CellHeadParentUseOriginV1;
use codex_hepta_agentd::CellHeadParentUseRequestV1;
use codex_hepta_agentd::CellHeadPublicationErrorV1;
use codex_hepta_agentd::CellHeadPublicationSourceV1;
use codex_hepta_agentd::CompletedCellHeadPublicationV1;
use codex_hepta_agentd::cell_head_parent_use_binding_v1;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::Value;
use serde_json::json;
use std::path::Path;
use std::time::Instant;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ParentUseCommandV1 {
    schema: String,
    pub parent: ArtifactCommandV1,
    pub lease_id: String,
    pub lease_revision: u64,
    valid_for_ms: Option<u64>,
    pub expected_origin_sha256: Option<String>,
}

pub(crate) fn budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 4 * 1_048_576,
        maximum_elapsed_micros: 10_000_000,
    }
}

pub(crate) fn source_request(
    command: &ParentUseCommandV1,
    training: &OriginalOperatorTrainingV1,
) -> OperatorResult<CellHeadParentUseRequestV1> {
    Ok(CellHeadParentUseRequestV1 {
        consumer_agent: training.owners.consumer.agent_id().clone(),
        consumer_workspace: training.owners.consumer.workspace_sha256().clone(),
        successor_work_digest: pin(command.parent.successor_work_sha256.as_deref())?,
        required_current_head: pin(command.parent.required_current_head.as_deref())?,
    })
}

pub(crate) async fn execute(path: &Path, issue: bool) -> OperatorResult<Value> {
    let started = Instant::now();
    let bytes = read_private_config(path)?;
    let command: ParentUseCommandV1 = serde_json::from_slice(&bytes)?;
    let expected = if issue {
        "hepta.operator.issue-derived-parent-use.v1"
    } else {
        "hepta.operator.read-derived-parent.v1"
    };
    if command.schema != expected
        || command.parent.schema != "hepta.operator.read-current-parent.v1"
        || command.parent.training_code_sha256.is_some()
        || command.parent.runtime_tuple_sha256.is_some()
        || command.parent.device_profile_sha256.is_some()
        || command.lease_revision != 1
    {
        return Err("explicit derived ParentUse command profile differs".into());
    }
    StableId::new(&command.lease_id)?;
    pin(command.parent.expected_publication_record_sha256.as_deref())?;
    pin(command.parent.required_current_head.as_deref())?;
    pin(command.parent.successor_work_sha256.as_deref())?;
    if issue {
        if command.expected_origin_sha256.is_some()
            || !command
                .valid_for_ms
                .is_some_and(|v| (1_000..=120_000).contains(&v))
        {
            return Err(
                "fresh ParentUse requires explicit bounded lifetime and no decoded origin".into(),
            );
        }
    } else if command.valid_for_ms.is_some() {
        return Err("cold ParentUse cannot issue or renew a lease".into());
    } else {
        pin(command.expected_origin_sha256.as_deref())?;
    }
    let context = ArtifactCommandContextV1::open(&command.parent, &bytes)?;
    let result: OperatorResult<Value> = async {
        let mut training = OriginalOperatorTrainingV1::open(
            &context.config,
            &context.original,
            &context.data,
            &context.custody,
            context.candidate_digest,
        )
        .await?;
        let result: OperatorResult<Value> = async {
            let record_bytes = context
                .data
                .read_file("original-publication.json", 1_048_576)?;
            if Digest32::of_bytes(&record_bytes)
                != pin(command.parent.expected_publication_record_sha256.as_deref())?
            {
                return Err("original publication descriptor pin differs".into());
            }
            let record: PublicationRecordV1 = serde_json::from_slice(&record_bytes)?;
            let manifest = record.manifest.decode()?.manifest;
            if record.original_config_sha256 != context.config_digest.to_string()
                || record.original_candidate_sha256 != context.candidate_digest.to_string()
                || Some(manifest.artifact_id.as_str())
                    != command.parent.selected_artifact_id.as_deref()
                || Some(training.candidate.head().cell_id().as_str())
                    != command.parent.selected_cell_id.as_deref()
                || Some(training.candidate.head().generation().get())
                    != command.parent.selected_generation
            {
                return Err("explicit derived parent artifact/cell/generation differs".into());
            }
            let artifact = OperatorArtifactOwnerV1::reopen(
                &context.data,
                &context.custody,
                context.config_digest,
                training.clock.now_unix_ms()? / 1000,
            )?;
            if artifact.authority.producer_id != training.route.owners.training_owner_id.as_str()
                || manifest.producer_id != training.route.owners.training_owner_id
            {
                return Err("original Artifact and strict journal producer differ".into());
            }
            let result = if issue {
                issue_from_live_origin(&context, &command, &mut training, &artifact, &record).await
            } else {
                super::operator_parent_use_restore::read(
                    &context,
                    &command,
                    &mut training,
                    &artifact,
                    &record,
                )
                .await
            };
            let unchanged = context
                .data
                .read_file("original-publication.json", 1_048_576)?
                == record_bytes;
            // Persist any entered result before a descriptor postcheck refusal.
            write_value(
                &context.output,
                "publication-descriptor-postcheck.json",
                &json!({"unchanged":unchanged,"result":format!("{result:?}")}),
            )?;
            if !unchanged {
                return Err("original publication descriptor changed during ParentUse".into());
            }
            result
        }
        .await;
        training.owners.close().await;
        result
    }
    .await;
    write_value(
        &context.output,
        "result.json",
        &json!({
            "result":match &result { Ok(value)=>value.clone(), Err(error)=>json!({
                "status":"refused_or_unknown","error":error.to_string(),"automatic_retry":false,
                "old_grants_renewed":false,"provider_calls":0,"training_calls":0,
                "candidate_adopted":false,"evaluation":false,"pouw":false
            })},
            "through_boundary_receipts_elapsed_nanos":started.elapsed().as_nanos().to_string(),
            "time_scope":"excludes final result write"
        }),
    )?;
    result
}

async fn issue_from_live_origin(
    context: &ArtifactCommandContextV1,
    command: &ParentUseCommandV1,
    training: &mut OriginalOperatorTrainingV1,
    artifact: &OperatorArtifactOwnerV1,
    record: &PublicationRecordV1,
) -> OperatorResult<Value> {
    artifact.check()?;
    let request = source_request(command, training)?;
    let pins = super::operator_artifact_parent::pins(record)?;
    let selected = pins.artifact_id.clone();
    let original = record.decode(&artifact.authority, training.candidate.to_bytes()?)?;
    let actual = training
        .owners
        .memory
        .read_current_replay_uses(
            &training.owners.consumer,
            &training.target,
            &training.policy_ids,
        )
        .await?;
    let mut artifact_error = None;
    let boundary = training
        .owners
        .memory
        .preview_parent_use_origin(
            &training.owners.consumer,
            &training.target,
            &training.rows,
            &actual,
            budget(),
            |entry| {
                let result = (|| {
                    let mut source = CellHeadPublicationSourceV1 {
                        journal: &mut training.journal,
                        request: &training.route.request,
                        replay: entry,
                    };
                    let completed =
                        CompletedCellHeadPublicationV1::read_completed(&mut source, pins)?;
                    let published = completed.read_current_publication(
                        &mut source,
                        &artifact.owner,
                        &original,
                        request.required_current_head,
                        training.clock.as_ref(),
                    )?;
                    let (snapshot, payload) = artifact
                        .files(
                            &selected,
                            context.candidate_digest,
                            training.clock.now_unix_ms()? / 1000,
                        )
                        .map_err(host_error)?;
                    let mut shadow = published.load_shadow(
                        &mut source,
                        &artifact.owner,
                        snapshot,
                        payload,
                        training.clock.as_ref(),
                    )?;
                    shadow.observe_parent_use_origin(
                        &mut source,
                        &artifact.owner,
                        training.clock.as_ref(),
                        request.required_current_head,
                    )
                })();
                result.map_err(|error: CellHeadPublicationErrorV1| {
                    artifact_error = Some(format!("{error:?}"));
                    CellHeadTrainingErrorV1::SourceUseDenied
                })
            },
        )
        .await?;
    write_value(
        &context.output,
        "live-origin-boundary.json",
        &json!({
            "actual_artifact_error":artifact_error,
            "origin_callback_error":boundary.outcome.as_ref().err().map(ToString::to_string),
            "source_postcheck":format!("{:?}",boundary.source_postcheck),
            "source_expiries_unix_seconds":actual.iter().map(
                codex_hepta_memory::SharedExperienceUseV1::expires_at_unix_seconds).collect::<Vec<_>>()
        }),
    )?;
    let preview = boundary.outcome?;
    boundary.source_postcheck?;
    let origin = serde_json::to_vec(preview.origin())?;
    let _: CellHeadParentUseOriginV1 = serde_json::from_slice(&origin)?;
    context
        .data
        .write_new("derived-parent-origin.json", &origin)?;
    let issued_at = training.clock.now_unix_ms()?;
    let lease = AuthorityLease {
        schema_version: 1,
        lease_id: command.lease_id.clone(),
        authority_epoch: training.owners.registry.frontier()?.authority_epoch,
        revision: command.lease_revision,
        binding: cell_head_parent_use_binding_v1(&preview, &request)?,
        issued_at_unix_ms: issued_at,
        expires_at_unix_ms: issued_at
            .checked_add(command.valid_for_ms.ok_or("missing lifetime")?)
            .ok_or("ParentUse expiry overflow")?,
    };
    // Explicit original same-user source administration, after all Memory locks.
    let observed = training.owners.registry.put_lease(lease, 0)?;
    write_value(
        &context.output,
        "actual-new-parent-use-grant.json",
        &json!(observed),
    )?;
    context.data.check()?;
    context.custody.check()?;
    artifact.check()?;
    Ok(json!({
        "schema":"hepta.operator.derived-parent-use.issued.v1","status":"new_distinct_parent_use_issued",
        "origin_sha256":Digest32::of_bytes(&origin).to_string(),
        "lease_id":command.lease_id,"lease_revision":command.lease_revision,
        "required_current_head":request.required_current_head.to_string(),
        "successor_work_sha256":request.successor_work_digest.to_string(),
        "original_grants_renewed":false,"provider_calls":0,"training_calls":0,
        "evaluation":false,"candidate_adopted":false,"pouw":false,
        "scope":"new derived-only source lease; every later use reenters original current owners"
    }))
}

pub(crate) fn host_error(
    error: Box<dyn std::error::Error + Send + Sync>,
) -> CellHeadPublicationErrorV1 {
    CellHeadPublicationErrorV1::HostIo(std::io::Error::other(error.to_string()))
}
