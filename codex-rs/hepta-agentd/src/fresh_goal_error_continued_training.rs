//! Actual complete-parent fitting in one live cumulative source scope. This
//! creates an unadmitted research candidate; no Selector or activation occurs.
use super::*;
use super::continued_authority::{ContinuedModelAuthorityAttemptV2,ContinuedModelRequestV2};
use crate::cell_semantic_process::{read_pinned,write_new};
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use std::collections::BTreeMap;
use std::path::PathBuf;

pub(crate) struct ContinuedReadoutTrainingAttemptV2 {
    pub(crate) attempt_id:String,pub(crate) model_use_lease_id:String,pub(crate) model_update_lease_id:String,
    pub(crate) lease_lifetime_ms:u64,pub(crate) replay_budget:SharedReplayConsumerBudgetV1,
}
pub(crate) struct ContinuedReadoutTrainingCaptureV2 {
    pub(super) directory:PathBuf,pub(super) originals:BTreeMap<String,Vec<u8>>,
    numerical:Result<CompleteGoalErrorReadoutV2>,progress:Option<super::fit::Progress>,
    model_use_postcheck:Result<()>,model_update_postcheck:Result<()>,parent_postcheck:Result<()>,
    dataset_postcheck:Result<()>,source_postcheck:Result<()>,
    authority:Result<ContinuedModelAuthorityAttemptV2>,report:serde_json::Value,
    archive:Option<Digest32>,archive_error:Option<String>,
}
impl ContinuedReadoutTrainingCaptureV2 {
    pub(crate) fn report(&self) -> &serde_json::Value {&self.report}
    pub(crate) fn returned_model(&self) -> Option<&CompleteGoalErrorReadoutV2> {self.numerical.as_ref().ok()}
    pub(crate) fn archive_digest(&self) -> Option<Digest32> {self.archive}
    pub(crate) fn archive_error(&self) -> Option<&str> {self.archive_error.as_deref()}
    pub(crate) fn checked_original(&self) -> Result<&CompleteGoalErrorReadoutV2> {
        if self.model_use_postcheck.is_err() || self.model_update_postcheck.is_err() || self.parent_postcheck.is_err()
            || self.dataset_postcheck.is_err() || self.source_postcheck.is_err() || self.archive.is_none() || self.archive_error.is_some()
            || !self.authority.as_ref().is_ok_and(|a|a.admission.is_ok() && a.archive.is_ok()) {
            return Err("continued original did not complete all model/source/parent/archive gates".into());
        }
        self.numerical.as_ref().map_err(|error|format!("continued numerical return unavailable: {error}").into())
    }
}

fn implementation_digest() -> Digest32 {
    let mut bytes=b"hepta.continued-readout.actual-full-parent-training.v2".to_vec();
    for part in [include_bytes!("fresh_goal_error_continued_training.rs").as_slice(),include_bytes!("fresh_goal_error_continued_authority.rs").as_slice(),
        include_bytes!("fresh_goal_error_continued_live.rs").as_slice(),include_bytes!("fresh_goal_error_continued_sources.rs").as_slice(),
        include_bytes!("fresh_goal_error_continued_issue.rs").as_slice(),include_bytes!("fresh_goal_error_source_session.rs").as_slice(),
        include_bytes!("fresh_goal_error_source_successor.rs").as_slice(),include_bytes!("fresh_goal_error_source_history.rs").as_slice(),
        include_bytes!("fresh_goal_error_continuation.rs").as_slice(),include_bytes!("fresh_goal_error_fit.rs").as_slice(),
        include_bytes!("fresh_goal_error_numeric_wire.rs").as_slice(),include_bytes!("fresh_goal_error_runtime.rs").as_slice(),
        include_bytes!("fresh_goal_error_numerical_source.rs").as_slice(),include_bytes!("fresh_goal_error_dataset.rs").as_slice(),
        include_bytes!("fresh_goal_error_authentication.rs").as_slice(),include_bytes!("research_readout_source_parent.rs").as_slice()] {
        bytes.extend_from_slice(&(part.len() as u64).to_le_bytes());bytes.extend_from_slice(part);
    }Digest32::of_bytes(&bytes)
}

pub(crate) async fn train_continued_goal_error_v2(sources:&IssuedContinuedReadoutSourcesV2<'_, '_, '_>,plan:&FreshGoalErrorFitPlanV1,
    attempt:ContinuedReadoutTrainingAttemptV2,prepared_runtime:PreparedFreshGoalErrorRuntimeV1) -> Result<ContinuedReadoutTrainingCaptureV2> {
    let started=prepared_runtime.started();let after_preparation=std::time::Instant::now();plan.validate()?;
    let source=&sources.recorded.prepared;let dataset=source.dataset;let parent=&source.parent.session.prepared.parent;
    if plan.maximum_elapsed_micros>5_000_000 || attempt.attempt_id!=source.transaction
        || parent.complete_model().continuation_depth()!=0 || parent.complete_manifests().len()!=2 {
        return Err("original 5-second numerical profile and exact first gen3 continuation required".into());
    }
    prepared_runtime.require_same_process()?;sources.check_original_files()?;source.check_current()?;
    let directory=&sources.recorded.directory;let code=implementation_digest();let rows=serde_json::to_vec(&dataset.rows)?;
    let manifests=crate::research_learning_namespace::encode_readout_manifest_chain_v1(parent.complete_manifests())?;
    let mut originals=BTreeMap::new();
    for (name,bytes) in [("AUTHORED-ROOT.bin",dataset.root.payload()),("PARENT-ARTIFACT.bin",parent.original_artifact_bytes()),
        ("PARENT-READOUT.bin",parent.complete_model().payload()),("PARENT-MANIFESTS.json",manifests.as_slice()),
        ("ROWS.json",rows.as_slice()),("COMPLETE-SOURCES.bin",dataset.complete_sources()),
        ("NATIVE-DATASET-FREEZE.json",dataset.original_freeze.as_slice()),("TRAINING-RUNTIME.json",prepared_runtime.bytes())] {
        originals.insert(name.to_owned(),bytes.to_vec());
    }
    let intent=serde_json::to_vec(&serde_json::json!({"schema":"hepta.continued-readout.bce-intent.v2","attempt_id":attempt.attempt_id,
        "training_code_sha256":code.to_string(),"authored_root_sha256":dataset.root.digest().to_string(),"external_frozen_basis_sha256":dataset.root.basis().digest().to_string(),
        "parent_artifact_sha256":parent.artifact_digest().to_string(),"parent_readout_sha256":parent.model_digest().to_string(),
        "parent_full_manifests_sha256":Digest32::of_bytes(&manifests).to_string(),"native_dataset_sha256":dataset.frozen.snapshot.dataset_digest.to_string(),
        "complete_dataset_sha256":dataset.digest.to_string(),"source_intent_sha256":Digest32::of_bytes(source.payload()).to_string(),
        "source_return_sha256":Digest32::of_bytes(&sources.original_return).to_string(),"source_session_originals_sha256":sources.recorded.session_archive_digest.to_string(),
        "original_files":originals.iter().map(|(name,bytes)|(name.clone(),Digest32::of_bytes(bytes).to_string())).collect::<BTreeMap<_,_>>(),
        "actual_rows":dataset.rows.len(),"parent_native_dataset_union":parent.described_native_datasets().iter().map(ToString::to_string).collect::<Vec<_>>(),
        "initialization":"exact complete parent weights and bias; original fixed normalization","planned_artifact_generation":3,
        "model_use_lease_id":attempt.model_use_lease_id,"model_update_lease_id":attempt.model_update_lease_id,"lease_lifetime_ms":attempt.lease_lifetime_ms,
        "plan":plan,"maximum_source_bytes":attempt.replay_budget.maximum_content_bytes,"maximum_source_elapsed_micros":attempt.replay_budget.maximum_elapsed_micros,
        "independent_science_n":0,"adoption":"NO_ADOPTION"}))?;
    originals.insert("CONTINUATION-TRAINING-INTENT.json".into(),intent.clone());
    for (name,bytes) in &originals {write_new(&directory.join(name),bytes)?;}
    std::fs::File::open(directory)?.sync_all()?;
    for (name,expected,maximum) in [("CONTINUATION-SOURCE-INTENT.json",Digest32::of_bytes(source.payload()),1024*1024),
        ("CONTINUATION-SOURCE-RETURN.json",Digest32::of_bytes(&sources.original_return),1024*1024),
        ("CONTINUATION-SESSION-ORIGINALS.bin",sources.recorded.session_archive_digest,17*1024*1024)] {
        originals.insert(name.into(),read_pinned(&directory.join(name),expected,maximum)?);
    }
    for (name,bytes) in &sources.grant_originals {
        originals.insert(name.clone(),read_pinned(&directory.join(name),Digest32::of_bytes(bytes),1024*1024)?);
    }
    let authority=sources.issue_model_permissions(ContinuedModelRequestV2 {use_id:&attempt.model_use_lease_id,
        update_id:&attempt.model_update_lease_id,lifetime_ms:attempt.lease_lifetime_ms,training_intent:&intent});
    let mut capture=ContinuedReadoutTrainingCaptureV2 {directory:directory.clone(),originals,
        numerical:Err("numerical entry not reached".into()),progress:None,model_use_postcheck:Err("ModelUse not admitted".into()),
        model_update_postcheck:Err("ModelUpdate not admitted".into()),parent_postcheck:Err("parent consumer not reached".into()),
        dataset_postcheck:Err("cumulative Dataset consumer not reached".into()),source_postcheck:Err("live source consumer not reached".into()),
        authority,report:serde_json::Value::Null,archive:None,archive_error:None};
    let live_started=std::time::Instant::now();
    let mut source_scope_elapsed=None;
    if let Ok(authority)=&capture.authority {
        capture.originals.extend(authority.originals.clone());
        if let Ok(permissions)=&authority.admission {
            let output=sources.with_live(attempt.replay_budget,|live| {
                live.with_numerical_source(|entry,actual_parent| -> Result<super::continuation::ContinuedNumericalAttemptV2> {
                    if actual_parent.digest()!=parent.model_digest() || actual_parent.payload()!=parent.complete_model().payload() {
                        return Err("actual live parent differs from the exact original training intent".into());
                    }
                    prepared_runtime.require_same_process()?;
                    permissions.enter(entry,|fresh| {
                        let check=||permissions.enter(entry,|_|());
                        super::continuation::continue_numerical(super::fit::FitSources {root:&dataset.root,rows:&dataset.rows,
                            dataset:dataset.digest,native_dataset:dataset.frozen.snapshot.dataset_digest,training_code:code,
                            protected_started_unix_ms:Some(fresh),training_attempt_offset_nanos:started.elapsed().as_nanos()},actual_parent,plan,&check)
                    })?
                })
            }).await;
            let [use_post,update_post]=permissions.check_current();capture.model_use_postcheck=use_post;capture.model_update_postcheck=update_post;
            match output {
                Ok(returned)=> {
                    source_scope_elapsed=Some(returned.elapsed_nanos);
                    capture.dataset_postcheck=returned.dataset_postcheck;capture.source_postcheck=returned.source_postcheck;
                    match returned.outcome {
                        Ok(scope)=> {
                            capture.parent_postcheck=scope.parent_postcheck;
                            match scope.outcome.and_then(std::convert::identity) {
                                Ok(numerical)=>{capture.numerical=numerical.model;capture.progress=Some(numerical.progress);}
                                Err(error)=>capture.numerical=Err(error),
                            }
                        }
                        Err(error)=>capture.numerical=Err(error),
                    }
                }
                Err(error)=>capture.numerical=Err(error),
            }
        }
    }
    capture.report=serde_json::json!({"schema":"hepta.continued-readout.original-training-return.v2","intent_sha256":Digest32::of_bytes(&intent).to_string(),
        "parent_readout_sha256":parent.model_digest().to_string(),"readout_sha256":capture.returned_model().map(|m|m.digest().to_string()),
        "numerical_error":capture.numerical.as_ref().err().map(ToString::to_string),"numerical_progress":capture.progress,
        "authority_preparation_error":capture.authority.as_ref().err().map(ToString::to_string),
        "authority_admission_error":capture.authority.as_ref().ok().and_then(|a|a.admission.as_ref().err()).map(ToString::to_string),
        "authority_archive_error":capture.authority.as_ref().ok().and_then(|a|a.archive.as_ref().err()).map(ToString::to_string),
        "actual_model_write_calls":capture.authority.as_ref().ok().map(|a|a.actual_returns.len()),
        "model_use_postcheck_error":capture.model_use_postcheck.as_ref().err().map(ToString::to_string),
        "model_update_postcheck_error":capture.model_update_postcheck.as_ref().err().map(ToString::to_string),
        "parent_postcheck_error":capture.parent_postcheck.as_ref().err().map(ToString::to_string),
        "dataset_postcheck_error":capture.dataset_postcheck.as_ref().err().map(ToString::to_string),
        "source_postcheck_error":capture.source_postcheck.as_ref().err().map(ToString::to_string),
        "actual_total_elapsed_nanos":started.elapsed().as_nanos(),"runtime_preparation_elapsed_nanos":prepared_runtime.elapsed_nanos(),
        "after_runtime_preparation_training_elapsed_nanos":after_preparation.elapsed().as_nanos(),
        "source_scope_returned_elapsed_nanos":source_scope_elapsed,"source_phase_elapsed_nanos":live_started.elapsed().as_nanos(),
        "arithmetic_count_scope":"selected executed scalar categories; original elapsed also covers every decode/hash/copy/current check",
        "new_encoder_forwards":0,"program_reexecutions":0,"independent_science_n":0,"adoption":"NO_ADOPTION"});
    archive_return(&mut capture);Ok(capture)
}

fn archive_return(capture:&mut ContinuedReadoutTrainingCaptureV2) {
    let archive=(|| -> Result<()> {
        if let Ok(model)=&capture.numerical {
            for (name,bytes) in [("UNADMITTED-CONTINUED-READOUT.bin",model.payload()),("CONTINUED-MEASUREMENTS.json",model.metadata_bytes())] {
                capture.originals.insert(name.into(),bytes.to_vec());write_new(&capture.directory.join(name),bytes)?;
            }
        }
        for (name,bytes) in &capture.originals {
            read_pinned(&capture.directory.join(name),Digest32::of_bytes(bytes),32*1024*1024)?;
        }Ok(())
    })();
    if let Err(error)=archive {capture.archive_error=Some(error.to_string());}
    capture.report["original_files"]=serde_json::json!(capture.originals.iter().map(|(name,bytes)|(name.clone(),Digest32::of_bytes(bytes).to_string())).collect::<BTreeMap<_,_>>());
    capture.report["archive_check_error"]=serde_json::json!(capture.archive_error);
    // Even failed original/archive checks retain this actual numerical return.
    // This journal is not CURRENT and has no retry or publication permission.
    let returned=(|| -> Result<Digest32> {
        let bytes=serde_json::to_vec(&capture.report)?;write_new(&capture.directory.join("CONTINUATION-ORIGINAL-RETURN.json"),&bytes)?;
        std::fs::File::open(&capture.directory)?.sync_all()?;Ok(Digest32::of_bytes(&bytes))
    })();
    match returned {
        Ok(digest)=>capture.archive=Some(digest),
        Err(error)=>capture.archive_error=Some(format!("{}; final original return: {error}",capture.archive_error.as_deref().unwrap_or("no earlier archive error"))),
    }
}
