//! Exact new ModelUpdate admission around actual new-readout gradients. The
//! numerical return survives failed current checks; no attempt auto-refits.
use super::*;
use crate::cell_semantic_process::write_new;
use codex_hepta_contracts::authority_lease::{AuthorityLease,AuthorityLeaseBinding,AuthorityLeaseRegistry,dispatch_authority_lease_with_witness};
use codex_hepta_memory::{FederationConsumerAccess,SharedExperienceGrantV1,SharedExperienceUseV1,SharedReplayConsumerBudgetV1};
use std::fs::File;
use std::os::unix::fs::DirBuilderExt;
use std::path::PathBuf;

pub(crate) struct FreshGoalErrorTrainingAttemptV1 {
    pub(crate) attempt_id:String,pub(crate) model_lease_id:String,pub(crate) directory:PathBuf,
    pub(crate) lease_lifetime_ms:u64,pub(crate) replay_budget:SharedReplayConsumerBudgetV1,
}

pub(crate) struct FreshGoalErrorTrainingCaptureV1 {
    pub(super) directory:PathBuf,pub(super) uses:Vec<SharedExperienceUseV1>,
    numerical:Result<FreshGoalErrorReadoutV1>,
    model_postcheck:Result<()>,dataset_postcheck:Result<()>,source_postcheck:Result<()>,
    archive:Option<Digest32>,archive_error:Option<String>,
    report:serde_json::Value,
}
impl FreshGoalErrorTrainingCaptureV1 {
    pub(crate) fn report(&self) -> &serde_json::Value { &self.report }
    pub(crate) fn returned_model(&self) -> Option<&FreshGoalErrorReadoutV1> { self.numerical.as_ref().ok() }
    pub(crate) fn archive_digest(&self) -> Option<Digest32> { self.archive }
    pub(crate) fn archive_error(&self) -> Option<&str> { self.archive_error.as_deref() }
    /// Historical completion only. Actual publication or inference needs its
    /// separate current Artifact/source and independently qualified use gates.
    pub(crate) fn checked_original(&self) -> Result<&FreshGoalErrorReadoutV1> {
        if self.model_postcheck.is_err() || self.dataset_postcheck.is_err() || self.source_postcheck.is_err()
            || self.archive.is_none() || self.archive_error.is_some() { return Err("original fresh fit did not finish all its source/model/archive checks".into()); }
        self.numerical.as_ref().map_err(|error|format!("original numerical return: {error}").into())
    }
}

fn implementation_digest() -> Digest32 {
    let mut bytes=b"hepta.fresh-readout.training-source-set.v1".to_vec();
    for source in [include_bytes!("fresh_goal_error.rs").as_slice(),include_bytes!("fresh_goal_error_training.rs").as_slice(),include_bytes!("fresh_goal_error_fit.rs").as_slice(),
        include_bytes!("fresh_goal_error_model.rs").as_slice(),include_bytes!("fresh_goal_error_numeric_wire.rs").as_slice(),include_bytes!("fresh_goal_error_dataset.rs").as_slice(),
        include_bytes!("fresh_goal_error_original.rs").as_slice(),include_bytes!("fresh_goal_error_program.rs").as_slice(),
        include_bytes!("fresh_goal_error_authentication.rs").as_slice(),include_bytes!("fresh_goal_error_live.rs").as_slice(),
        include_bytes!("fresh_goal_error_freeze_wire.rs").as_slice(),include_bytes!("fresh_goal_error_runtime.rs").as_slice()] {
        bytes.extend_from_slice(&(source.len() as u64).to_le_bytes());bytes.extend_from_slice(source);
    }
    Digest32::of_bytes(&bytes)
}

pub(crate) async fn train_fresh_goal_error_v1(dataset:&FreshGoalErrorDatasetV1,plan:&FreshGoalErrorFitPlanV1,
    consumer:&FederationConsumerAccess,model_admin:&AuthorityLeaseRegistry,attempt:FreshGoalErrorTrainingAttemptV1,
    prepared_runtime:PreparedFreshGoalErrorRuntimeV1) -> Result<FreshGoalErrorTrainingCaptureV1> {
    // Full preparation cost remains in the attempt's elapsed/offset, even
    // though the new Evaluator window is created only after the image hash.
    let started=prepared_runtime.started();let after_preparation=std::time::Instant::now();plan.validate()?;
    prepared_runtime.require_same_process()?;
    if consumer.agent_id()!=dataset.owner.memory.owner_agent_id() || !attempt.directory.is_absolute()
        || !attempt.directory.parent().is_some_and(std::path::Path::is_dir)
        || !(1_000..=60_000).contains(&attempt.lease_lifetime_ms)
        || !crate::cell_semantic_wire::identifier(&attempt.attempt_id) || !crate::cell_semantic_wire::identifier(&attempt.model_lease_id)
        || model_admin.read_lease(&attempt.model_lease_id)?.is_some() { return Err("actual original consumer and unused bounded fresh fit attempt required".into()); }
    std::fs::DirBuilder::new().mode(0o700).create(&attempt.directory)?;
    File::open(attempt.directory.parent().ok_or("fit parent absent")?)?.sync_all()?;
    let code=implementation_digest();let rows=serde_json::to_vec(&dataset.rows)?;let runtime=prepared_runtime.bytes();
    let intent=serde_json::to_vec(&serde_json::json!({"schema":"hepta.fresh-readout.bce-intent.v1","recipe":RECIPE,
        "attempt_id":attempt.attempt_id,"training_code_sha256":code.to_string(),"authored_root_sha256":dataset.root.digest().to_string(),
        "external_frozen_basis_sha256":dataset.root.basis().digest().to_string(),"dataset_sha256":dataset.digest.to_string(),
        "native_dataset_sha256":dataset.frozen.snapshot.dataset_digest.to_string(),"rows_sha256":Digest32::of_bytes(&rows).to_string(),
        "complete_sources_sha256":Digest32::of_bytes(dataset.complete_sources()).to_string(),"actual_source_rows":dataset.rows.len(),
        "native_freeze_sha256":Digest32::of_bytes(&dataset.original_freeze).to_string(),"training_runtime_sha256":Digest32::of_bytes(&runtime).to_string(),
        "source_owner":consumer.agent_id().as_str(),"model_owner":model_admin.owner_id(),"model_lease_id":attempt.model_lease_id,
        "lease_lifetime_ms":attempt.lease_lifetime_ms,"plan":plan,
        "replay_parameter_scope":format!("authored-goal-error:{}",dataset.root.digest()),"artifact_consumer":consumer.agent_id().as_str(),
        "maximum_source_bytes":attempt.replay_budget.maximum_content_bytes,"maximum_source_elapsed_micros":attempt.replay_budget.maximum_elapsed_micros,
        "source_preprocessing_elapsed_nanos":dataset.preprocessing_elapsed_nanos(),"independent_science_n":0,"adoption":"NO_ADOPTION"}))?;
    for (name,bytes) in [("INTENT.json",intent.as_slice()),("AUTHORED-ROOT.bin",dataset.root.payload()),
        ("ROWS.json",rows.as_slice()),("COMPLETE-SOURCES.bin",dataset.complete_sources()),("NATIVE-DATASET-FREEZE.json",dataset.original_freeze.as_slice()),
        ("TRAINING-RUNTIME.json",runtime)] { write_new(&attempt.directory.join(name),bytes)?; }
    File::open(&attempt.directory)?.sync_all()?;
    let purpose=dataset.replay_purpose();let now=dataset.owner.clock.now_unix_ms()?;
    let expires=i64::try_from(now/1000)?.checked_add(120).ok_or("fresh Replay expiry overflow")?;
    let mut uses=Vec::new();
    for original in &dataset.originals {
        uses.push(dataset.owner.memory.grant_shared_experience(&dataset.owner.access,&SharedExperienceGrantV1 {
            memory_id:original.memory.id.memory_id.clone(),memory_revision:original.memory.id.revision,consumer:consumer.clone(),
            purpose:purpose.clone(),expires_at_unix_seconds:expires },0).await?);
    }
    let replay_uses=serde_json::to_vec(&serde_json::json!({"schema":"hepta.fresh-readout.original-Replay-uses.v1",
        "parameter_scope":format!("authored-goal-error:{}",dataset.root.digest()),"artifact_consumer":consumer.agent_id().as_str(),
        "sources":uses.iter().map(|usage|serde_json::json!({"policy_id":usage.policy_id().as_str(),"policy_revision":usage.policy_revision(),
            "owner":usage.owner_id().as_str(),"consumer":usage.consumer().agent_id().as_str(),"workspace":usage.consumer().workspace_sha256().as_str(),
            "expires_at_unix_seconds":usage.expires_at_unix_seconds(),"memory":usage.memory()})).collect::<Vec<_>>(),"authority":"descriptive original; current owner read required"}))?;
    write_new(&attempt.directory.join("REPLAY-USES.json"),&replay_uses)?;
    // ModelUpdate creation happens only after real source admission. No child
    // is spawned and no Memory API is reentered while its live lock is held.
    let output=dataset.with_live(consumer,&uses,attempt.replay_budget,|live| -> Result<_> {
        let binding=AuthorityLeaseBinding {principal_id:consumer.agent_id().to_string(),operation_class:"cell.fresh-readout.bce.signed-f32.v1".into(),
            destination_id:"hepta.agentd.fresh-software-readout-research-candidate.v1".into(),
            scope_sha256:Digest32::of_bytes(&serde_json::to_vec(&(RECIPE,dataset.root.digest().to_string(),dataset.digest.to_string(),
                dataset.frozen.snapshot.dataset_digest.to_string()))?).into_array(),payload_sha256:Digest32::of_bytes(&intent).into_array()};
        live.check_current()?;
        let issued=dataset.owner.clock.now_unix_ms()?;
        let lease=AuthorityLease {schema_version:1,lease_id:attempt.model_lease_id.clone(),authority_epoch:model_admin.frontier()?.authority_epoch,
            revision:1,binding:binding.clone(),issued_at_unix_ms:issued,
            expires_at_unix_ms:issued.checked_add(attempt.lease_lifetime_ms).ok_or("fresh ModelUpdate expiry overflow")?};
        model_admin.put_lease(lease.clone(),0)?;
        let lease_bytes=serde_json::to_vec(&lease)?;
        write_new(&attempt.directory.join("MODEL-LEASE.json"),&lease_bytes)?;
        let verifier=model_admin.verifier();
        let check=|| -> Result<()> {live.check_current()?;verifier.verify_use(&attempt.model_lease_id,1,&binding)?;Ok(())};
        check()?;
        let token=verifier.verify_use(&attempt.model_lease_id,1,&binding)?;
        let (admitted,_)=dispatch_authority_lease_with_witness(&verifier,token,&binding,|witness| -> Result<Vec<u8>> {
            let bytes=serde_json::to_vec(&serde_json::json!({"schema":"hepta.fresh-readout.bce-admitted.v1",
                "intent_sha256":Digest32::of_bytes(&intent).to_string(),"model_lease_sha256":Digest32::of_bytes(&serde_json::to_vec(&lease)?).to_string(),
                "verified_dispatch_witness":witness,"unknown_until_original_return":true,"adoption":"NO_ADOPTION"}))?;
            write_new(&attempt.directory.join("ADMITTED.json"),&bytes)?;
            File::open(&attempt.directory)?.sync_all()?;Ok(bytes)
        })?;
        let admitted=admitted?;
        let numerical=super::fit::fit(super::fit::FitSources {root:&dataset.root,rows:&dataset.rows,dataset:dataset.digest,
            native_dataset:dataset.frozen.snapshot.dataset_digest,training_code:code,protected_started_unix_ms:Some(dataset.owner.clock.now_unix_ms()?),
            training_attempt_offset_nanos:started.elapsed().as_nanos()},plan,&check);
        let model_postcheck=verifier.verify_use(&attempt.model_lease_id,1,&binding).map(|_|()).map_err(Into::into);
        Ok((numerical,model_postcheck,lease_bytes,admitted))
    }).await?;
    let (numerical,model_postcheck,lease_bytes,admitted)=output.outcome?;
    let mut capture=FreshGoalErrorTrainingCaptureV1 {directory:attempt.directory.clone(),uses,numerical:numerical.model,model_postcheck,dataset_postcheck:output.dataset_postcheck,
        source_postcheck:output.source_postcheck,archive:None,archive_error:None,report:serde_json::Value::Null};
    capture.report=serde_json::json!({"schema":"hepta.fresh-readout.original-numerical-return.v1","intent_sha256":Digest32::of_bytes(&intent).to_string(),
        "readout_sha256":capture.numerical.as_ref().ok().map(|model|model.digest().to_string()),
        "numerical_error":capture.numerical.as_ref().err().map(ToString::to_string),
        "model_postcheck_error":capture.model_postcheck.as_ref().err().map(ToString::to_string),
        "dataset_postcheck_error":capture.dataset_postcheck.as_ref().err().map(ToString::to_string),
        "source_postcheck_error":capture.source_postcheck.as_ref().err().map(ToString::to_string),
        "source_scope_elapsed_nanos":output.elapsed_nanos,"actual_total_elapsed_nanos":started.elapsed().as_nanos(),
        "runtime_preparation_elapsed_nanos":prepared_runtime.elapsed_nanos(),
        "after_runtime_preparation_training_elapsed_nanos":after_preparation.elapsed().as_nanos(),
        "elapsed_scope":"same-process complete runtime preparation through this original return; normal command also retains its full elapsed cost",
        "numerical_progress":numerical.progress,"arithmetic_count_scope":"selected executed scalar operation categories; elapsed covers all work; not total hardware FLOPs",
        "new_encoder_forwards":0,"program_reexecutions":0,"independent_science_n":0,"adoption":"NO_ADOPTION"});
    // Historical return capture remains possible after lease expiry/revocation.
    // It never writes CURRENT, publishes an Artifact or grants the next use.
    let archived=(|| -> Result<Digest32> {
        let mut originals=std::collections::BTreeMap::new();
        for (name,bytes) in [("INTENT.json",intent.as_slice()),("AUTHORED-ROOT.bin",dataset.root.payload()),
            ("ROWS.json",rows.as_slice()),("COMPLETE-SOURCES.bin",dataset.complete_sources()),("MODEL-LEASE.json",lease_bytes.as_slice()),("ADMITTED.json",admitted.as_slice()),
            ("NATIVE-DATASET-FREEZE.json",dataset.original_freeze.as_slice()),("TRAINING-RUNTIME.json",runtime)] {
            let digest=Digest32::of_bytes(bytes);
            crate::cell_semantic_process::read_pinned(&attempt.directory.join(name),digest,16*1024*1024)?;
            originals.insert(name,digest.to_string());
        }
        let replay_digest=Digest32::of_bytes(&replay_uses);
        crate::cell_semantic_process::read_pinned(&attempt.directory.join("REPLAY-USES.json"),replay_digest,1024*1024)?;
        originals.insert("REPLAY-USES.json",replay_digest.to_string());
        if let Ok(model)=&capture.numerical {
            write_new(&attempt.directory.join("UNADMITTED-READOUT.bin"),model.payload())?;
            let metadata=model.metadata_bytes()?;
            write_new(&attempt.directory.join("MEASUREMENTS.json"),&metadata)?;
            originals.insert("UNADMITTED-READOUT.bin",model.digest().to_string());originals.insert("MEASUREMENTS.json",Digest32::of_bytes(&metadata).to_string());
        }
        capture.report["original_files"]=serde_json::to_value(originals)?;
        let returned=serde_json::to_vec(&capture.report)?;write_new(&attempt.directory.join("ORIGINAL-RETURN.json"),&returned)?;
        File::open(&attempt.directory)?.sync_all()?;Ok(Digest32::of_bytes(&returned))
    })();
    match archived {Ok(digest)=>capture.archive=Some(digest),Err(error)=>capture.archive_error=Some(error.to_string())}
    Ok(capture)
}
