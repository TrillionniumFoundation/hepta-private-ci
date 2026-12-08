//! Files are artificial loader inputs, not an encoder or authority fixture.
use super::*;
use pretty_assertions::assert_eq;

fn fixture() -> Result<(tempfile::TempDir,ResearchReadoutDecisionTaskV1,BTreeMap<PathBuf,Digest32>,serde_json::Value)> {
    let temporary=tempfile::tempdir()?;let root=temporary.path();
    let package=PathBuf::from("experiments/verification_cell_verify1");
    std::fs::create_dir_all(root.join(&package))?;std::fs::create_dir(root.join("attempts"))?;
    let mut sources=BTreeMap::new();
    for name in ["__init__.py","software_action.py","software_tasks.py","software_feature_service.py","software_backend.py",
        "torch_backend.py","model_backend.py","model_protocol.py","software_service.py","model_heads.py"] {
        let bytes=b"# synthetic loader input; never executed\n";
        std::fs::write(root.join(&package).join(name),bytes)?;sources.insert(package.join(name),Digest32::of_bytes(bytes));
    }
    let workload=serde_json::json!({"schema":"hepta.registered-software-workload.v1","source_sha256":{
        "software_action.py":sources[&package.join("software_action.py")].to_string(),
        "software_tasks.py":sources[&package.join("software_tasks.py")].to_string()},"episodes":[{
        "episode_id":"loader-episode","hidden_suite":[{"expected":"private-sentinel-never-in-feature-input"}],
        "public_request":{"schema":"hepta.software-inference-request.v1","request_id":"historical-description",
            "candidates":[{"candidate_id":"program.left","view":{"schema":"hepta.software-view.v1","context":"numeric",
                "specification":"return input unchanged","source":"def solve(x): return x"}},
                {"candidate_id":"program.right","view":{"schema":"hepta.software-view.v1","context":"numeric",
                "specification":"return input unchanged","source":"def solve(x): return x + 1"}}]}}]});
    let bytes=serde_json::to_vec(&workload)?;std::fs::write(root.join("workload.json"),&bytes)?;
    let task=ResearchReadoutDecisionTaskV1 {actor:RegisteredSoftwareProcessConfigV1 {python:root.join("not-executed-python"),
        project_root:root.to_path_buf(),workload:root.join("workload.json"),attempts_root:root.join("attempts"),maximum_elapsed:Duration::from_secs(1)},
        run_id:"new-loader-run".into(),episode_id:"loader-episode".into(),workload:Digest32::of_bytes(&bytes),source_session_id:StableId::new("source-loader")?,
        model_use_lease_id:"model-loader".into(),maximum_source_bytes:1024,maximum_source_elapsed_micros:1_000_000,model_use_lifetime_ms:1_000};
    Ok((temporary,task,sources,workload))
}

#[test]
fn private_task_fields_never_enter_the_public_feature_request() -> Result<()> {
    let (_temporary,mut task,sources,mut workload)=fixture()?;
    let actual=load_public_task(&task,&sources)?;
    assert_eq!(actual.request_id,"new-loader-run");
    assert!(!std::str::from_utf8(&actual.canonical_bytes()?)?.contains("private-sentinel"));
    workload["episodes"][0]["hidden_suite"]=serde_json::json!([{"expected":"different-private-target"}]);
    let bytes=serde_json::to_vec(&workload)?;std::fs::write(&task.actor.workload,&bytes)?;task.workload=Digest32::of_bytes(&bytes);
    assert_eq!(load_public_task(&task,&sources)?,actual);
    workload["episodes"][0]["public_request"]["expected"]=serde_json::json!("forbidden-target");
    let bytes=serde_json::to_vec(&workload)?;std::fs::write(&task.actor.workload,&bytes)?;task.workload=Digest32::of_bytes(&bytes);
    assert!(load_public_task(&task,&sources).is_err());Ok(())
}

#[test]
fn registered_source_replacement_and_ambiguous_episode_are_rejected() -> Result<()> {
    let (_temporary,mut task,sources,mut workload)=fixture()?;
    let episode=workload["episodes"][0].clone();workload["episodes"].as_array_mut().ok_or("fixture episodes absent")?.push(episode);
    let bytes=serde_json::to_vec(&workload)?;std::fs::write(&task.actor.workload,&bytes)?;task.workload=Digest32::of_bytes(&bytes);
    assert!(load_public_task(&task,&sources).is_err());
    workload["episodes"].as_array_mut().ok_or("fixture episodes absent")?.pop();
    let bytes=serde_json::to_vec(&workload)?;std::fs::write(&task.actor.workload,&bytes)?;task.workload=Digest32::of_bytes(&bytes);
    std::fs::write(task.actor.project_root.join("experiments/verification_cell_verify1/software_action.py"),b"# substituted source\n")?;
    assert!(load_public_task(&task,&sources).is_err());Ok(())
}

// Actual namespace/key custody, but every model/source pin below is an
// explicit authored fixture. Neither an encoder nor a program is invoked.
fn authored_signed_plan_fixture() -> Result<(tempfile::TempDir,ResearchLearningNamespaceV1,FrozenResearchReadoutDecisionPlanV1)> {
    use codex_hepta_contracts::{AgentId,Sha256Digest,HostAuthorityClockPolicyV1};
    let (temporary,task,sources,_)=fixture()?;let path=std::fs::canonicalize(temporary.path())?;
    let objective=Digest32::of_bytes(b"authored pre-feature custody fixture; no model or task execution");
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 {data_directory:path.join("owner-data"),custody_directory:path.join("owner-custody")},
        namespace:"research:pre-feature-custody-fixture".into(),purpose_digest:objective,objective_digest:objective,
        authority_lifetime_ms:300_000,clock_policy:HostAuthorityClockPolicyV1 {
            maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    let d=Digest32::of_bytes(b"synthetic feature-only identity, never executed");
    let basis=crate::FrozenSoftwareFeatureBasisV1::new(crate::SemanticEncoderIdentityV1 {
        model_repository:"unit/pre-feature-custody".into(),model_revision:"c".repeat(40),
        weight_files:BTreeMap::from([("model.safetensors".into(),d.to_string())]),
        tokenizer_sha256:d.to_string(),prompt_template_sha256:d.to_string(),hidden_layer:-1,
        normalization:"none; final prompt token float32; no train/test shared whitening".into(),backend_sha256:d.to_string(),
    },d)?;
    let request=load_public_task(&task,&sources)?;
    let original=serde_json::to_vec(&serde_json::json!({"schema":"authored-pre-feature-mechanism-fixture",
        "namespace":namespace.pin,"public_request":request,"objective":objective.to_string(),"actual_model":false}))?;
    let journal=files::create_directory(&namespace._custody,"authored-pre-feature-plan")?;
    files::write_new(&journal,"PROTOCOL.json",&original)?;
    let plan=FrozenResearchReadoutDecisionPlanV1 {task,request,namespace:namespace.pin.clone(),
        consumer:FederationConsumerAccess::new(AgentId::parse("6e655cb2-00d5-4fa2-b04a-4baad156ffcc")?,Sha256Digest::for_bytes(b"authored-test-workspace")),
        artifact:d,readout:d,dataset:d,manifest:d,basis,implementation:b"authored only".to_vec(),
        digest:Digest32::of_bytes(&original),original,journal,roots:namespace.roots.clone(),
        learning:namespace.learning.clone(),clock:namespace.clock.clone(),objective};
    Ok((temporary,namespace,plan))
}

#[test]
fn actual_generator_preserves_one_original_plan_and_verifies_before_feature_entry() -> Result<()> {
    let (_temporary,namespace,plan)=authored_signed_plan_fixture()?;
    let attempted=namespace.sign_readout_feature_plan(&plan,/*lifetime_ms*/60_000)?;
    attempted.original_archive?;
    let signed=attempted.admission?;
    let original=attempted.original;
    // The custody layer re-reads the same actual signature. The plan journal
    // independently rejects a second create-only admission, with no resign.
    let repeated=namespace.sign_readout_feature_plan(&plan,/*lifetime_ms*/60_000)?;
    assert_eq!(repeated.original,original);
    assert!(repeated.original_archive.is_err());assert!(repeated.admission.is_err());
    let entry=signed.admit_feature(&plan)?;
    let body:serde_json::Value=serde_json::from_slice(entry.original_bytes())?;
    assert_eq!(body["complete_plan_sha256"],plan.digest.to_string());
    let now=body["entry_original_unix_ms"].as_u64().ok_or("actual original entry time absent")?;
    assert!(original.issued_at<=now && now<=original.expires_at);
    assert_eq!(namespace.learning.try_with_writer(|writer|writer.witness_frontier())??,codex_hepta_learning_ledger::LedgerWitnessFrontier::empty());
    Ok(())
}

#[test]
fn changed_frozen_protocol_prevents_feature_entry_and_keeps_original_signature() -> Result<()> {
    use std::io::Write;
    let (_temporary,namespace,plan)=authored_signed_plan_fixture()?;
    let attempted=namespace.sign_readout_feature_plan(&plan,/*lifetime_ms*/60_000)?;
    let signed=attempted.admission?;
    let original=files::read(&plan.journal,"PRE-FEATURE-GENERATOR.json",32*1024)?;
    let mut protocol=files::open_file(&plan.journal,"PROTOCOL.json")?;
    protocol.set_len(0)?;protocol.write_all(b"changed original public task")?;protocol.sync_all()?;
    assert!(signed.admit_feature(&plan).is_err());
    assert_eq!(files::read(&plan.journal,"PRE-FEATURE-GENERATOR.json",32*1024)?,original);
    assert!(files::read(&plan.journal,"FEATURE-INTENT.json",32*1024).is_err());
    assert!(namespace.sign_readout_feature_plan(&plan,/*lifetime_ms*/60_000).is_err());
    Ok(())
}
