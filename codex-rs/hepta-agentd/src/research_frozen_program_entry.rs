//! Ordinary software-task composition using explicitly enrolled real owners.
//! The fixed collection policy supplies actual training observations; it is
//! never a learned/adopted selector or independent evidence of improvement.
use crate::{AuthoredGoalErrorRootV1,FrozenSoftwareFeatureProcessV1,ResearchLearningNamespaceV1,
    RegisteredProgramReceptionOwnerV1,RegisteredSoftwareOutcomeOwnerV1,RegisteredSoftwareProcessConfigV1,
    RegisteredVerificationControllerV1,RegisteredVerificationIntentV1,RegisteredVerificationPlanV1,
    SemanticPredictionResultV1 as Result};
use crate::cell_semantic_process::write_new;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_types::Digest32;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use serde::{Deserialize,Serialize};
use std::fs::File;
use std::os::unix::fs::DirBuilderExt;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::{Duration,Instant};

#[derive(Clone,Deserialize,Serialize)]
#[serde(tag="mode",rename_all="snake_case",deny_unknown_fields)]
pub enum ResearchReadoutMemoryModeV1 { Initialize {lifetime_ms:u64}, Existing }

pub struct ResearchFrozenProgramTaskV1 {
    pub python:PathBuf,pub project_root:PathBuf,pub workload:PathBuf,pub workload_digest:Digest32,
    pub directory:PathBuf,pub run_id:String,pub episode_id:String,pub objective:Digest32,
    pub maximum_actor_elapsed:Duration,pub memory:ResearchReadoutMemoryModeV1,
}
pub struct ResearchFrozenProgramResultV1 { receipt:serde_json::Value, completion:std::result::Result<(),String> }
/// Exact externally retained candidate selection for a research shadow only.
/// These pins supply no CURRENT, Dataset, Replay, risk or activation authority.
#[derive(Clone,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchReadoutShadowPlanV1 {
    pub payload_sha256:String,pub readout_sha256:String,pub full_manifest_sha256:String,pub native_dataset_sha256:String,
    pub maximum_source_bytes:u64,pub maximum_source_elapsed_micros:u64,
}
/// A distinct owner-issued source use. This does not extend any prior Replay,
/// Observer/Evaluator signature, namespace lifetime or action permission.
#[derive(Clone,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchReadoutSourceSessionPlanV2 {
    pub session_id:String,pub maximum_lifetime_seconds:u64,
}
#[derive(Serialize)]
#[serde(tag="mode",rename_all="snake_case")]
enum SourceAuthorization { OriginalCurrentReplay,NewSignedSession {plan:ResearchReadoutSourceSessionPlanV2} }
struct ShadowRequest {plan:ResearchReadoutShadowPlanV1,source:SourceAuthorization}
impl ResearchFrozenProgramResultV1 {
    pub fn receipt(&self) -> &serde_json::Value { &self.receipt }
    pub fn completion(&self) -> std::result::Result<(),&str> { self.completion.as_ref().map(|()|()).map_err(String::as_str) }
}

pub async fn execute_research_frozen_program_v1(namespace:Arc<ResearchLearningNamespaceV1>,process:&FrozenSoftwareFeatureProcessV1,
    task:ResearchFrozenProgramTaskV1) -> Result<ResearchFrozenProgramResultV1> {
    execute(namespace,process,task,None).await
}
pub async fn execute_research_frozen_program_shadow_v1(namespace:Arc<ResearchLearningNamespaceV1>,process:&FrozenSoftwareFeatureProcessV1,
    task:ResearchFrozenProgramTaskV1,shadow:ResearchReadoutShadowPlanV1) -> Result<ResearchFrozenProgramResultV1> {
    require_shadow(&task,&shadow)?;
    execute(namespace,process,task,Some(ShadowRequest {plan:shadow,source:SourceAuthorization::OriginalCurrentReplay})).await
}
pub async fn execute_research_frozen_program_session_shadow_v2(namespace:Arc<ResearchLearningNamespaceV1>,process:&FrozenSoftwareFeatureProcessV1,
    task:ResearchFrozenProgramTaskV1,shadow:ResearchReadoutShadowPlanV1,session:ResearchReadoutSourceSessionPlanV2) -> Result<ResearchFrozenProgramResultV1> {
    require_shadow(&task,&shadow)?;
    codex_hepta_types::StableId::new(&session.session_id)?;
    if !(1..=120).contains(&session.maximum_lifetime_seconds) {return Err("distinct bounded source-session lifetime required".into());}
    execute(namespace,process,task,Some(ShadowRequest {plan:shadow,source:SourceAuthorization::NewSignedSession {plan:session}})).await
}
fn require_shadow(task:&ResearchFrozenProgramTaskV1,shadow:&ResearchReadoutShadowPlanV1) -> Result<()> {
    if !matches!(&task.memory,ResearchReadoutMemoryModeV1::Existing) {return Err("a next-task shadow must reopen the actual original Memory owner".into());}
    for pin in [&shadow.payload_sha256,&shadow.readout_sha256,&shadow.full_manifest_sha256,&shadow.native_dataset_sha256] {crate::cell_semantic_wire::require_digest(pin)?;}
    Ok(())
}
async fn execute(namespace:Arc<ResearchLearningNamespaceV1>,process:&FrozenSoftwareFeatureProcessV1,
    task:ResearchFrozenProgramTaskV1,shadow:Option<ShadowRequest>) -> Result<ResearchFrozenProgramResultV1> {
    let started=Instant::now();
    namespace.learning()?;
    if [&task.python,&task.project_root,&task.workload,&task.directory].iter().any(|p|!p.is_absolute())
        || !task.directory.parent().is_some_and(std::path::Path::is_dir)
        || !crate::cell_semantic_wire::identifier(&task.run_id) || !crate::cell_semantic_wire::identifier(&task.episode_id)
        || task.objective.is_zero() || !(Duration::from_secs(1)..=Duration::from_secs(30)).contains(&task.maximum_actor_elapsed) {
        return Err("explicit bounded new research software task required".into());
    }
    std::fs::DirBuilder::new().mode(0o700).create(&task.directory)?;
    File::open(task.directory.parent().ok_or("task parent absent")?)?.sync_all()?;
    let intent=serde_json::to_vec(&serde_json::json!({"schema":"hepta.research-frozen-program-intent.v1","namespace_pin":namespace.pin(),
        "run_id":task.run_id,"episode_id":task.episode_id,"objective_sha256":task.objective.to_string(),
        "workload":task.workload,"workload_sha256":task.workload_digest.to_string(),"actor_python":task.python,"actor_project_root":task.project_root,
        "maximum_actor_elapsed_millis":task.maximum_actor_elapsed.as_millis(),"memory":task.memory,
        "feature_basis_sha256":process.basis().digest().to_string(),"readout_shadow":shadow.as_ref().map(|request|&request.plan),
        "readout_source":shadow.as_ref().map(|request|&request.source),"controller":"fixed program.left; no trained selection","adoption":"NONE"}))?;
    write_new(&task.directory.join("INTENT.json"),&intent)?;
    let root=AuthoredGoalErrorRootV1::initialize(process.basis().clone())?;
    write_new(&task.directory.join("AUTHORED-READOUT-ROOT.bin"),root.payload())?;
    let memory=match &task.memory {
        ResearchReadoutMemoryModeV1::Initialize {lifetime_ms}=>namespace.create_readout_memory(&root,*lifetime_ms).await?,
        ResearchReadoutMemoryModeV1::Existing=>namespace.open_readout_memory(&root).await?,
    };
    let outcome:Result<serde_json::Value>=async {
        let attempts=task.directory.join("actor-attempts");std::fs::DirBuilder::new().mode(0o700).create(&attempts)?;
        let plan=Arc::new(RegisteredVerificationPlanV1::for_frozen_features(RegisteredSoftwareProcessConfigV1 {
            python:task.python,project_root:task.project_root,workload:task.workload,attempts_root:attempts,maximum_elapsed:task.maximum_actor_elapsed,
        },RegisteredVerificationIntentV1 {subject:memory.access.agent_id().clone(),run_id:task.run_id.clone(),episode_id:task.episode_id,
            objective:task.objective,workload:task.workload_digest,sources:process.implementation_pins().clone()},process.basis())?);
        write_new(&task.directory.join("PLAN.json"),plan.source_bytes())?;
        File::open(&task.directory)?.sync_all()?;
        let features=process.execute_once(plan.request().clone(),&task.directory.join("feature-attempt"))?;
        write_new(&task.directory.join("COMPLETE-FEATURE-SOURCE.bin"),features.source_bytes())?;
        write_new(&task.directory.join("FEATURE-COST.json"),&serde_json::to_vec(&serde_json::json!({
            "source_sha256":features.source_digest().to_string(),"actual_forwards":features.cost().forward_passes,
            "actual_prompt_tokens":features.cost().input_tokens,"process_elapsed_nanos":features.process_elapsed_nanos(),
            "service_elapsed_nanos":features.measured_service_elapsed_nanos()}))?)?;
        namespace.learning()?;
        let generator=Arc::new(namespace.generator(plan.clone(),&features,60_000)?);
        let observer=Arc::new(namespace.observer(60_000)?);
        let outcomes=Arc::new(RegisteredSoftwareOutcomeOwnerV1::new(memory.memory.clone(),memory.access.clone(),namespace.learning()?,observer,namespace.clock())?);
        let shadow_report=if let Some(request)=&shadow {
            let plan=&request.plan;
            let artifact=namespace.open_readout_artifacts(&root)?;
            let mut cold=artifact.load_current_fresh_readout()?;
            if cold.payload_digest().to_string()!=plan.payload_sha256 || cold.readout_digest().to_string()!=plan.readout_sha256
                || cold.manifest_digest().to_string()!=plan.full_manifest_sha256 || cold.native_dataset_digest()?.to_string()!=plan.native_dataset_sha256 {
                return Err("the next task's externally retained original candidate pin differs".into());
            }
            let head=namespace.learning()?.try_with_writer(|writer|writer.snapshot().map(|snapshot|snapshot.head_digest))??;
            let budget=SharedReplayConsumerBudgetV1 {maximum_content_bytes:plan.maximum_source_bytes,maximum_elapsed_micros:plan.maximum_source_elapsed_micros};
            let captured=match &request.source {
                SourceAuthorization::OriginalCurrentReplay=>cold.predict_current(&artifact,&outcomes,&memory.consumer,&features,budget).await?,
                SourceAuthorization::NewSignedSession {plan}=>cold.predict_in_new_source_session(&artifact,&outcomes,&memory,&features,budget,plan).await?,
            };
            let mut report=captured.report().clone();
            let after:Result<Digest32>=(||Ok(namespace.learning()?.try_with_writer(|writer|writer.snapshot().map(|snapshot|snapshot.head_digest))??))();
            let completed:Result<u64>=namespace.clock().now_unix_ms().map_err(Into::into);
            report["actual_before_decision_ledger_head"]=serde_json::json!(head.to_string());
            report["actual_after_shadow_ledger_head"]=serde_json::json!(after.as_ref().ok().map(ToString::to_string));
            report["after_shadow_ledger_error"]=serde_json::json!(after.as_ref().err().map(ToString::to_string));
            report["protected_completed_unix_ms"]=serde_json::json!(completed.as_ref().ok());
            report["completed_clock_error"]=serde_json::json!(completed.as_ref().err().map(ToString::to_string));
            // This durable original precedes Generator append and actual actor
            // invocation. The future outcome is not an input to these numbers.
            write_new(&task.directory.join("PRE-OUTCOME-READOUT-SHADOW.json"),&serde_json::to_vec(&report)?)?;
            File::open(&task.directory)?.sync_all()?;
            captured.checked()?;
            completed?;
            if head!=after? {return Err("learning ledger changed during the pre-outcome readout phase".into());}
            Some(report)
        } else {None};
        let receiver=Arc::new(RegisteredProgramReceptionOwnerV1::new(outcomes.clone(),task.run_id.clone(),task.directory.join("native-reception"))?);
        let (authority,issuer)=namespace.create_fixed_program_effect(plan.clone(),&features,generator.clone())?;
        let controller=RegisteredVerificationControllerV1::for_native_reception(plan,generator,outcomes,authority,issuer,receiver)?;
        let mut report=controller.execute_frozen_features_once(features).await?;
        report["pre_outcome_readout_shadow"]=serde_json::to_value(shadow_report)?;
        Ok(report)
    }.await;
    let current=namespace.learning().map(|_|()).map_err(|error|error.to_string());
    let memory_close=memory.close().await.map_err(|error|error.to_string());
    let completion=match (&outcome,&current,&memory_close) {
        (Ok(report),Ok(()),Ok(())) if report["actual_actor_goal_error"].is_boolean()
            && report["research"]["status"]=="original_received" && report["research"]["source_postcheck_error"].is_null()=>Ok(()),
        _=>Err(format!("program original/result status: {}; current: {current:?}; Memory close: {memory_close:?}",
            outcome.as_ref().err().map(ToString::to_string).unwrap_or_else(||"original retained; binary outcome and current native reception are required".into()))),
    };
    let receipt=serde_json::json!({"schema":"hepta.research-frozen-program-result.v1","namespace_pin":namespace.pin(),
        "intent_sha256":Digest32::of_bytes(&intent).to_string(),"run_id":task.run_id,"complete_result":outcome.as_ref().ok(),
        "error":outcome.as_ref().err().map(ToString::to_string),"current_postcheck":current,"memory_close":memory_close,
        "completion":completion,"protected_completed_unix_ms":namespace.clock().now_unix_ms().map_err(|error|error.to_string()),
        "elapsed_nanos":started.elapsed().as_nanos(),"training_updates":0,"independent_science_n":0,"adoption":"NO_ADOPTION",
        "failed_or_unknown_effect":"retain original actor terminal and journal; no automatic redispatch"});
    write_new(&task.directory.join("RESULT.json"),&serde_json::to_vec(&receipt)?)?;
    File::open(&task.directory)?.sync_all()?;
    Ok(ResearchFrozenProgramResultV1 {receipt,completion})
}
