//! Ordinary research owner path: full public originals -> actual Memory ->
//! independent current-source freeze -> ModelUpdate child -> typed Artifact.
//! This command initializes only an absent Tool profile. It never replays an
//! old operation, changes historical execution custody or supplies a goal label.
use super::*;
use crate::authored_tool_state_root::AuthoredToolStateRootV1;
use crate::learning_model_dispatch::LearningModelAttemptV1;
use crate::policy_tool_state_request::PolicyToolStateModeV1;
use crate::policy_tool_state_update::{PolicyToolStateSourcePlanV1,update_policy_tool_state_v1,with_tool_state_source_v1};
use codex_hepta_memory::{CognitiveScope,LedgerSourceKind,MemoryDraft,MemoryLifecycleState,
    MemoryRevisionDraft,MemoryVerification,SharedExperienceGrantV1,SharedExperiencePurposeV1,
    SharedExperienceUseV1,SharedReplayConsumerBudgetV1,SourceDraft};
use codex_hepta_types::StableId;
use serde_json::{Value,json};
use std::cell::RefCell;

#[path="research_tool_state_inputs.rs"]
mod inputs;
pub use inputs::{ResearchToolOriginalReferenceV1,ResearchToolStateTaskV1,ResearchToolWindowReferenceV1,ResearchToolStateBatchTaskV1,ResearchToolStateContinueTaskV1};
use inputs::ResearchToolStateInputsV1;
#[path="research_tool_state_batch_reception.rs"]
mod batch_reception;
#[path="research_tool_state_continue_sources.rs"]
mod continue_sources;
#[path="research_tool_state_continue.rs"]
mod continued;
pub use continued::continue_research_tool_state_v1;
pub(super) use inputs::tool_host_profile;

pub struct ResearchToolStateResultV1 { receipt:Value,completion:std::result::Result<(),String> }
impl ResearchToolStateResultV1 {
    pub fn receipt(&self) -> &Value {&self.receipt}
    pub fn completion(&self) -> std::result::Result<(),&str> {self.completion.as_ref().map(|()|()).map_err(String::as_str)}
}
fn budget() -> SharedReplayConsumerBudgetV1 {
    SharedReplayConsumerBudgetV1 {maximum_content_bytes:6*1024*1024,maximum_elapsed_micros:30_000_000}
}
fn record(journal:&File,name:&str,value:&Value) -> Result<()> {
    files::write_new(journal,name,&serde_json::to_vec(value)?)?;Ok(())
}
fn usage_value(usage:&SharedExperienceUseV1) -> Value {
    json!({"memory":usage.memory(),"owner":usage.owner_id().as_str(),"policy_id":usage.policy_id().as_str(),
        "policy_revision":usage.policy_revision(),"consumer":usage.consumer().agent_id().as_str(),
        "consumer_workspace":usage.consumer().workspace_sha256().as_str(),"expires_at_unix_seconds":usage.expires_at_unix_seconds()})
}
async fn receive(namespace:&ResearchLearningNamespaceV1,memory:&ResearchToolStateMemoryV1,inputs:&ResearchToolStateInputsV1,
    journal:&File,progress:&mut Value) -> Result<(SharedExperiencePurposeV1,Vec<SharedExperienceUseV1>)> {
    if memory.namespace_pin()!=namespace.pin() || memory.parameter_scope()!=inputs.identity.parameter_scope() {
        return Err("actual ordinary Tool Memory belongs to another namespace or producer".into());
    }
    let now=i64::try_from(namespace.clock.now_unix_ms()?/1000)?;
    let expires=now.checked_add(90).ok_or("Tool Replay expiry overflow")?;
    let purpose=SharedExperiencePurposeV1::Replay {parameter_scope:inputs.identity.parameter_scope().into(),artifact_consumer:memory.consumer.agent_id().clone()};
    let mut uses=Vec::new();
    for (index,body) in inputs.bodies.iter().enumerate() {
        let label=format!("SOURCE-{index:02}");let key=format!("received-historical-tool-{index}-{}",body.digest());
        record(journal,&format!("{label}-INTENT.json"),&json!({"body_sha256":body.digest().to_string(),"stable_key":key,
            "observed_at_unix_seconds":now,"expires_at_unix_seconds":expires,"parameter_scope":inputs.identity.parameter_scope(),
            "consumer":memory.consumer.agent_id().as_str(),"consumer_workspace":memory.consumer.workspace_sha256().as_str(),
            "kind":"file_observation","meaning":"received original public bytes today; not historical execution attestation"}))?;
        progress["source_append_attempts"]=json!(index+1);
        let appended=memory.memory.append_source(&memory.access,&SourceDraft {scope:CognitiveScope::AgentPrivate,kind:LedgerSourceKind::FileObservation,
            event_key:key.clone(),content:body.original_bytes().to_vec(),observed_at_unix_seconds:now}).await;
        record(journal,&format!("{label}-APPEND-RETURN.json"),&json!({"original":appended.as_ref().ok(),"error":appended.as_ref().err().map(ToString::to_string)}))?;
        let citation=appended?;
        progress["memory_create_attempts"]=json!(index+1);
        let created=memory.memory.create_memory(&memory.access,&MemoryDraft {stable_key:key,revision:MemoryRevisionDraft {
            scope:CognitiveScope::AgentPrivate,content:std::str::from_utf8(body.original_bytes())?.into(),verification:MemoryVerification::Verified,
            lifecycle:MemoryLifecycleState::Active,valid_from_unix_seconds:now,valid_to_unix_seconds:Some(expires),citations:vec![citation]}}).await;
        record(journal,&format!("{label}-MEMORY-RETURN.json"),&json!({"original":created.as_ref().ok(),"error":created.as_ref().err().map(ToString::to_string)}))?;
        let created=created?;progress["replay_grant_attempts"]=json!(index+1);
        let granted=memory.memory.grant_shared_experience(&memory.access,&SharedExperienceGrantV1 {memory_id:created.id.memory_id,
            memory_revision:created.id.revision,consumer:memory.consumer.clone(),purpose:purpose.clone(),expires_at_unix_seconds:expires},0).await;
        record(journal,&format!("{label}-GRANT-RETURN.json"),&json!({"original":granted.as_ref().ok().map(usage_value),
            "error":granted.as_ref().err().map(ToString::to_string),"expected_revision":0,"retry_authorized":false}))?;
        uses.push(granted?);progress["complete_returned_grants"]=json!(uses.len());
    }
    namespace.check_current()?;Ok((purpose,uses))
}

pub async fn initialize_research_tool_state_v1(namespace:&ResearchLearningNamespaceV1,task:ResearchToolStateTaskV1) -> Result<ResearchToolStateResultV1> {
    initialize(namespace,task,None).await
}
pub async fn initialize_research_tool_state_batches_v1(namespace:&ResearchLearningNamespaceV1,task:ResearchToolStateBatchTaskV1) -> Result<ResearchToolStateResultV1> {
    initialize(namespace,task.task,Some(task.batch_sizes)).await
}
async fn initialize(namespace:&ResearchLearningNamespaceV1,task:ResearchToolStateTaskV1,batch_sizes:Option<Vec<usize>>) -> Result<ResearchToolStateResultV1> {
    let started=std::time::Instant::now();namespace.check_current()?;
    let operation=StableId::new(&task.operation_id)?;
    let directory=format!("tool-initialize-{}",Digest32::of_bytes(operation.as_str().as_bytes()));
    let journal=files::create_directory(&namespace._data,&directory)?;
    record(&journal,"TASK.json",&serde_json::to_value(&task)?)?;
    if let Some(sizes)=&batch_sizes {record(&journal,"EXPLICIT-BATCH-LAYOUT.json",&json!({"schema":"hepta.tool-batch-layout.v1","batch_sizes":sizes}))?;}
    let path=namespace.paths.data_directory.join(&directory);
    let mut progress=json!({"source_append_attempts":0,"memory_create_attempts":0,"replay_grant_attempts":0,"complete_returned_grants":0});
    let mut memory_owner=None;
    let returned:Result<Value>=async {
        let inputs=if batch_sizes.is_some() {ResearchToolStateInputsV1::read_batched(&task,&journal)?} else {ResearchToolStateInputsV1::read(&task,&journal)?};
        let batches=batch_sizes.as_deref().map(|sizes|batch_reception::prepare_batches(&inputs.bodies,sizes)).transpose()?;
        let root=AuthoredToolStateRootV1::initialize(&inputs.identity)?;
        files::write_new(&journal,"AUTHORED-TOOL-ROOT.json",root.payload())?;
        memory_owner=Some(namespace.create_tool_state_memory(&root,/*lifetime_ms*/120_000).await?);
        let memory=memory_owner.as_ref().ok_or("actual Tool Memory absent")?;
        let (purpose,uses)=if let Some(batches)=&batches {
            batch_reception::receive_batches(namespace,memory,&inputs.identity,batches,&journal,&mut progress).await?
        } else {receive(namespace,memory,&inputs,&journal,&mut progress).await?};
        let roles=namespace.tool_state_roles(/*lifetime_ms*/60_000)?;
        let mut publisher=namespace.create_tool_state_artifacts(&root)?;
        let initial=publisher.publish_authored_tool_root(&root)?;
        record(&journal,"ROOT-RETURN.json",&initial.report())?;initial.checked()?;
        let (mut prior,history)=publisher.cold_tool_state(&root,&inputs.config,&inputs.identity)?;
        let publisher=RefCell::new(publisher);let windows=inputs.windows.iter().collect::<Vec<_>>();
        let freeze=memory.memory.with_current_replay_sources_v1(&memory.consumer,&purpose,&uses,budget(),|live| {
            with_tool_state_source_v1(live,&mut prior,history.lineage(),(&publisher).into(),inputs.identity.parameter_scope(),&windows,
                |entry|roles.freeze(entry,&inputs.identity))
        }).await?;
        let source=freeze.outcome?;record(&journal,"FREEZE-RETURN.json",&json!({"original":source.outcome.report(),
            "memory_postcheck":freeze.source_postcheck.as_ref().err().map(ToString::to_string),
            "artifact_postcheck":source.artifact_postcheck.as_ref().err().map(ToString::to_string),
            "dataset_postcheck":source.dataset_postcheck.as_ref().err().map(ToString::to_string),"cost":source.cost}))?;
        freeze.source_postcheck?;source.artifact_postcheck?;source.dataset_postcheck?;
        let frozen=source.outcome.checked()?;
        let updated=update_policy_tool_state_v1(PolicyToolStateSourcePlanV1 {memory:&memory.memory,consumer:&memory.consumer,purpose:&purpose,uses:&uses,
            artifact:&mut prior,lineage:history.lineage(),artifact_owner:(&publisher).into(),windows:&windows,frozen},
            &inputs.config,&inputs.identity,PolicyToolStateModeV1::Migrate,&memory.admin,&namespace.clock,LearningModelAttemptV1 {
                transaction_id:operation.clone(),model_lease_id:format!("tool-model-{}",Digest32::of_bytes(operation.as_str().as_bytes())),
                directory:path.join("initial-model-update"),lease_lifetime_ms:60_000,replay_budget:budget(),
            }).await;
        record(&journal,"MODEL-RETURN.json",&json!({"original":updated.as_ref().ok().map(|r|r.report()),
            "error":updated.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?;
        let updated=updated?;let complete=updated.checked_completion(&inputs.config)?;
        let expected_payload=complete.artifact().to_vec();
        let published=memory.memory.with_current_replay_sources_v1(&memory.consumer,&purpose,&uses,budget(),|live| {
            with_tool_state_source_v1(live,&mut prior,history.lineage(),(&publisher).into(),inputs.identity.parameter_scope(),&windows,|entry| {
                frozen.with_current(entry,|current| -> Result<_> {
                    let (artifact,producer)=publisher.try_borrow().map_err(|_|"sole Tool publisher is busy")?.next_tool_artifact_ids(&history)?;
                    let material=updated.prepare_artifact(current,&inputs.config,&namespace.clock,artifact,producer)?;
                    publish_derived_tool_state_v1(&publisher,&root,&history,&material,&inputs.config,&inputs.identity,current)
                })
            })
        }).await?;
        let source=published.outcome?;let roles=source.outcome?;let captured=roles.outcome;
        record(&journal,"DERIVED-RETURN.json",&json!({"original":captured.as_ref().ok().map(|v|v.report()),
            "error":captured.as_ref().err().map(ToString::to_string),"memory_postcheck":published.source_postcheck.as_ref().err().map(ToString::to_string),
            "artifact_postcheck":source.artifact_postcheck.as_ref().err().map(ToString::to_string),"dataset_postcheck":source.dataset_postcheck.as_ref().err().map(ToString::to_string),
            "role_postcheck":roles.source_and_role_postcheck.as_ref().err().map(ToString::to_string),"cost":source.cost,"retry_authorized":false}))?;
        published.source_postcheck?;source.artifact_postcheck?;source.dataset_postcheck?;roles.source_and_role_postcheck?;
        let captured=captured?;captured.checked()?;drop(publisher);drop(uses);drop(purpose);
        let original_cut=memory.memory.current_anchor().await?;
        memory_owner.take().ok_or("original Memory owner absent before close")?.close().await?;
        memory_owner=Some(namespace.open_tool_state_memory(&root).await?);
        let memory=memory_owner.as_ref().ok_or("actual cold Memory owner absent")?;
        let restored_cut=memory.memory.current_anchor().await?;
        record(&journal,"MEMORY-COLD-RETURN.json",&json!({"original_cut":original_cut,"restored_cut":restored_cut,
            "new_grants_issued":0,"same_retained_independent_floor":true}))?;
        if restored_cut!=original_cut {return Err("ordinary cold Memory differs from its retained original cut".into());}
        let cold=RefCell::new(namespace.open_tool_state_artifacts(&root)?);
        let (mut current,history)=cold.borrow().cold_tool_state(&root,&inputs.config,&inputs.identity)?;
        let recovered=memory.read_original_tool_state_sources(&history,budget()).await;
        record(&journal,"SOURCE-COLD-READ-RETURN.json",&json!({"original":recovered.as_ref().ok().map(|value|value.report()),
            "error":recovered.as_ref().err().map(ToString::to_string),"retry_authorized":false}))?;
        let recovered=recovered?;let (purpose,uses)=recovered.checked()?;
        let read=memory.memory.with_current_replay_sources_v1(&memory.consumer,purpose,uses,budget(),|live| {
            with_tool_state_source_v1(live,&mut current,history.lineage(),(&cold).into(),inputs.identity.parameter_scope(),&windows,|entry| -> Result<_> {
                entry.check_current()?;
                if entry.prior_payload()!=expected_payload {return Err("ordinary cold source differs from complete actual returned payload".into());}
                Ok(Digest32::of_bytes(entry.prior_payload()).to_string())
            })
        }).await?;
        let source=read.outcome?;let payload=source.outcome;
        record(&journal,"COLD-RETURN.json",&json!({"payload":payload.as_ref().ok(),"error":payload.as_ref().err().map(ToString::to_string),
            "memory_postcheck":read.source_postcheck.as_ref().err().map(ToString::to_string),"artifact_postcheck":source.artifact_postcheck.as_ref().err().map(ToString::to_string),
            "dataset_postcheck":source.dataset_postcheck.as_ref().err().map(ToString::to_string),"cost":source.cost,"full_history":history.report()}))?;
        read.source_postcheck?;source.artifact_postcheck?;source.dataset_postcheck?;
        let mut output=json!({"complete_payload_sha256":payload?,"complete_payload_bytes":expected_payload.len(),
            "complete_payload_utf8":std::str::from_utf8(&expected_payload)?,"complete_manifest_sha256":history.leaf().manifest_digest.to_string(),
            "payload_scope":"complete original bytes matched inside the actual cold current-source read; this return is not a subsequent use lease",
            "generation":history.leaf().manifest.generation.get(),
            "original_model_update":updated.report(),"original_publication":captured.report(),"actual_source_count":uses.len(),
            "actual_window_count":windows.len(),"current_uses":uses.iter().map(usage_value).collect::<Vec<_>>(),
            "original_cold_source_read":recovered.report(),
            "cold_mode":"same Rust process; original owners and all old use values dropped, full history/payload reopened, exact grants reconstructed only by actual current store reads"});
        if batches.is_some() {output["actual_source_body_count"]=json!(inputs.bodies.len());output["actual_replay_grant_count"]=json!(uses.len());}
        Ok(output)
    }.await;
    let namespace_post=namespace.check_current().map_err(|error|error.to_string());
    let closed=match memory_owner.take() {Some(memory)=>memory.close().await.map_err(|error|error.to_string()),None=>Ok(())};
    let completion=match (&returned,&namespace_post,&closed) {(Ok(_),Ok(()),Ok(()))=>Ok(()),_=>Err(format!("ordinary Tool entry: {}; namespace: {namespace_post:?}; close: {closed:?}",returned.as_ref().err().map(ToString::to_string).unwrap_or_default()))};
    let mut receipt=json!({"schema":"hepta.ordinary-tool-state-initialization-result.v1","namespace_pin":namespace.pin(),"original_command":task,
        "original_result":returned.as_ref().ok(),"original_error":returned.as_ref().err().map(ToString::to_string),"progress":progress,
        "namespace_postcheck":namespace_post,"memory_close":closed,"completion":completion,"total_elapsed_nanos":started.elapsed().as_nanos(),
        "new_tool_executions":0,"neural_forwards":0,"historical_execution_custody":false,"native_dataset_v3":false,
        "independent_goal_error_labels":0,"independent_science_n":0,"adoption":"NO_ADOPTION","retry_authorized":false});
    if let Some(sizes)=batch_sizes {receipt["schema"]=json!("hepta.ordinary-tool-state-batch-initialization-result.v1");receipt["original_batch_sizes"]=json!(sizes);}
    record(&journal,"RESULT.json",&receipt)?;Ok(ResearchToolStateResultV1 {receipt,completion})
}

#[cfg(test)]
#[path="research_tool_state_entry_tests.rs"]
mod tests;
