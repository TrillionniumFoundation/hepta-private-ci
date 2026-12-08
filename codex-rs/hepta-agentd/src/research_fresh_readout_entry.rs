//! Ordinary research command: original program Memory -> native Dataset ->
//! explicit Replay/ModelUpdate -> new full readout. No forward or program retry.
use crate::{AuthoredGoalErrorRootV1,ResearchLearningNamespaceV1,RegisteredSoftwareOutcomeOwnerV1,
    ObservedGoalErrorEvaluatorV1,SemanticPredictionResultV1 as Result};
use crate::registered_software_outcome::fresh::{self,FreshGoalErrorFitPlanV1,FreshGoalErrorReferenceV1,FreshGoalErrorTrainingAttemptV1};
use crate::cell_semantic_process::{read_pinned,write_new};
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_types::{Digest32,StableId};
use serde::{Deserialize,Serialize};
use std::fs::File;
use std::path::PathBuf;
use std::sync::Arc;
#[path="research_fresh_readout_publication.rs"]
mod publication;

#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchOriginalReceptionReferenceV1 {pub path:PathBuf,pub sha256:String}
#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchFreshReadoutTaskV1 {
    pub directory:PathBuf,pub authored_root:PathBuf,pub authored_root_sha256:String,
    pub objective_sha256:String,pub snapshot_id:String,pub attempt_id:String,pub model_lease_id:String,
    pub original_receptions:Vec<ResearchOriginalReceptionReferenceV1>,
    pub steps:u32,pub requested_learning_rate:f64,pub l2:f64,pub maximum_numerical_elapsed_micros:u64,
    pub model_lease_lifetime_ms:u64,pub maximum_source_bytes:u64,pub maximum_source_elapsed_micros:u64,
}
pub struct ResearchFreshReadoutResultV1 {receipt:serde_json::Value,completion:std::result::Result<(),String>}
impl ResearchFreshReadoutResultV1 {
    pub fn receipt(&self) -> &serde_json::Value {&self.receipt}
    pub fn completion(&self) -> std::result::Result<(),&str> {self.completion.as_ref().map(|()|()).map_err(String::as_str)}
}

pub(crate) fn reference(value:&ResearchOriginalReceptionReferenceV1) -> Result<FreshGoalErrorReferenceV1> {
    if !value.path.is_absolute() {return Err("absolute original native reception required".into());}
    let bytes=read_pinned(&value.path,value.sha256.parse()?,4*1024*1024)?;
    let mut remaining=bytes.strip_prefix(b"hepta.agentd.native-program-feedback-reception.v1\0").ok_or("native reception domain differs")?;
    let mut parts=Vec::new();
    for _ in 0..9 {
        let len=usize::try_from(u64::from_le_bytes(remaining.get(..8).ok_or("reception frame absent")?.try_into()?))?;
        remaining=&remaining[8..];parts.push(remaining.get(..len).ok_or("reception frame incomplete")?);remaining=&remaining[len..];
    }
    if !remaining.is_empty() {return Err("native reception has extra source frames".into());}
    let index:serde_json::Value=serde_json::from_slice(parts[1])?;
    let content=index["content"].as_str().ok_or("original Memory index content absent")?;
    let digest=Digest32::of_bytes(content.as_bytes());
    if index["content_sha256"]!=digest.to_string() {return Err("original Memory index digest differs".into());}
    Ok(FreshGoalErrorReferenceV1 {memory_id:index["id"]["memory_id"].as_str().ok_or("original Memory identity absent")?.try_into()?,
        revision:index["id"]["revision"].as_u64().ok_or("original Memory revision absent")?,content_digest:digest})
}

pub async fn train_research_fresh_readout_v1(namespace:&ResearchLearningNamespaceV1,task:ResearchFreshReadoutTaskV1) -> Result<ResearchFreshReadoutResultV1> {
    train(namespace,task,false).await
}
pub async fn train_publish_research_fresh_readout_v1(namespace:&ResearchLearningNamespaceV1,task:ResearchFreshReadoutTaskV1) -> Result<ResearchFreshReadoutResultV1> {
    train(namespace,task,true).await
}
async fn train(namespace:&ResearchLearningNamespaceV1,task:ResearchFreshReadoutTaskV1,publish:bool) -> Result<ResearchFreshReadoutResultV1> {
    let started=std::time::Instant::now();namespace.learning()?;
    if !task.directory.is_absolute() || !task.authored_root.is_absolute() || !(1..=16).contains(&task.original_receptions.len()) {
        return Err("explicit bounded original source set and new training path required".into());
    }
    let root=AuthoredGoalErrorRootV1::from_original_bytes(&read_pinned(&task.authored_root,task.authored_root_sha256.parse()?,128*1024)?,task.authored_root_sha256.parse()?)?;
    let references=task.original_receptions.iter().map(reference).collect::<Result<Vec<_>>>()?;
    let plan=FreshGoalErrorFitPlanV1 {steps:task.steps,requested_learning_rate:task.requested_learning_rate,
        l2:task.l2,maximum_elapsed_micros:task.maximum_numerical_elapsed_micros};
    plan.validate()?;
    // No new Dataset proof, Replay or ModelUpdate exists during this complete
    // image read. Old PROGRAM facts use their existing recorded-owner API;
    // namespace, credential and Memory expiry are never extended here.
    let prepared_runtime=fresh::PreparedFreshGoalErrorRuntimeV1::capture()?;
    let runtime_preparation_completed_original_unix_ms=namespace.clock().now_unix_ms()?;
    let memory=namespace.open_readout_memory(&root).await?;
    let outcome:Result<serde_json::Value>=async {
        let owner=Arc::new(RegisteredSoftwareOutcomeOwnerV1::new(memory.memory.clone(),memory.access.clone(),namespace.learning()?,
            Arc::new(namespace.observer(60_000)?),namespace.clock())?);
        let freeze=DatasetFreezePlanV2 {snapshot_id:StableId::new(&task.snapshot_id)?,objective_digest:task.objective_sha256.parse()?,
            inclusion_policy_digest:Digest32::of_bytes(fresh::RECIPE.as_bytes())};
        let evaluator=namespace.evaluator(freeze.clone(),60_000)?;
        let payload=owner.fresh_snapshot_payload(&freeze).await?;
        prepared_runtime.require_same_process()?;
        let signed=evaluator.sign_original_snapshot(&payload,namespace.clock().now_unix_ms()?)?;
        let dataset=owner.prepare_fresh_dataset(root,freeze,&signed,&references).await?;
        let captured=fresh::train_fresh_goal_error_v1(&dataset,&plan,&memory.consumer,&memory.admin,FreshGoalErrorTrainingAttemptV1 {
                attempt_id:task.attempt_id.clone(),model_lease_id:task.model_lease_id.clone(),directory:task.directory.clone(),lease_lifetime_ms:task.model_lease_lifetime_ms,
                replay_budget:SharedReplayConsumerBudgetV1 {maximum_content_bytes:task.maximum_source_bytes,maximum_elapsed_micros:task.maximum_source_elapsed_micros},
            },prepared_runtime).await?;
        let checked=captured.checked_original().map(|model|model.digest().to_string()).map_err(|error|error.to_string());
        let publication=if publish {Some(publication::publish(namespace,&dataset,&captured,&memory.consumer,
            SharedReplayConsumerBudgetV1 {maximum_content_bytes:task.maximum_source_bytes,maximum_elapsed_micros:task.maximum_source_elapsed_micros},&task.directory).await)} else {None};
        Ok(serde_json::json!({"native_dataset_sha256":dataset.native_receipt().snapshot.dataset_digest.to_string(),
            "dataset_sha256":dataset.digest().to_string(),"actual_training_rows":dataset.row_count(),"original_return":captured.report(),
            "original_return_sha256":captured.archive_digest().map(|digest|digest.to_string()),"archive_error":captured.archive_error(),
            "checked_original":checked,"returned_readout_sha256":captured.returned_model().map(|model|model.digest().to_string()),
            "publication_requested":publish,"publication":publication.as_ref().and_then(|value|value.as_ref().ok()),
            "publication_error":publication.as_ref().and_then(|value|value.as_ref().err()).map(ToString::to_string)}))
    }.await;
    let current=namespace.learning().map(|_|()).map_err(|error|error.to_string());
    let close=memory.close().await.map_err(|error|error.to_string());
    let completion=match (&outcome,&current,&close) {
        (Ok(value),Ok(()),Ok(())) if value["checked_original"]["Ok"].is_string() && (!publish || value["publication"]["complete"]==true)=>Ok(()),
        _=>Err(format!("fresh fit: {}; namespace: {current:?}; Memory close: {close:?}",outcome.as_ref().err().map(ToString::to_string).unwrap_or_else(||"original return retained; checked completion refused".into()))),
    };
    let receipt=serde_json::json!({"schema":"hepta.research-fresh-readout-result.v1","namespace_pin":namespace.pin(),"original_command":task,
        "fit":outcome.as_ref().ok(),"error":outcome.as_ref().err().map(ToString::to_string),"namespace_postcheck":current,"memory_close":close,
        "completion":completion,"total_elapsed_nanos":started.elapsed().as_nanos(),"new_encoder_forwards":0,"program_reexecutions":0,
        "runtime_preparation_completed_original_unix_ms":runtime_preparation_completed_original_unix_ms,
        "independent_science_n":0,"adoption":"NO_ADOPTION"});
    if task.directory.is_dir() {write_new(&task.directory.join("NORMAL-RESULT.json"),&serde_json::to_vec(&receipt)?)?;File::open(&task.directory)?.sync_all()?;}
    Ok(ResearchFreshReadoutResultV1 {receipt,completion})
}

pub fn recover_research_fresh_readout_v1(directory:&std::path::Path,expected_return:Digest32) -> Result<serde_json::Value> {
    let (model,original)=fresh::recover_fresh_readout_original_v1(directory,expected_return)?;
    Ok(serde_json::json!({"schema":"hepta.research-fresh-readout-cold-original.v1","original_return_sha256":expected_return.to_string(),
        "readout_sha256":model.digest().to_string(),"readout_bytes":model.payload().len(),"exact_metadata":serde_json::from_slice::<serde_json::Value>(&model.metadata_bytes()?)?,
        "original_model_postcheck_error":original["model_postcheck_error"],"original_dataset_postcheck_error":original["dataset_postcheck_error"],
        "original_source_postcheck_error":original["source_postcheck_error"],"original_numerical_progress":original["numerical_progress"],
        "new_forwards":0,"program_executions":0,"training_steps_executed_by_recovery":0,"current_use_authority":false,"adoption":"NO_ADOPTION"}))
}
