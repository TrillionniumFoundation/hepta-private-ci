//! Actual generation-three ACK recovery under both original Replay owners.
use super::operator_action_sample::OperatorResult;
use super::operator_artifact_cli::ArtifactCommandContextV1;
use super::operator_artifact_cli::ArtifactCommandV1;
use super::operator_artifact_cli::pin;
use super::operator_artifact_cli::write_value;
use super::operator_artifact_record::PublicationRecordV1;
use super::operator_continued_publication::budget;
use super::operator_original_training::OriginalOperatorTrainingV1;
use super::operator_parent_selection::SelectedOperatorParentV1;
use codex_hepta_agentd::CellHeadCurrentReplayRequestV1;
use codex_hepta_agentd::CellHeadParentReadRequestV1;
use codex_hepta_agentd::CellHeadPublicationErrorV1;
use codex_hepta_agentd::CellHeadPublicationSourceV1;
use codex_hepta_agentd::CompletedCellHeadPublicationV1;
use codex_hepta_agentd::with_current_cell_head_replay_pair_v1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

pub(crate) async fn read(
    context: &ArtifactCommandContextV1,
    command: &ArtifactCommandV1,
    fresh: &mut OriginalOperatorTrainingV1,
    selected: &mut SelectedOperatorParentV1,
) -> OperatorResult<Value> {
    let bytes = context
        .data
        .read_file("original-publication.json", 1_048_576)?;
    if Digest32::of_bytes(&bytes) != pin(command.expected_publication_record_sha256.as_deref())? {
        return Err("continued original publication descriptor pin differs".into());
    }
    let record: PublicationRecordV1 = serde_json::from_slice(&bytes)?;
    if record.original_config_sha256 != context.config_digest.to_string()
        || record.original_candidate_sha256 != context.candidate_digest.to_string()
        || Some(record.manifest.decode()?.manifest.artifact_id.as_str())
            != command.selected_artifact_id.as_deref()
        || Some(fresh.candidate.head().cell_id().as_str()) != command.selected_cell_id.as_deref()
        || Some(fresh.candidate.head().generation().get()) != command.selected_generation
    {
        return Err("continued selected artifact, cell or generation differs".into());
    }
    let result = read_record(
        context,
        fresh,
        selected,
        &record,
        pin(command.required_current_head.as_deref())?,
        pin(command.successor_work_sha256.as_deref())?,
        "cold",
    )
    .await?;
    if context
        .data
        .read_file("original-publication.json", 1_048_576)?
        != bytes
    {
        return Err("continued descriptor changed during read".into());
    }
    Ok(result)
}
pub(crate) async fn read_record(
    context: &ArtifactCommandContextV1,
    fresh: &mut OriginalOperatorTrainingV1,
    selected: &mut SelectedOperatorParentV1,
    record: &PublicationRecordV1,
    current_pin: Digest32,
    work: Digest32,
    label: &str,
) -> OperatorResult<Value> {
    let publication_pins = super::operator_artifact_parent::pins(record)?;
    let artifact_id = publication_pins.artifact_id.clone();
    let original = record.decode(&selected.artifact.authority, fresh.candidate.to_bytes()?)?;
    let old_registry = selected.training.owners.registry.frontier()?;
    let old_memory = selected.training.owners.memory.current_anchor().await?;
    let new_registry = fresh.owners.registry.frontier()?;
    let new_memory = fresh.owners.memory.current_anchor().await?;
    let before = selected
        .artifact
        .owner
        .status(fresh.clock.now_unix_ms()? / 1000);
    let old_uses = selected.actual_uses().await?;
    let new_uses = fresh
        .owners
        .memory
        .read_current_replay_uses(&fresh.owners.consumer, &fresh.target, &fresh.policy_ids)
        .await?;
    let (old, mut parent) = selected.parts(&old_uses);
    let began = std::time::Instant::now();
    let joined=with_current_cell_head_replay_pair_v1(&fresh.owners.consumer,[
        old,CellHeadCurrentReplayRequestV1 {owner:&fresh.owners.memory,target:&fresh.target,rows:&fresh.rows,expected:&new_uses}],
        budget(),|old,new|Ok::<_,CellHeadTrainingErrorV1>((|| -> OperatorResult<Value> {
            let checked=parent.with_parent(old,current_pin,work,&format!("{label}-original"),|current|
                current.artifact()==&fresh.inputs.parent && current.binding()==&fresh.inputs.binding)?;
            write_value(&context.output,&format!("{label}-original-parent-boundary.json"),&json!({"actual":format!("{checked:?}")}))?;
            checked.source_postcheck?;checked.artifact_postcheck?;
            if !checked.outcome {return Err("continued original parent differs during current read".into());}
            old.check_current()?;
            let mut source=CellHeadPublicationSourceV1 {journal:&mut fresh.journal,request:&fresh.route.request,replay:new};
            let completed=CompletedCellHeadPublicationV1::read_completed(&mut source,publication_pins)?;
            let binding=completed.binding().clone();
            let published=completed.read_current_publication(&mut source,&parent.artifact.owner,&original,current_pin,fresh.clock.as_ref())?;
            let (snapshot,payload)=parent.artifact.files(&artifact_id,context.candidate_digest,fresh.clock.now_unix_ms()?/1000)?;
            let mut shadow=published.load_shadow(&mut source,&parent.artifact.owner,snapshot,payload,fresh.clock.as_ref())?;
            let attempt=shadow.with_current_parent(&mut source,&parent.artifact.owner,fresh.clock.as_ref(),
                &CellHeadParentReadRequestV1 {artifact_digest:context.candidate_digest,binding_digest:binding.binding_digest,successor_work_digest:work},
                |admission|write_value(&context.output,&format!("{label}-continued-parent-admission.json"),&json!({
                    "actual":format!("{admission:?}"),"fsync_before_callback":true
                })).map_err(|error|CellHeadPublicationErrorV1::HostIo(std::io::Error::other(error.to_string()))),
                |current|json!({"parent_sha256":current.binding().spec.artifact_digest.to_string(),
                    "action_binding_sha256":current.binding().binding_digest.to_string(),
                    "cell_id":current.artifact().head().cell_id().as_str(),"generation":current.artifact().head().generation().get()}))?;
            write_value(&context.output,&format!("{label}-continued-parent-boundary.json"),&json!({
                "actual":format!("{attempt:?}"),"elapsed_nanos":attempt.elapsed_nanos.to_string()
            }))?;
            attempt.source_postcheck?;attempt.artifact_postcheck?;Ok(attempt.outcome)
        })())).await?;
    write_value(
        &context.output,
        &format!("{label}-continued-source-boundary.json"),
        &json!({
            "callback":format!("{:?}",joined.outcome),"memory_postcheck":format!("{:?}",joined.memory_postcheck),
            "current_postchecks":format!("{:?}",joined.current_postchecks),"pair_elapsed_nanos":began.elapsed().as_nanos().to_string(),
            "original_policy_ids":old_uses.iter().map(|u|u.policy_id().as_str()).collect::<Vec<_>>(),
            "fresh_policy_ids":new_uses.iter().map(|u|u.policy_id().as_str()).collect::<Vec<_>>()
        }),
    )?;
    let observed = joined.outcome??;
    joined.memory_postcheck?;
    for check in joined
        .current_postchecks
        .ok_or("continued read did not enter pair")?
    {
        check?;
    }
    parent.artifact.check()?;
    let after = parent
        .artifact
        .owner
        .status(fresh.clock.now_unix_ms()? / 1000);
    if before.successful_requests != after.successful_requests
        || before.terminal_replays != after.terminal_replays
        || old_registry != selected.training.owners.registry.frontier()?
        || old_memory != selected.training.owners.memory.current_anchor().await?
        || new_registry != fresh.owners.registry.frontier()?
        || new_memory != fresh.owners.memory.current_anchor().await?
    {
        return Err("continued read changed original source or publication frontier".into());
    }
    Ok(
        json!({"schema":"hepta.operator.current-continued-parent.result.v1","status":"both_original_sources_and_continued_parent_current",
        "observed_parent":observed,"required_current_head":current_pin.to_string(),"successor_work_sha256":work.to_string(),
        "original_owner_initialized":false,"original_grants_renewed":false,"original_writer_renewed":false,
        "provider_calls":0,"training_calls":0,"publication_requests_during_read":0,"terminal_publish_replays":0,
        "current_parent_artifact_verified":true,"candidate_adopted":false,"independent_usefulness":false,"pouw":false}),
    )
}
