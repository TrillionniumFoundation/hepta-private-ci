//! Ordinary Linux research entry: exact cold gen2 -> new bounded source use ->
//! actual learned choice/Decision/FinalUse/program -> independent native fact.
//! No qualified risk, adoption, new fitting or automatic replay is introduced.
use super::*;
use super::decision_plan::ResearchReadoutDecisionTaskV1;
use crate::{AuthoredGoalErrorRootV1,FrozenSoftwareFeatureProcessV1,ResearchFrozenProgramTaskV1,
    ResearchReadoutMemoryModeV1,ResearchReadoutShadowPlanV1,ResearchReadoutSourceSessionPlanV2,RegisteredProgramReceptionOwnerV1};
use crate::registered_software_outcome::fresh::ReadoutSourceSessionRecoveryPinsV2;
use crate::cell_semantic_process::write_new;
use std::os::unix::fs::DirBuilderExt;

#[derive(Clone,serde::Deserialize,serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchReadoutSessionPredecessorV1 {
    pub session_id:String,pub signed_intent_sha256:String,pub original_return_sha256:String,
}
#[derive(Clone,serde::Deserialize,serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct ResearchLearnedDecisionPlanV1 {
    /// Shared descriptor holds external pins only; it confers no qualification.
    pub candidate:ResearchReadoutShadowPlanV1,pub source_session:ResearchReadoutSourceSessionPlanV2,
    pub predecessor:Option<ResearchReadoutSessionPredecessorV1>,pub model_use_lease_id:String,pub model_use_lifetime_ms:u64,
}
pub struct ResearchLearnedProgramResultV1 {receipt:serde_json::Value,completion:std::result::Result<(),String>}
impl ResearchLearnedProgramResultV1 {
    pub fn receipt(&self) -> &serde_json::Value {&self.receipt}
    pub fn completion(&self) -> std::result::Result<(),&str> {self.completion.as_ref().map(|()|()).map_err(String::as_str)}
}
fn stage(directory:&Path,name:&str,stages:&mut serde_json::Value,value:serde_json::Value) -> Result<()> {
    stages[name]=value; // Preserve the actual value before this fallible archive.
    write_new(&directory.join(format!("NORMAL-{name}.json")),&serde_json::to_vec(&stages[name])?)?;
    File::open(directory)?.sync_all()?;Ok(())
}
fn feedback_original(value:&crate::RegisteredSoftwareOutcomeReceiptV1) -> serde_json::Value {
    serde_json::json!({"semantic_source":value.semantic_source,"outcome_source":value.outcome_source,"relation_sha256":value.relation_digest.to_string(),
        "original_append":value.append.as_ref().map(|r|serde_json::json!({"disposition":format!("{:?}",r.disposition),"sequence":r.sequence.get(),
            "event_sha256":r.event_digest.to_string(),"chain_sha256":r.chain_digest.to_string()})),"feedback_memory":value.feedback_memory})
}
pub async fn execute_research_learned_program_v1(namespace:Arc<ResearchLearningNamespaceV1>,process:&FrozenSoftwareFeatureProcessV1,
    task:ResearchFrozenProgramTaskV1,decision:ResearchLearnedDecisionPlanV1) -> Result<ResearchLearnedProgramResultV1> {
    let started=std::time::Instant::now();namespace.learning()?;
    if !matches!(&task.memory,ResearchReadoutMemoryModeV1::Existing) || !task.directory.is_absolute()
        || !task.directory.parent().is_some_and(Path::is_dir) || task.objective.is_zero()
        || !(1..=120).contains(&decision.source_session.maximum_lifetime_seconds) {
        return Err("new bounded learned research task must reopen original Memory and candidate".into());
    }
    for sha in [&decision.candidate.payload_sha256,&decision.candidate.readout_sha256,&decision.candidate.full_manifest_sha256,&decision.candidate.native_dataset_sha256] {
        crate::cell_semantic_wire::require_digest(sha)?;
    }
    let objective=namespace.learning()?.try_with_writer(|writer|Ok::<_,codex_hepta_learning_ledger::ProductionLedgerError>(writer.verifier().objective_digest()))??;
    if objective!=task.objective {return Err("learned task must keep the actual enrolled objective".into());}
    let next_id=StableId::new(&decision.source_session.session_id)?;
    let previous=decision.predecessor.as_ref().map(|p| -> Result<_> {Ok(ReadoutSourceSessionRecoveryPinsV2 {
        session_id:StableId::new(&p.session_id)?,signed_intent_sha256:p.signed_intent_sha256.parse()?,original_return_sha256:p.original_return_sha256.parse()?})}).transpose()?;
    std::fs::DirBuilder::new().mode(0o700).create(&task.directory)?;
    File::open(task.directory.parent().ok_or("learned task parent absent")?)?.sync_all()?;
    let intent=serde_json::to_vec(&serde_json::json!({"schema":"hepta.normal-learned-research-program-intent.v1","namespace_pin":namespace.pin(),
        "run_id":task.run_id,"episode_id":task.episode_id,"objective_sha256":task.objective.to_string(),"workload_sha256":task.workload_digest.to_string(),
        "workload":task.workload,"actor_python":task.python,"actor_project_root":task.project_root,"maximum_actor_elapsed_nanos":task.maximum_actor_elapsed.as_nanos(),
        "exact_decision_request":decision,"feature_basis_sha256":process.basis().digest().to_string(),
        "behavior_rule_utf8":std::str::from_utf8(&behavior::rule_bytes()?)?,"source_sha256":Digest32::of_bytes(include_bytes!("research_readout_program_entry.rs")).to_string(),
        "status":"PENDING; no automatic redispatch, redraw or resume","qualified_risk":null,"adoption":"NO_ADOPTION"}))?;
    write_new(&task.directory.join("INTENT.json"),&intent)?;
    // This reconstructs the exact authored constant root, never resets or fits
    // the loaded derived model. The Artifact decoder compares all root bytes.
    let root=AuthoredGoalErrorRootV1::initialize(process.basis().clone())?;
    let memory=namespace.open_readout_memory(&root).await?;let mut stages=serde_json::json!({});
    let returned:Result<()>=async {
        let owner=namespace.open_readout_artifacts(&root)?;let mut cold=owner.load_current_fresh_readout()?;
        let pins=&decision.candidate;
        if cold.payload_digest().to_string()!=pins.payload_sha256 || cold.readout_digest().to_string()!=pins.readout_sha256
            || cold.manifest_digest().to_string()!=pins.full_manifest_sha256 || cold.native_dataset_digest()?.to_string()!=pins.native_dataset_sha256 {
            return Err("explicit original gen2 candidate pins differ from actual cold Artifact".into());
        }
        let outcomes=Arc::new(RegisteredSoftwareOutcomeOwnerV1::new(memory.memory.clone(),memory.access.clone(),namespace.learning()?,
            Arc::new(namespace.observer(60_000)?),namespace.clock())?);
        let receiver=RegisteredProgramReceptionOwnerV1::new(outcomes.clone(),task.run_id.clone(),task.directory.join("native-reception"))?;
        let attempts=task.directory.join("actor-attempts");std::fs::DirBuilder::new().mode(0o700).create(&attempts)?;
        let plan=cold.freeze_research_decision_plan(&owner,&memory,process,ResearchReadoutDecisionTaskV1 {
            actor:crate::RegisteredSoftwareProcessConfigV1 {python:task.python.clone(),project_root:task.project_root.clone(),workload:task.workload.clone(),
                attempts_root:attempts,maximum_elapsed:task.maximum_actor_elapsed},run_id:task.run_id.clone(),episode_id:task.episode_id.clone(),workload:task.workload_digest,
            source_session_id:next_id.clone(),model_use_lease_id:decision.model_use_lease_id.clone(),model_use_lifetime_ms:decision.model_use_lifetime_ms,
            maximum_source_bytes:pins.maximum_source_bytes,maximum_source_elapsed_micros:pins.maximum_source_elapsed_micros})?;
        stage(&task.directory,"FROZEN-PLAN",&mut stages,serde_json::json!({"digest":plan.digest().to_string(),"original_utf8":std::str::from_utf8(plan.original_bytes())?}))?;
        let authorization=namespace.sign_readout_feature_plan(&plan,60_000)?;
        stage(&task.directory,"PRE-FEATURE-GENERATOR",&mut stages,serde_json::json!({"original_signing_bytes":authorization.original.signing_bytes(),
            "original_signature":authorization.original.signature.to_vec(),"archive_error":authorization.original_archive.as_ref().err().map(ToString::to_string),
            "admission_error":authorization.admission.as_ref().err().map(ToString::to_string),"elapsed_nanos":authorization.elapsed_nanos}))?;
        authorization.original_archive?;
        let features=plan.execute_features_once(authorization.admission?,process,&task.directory.join("feature-attempt"))?;
        stage(&task.directory,"FEATURES",&mut stages,serde_json::json!({"original_source_sha256":features.returned.as_ref().ok().map(|f|f.source_digest().to_string()),
            "actual_forwards":features.returned.as_ref().ok().map(|f|f.cost().forward_passes),"actual_prompt_tokens":features.returned.as_ref().ok().map(|f|f.cost().input_tokens),
            "actual_process_elapsed_nanos":features.returned.as_ref().ok().map(|f|f.process_elapsed_nanos()),
            "original_error":features.returned.as_ref().err().map(ToString::to_string),"archive_error":features.archive.as_ref().err().map(ToString::to_string),
            "current_error":features.current.as_ref().err().map(ToString::to_string)}))?;features.features()?;
        // Heavy feature work precedes a NEW signature/use window. Historical
        // original signatures are not renewed; strict actual latest SQL
        // predecessor decides whether this requested new session can be issued.
        let parent=cold.bind_original_source_parent(&owner)?;
        let prepared=if let Some(previous)=&previous {
            outcomes.prepare_readout_source_successor_v3(&cold.decoded,parent,&memory,previous,next_id,decision.source_session.maximum_lifetime_seconds).await?
        } else {
            outcomes.prepare_readout_source_session_v2(&cold.decoded,parent,&memory,next_id,decision.source_session.maximum_lifetime_seconds).await?
        };
        let signed=namespace.readout_source_evaluator(decision.source_session.maximum_lifetime_seconds.checked_mul(1000).ok_or("source lifetime overflow")?)?.authorize(prepared)?;
        stage(&task.directory,"SOURCE-SIGNATURE",&mut stages,serde_json::json!({"original_signing_bytes":signed.original.signing_bytes(),"original_signature":signed.original.signature.to_vec(),
            "archive_error":signed.original_archive.as_ref().err().map(ToString::to_string),"admission_error":signed.admission.as_ref().err().map(ToString::to_string),"elapsed_nanos":signed.elapsed_nanos}))?;
        signed.original_archive?;let issued=signed.admission?.issue_replay().await?;
        stage(&task.directory,"SOURCE-GRANTS",&mut stages,serde_json::json!({"original_return":issued.original_return,"archive_error":issued.original_archive.as_ref().err().map(ToString::to_string),
            "admission_error":issued.admission.as_ref().err().map(ToString::to_string)}))?;issued.original_archive?;let session=issued.admission?;
        let permission=cold.issue_decision_model_use(&owner,&memory,&features,&session)?;
        stage(&task.directory,"MODEL-USE",&mut stages,serde_json::json!({"original_lease":permission.original_lease,"original_return":permission.original_return.as_ref().ok(),
            "original_error":permission.original_return.as_ref().err().map(ToString::to_string),"archive_error":permission.archive.as_ref().err().map(ToString::to_string),
            "original_dispatch":permission.original_dispatch.as_ref().map(|v|v.report()),"admission_error":permission.admission.as_ref().err().map(ToString::to_string),
            "completion_archive_error":permission.completion_archive.as_ref().err().map(ToString::to_string),"elapsed_nanos":permission.elapsed_nanos}))?;
        let permission=permission.admission?;
        let scores=cold.score_research_decision(&owner,&memory,&features,&session,&permission).await?;
        stage(&task.directory,"SCORES",&mut stages,scores.report().clone())?;scores.original_proposal()?;
        let draw=cold.draw_research_decision_once(&owner,&memory,&features,&scores,&session,&permission).await?;
        stage(&task.directory,"ORIGINAL-DRAW",&mut stages,draw.report().clone())?;let selected=draw.original_selection()?;
        let material=cold.prepare_research_decision_material(&owner,&memory,&features,&scores,selected,&session,&permission)?;
        let signature=namespace.research_readout_generator(&material,60_000)?.capture_unadmitted(&material)?;
        stage(&task.directory,"DECISION-GENERATOR",&mut stages,serde_json::json!({"original_signing_bytes":signature.original.signing_bytes(),"original_signature":signature.original.signature.to_vec(),
            "archive_error":signature.original_archive.as_ref().err().map(ToString::to_string),"current_error":signature.generator_current.as_ref().err().map(ToString::to_string),"elapsed_nanos":signature.elapsed_nanos}))?;
        let append=cold.append_research_decision_once(&owner,&memory,&features,&scores,selected,&session,&permission,&material,&signature).await?;
        stage(&task.directory,"DECISION-ACK",&mut stages,append.report().clone())?;append.acknowledged_original()?;
        let program=cold.execute_research_program_once(&namespace,&owner,&memory,&features,&scores,selected,&session,&permission,&material,&signature,&append).await?;
        stage(&task.directory,"PROGRAM",&mut stages,program.report().clone())?;
        let feedback=outcomes.record_learned_research(&program).await;
        stage(&task.directory,"OBSERVED-OUTCOME",&mut stages,serde_json::json!({"original_return":feedback.as_ref().ok().map(feedback_original),
            "error":feedback.as_ref().err().map(ToString::to_string),"acknowledged_before_error":feedback.as_ref().err().and_then(|e|e.downcast_ref::<crate::RegisteredSoftwareOutcomeAcknowledgedErrorV1>())
                .map(|e|serde_json::json!({"event_sha256":e.append.event_digest.to_string(),"chain_sha256":e.append.chain_digest.to_string(),"sequence":e.append.sequence.get(),"reason":e.reason}))}))?;
        let feedback=feedback?;let reception=receiver.consume_original(program.action().request(),&feedback).await;
        stage(&task.directory,"NATIVE-RECEPTION",&mut stages,serde_json::json!({"original_return":reception.as_ref().ok(),"error":reception.as_ref().err().map(ToString::to_string)}))?;
        let reception=serde_json::to_value(reception?)?;
        program.checked()?;
        if program.factual_original()?.goal_error().is_none() || reception["status"]!="original_received" || !reception["source_postcheck_error"].is_null() {
            return Err("actual learned task is UNKNOWN or native reception is unavailable; original retained".into());
        }Ok(())
    }.await;
    let current=namespace.learning().map(|_|()).map_err(|e|e.to_string());let close=memory.close().await.map_err(|e|e.to_string());
    let completion=match (&returned,&current,&close) {(Ok(()),Ok(()),Ok(()))=>Ok(()),_=>Err(format!("learned task: {}; namespace: {current:?}; Memory close: {close:?}",
        returned.as_ref().err().map(ToString::to_string).unwrap_or_else(||"original result retained".into())))};
    let mut receipt=serde_json::json!({"schema":"hepta.normal-learned-research-program-result.v1","namespace_pin":namespace.pin(),"run_id":task.run_id,
        "intent_sha256":Digest32::of_bytes(&intent).to_string(),"actual_stages":stages,"error":returned.as_ref().err().map(ToString::to_string),
        "namespace_postcheck":current,"memory_close":close,"completion":completion,"elapsed_before_final_archive_nanos":started.elapsed().as_nanos(),
        "new_training_updates":0,"independent_science_n":0,"qualified_risk":null,"adoption":"NO_ADOPTION","automatic_retry":false});
    let archive=(|| -> Result<()> {write_new(&task.directory.join("RESULT.json"),&serde_json::to_vec(&receipt)?)?;File::open(&task.directory)?.sync_all()?;Ok(())})();
    receipt["final_archive_error"]=serde_json::json!(archive.as_ref().err().map(ToString::to_string));receipt["actual_total_elapsed_nanos"]=serde_json::json!(started.elapsed().as_nanos());
    let completion=completion.and_then(|()|archive.map_err(|e|e.to_string()));Ok(ResearchLearnedProgramResultV1 {receipt,completion})
}
