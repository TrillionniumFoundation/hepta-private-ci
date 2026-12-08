#![cfg(unix)]
//! Opt-in actual normal commands; every original is retained on failure.
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use serde_json::{Value,json};
use std::fs::{File,OpenOptions};
use std::io::Write;
use std::os::unix::fs::{DirBuilderExt,OpenOptionsExt};
use std::path::{Path,PathBuf};
type Result<T>=std::result::Result<T,Box<dyn std::error::Error+Send+Sync>>;
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Config {schema:String,output:PathBuf,namespace:String,process:Value,program:Value,training:Value,next_program:Value}
fn save(path:&Path,bytes:&[u8]) -> Result<()> {
    let mut file=OpenOptions::new().write(true).create_new(true).mode(0o600).open(path)?;
    file.write_all(bytes)?;file.sync_all()?;Ok(())
}
fn run(binary:&Path,root:&Path,name:&str,request:Value) -> Result<Value> {
    let bytes=serde_json::to_vec(&request)?;let path=root.join(format!("{name}-REQUEST.json"));let receipt=root.join(format!("{name}-RECEIPT.json"));
    save(&path,&bytes)?;
    let out=std::process::Command::new(binary).args([path.as_os_str(),std::ffi::OsStr::new(&Digest32::of_bytes(&bytes).to_string()),receipt.as_os_str()]).output()?;
    save(&root.join(format!("{name}-STDOUT.bin")),&out.stdout)?;save(&root.join(format!("{name}-STDERR.bin")),&out.stderr)?;
    save(&root.join(format!("{name}-STATUS.json")),&serde_json::to_vec(&json!({"success":out.status.success(),"exit_code":out.status.code()}))?)?;
    File::open(root)?.sync_all()?;
    if !out.status.success() {return Err(format!("normal {name} returned failure; original files retained; no retry").into());}
    let value:Value=serde_json::from_slice(&std::fs::read(receipt)?)?;
    assert_eq!(serde_json::from_slice::<Value>(&out.stdout)?,value);Ok(value)
}

#[test]
#[ignore="fresh actual namespace, two new software tasks, native Dataset/BCE/Artifact publication and cold pre-outcome shadow; four Qwen forwards, no old run replay"]
fn normal_entry_runs_fresh_native_bce_artifact_cold_and_next_task_shadow() -> Result<()> {
    actual_normal_chain(SourceUse::OriginalReplay)
}
#[test]
#[ignore="separate fresh namespace: original native fit plus explicit new source-session policies before the next task shadow; four Qwen forwards, no original run replay"]
fn normal_entry_uses_new_signed_source_session_for_current_readout_shadow() -> Result<()> {
    actual_normal_chain(SourceUse::NewSignedSession)
}
#[derive(Clone,Copy)]
enum SourceUse {OriginalReplay,NewSignedSession}
fn actual_normal_chain(source_use:SourceUse) -> Result<()> {
    let path=std::env::var_os("HEPTA_FRESH_READOUT_NATIVE_CONFIG").ok_or("explicit frozen whole-chain config required")?;
    let expected:Digest32=std::env::var("HEPTA_FRESH_READOUT_NATIVE_CONFIG_SHA256")?.parse()?;
    let bytes=std::fs::read(path)?;
    if bytes.len()>64*1024 || Digest32::of_bytes(&bytes)!=expected {return Err("whole-chain config bytes differ".into());}
    let config:Config=serde_json::from_slice(&bytes)?;
    let schema=match source_use {SourceUse::OriginalReplay=>"hepta.actual-normal-fresh-readout-artifact-next-task-experiment.v1",
        SourceUse::NewSignedSession=>"hepta.actual-normal-fresh-readout-source-session-next-task-experiment.v2"};
    if config.schema!=schema || !config.output.is_absolute()
        || config.program["directory"]!=json!(config.output.join("software-task")) || config.program["memory"]["mode"]!="initialize"
        || config.training["directory"]!=json!(config.output.join("gradient"))
        || config.next_program["directory"]!=json!(config.output.join("software-next-task")) || config.next_program["memory"]["mode"]!="existing"
        || config.next_program["run_id"]==config.program["run_id"] || config.next_program["episode_id"]==config.program["episode_id"]
        || config.next_program["workload_sha256"]==config.program["workload_sha256"] || config.next_program["objective_sha256"]!=config.program["objective_sha256"] {
        return Err("explicit absent namespace/task/fit roots required".into());
    }
    std::fs::DirBuilder::new().mode(0o700).create(&config.output)?;save(&config.output.join("CONFIG.json"),&bytes)?;
    let binary=codex_utils_cargo_bin::cargo_bin("hepta-learning-research")?;
    let policy=json!({"maximum_anchor_age_ms":900000,"maximum_wall_clock_skew_ms":5000});
    let create=run(&binary,&config.output,"CREATE",json!({"schema":"hepta.research-learning-command.v1","operation":"create",
        "data_directory":config.output.join("owners-data"),"custody_directory":config.output.join("owners-custody"),"namespace":config.namespace,
        "purpose_sha256":Digest32::of_bytes(b"fresh actual software readout learning, signed Artifact, cold next-task shadow; DEV only").to_string(),
        "objective_sha256":config.program["objective_sha256"],"authority_lifetime_ms":900000,"clock_policy":policy}))?;
    let original=run(&binary,&config.output,"PROGRAM",json!({"schema":"hepta.research-frozen-program-command.v1","operation":"program",
        "data_directory":config.output.join("owners-data"),"custody_directory":config.output.join("owners-custody"),"expected_pin":create["external_pin"],
        "clock_policy":policy,"process":config.process,"task":config.program}))?;
    let program=&original["program"]["complete_result"];
    assert!(program["actual_actor_goal_error"].is_boolean());assert_eq!(program["research"]["status"],"original_received");
    let root=config.output.join("software-task/AUTHORED-READOUT-ROOT.bin");
    let mut task=config.training;
    task["authored_root"]=json!(root);task["authored_root_sha256"]=json!(Digest32::of_bytes(&std::fs::read(&root)?).to_string());
    task["original_receptions"]=json!([{"path":config.output.join("software-task/native-reception/ORIGINAL.bundle"),"sha256":program["research"]["bundle_sha256"]}]);
    task["objective_sha256"]=config.program["objective_sha256"].clone();
    let trained=run(&binary,&config.output,"TRAIN",json!({"schema":"hepta.research-fresh-readout-command.v1","operation":"train_publish_fresh_readout",
        "data_directory":config.output.join("owners-data"),"custody_directory":config.output.join("owners-custody"),"expected_pin":create["external_pin"],
        "clock_policy":policy,"task":task}))?;
    let fit=&trained["fit"]["fit"];let returned=&fit["original_return"];
    assert_eq!(trained["fit"]["completion"],json!({"Ok":null}));assert_eq!(fit["actual_training_rows"],1);
    for field in ["numerical_error","model_postcheck_error","dataset_postcheck_error","source_postcheck_error"] {assert!(returned[field].is_null());}
    assert_eq!(returned["numerical_progress"]["completed_parameter_steps"],task["steps"]);
    let publication=&fit["publication"];assert_eq!(publication["complete"],true);assert!(fit["publication_error"].is_null());
    let root_publication=&publication["root"];let trained_publication=&publication["descendant"]["original_publication"];
    for value in [root_publication,trained_publication] {
        assert_eq!(value["dispatched"],true);assert!(value["original_receipt"]["registry_head_digest"].is_string());
        for field in ["publication_error","floor_error","archive_error","artifact_postcheck_error","source_postcheck_error"] {assert!(value[field].is_null());}
    }
    for field in ["pre_dispatch_error","dataset_postcheck_error","memory_postcheck_error"] {assert!(publication["descendant"][field].is_null());}
    let cold=run(&binary,&config.output,"COLD",json!({"schema":"hepta.research-fresh-readout-command.v1","operation":"recover_fresh_readout",
        "directory":config.output.join("gradient"),"original_return_sha256":fit["original_return_sha256"]}))?;
    assert_eq!(cold["original"]["readout_sha256"],fit["returned_readout_sha256"]);
    assert_eq!(cold["original"]["original_numerical_progress"],returned["numerical_progress"]);
    assert_eq!(cold["original"]["training_steps_executed_by_recovery"],0);
    let measurements=&cold["original"]["exact_metadata"]["measurements"];
    assert!(measurements["final_bce"].as_f64().ok_or("actual final loss")?<measurements["initial_bce"].as_f64().ok_or("actual initial loss")?);
    assert!(measurements["maximum_training_probability_change"].as_f64().ok_or("actual probability change")?>0.0);
    let cost:Value=serde_json::from_slice(&std::fs::read(config.output.join("software-task/FEATURE-COST.json"))?)?;
    assert_eq!(cost["actual_forwards"],2);
    let original_uses_bytes=std::fs::read(config.output.join("gradient/REPLAY-USES.json"))?;
    let mut next_request=json!({"schema":"hepta.research-frozen-program-command.v1","operation":"program_with_current_readout_shadow",
        "data_directory":config.output.join("owners-data"),"custody_directory":config.output.join("owners-custody"),"expected_pin":create["external_pin"],
        "clock_policy":policy,"process":config.process,"task":config.next_program,
        "shadow":{"payload_sha256":publication["payload_sha256"],"readout_sha256":publication["readout_sha256"],
            "full_manifest_sha256":trained_publication["manifest_sha256"],"native_dataset_sha256":fit["native_dataset_sha256"],
            "maximum_source_bytes":task["maximum_source_bytes"],"maximum_source_elapsed_micros":task["maximum_source_elapsed_micros"]}});
    if matches!(source_use,SourceUse::NewSignedSession) {
        next_request["schema"]=json!("hepta.research-frozen-program-source-session-command.v2");
        next_request["operation"]=json!("program_with_source_session_readout_shadow");
        next_request["source_session"]=json!({"session_id":format!("source-session:{}",config.next_program["run_id"].as_str().ok_or("next run absent")?),
            "maximum_lifetime_seconds":120});
    }
    let next=run(&binary,&config.output,"NEXT-PROGRAM",next_request)?;
    assert_eq!(next["program"]["completion"],json!({"Ok":null}));
    let next_program=&next["program"]["complete_result"];assert!(next_program["actual_actor_goal_error"].is_boolean());
    assert_eq!(next_program["research"]["status"],"original_received");assert_eq!(next_program["learned_selector_used"],false);
    let shadow=&next_program["pre_outcome_readout_shadow"];
    assert_eq!(shadow["status"],"CURRENT_SHADOW_RETURN");assert_eq!(shadow["readout_sha256"],fit["returned_readout_sha256"]);
    assert_eq!(shadow["artifact_payload_sha256"],publication["payload_sha256"]);assert_eq!(shadow["full_manifest_sha256"],trained_publication["manifest_sha256"]);
    assert_eq!(shadow["native_dataset_sha256"],fit["native_dataset_sha256"]);assert_eq!(shadow["next_task_run_id"],config.next_program["run_id"]);
    assert_eq!(std::fs::read(config.output.join("gradient/REPLAY-USES.json"))?,original_uses_bytes);
    if matches!(source_use,SourceUse::NewSignedSession) {
        let old:Value=serde_json::from_slice(&original_uses_bytes)?;
        let session=&shadow["new_source_session"];let batch=&session["grant_batch"];
        for field in ["signature_archive_error","signature_admission_error","grant_archive_error","grant_admission_error"] {assert!(session[field].is_null());}
        assert_eq!(session["historical_signatures_or_policies_renewed"],false);assert_eq!(session["numerical_consumer_submitted"],true);
        assert!(batch["batch_error"].is_null());assert_eq!(batch["completed_grants"],old["sources"].as_array().ok_or("original policies absent")?.len());
        assert_eq!(batch["signed_intent_sha256"],shadow["source_use"]["fresh_signed_payload_sha256"]);
        for (returned,prior) in batch["grant_returns"].as_array().ok_or("actual new policy returns absent")?.iter().zip(old["sources"].as_array().ok_or("old policies absent")?) {
            assert!(returned["archive_error"].is_null());let returned=&returned["returned"];
            for field in ["return_error","cut_completion_error","authority_postcheck_error"] {assert!(returned[field].is_null());}
            assert_eq!(returned["dispatch"],"SUBMITTED");let current=&returned["original_return"];
            for field in ["policy_id","owner","consumer","workspace","memory"] {assert_eq!(current[field],prior[field]);}
            assert_eq!(current["policy_revision"].as_u64(),prior["policy_revision"].as_u64().and_then(|n|n.checked_add(1)));
            let expires=current["expires_at_unix_seconds"].as_u64().ok_or("new policy expiry absent")?;
            assert!(expires>prior["expires_at_unix_seconds"].as_u64().ok_or("old expiry absent")?);
            assert!(expires.checked_mul(1000).ok_or("new expiry overflow")?<=shadow["source_use"]["fresh_expires_at_original_ms"].as_u64().ok_or("fresh signature expiry absent")?);
        }
    }
    assert_eq!(shadow["actual_before_decision_ledger_head"],shadow["actual_after_shadow_ledger_head"]);
    assert!(shadow["actual_before_decision_ledger_head"].is_string());assert_eq!(shadow["completed_dot_products"],2);
    for field in ["numerical_error","numerical_postcheck_error","dataset_postcheck_error","memory_postcheck_error","artifact_postcheck_error",
        "after_shadow_ledger_error","completed_clock_error"] {assert!(shadow[field].is_null());}
    let values=shadow["returned_values"].as_array().ok_or("actual next-task numeric values absent")?;assert_eq!(values.len(),2);
    let mut changed=false;
    for value in values {
        let p=value["new_uncalibrated_goal_error"].as_f64().ok_or("actual uncalibrated number absent")?;
        assert!(p.is_finite() && (0.0..=1.0).contains(&p));assert_eq!(value["authored_baseline"],0.5);assert!(value["qualified_upper_risk"].is_null());
        changed|=(p-0.5).abs()>1e-12;
    }
    assert!(changed,"the new actual head must change at least one next-task number; this is not a gain or qualification claim");
    let saved:Value=serde_json::from_slice(&std::fs::read(config.output.join("software-next-task/PRE-OUTCOME-READOUT-SHADOW.json"))?)?;
    assert_eq!(&saved,shadow);
    let relation=original_relation(&config.output.join("software-next-task/native-reception/ORIGINAL.bundle"),
        next_program["research"]["bundle_sha256"].as_str().ok_or("next actual reception pin absent")?.parse()?)?;
    assert!(shadow["protected_completed_unix_ms"].as_u64().ok_or("actual shadow time absent")?
        <=relation["observed_at_ms"].as_u64().ok_or("actual next Outcome time absent")?);
    assert_eq!(relation["semantic_source_sha256"],shadow["feature_source_sha256"]);
    let next_cost:Value=serde_json::from_slice(&std::fs::read(config.output.join("software-next-task/FEATURE-COST.json"))?)?;
    assert_eq!(next_cost["actual_forwards"],2);
    let result=json!({"schema":"hepta.actual-normal-fresh-readout-artifact-next-task-boundary.v1","status":"NATIVE_READOUT_CURRENT_SHADOW_MECHANISM_PASS",
        "source_authorization":match source_use {SourceUse::OriginalReplay=>"original-current-Replay",SourceUse::NewSignedSession=>"new-signed-source-session"},
        "normal_commands":5,"actual_frozen_qwen_forwards":4,"actual_selected_programs":2,"actual_readout_gradient_steps":task["steps"],
        "feature_costs":[cost,next_cost],"native_dataset_sha256":fit["native_dataset_sha256"],"measurements":measurements,"cold_original":cold["original"],
        "publication":publication,"actual_next_task_shadow":shadow,"actual_next_task_outcome":next_program["actual_actor_goal_error"],
        "encoder_weights_updated":false,"artifact_current_at_use":true,"next_task_numerical_use":true,"learned_selector_used":false,
        "system_benefit_established":false,"independent_science_n":0,"adoption":"NO_ADOPTION"});
    save(&config.output.join("RESULT.json"),&serde_json::to_vec(&result)?)?;File::open(&config.output)?.sync_all()?;
    println!("{}",serde_json::to_string(&result)?);Ok(())
}

fn original_relation(path:&Path,expected:Digest32) -> Result<Value> {
    let bytes=std::fs::read(path)?;
    if bytes.len()>4*1024*1024 || Digest32::of_bytes(&bytes)!=expected {return Err("full original next-task reception differs".into());}
    let mut tail=bytes.strip_prefix(b"hepta.agentd.native-program-feedback-reception.v1\0").ok_or("actual reception domain differs")?;
    let mut parts=Vec::new();
    for _ in 0..9 {let n=usize::try_from(u64::from_le_bytes(tail.get(..8).ok_or("reception frame absent")?.try_into()?))?;
        tail=&tail[8..];parts.push(tail.get(..n).ok_or("reception frame incomplete")?);tail=&tail[n..];}
    if !tail.is_empty() {return Err("extra reception bytes".into());}
    let signed:Value=serde_json::from_slice(parts[8])?;
    if signed["schema"]!="hepta.registered-program.original-signed-outcome.v1" {return Err("native original Observer envelope absent".into());}
    Ok(signed["relation"].clone())
}
