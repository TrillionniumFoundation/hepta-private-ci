//! Explicit ordinary commands over an existing Tool Memory owner. No command
//! creates a root, source, Artifact, learning child or historical execution.
use super::*;
use crate::authored_tool_state_root::AuthoredToolStateRootV1;
use crate::cell_semantic_process::read_pinned;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::{SharedExperiencePurposeV1,SharedReplayConsumerBudgetV1};
use codex_hepta_types::StableId;
use serde_json::{Value,json};
use std::collections::BTreeSet;

#[derive(Clone,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchRetainedSourcePinV1 {pub policy_id:String,pub revision:u64}
#[derive(Clone,Deserialize,Serialize)]
#[serde(tag="action",rename_all="snake_case",deny_unknown_fields)]
pub enum ResearchRetainedToolActionV1 {
    Retain {retention_key:String,sources:Vec<ResearchRetainedSourcePinV1>,retain_until_unix_seconds:i64},
    Read {retention_key:String,request_key:String,lifetime_ms:u64},
}
#[derive(Clone,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchRetainedToolTaskV1 {
    pub operation_id:String,pub host_config:ResearchToolOriginalReferenceV1,pub request:ResearchRetainedToolActionV1,
}
pub struct ResearchRetainedToolResultV1 {receipt:Value,completion:std::result::Result<(),String>}
impl ResearchRetainedToolResultV1 {
    pub fn receipt(&self) -> &Value {&self.receipt}
    pub fn completion(&self) -> std::result::Result<(),&str> {self.completion.as_ref().map(|()|()).map_err(String::as_str)}
}
fn save(journal:&File,name:&str,value:&Value) -> Result<()> {files::write_new(journal,name,&serde_json::to_vec(value)?)?;Ok(())}

pub async fn execute_research_retained_tool_v1(namespace:&ResearchLearningNamespaceV1,task:ResearchRetainedToolTaskV1) -> Result<ResearchRetainedToolResultV1> {
    let started=std::time::Instant::now();namespace.check_current()?;
    let operation=StableId::new(&task.operation_id)?;
    let journal=files::create_directory(&namespace._data,&format!("tool-retention-{}",Digest32::of_bytes(operation.as_str().as_bytes())))?;
    save(&journal,"TASK.json",&serde_json::to_value(&task)?)?;
    let mut progress=json!({});let mut memory_owner=None;
    let returned:Result<Value>=async {
        if !task.host_config.path.is_absolute() {return Err("absolute pinned original Tool configuration required".into());}
        let raw=read_pinned(&task.host_config.path,task.host_config.sha256.parse()?,128*1024)?;
        files::write_new(&journal,"HOST-CONFIG.json",&raw)?;
        let (_config,identity)=tool_entry::tool_host_profile(&raw)?;
        let root=AuthoredToolStateRootV1::initialize(&identity)?;
        // Reconstruct expected authored bytes only, then open existing owners.
        // Missing/mismatched Memory custody is never repaired with new genesis.
        memory_owner=Some(namespace.open_tool_state_memory(&root).await?);
        let memory=memory_owner.as_ref().ok_or("original Tool Memory absent")?;
        match &task.request {
            ResearchRetainedToolActionV1::Retain {retention_key,sources,retain_until_unix_seconds}=> {
                if !(1..=16).contains(&sources.len()) {return Err("one complete bounded set of original grant references required".into());}
                let pins=sources.iter().map(|source|Ok((source.policy_id.parse::<Sha256Digest>()?,source.revision))).collect::<Result<Vec<_>>>()?;
                if pins.iter().any(|(_,revision)|*revision==0) || pins.iter().map(|(id,_)|id).collect::<BTreeSet<_>>().len()!=pins.len() {
                    return Err("distinct exact original policy revisions required".into());
                }
                let purpose=SharedExperiencePurposeV1::Replay {parameter_scope:memory.parameter_scope().into(),artifact_consumer:memory.consumer.agent_id().clone()};
                // This existing wrapper performs actual Host and current SQL
                // reads. Its legacy name does not supply a GoalError label.
                let uses=memory.memory.read_observed_goal_error_grants(&memory.consumer,&purpose,&pins).await?;
                let sources=uses.iter().map(|usage|Ok(json!({"full_identity":usage.retention_identity_v1()?,"memory":usage.memory(),
                    "consumer":usage.consumer().agent_id(),"workspace":usage.consumer().workspace_sha256(),"original_expires_at":usage.expires_at_unix_seconds()})))
                    .collect::<Result<Vec<_>>>()?;
                save(&journal,"ORIGINAL-SOURCES.json",&json!({"original_grants":sources,"public_tool_body_count":null}))?;
                let (prepared,preparation)=namespace.prepare_retained_tool_history_v1(memory,&uses,retention_key,*retain_until_unix_seconds).await?.into_parts();
                progress["preparation"]=preparation.clone();save(&journal,"PREPARATION-RETURN.json",&preparation)?;
                let mut retained=prepared?;let result=retained.retain(namespace,memory,&uses).await?;
                progress["original_retention_return"]=result.clone();save(&journal,"RETENTION-RETURN.json",&result)?;
                if result["completed_retention"]!=true {return Err("original retention returned; checked completion refused".into());}
                retained.check_control(namespace,memory).await?;
                Ok(json!({"retention_key":retention_key,"historical_pin":retained.historical_pin()?,"original_grant_count":uses.len(),
                    "original_retention_return":result,"future_use_granted":false}))
            }
            ResearchRetainedToolActionV1::Read {retention_key,request_key,lifetime_ms}=> {
                let retained=namespace.open_retained_tool_history_v1(memory,retention_key).await?;
                let result=retained.read_original_bodies_v1(namespace,memory,request_key,*lifetime_ms,SharedReplayConsumerBudgetV1 {
                    maximum_content_bytes:4*1024*1024,maximum_elapsed_micros:15_000_000}).await?;
                progress["original_use_return"]=result.clone();save(&journal,"USE-RETURN.json",&result)?;
                if result["completed_read"]!=true {return Err("original U return retained; checked completion refused".into());}Ok(result)
            }
        }
    }.await;
    let namespace_post=namespace.check_current().map_err(|error|error.to_string());
    let closed=match memory_owner.take() {Some(memory)=>memory.close().await.map_err(|error|error.to_string()),None=>Ok(())};
    let mut completion=match (&returned,&namespace_post,&closed) {(Ok(_),Ok(()),Ok(()))=>Ok(()),_=>Err(format!("retained Tool command: {}; namespace={namespace_post:?}; close={closed:?}",returned.as_ref().err().map(ToString::to_string).unwrap_or_default()))};
    let original=json!({"schema":"hepta.ordinary-retained-tool-result.v1","namespace_pin":namespace.pin(),"original_task":task,
        "original_result":returned.as_ref().ok(),"original_error":returned.as_ref().err().map(ToString::to_string),"progress":progress,
        "namespace_postcheck":namespace_post,"memory_close":closed,"completion":completion,"total_elapsed_nanos":started.elapsed().as_nanos(),
        "elapsed_scope":"task method; excludes outer command decode and namespace open","new_original_source_grants":0,"new_tool_executions":0,
        "model_updates":0,"independent_goal_error_labels":0,"independent_science_n":0,"adoption":"NO_ADOPTION","future_use_granted":false});
    let archive=save(&journal,"RESULT.json",&original);
    if let Err(error)=&archive {completion=Err(format!("original command return retained; result archive failed: {error}"));}
    Ok(ResearchRetainedToolResultV1 {receipt:json!({"original":original,"result_archive_error":archive.err().map(|e|e.to_string())}),completion})
}
