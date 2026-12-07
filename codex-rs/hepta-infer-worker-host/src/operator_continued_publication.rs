//! Publish generation three through both original Memory owners and the existing Artifact writer.
use super::operator_action_sample::OperatorResult;
use super::operator_artifact_cli::ArtifactCommandContextV1;
use super::operator_artifact_cli::ArtifactCommandV1;
use super::operator_artifact_cli::pin;
use super::operator_artifact_cli::write_value;
use super::operator_artifact_record::ManifestRecordV1;
use super::operator_artifact_record::PublicationRecordV1;
use super::operator_original_training::OriginalOperatorTrainingV1;
use super::operator_parent_selection::SelectedOperatorParentV1;
use codex_hepta_agentd::CellHeadCurrentReplayRequestV1;
use codex_hepta_agentd::CellHeadPublicationPinsV1;
use codex_hepta_agentd::CellHeadPublicationSourceV1;
use codex_hepta_agentd::CompletedCellHeadPublicationV1;
use codex_hepta_agentd::with_current_cell_head_replay_pair_v1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;

// The strict source frontier commits this exact original per-entry budget.
// The two-owner join does not authorize increasing it to a summed allowance.
pub(crate) fn budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {
        maximum_content_bytes: 4 * 1_048_576,
        maximum_elapsed_micros: 10_000_000,
    }
}
pub(crate) async fn publish(
    context: &ArtifactCommandContextV1,
    command: &ArtifactCommandV1,
    fresh: &mut OriginalOperatorTrainingV1,
    selected: &mut SelectedOperatorParentV1,
) -> OperatorResult<Value> {
    let mut ancestors = vec![selected.record.manifest.decode()?];
    ancestors.extend(
        selected
            .record
            .ancestors
            .iter()
            .map(ManifestRecordV1::decode)
            .collect::<OperatorResult<Vec<_>>>()?,
    );
    let expiry = ancestors[0]
        .manifest
        .expires_at
        .min(selected.artifact.authority.expires_at);
    let publication_pins = CellHeadPublicationPinsV1 {
        artifact_id: StableId::new(format!(
            "operator-trained-generation-{}:{}",
            fresh.candidate.head().generation().get(),
            context.candidate_digest
        ))?,
        predecessor_artifact_id: ancestors[0].manifest.artifact_id.clone(),
        predecessor_closure: ancestors.clone(),
        objective_class_digest: context.config.profile.objective_class_digest.parse()?,
        training_code_digest: pin(command.training_code_sha256.as_deref())?,
        runtime_tuple_digest: pin(command.runtime_tuple_sha256.as_deref())?,
        device_profile_digest: pin(command.device_profile_sha256.as_deref())?,
    };
    let uses = fresh
        .owners
        .memory
        .read_current_replay_uses(&fresh.owners.consumer, &fresh.target, &fresh.policy_ids)
        .await?;
    let preview = fresh
        .owners
        .memory
        .with_replay(
            &fresh.owners.consumer,
            &fresh.target,
            &fresh.rows,
            &uses,
            budget(),
            |entry| {
                Ok::<_, CellHeadTrainingErrorV1>(CompletedCellHeadPublicationV1::read_completed(
                    &mut CellHeadPublicationSourceV1 {
                        journal: &mut fresh.journal,
                        request: &fresh.route.request,
                        replay: entry,
                    },
                    publication_pins,
                ))
            },
        )
        .await?;
    write_value(
        &context.output,
        "continued-publication-preview.json",
        &json!({
            "callback":match &preview.outcome {Ok(Ok(_))=>"completed".to_owned(),Ok(Err(e))=>format!("{e:?}"),Err(e)=>format!("{e:?}")},
            "memory_postcheck":format!("{:?}",preview.source_postcheck)
        }),
    )?;
    let completed = preview.outcome??;
    preview.source_postcheck?;
    let now = fresh.clock.now_unix_ms()? / 1000;
    let key = selected.artifact.retained_publisher_key(now)?;
    let request = selected.artifact.request(
        &key,
        &format!("operator-continued-publication:{}", context.config_digest),
        completed.manifest(now, expiry),
        completed.payload().to_vec(),
        now,
    )?;
    drop(key);
    let record = PublicationRecordV1::encode(context.config_digest, &request, &ancestors)?;
    let record_bytes = serde_json::to_vec(&record)?;
    context
        .data
        .write_new("original-publication.json", &record_bytes)?;
    let head = request.signed_current_head.clone();
    let old_uses = selected.actual_uses().await?;
    let original_pin = selected.selection.current_pin()?;
    let work = fresh.use_digest;
    let (old, mut parent) = selected.parts(&old_uses);
    let began = std::time::Instant::now();
    let joined = with_current_cell_head_replay_pair_v1(
        &fresh.owners.consumer,
        [
            old,
            CellHeadCurrentReplayRequestV1 {
                owner: &fresh.owners.memory,
                target: &fresh.target,
                rows: &fresh.rows,
                expected: &uses,
            },
        ],
        budget(),
        |old, new| {
            Ok::<_, CellHeadTrainingErrorV1>((|| -> OperatorResult<_> {
                let checked = parent.with_parent(
                    old,
                    original_pin,
                    work,
                    "before-successor-publication",
                    |current| {
                        current.artifact() == &fresh.inputs.parent
                            && current.binding() == &fresh.inputs.binding
                    },
                )?;
                write_value(
                    &context.output,
                    "continued-publication-original-parent.json",
                    &json!({
                        "actual":format!("{checked:?}"),"same_parent":checked.outcome
                    }),
                )?;
                checked.source_postcheck?;
                checked.artifact_postcheck?;
                if !checked.outcome {
                    return Err("continued publication parent or binding changed".into());
                }
                old.check_current()?;
                let mut source = CellHeadPublicationSourceV1 {
                    journal: &mut fresh.journal,
                    request: &fresh.route.request,
                    replay: new,
                };
                Ok(completed.publish(
                    &mut source,
                    &mut parent.artifact.owner,
                    request,
                    fresh.clock.as_ref(),
                )?)
            })())
        },
    )
    .await?;
    write_value(
        &context.output,
        "continued-publication-boundary.json",
        &json!({
            "callback":match &joined.outcome {Ok(Ok(v))=>format!("acknowledged: {:?}",v.receipt()),Ok(Err(e))=>format!("{e:?}"),Err(e)=>format!("{e:?}")},
            "memory_postcheck":format!("{:?}",joined.memory_postcheck),"current_postchecks":format!("{:?}",joined.current_postchecks),
            "pair_total_elapsed_nanos":began.elapsed().as_nanos().to_string(),"original_writer_renewed":false
        }),
    )?;
    let published = joined.outcome??;
    joined.memory_postcheck?;
    for check in joined
        .current_postchecks
        .ok_or("continued publication did not enter pair")?
    {
        check?;
    }
    write_value(
        &context.output,
        "continued-publication-ack.json",
        &json!({"actual_ack":format!("{:?}",published.receipt())}),
    )?;
    drop(published);
    parent
        .artifact
        .acknowledge_successor(&head, fresh.clock.now_unix_ms()? / 1000)?;
    // Warm recovery reconstructs the handle from the actual durable ACK.
    let warm = super::operator_continued_parent::read_record(
        context,
        fresh,
        selected,
        &record,
        head.witness.head_digest,
        Digest32::of_bytes(b"hepta.operator.continued-publication.warm-parent-check.v1"),
        "warm",
    )
    .await?;
    Ok(
        json!({"schema":"hepta.operator.publish-continued-artifact.result.v1","status":"continued_candidate_published_and_parent_checked",
        "publication_record_sha256":Digest32::of_bytes(&record_bytes).to_string(),"required_current_head":head.witness.head_digest.to_string(),
        "selected_artifact_id":record.manifest.decode()?.manifest.artifact_id.as_str(),"selected_cell_id":fresh.candidate.head().cell_id().as_str(),
        "selected_generation":fresh.candidate.head().generation().get(),"candidate_sha256":context.candidate_digest.to_string(),
        "warm_parent":warm,"provider_calls":0,"training_calls":0,"actual_new_publications":1,"terminal_publish_replays":0,
        "original_grants_renewed":false,"original_writer_renewed":false,"candidate_adopted":false,"independent_usefulness":false,"pouw":false}),
    )
}
