//! Ordinary complete-parent continuation. This command consumes already
//! executed native software observations; it never replays their programs.
//! Every returned signature/grant/fit/ACK is retained before later checks.
use crate::{AuthoredGoalErrorRootV1,ObservedGoalErrorEvaluatorV1,RegisteredSoftwareOutcomeOwnerV1,
    ResearchFreshReadoutTaskV1,ResearchLearningNamespaceV1,ResearchReadoutSourceSessionPlanV2,
    SemanticPredictionResultV1 as Result};
use crate::registered_software_outcome::fresh::{self,FreshGoalErrorFitPlanV1,FreshGoalErrorReferenceV1,
    PreparedFreshGoalErrorRuntimeV1,ReadoutSourceSessionRecoveryPinsV2};
use crate::research_learning_namespace::{ResearchReadoutMemoryV1,publish_continued_readout_v2};
use crate::cell_semantic_process::{read_pinned,write_new};
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_types::{Digest32,StableId};
use serde::{Deserialize,Serialize};
use std::cell::RefCell;
use std::fs::File;
use std::os::unix::fs::DirBuilderExt;
use std::path::Path;
use std::sync::Arc;

#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchContinuedReadoutParentV2 {
    pub payload_sha256:String,pub readout_sha256:String,pub full_manifest_sha256:String,pub native_dataset_sha256:String,
    pub session_id:String,pub source_intent_sha256:String,pub source_return_sha256:String,
}
#[derive(Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchContinuedReadoutTaskV2 {
    /// The original model_lease_id names the NEW ModelUpdate, never ModelUse.
    pub training:ResearchFreshReadoutTaskV1,pub parent:ResearchContinuedReadoutParentV2,
    pub next_source_session:ResearchReadoutSourceSessionPlanV2,pub model_use_lease_id:String,
}
pub struct ResearchContinuedReadoutResultV2 {receipt:serde_json::Value,completion:std::result::Result<(),String>}
impl ResearchContinuedReadoutResultV2 {
    pub fn receipt(&self) -> &serde_json::Value {&self.receipt}
    pub fn completion(&self) -> std::result::Result<(),&str> {self.completion.as_ref().map(|()|()).map_err(String::as_str)}
}

fn stage(directory:&Path,label:&str,stages:&mut serde_json::Value,value:serde_json::Value) -> Result<()> {
    stages[label]=value;
    write_new(&directory.join(format!("NORMAL-{label}.json")),&serde_json::to_vec(&stages[label])?)?;
    File::open(directory)?.sync_all()?;Ok(())
}

pub async fn continue_publish_research_readout_v2(namespace:&ResearchLearningNamespaceV1,task:ResearchContinuedReadoutTaskV2)
    -> Result<ResearchContinuedReadoutResultV2> {
    let started=std::time::Instant::now();namespace.learning()?;
    let training=&task.training;
    if !training.directory.is_absolute() || !training.authored_root.is_absolute() || !(2..=16).contains(&training.original_receptions.len())
        || !(1..=120).contains(&task.next_source_session.maximum_lifetime_seconds)
        || !(1..=60_000).contains(&training.model_lease_lifetime_ms)
        || !(1..=30_000_000).contains(&training.maximum_source_elapsed_micros) || training.maximum_source_bytes==0
        || training.maximum_numerical_elapsed_micros>5_000_000 || task.parent.session_id==task.next_source_session.session_id
        || task.model_use_lease_id==training.model_lease_id {
        return Err("explicit cumulative gen3 request, distinct bounded authorizations and original 5-second numerical cap required".into());
    }
    for id in [&training.snapshot_id,&training.attempt_id,&training.model_lease_id,&task.model_use_lease_id,
        &task.parent.session_id,&task.next_source_session.session_id] {StableId::new(id.as_str())?;}
    let pins=ReadoutSourceSessionRecoveryPinsV2 {session_id:StableId::new(&task.parent.session_id)?,
        signed_intent_sha256:task.parent.source_intent_sha256.parse()?,original_return_sha256:task.parent.source_return_sha256.parse()?};
    let parent_pins=[task.parent.payload_sha256.parse::<Digest32>()?,task.parent.readout_sha256.parse()?,
        task.parent.full_manifest_sha256.parse()?,task.parent.native_dataset_sha256.parse()?];
    let root=AuthoredGoalErrorRootV1::from_original_bytes(&read_pinned(&training.authored_root,training.authored_root_sha256.parse()?,128*1024)?,training.authored_root_sha256.parse()?)?;
    let references=training.original_receptions.iter().map(crate::research_fresh_readout_entry::reference).collect::<Result<Vec<_>>>()?;
    let plan=FreshGoalErrorFitPlanV1 {steps:training.steps,requested_learning_rate:training.requested_learning_rate,l2:training.l2,
        maximum_elapsed_micros:training.maximum_numerical_elapsed_micros};plan.validate()?;
    std::fs::DirBuilder::new().mode(0o700).create(&training.directory)?;
    write_new(&training.directory.join("NORMAL-INTENT.json"),&serde_json::to_vec(&task)?)?;
    File::open(&training.directory)?.sync_all()?;
    let mut stages=serde_json::json!({});let mut memory_close:Option<std::result::Result<(),String>>=None;
    let outcome:Result<()>=async {
        // Full image hashing precedes every NEW source/Dataset signature.
        // This same FD/PID is kept alive through actual warm fitting.
        let runtime=PreparedFreshGoalErrorRuntimeV1::capture()?;
        stage(&training.directory,"RUNTIME-PREFLIGHT",&mut stages,serde_json::from_slice(runtime.original_receipt_bytes())?)?;
        let memory=namespace.open_readout_memory(&root).await?;
        let returned=run(namespace,&task,&root,&references,&plan,&pins,parent_pins,&memory,runtime,&mut stages).await;
        memory_close=Some(memory.close().await.map_err(|error|error.to_string()));returned
    }.await;
    let namespace_postcheck=namespace.learning().map(|_|()).map_err(|error|error.to_string());
    let mut completion=if outcome.is_ok() && namespace_postcheck.is_ok() && matches!(memory_close,Some(Ok(()))) {Ok(())}
        else {Err(format!("continued command: {}; namespace: {namespace_postcheck:?}; Memory close: {memory_close:?}",
            outcome.as_ref().err().map(ToString::to_string).unwrap_or_else(||"returned originals retained; completion refused".into())))};
    let mut receipt=serde_json::json!({"schema":"hepta.research-continued-readout-result.v2","namespace_pin":namespace.pin(),"original_command":task,
        "stages":stages,"error":outcome.as_ref().err().map(ToString::to_string),"namespace_postcheck":namespace_postcheck,"memory_close":memory_close,
        "completion":completion,"elapsed_before_normal_archive_nanos":started.elapsed().as_nanos(),"new_encoder_forwards":0,"program_reexecutions":0,
        "parameter_start":"complete original gen2 weights and bias; never fresh zero","new_artifact_generation":3,
        "independent_science_n":0,"historical_authority_extended":false,"selected_action_changed":false,"adoption":"NO_ADOPTION"});
    let archive=(|| -> Result<()> {write_new(&training.directory.join("NORMAL-RESULT.json"),&serde_json::to_vec(&receipt)?)?;
        File::open(&training.directory)?.sync_all()?;Ok(())})();
    if let Err(error)=archive {
        receipt["normal_archive_error"]=serde_json::json!(error.to_string());
        completion=Err(format!("original command result retained; normal archive failed: {error}"));receipt["completion"]=serde_json::json!(completion);
    }
    receipt["elapsed_through_normal_archive_nanos"]=serde_json::json!(started.elapsed().as_nanos());
    Ok(ResearchContinuedReadoutResultV2 {receipt,completion})
}

async fn run(namespace:&ResearchLearningNamespaceV1,task:&ResearchContinuedReadoutTaskV2,root:&AuthoredGoalErrorRootV1,
    references:&[FreshGoalErrorReferenceV1],plan:&FreshGoalErrorFitPlanV1,pins:&ReadoutSourceSessionRecoveryPinsV2,parent_pins:[Digest32;4],
    memory:&ResearchReadoutMemoryV1,runtime:PreparedFreshGoalErrorRuntimeV1,stages:&mut serde_json::Value) -> Result<()> {
    let training=&task.training;let directory=&training.directory;
    let budget=||SharedReplayConsumerBudgetV1 {maximum_content_bytes:training.maximum_source_bytes,maximum_elapsed_micros:training.maximum_source_elapsed_micros};
    let outcomes=Arc::new(RegisteredSoftwareOutcomeOwnerV1::new(memory.memory.clone(),memory.access.clone(),namespace.learning()?,
        Arc::new(namespace.observer(60_000)?),namespace.clock())?);
    let artifacts=RefCell::new(namespace.open_readout_artifacts(root)?);
    let (expected_bytes,expected_payload,expected_manifest,expected_head)={
        let cold={let actual=artifacts.try_borrow().map_err(|_|"actual publisher borrowed before cold parent read")?;actual.load_current_fresh_readout()?};
        if [cold.payload_digest(),cold.readout_digest(),cold.manifest_digest(),cold.native_dataset_digest()?]!=parent_pins {
            return Err("actual full gen2 parent differs from retained command pins".into());
        }
        let prepared=cold.prepare_continued_source_session_v3(&artifacts,&outcomes,memory,pins,&task.next_source_session).await?;
        runtime.require_same_process()?;
        let evaluator=namespace.readout_source_evaluator(task.next_source_session.maximum_lifetime_seconds*1000)?;
        let signed=evaluator.authorize(prepared)?;
        stage(directory,"SOURCE-SIGNATURE",stages,serde_json::json!({"complete_original_signing_bytes":signed.original.signing_bytes(),
            "original_signature":signed.original.signature.to_vec(),"evidence_id":signed.original.evidence_id.as_str(),
            "payload_sha256":signed.original.payload_digest.to_string(),"original_archive_error":signed.original_archive.as_ref().err().map(ToString::to_string),
            "admission_error":signed.admission.as_ref().err().map(ToString::to_string),"elapsed_nanos":signed.elapsed_nanos}))?;
        signed.original_archive?;let issued=signed.admission?.issue_replay().await?;
        stage(directory,"PARENT-SOURCE-GRANTS",stages,serde_json::json!({"original_return":issued.original_return,
            "archive_error":issued.original_archive.as_ref().err().map(ToString::to_string),"admission_error":issued.admission.as_ref().err().map(ToString::to_string)}))?;
        issued.original_archive?;let issued=issued.admission?;
        let freeze=DatasetFreezePlanV2 {snapshot_id:StableId::new(&training.snapshot_id)?,objective_digest:training.objective_sha256.parse()?,
            inclusion_policy_digest:Digest32::of_bytes(fresh::RECIPE.as_bytes())};
        let evaluator=namespace.evaluator(freeze.clone(),60_000)?;
        let payload=outcomes.fresh_snapshot_payload(&freeze).await?;runtime.require_same_process()?;
        let signed=evaluator.sign_original_snapshot(&payload,namespace.clock().now_unix_ms()?)?;
        stage(directory,"DATASET-SIGNATURE",stages,serde_json::json!({"complete_original_signing_bytes":signed.signing_bytes(),
            "original_signature":signed.signature.to_vec(),"evidence_id":signed.evidence_id.as_str(),"payload_sha256":signed.payload_digest.to_string()}))?;
        let dataset=outcomes.prepare_fresh_dataset(root.clone(),freeze,&signed,references).await?;
        let prepared=fresh::PreparedContinuedReadoutSourcesV2::prepare(&dataset,&issued,memory,&training.attempt_id).await?;
        let sources=prepared.issue_new_sources(directory.clone()).await?;
        stage(directory,"CUMULATIVE-SOURCE-GRANTS",stages,serde_json::json!({"original_return":sources.original_return,
            "archive_error":sources.archive.as_ref().err().map(ToString::to_string),"admission_error":sources.admission.as_ref().err().map(ToString::to_string)}))?;
        sources.archive?;let sources=sources.admission?;
        let captured=fresh::train_continued_goal_error_v2(&sources,plan,fresh::ContinuedReadoutTrainingAttemptV2 {attempt_id:training.attempt_id.clone(),
            model_use_lease_id:task.model_use_lease_id.clone(),model_update_lease_id:training.model_lease_id.clone(),lease_lifetime_ms:training.model_lease_lifetime_ms,replay_budget:budget()},runtime).await?;
        stage(directory,"FIT",stages,serde_json::json!({"native_dataset_sha256":dataset.native_receipt().snapshot.dataset_digest.to_string(),
            "actual_rows":dataset.row_count(),"original_return":captured.report(),"original_return_sha256":captured.archive_digest().map(|v|v.to_string()),
            "archive_error":captured.archive_error(),"returned_readout_sha256":captured.returned_model().map(|m|m.digest().to_string())}))?;
        let expected_bytes=captured.checked_original()?.payload().to_vec();
        let material=captured.prepare_continued_artifact(&sources,budget()).await?;
        stage(directory,"MATERIAL",stages,material.report())?;let material=material.checked()?;
        let publication=publish_continued_readout_v2(&artifacts,&sources,material,budget()).await?;
        stage(directory,"PUBLICATION",stages,publication.report())?;
        let head=publication.checked()?.registry_head_digest;
        let manifest=publication.publication.as_ref().map_err(|error|format!("original publication unavailable: {error}"))?.manifest_digest();
        (expected_bytes,material.digest(),manifest,head)
    };
    // All source/session borrows are gone. Release the sole writer and reopen
    // from the actual independent floor; no returned in-memory model is reused.
    drop(artifacts.into_inner());
    let reopened=namespace.open_readout_artifacts(root)?;
    let cold=reopened.load_current_continued_readout()?;
    let restored=cold.original_readout_bytes()==expected_bytes && cold.payload_digest()==expected_payload && cold.manifest_digest()==expected_manifest
        && cold.report()["current_registry_head_sha256"]==expected_head.to_string();
    stage(directory,"COLD-RESTORE",stages,serde_json::json!({"original":cold.report(),"entire_readout_bytes_equal":restored,
        "expected_payload_sha256":expected_payload.to_string(),"expected_manifest_sha256":expected_manifest.to_string(),
        "expected_actual_ack_registry_head_sha256":expected_head.to_string(),"numerical_calls":0,"adoption":"NO_ADOPTION"}))?;
    if !restored {return Err("actual gen3 cold read differs from complete original fit and acknowledged publication".into());}
    Ok(())
}
