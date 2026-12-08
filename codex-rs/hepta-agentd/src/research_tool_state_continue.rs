//! Continue only the already enrolled batch-born Tool family. This command
//! cannot initialize/convert a parent or turn a past receipt into current use.
use super::*;
use super::continue_sources::PreparedToolStateContinueSourcesV1;

pub async fn continue_research_tool_state_v1(namespace:&ResearchLearningNamespaceV1,task:ResearchToolStateContinueTaskV1) -> Result<ResearchToolStateResultV1> {
    let started=std::time::Instant::now();namespace.check_current()?;
    let name=&task.task.operation_id;
    if !(1..=64).contains(&name.len()) || !name.as_bytes()[0].is_ascii_alphabetic()
        || !name.bytes().all(|value|value.is_ascii_alphanumeric() || matches!(value,b'_'|b'-')) {
        return Err("closed public continuation operation identifier required".into());
    }
    let operation=StableId::new(name)?;
    let directory=format!("tool-continue-{}",Digest32::of_bytes(operation.as_str().as_bytes()));
    let journal=files::create_directory(&namespace._data,&directory)?;
    record(&journal,"TASK.json",&serde_json::to_value(&task)?)?;
    let path=namespace.paths.data_directory.join(&directory);
    let mut progress=json!({"source_append_attempts":0,"memory_create_attempts":0,"replay_grant_attempts":0,"complete_returned_grants":0,
        "model_update_call_attempted":false,"publication_scope_attempted":false});
    let mut memory_owner=None;
    let returned:Result<Value>=async {
        let inputs=ResearchToolStateInputsV1::read_batched(&task.task,&journal)?;
        // Reconstruction of expected authored bytes is not new enrollment.
        let root=AuthoredToolStateRootV1::initialize(&inputs.identity)?;
        memory_owner=Some(namespace.open_tool_state_memory(&root).await?);
        let memory=memory_owner.as_ref().ok_or("original Tool Memory absent")?;
        let publisher=namespace.open_tool_state_artifacts(&root)?;
        let (mut prior,history)=publisher.cold_tool_state(&root,&inputs.config,&inputs.identity)?;
        files::write_new(&journal,"COMPLETE-PARENT.bin",history.payload())?;
        record(&journal,"ORIGINAL-HISTORY.json",&history.report())?;
        let previous_generation=history.leaf().manifest.generation.get();
        let prepared=PreparedToolStateContinueSourcesV1::prepare(&task,inputs,&history)?;
        let original=memory.read_original_tool_state_sources(&history,budget()).await;
        record(&journal,"ORIGINAL-SOURCE-READ.json",&json!({"original":original.as_ref().ok().map(|value|value.report()),
            "error":original.as_ref().err().map(ToString::to_string)}))?;
        let original=original?;let publisher=RefCell::new(publisher);
        let (purpose,uses)=prepared.append_new_sources(namespace,memory,&original,&mut prior,&history,(&publisher).into(),&journal,&mut progress).await?;
        let inputs=&prepared.inputs;let windows=inputs.windows.iter().collect::<Vec<_>>();
        let roles=namespace.tool_state_roles(60_000)?;
        let captured=memory.memory.with_current_replay_sources_v1(&memory.consumer,&purpose,&uses,budget(),|live| {
            with_tool_state_source_v1(live,&mut prior,history.lineage(),(&publisher).into(),inputs.identity.parameter_scope(),&windows,
                |entry|roles.freeze(entry,&inputs.identity))
        }).await?;
        let source=captured.outcome?;
        record(&journal,"FREEZE-RETURN.json",&json!({"original":source.outcome.report(),"cost":source.cost,
            "memory_postcheck":captured.source_postcheck.as_ref().err().map(ToString::to_string),
            "artifact_postcheck":source.artifact_postcheck.as_ref().err().map(ToString::to_string),
            "dataset_postcheck":source.dataset_postcheck.as_ref().err().map(ToString::to_string)}))?;
        captured.source_postcheck?;source.artifact_postcheck?;source.dataset_postcheck?;
        let frozen=source.outcome.checked()?;progress["model_update_call_attempted"]=json!(true);
        let updated=update_policy_tool_state_v1(PolicyToolStateSourcePlanV1 {memory:&memory.memory,consumer:&memory.consumer,purpose:&purpose,uses:&uses,
            artifact:&mut prior,lineage:history.lineage(),artifact_owner:(&publisher).into(),windows:&windows,frozen},
            &inputs.config,&inputs.identity,PolicyToolStateModeV1::Continue,&memory.admin,&namespace.clock,LearningModelAttemptV1 {
                transaction_id:operation.clone(),model_lease_id:format!("tool-continue-model-{}",Digest32::of_bytes(operation.as_str().as_bytes())),
                directory:path.join("continued-model-update"),lease_lifetime_ms:60_000,replay_budget:budget(),
            }).await;
        record(&journal,"MODEL-RETURN.json",&json!({"original":updated.as_ref().ok().map(|value|value.report()),
            "error":updated.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?;
        let updated=updated?;let completion=updated.checked_completion(&inputs.config)?;
        let expected_payload=completion.artifact().to_vec();progress["publication_scope_attempted"]=json!(true);
        let published=memory.memory.with_current_replay_sources_v1(&memory.consumer,&purpose,&uses,budget(),|live| {
            with_tool_state_source_v1(live,&mut prior,history.lineage(),(&publisher).into(),inputs.identity.parameter_scope(),&windows,|entry| {
                frozen.with_current(entry,|current| -> Result<_> {
                    let (artifact,producer)=publisher.try_borrow().map_err(|_|"sole Tool publisher is busy")?.next_tool_artifact_ids(&history)?;
                    let material=updated.prepare_artifact(current,&inputs.config,&namespace.clock,artifact,producer)?;
                    publish_derived_tool_state_v1(&publisher,&root,&history,&material,&inputs.config,&inputs.identity,current)
                })
            })
        }).await?;
        let source=published.outcome?;let roles=source.outcome?;let publication=roles.outcome;
        record(&journal,"DERIVED-RETURN.json",&json!({"original":publication.as_ref().ok().map(|value|value.report()),
            "error":publication.as_ref().err().map(ToString::to_string),"memory_postcheck":published.source_postcheck.as_ref().err().map(ToString::to_string),
            "artifact_postcheck":source.artifact_postcheck.as_ref().err().map(ToString::to_string),"dataset_postcheck":source.dataset_postcheck.as_ref().err().map(ToString::to_string),
            "role_postcheck":roles.source_and_role_postcheck.as_ref().err().map(ToString::to_string),"cost":source.cost,"retry_authorized":false}))?;
        published.source_postcheck?;source.artifact_postcheck?;source.dataset_postcheck?;roles.source_and_role_postcheck?;
        let publication=publication?;publication.checked()?;
        drop(publisher);drop(prior);drop(uses);drop(purpose);drop(original);
        let cut=memory.memory.current_anchor().await?;
        memory_owner.take().ok_or("original Memory owner absent before close")?.close().await?;
        memory_owner=Some(namespace.open_tool_state_memory(&root).await?);
        let memory=memory_owner.as_ref().ok_or("cold original Tool Memory absent")?;
        let actual_cut=memory.memory.current_anchor().await?;
        record(&journal,"MEMORY-COLD-RETURN.json",&json!({"original_cut":cut,"restored_cut":actual_cut,"new_grants_issued":0}))?;
        if actual_cut!=cut {return Err("original independent Memory floor changed during cold recovery".into());}
        let cold=RefCell::new(namespace.open_tool_state_artifacts(&root)?);
        let (mut current,history)=cold.borrow().cold_tool_state(&root,&inputs.config,&inputs.identity)?;
        let reread=memory.read_original_tool_state_sources(&history,budget()).await;
        record(&journal,"COLD-SOURCE-READ.json",&json!({"original":reread.as_ref().ok().map(|value|value.report()),
            "error":reread.as_ref().err().map(ToString::to_string)}))?;
        let reread=reread?;let (purpose,uses)=reread.checked()?;
        let read=memory.memory.with_current_replay_sources_v1(&memory.consumer,purpose,uses,budget(),|live| {
            with_tool_state_source_v1(live,&mut current,history.lineage(),(&cold).into(),inputs.identity.parameter_scope(),&windows,|entry| -> Result<_> {
                entry.check_current()?;
                if entry.prior_payload()!=expected_payload || history.leaf().manifest.generation.get()!=previous_generation+1 {
                    return Err("full current continued generation differs from actual ModelUpdate return".into());
                }Ok(Digest32::of_bytes(entry.prior_payload()).to_string())
            })
        }).await?;
        let source=read.outcome?;let payload=source.outcome;
        record(&journal,"COLD-RETURN.json",&json!({"payload":payload.as_ref().ok(),"error":payload.as_ref().err().map(ToString::to_string),
            "memory_postcheck":read.source_postcheck.as_ref().err().map(ToString::to_string),"artifact_postcheck":source.artifact_postcheck.as_ref().err().map(ToString::to_string),
            "dataset_postcheck":source.dataset_postcheck.as_ref().err().map(ToString::to_string),"cost":source.cost,"full_history":history.report()}))?;
        read.source_postcheck?;source.artifact_postcheck?;source.dataset_postcheck?;
        Ok(json!({"complete_payload_sha256":payload?,"complete_payload_bytes":expected_payload.len(),
            "complete_payload_utf8":std::str::from_utf8(&expected_payload)?,"complete_manifest_sha256":history.leaf().manifest_digest.to_string(),
            "payload_scope":"complete original bytes matched inside the actual cold current-source read; this return is not a subsequent use lease",
            "generation":history.leaf().manifest.generation.get(),
            "original_model_update":updated.report(),"original_publication":publication.report(),"original_cold_source_read":reread.report(),
            "complete_public_body_count":inputs.bodies.len(),"complete_window_count":windows.len(),"actual_replay_grant_count":uses.len(),
            "cold_mode":"original owners and all retained uses dropped; exact original store, full ancestry and complete payload reopened"}))
    }.await;
    let namespace_post=namespace.check_current().map_err(|error|error.to_string());
    let closed=match memory_owner.take() {Some(memory)=>memory.close().await.map_err(|error|error.to_string()),None=>Ok(())};
    let completion=match (&returned,&namespace_post,&closed) {(Ok(_),Ok(()),Ok(()))=>Ok(()),_=>Err(format!("Tool continuation: {}; namespace: {namespace_post:?}; close: {closed:?}",
        returned.as_ref().err().map(ToString::to_string).unwrap_or_default()))};
    let receipt=json!({"schema":"hepta.ordinary-tool-state-continuation-result.v1","namespace_pin":namespace.pin(),"original_command":task,
        "original_result":returned.as_ref().ok(),"original_error":returned.as_ref().err().map(ToString::to_string),"progress":progress,
        "namespace_postcheck":namespace_post,"memory_close":closed,"completion":completion,"total_elapsed_nanos":started.elapsed().as_nanos(),
        "cost_scope":"entire owner command before final RESULT write; nested timers are not additive",
        "new_tool_executions":0,"neural_forwards":0,"historical_execution_custody":false,"native_dataset_v3":false,
        "independent_goal_error_labels":0,"independent_science_n":0,"adoption":"NO_ADOPTION","retry_authorized":false});
    record(&journal,"RESULT.json",&receipt)?;Ok(ResearchToolStateResultV1 {receipt,completion})
}
