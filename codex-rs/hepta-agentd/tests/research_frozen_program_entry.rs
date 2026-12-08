#![cfg(unix)]
//! Opt-in real model/program via ordinary commands, never an authored backend.
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::{Value,json};
use std::fs::{File,OpenOptions};
use std::io::Write;
use std::os::unix::fs::{DirBuilderExt,OpenOptionsExt};
use std::path::{Path,PathBuf};
type Result<T>=std::result::Result<T,Box<dyn std::error::Error+Send+Sync>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Config {schema:String,output:PathBuf,namespace:String,process:Value,task:Value}
fn save(path:&Path,bytes:&[u8]) -> Result<()> {
    let mut file=OpenOptions::new().write(true).create_new(true).mode(0o600).open(path)?;
    file.write_all(bytes)?;file.sync_all()?;Ok(())
}
fn run(binary:&Path,root:&Path,name:&str,request:Value) -> Result<Value> {
    let bytes=serde_json::to_vec(&request)?;let input=root.join(format!("{name}-REQUEST.json"));let receipt=root.join(format!("{name}-RECEIPT.json"));
    save(&input,&bytes)?;
    let output=std::process::Command::new(binary).args([input.as_os_str(),std::ffi::OsStr::new(&Digest32::of_bytes(&bytes).to_string()),receipt.as_os_str()]).output()?;
    save(&root.join(format!("{name}-STDOUT.bin")),&output.stdout)?;save(&root.join(format!("{name}-STDERR.bin")),&output.stderr)?;
    save(&root.join(format!("{name}-STATUS.json")),&serde_json::to_vec(&json!({"exit_code":output.status.code(),"success":output.status.success()}))?)?;
    File::open(root)?.sync_all()?;
    if !output.status.success() {return Err(format!("actual ordinary command {name} failed; originals retained").into());}
    let value:Value=serde_json::from_slice(&std::fs::read(receipt)?)?;
    assert_eq!(serde_json::from_slice::<Value>(&output.stdout)?,value);Ok(value)
}

#[test]
#[ignore="executes two actual Qwen forwards and one controlled program through enrolled ordinary owners; needs exact private workload and complete feature/actor source pins"]
fn normal_entry_runs_actual_frozen_program_and_independent_native_outcome() -> Result<()> {
    let path=std::env::var_os("HEPTA_FROZEN_PROGRAM_NATIVE_CONFIG").ok_or("explicit actual normal software config required")?;
    let expected:Digest32=std::env::var("HEPTA_FROZEN_PROGRAM_NATIVE_CONFIG_SHA256")?.parse()?;
    let bytes=std::fs::read(path)?;
    if bytes.len()>64*1024 || Digest32::of_bytes(&bytes)!=expected {return Err("exact bounded original software experiment config required".into());}
    let config:Config=serde_json::from_slice(&bytes)?;
    if config.schema!="hepta.actual-normal-frozen-program-experiment.v1" || !config.output.is_absolute()
        || config.task["directory"]!=json!(config.output.join("software-task")) || config.task["memory"]["mode"]!="initialize" {
        return Err("predeclared new ordinary software task and independent namespace required".into());
    }
    std::fs::DirBuilder::new().mode(0o700).create(&config.output)?;save(&config.output.join("CONFIG.json"),&bytes)?;
    let binary=codex_utils_cargo_bin::cargo_bin("hepta-learning-research")?;
    let policy=json!({"maximum_anchor_age_ms":900000,"maximum_wall_clock_skew_ms":5000});
    let create=run(&binary,&config.output,"CREATE",json!({"schema":"hepta.research-learning-command.v1","operation":"create",
        "data_directory":config.output.join("owners-data"),"custody_directory":config.output.join("owners-custody"),"namespace":config.namespace,
        "purpose_sha256":Digest32::of_bytes(b"ordinary frozen encoder, new constant readout, actual software Outcome only").to_string(),
        "objective_sha256":config.task["objective_sha256"],"authority_lifetime_ms":900000,"clock_policy":policy}))?;
    let program=run(&binary,&config.output,"PROGRAM",json!({"schema":"hepta.research-frozen-program-command.v1","operation":"program",
        "data_directory":config.output.join("owners-data"),"custody_directory":config.output.join("owners-custody"),"expected_pin":create["external_pin"],
        "clock_policy":policy,"process":config.process,"task":config.task}))?;
    assert_eq!(program["program"],serde_json::from_slice::<Value>(&std::fs::read(config.output.join("software-task/RESULT.json"))?)?);
    let actual=&program["program"]["complete_result"];
    assert!(actual["actual_actor_goal_error"].is_boolean());
    assert_eq!(actual["research"]["status"],json!("original_received"));
    assert!(actual["research"]["source_postcheck_error"].is_null());
    assert_eq!(program["program"]["completion"],json!({"Ok":null}));
    let opened=run(&binary,&config.output,"OPEN",json!({"schema":"hepta.research-learning-command.v1","operation":"open",
        "data_directory":config.output.join("owners-data"),"custody_directory":config.output.join("owners-custody"),"expected_pin":create["external_pin"],"clock_policy":policy}))?;
    assert_eq!(opened["external_pin"],create["external_pin"]);
    let cost:Value=serde_json::from_slice(&std::fs::read(config.output.join("software-task/FEATURE-COST.json"))?)?;
    assert_eq!(cost["actual_forwards"],json!(2));
    let result=json!({"schema":"hepta.actual-normal-frozen-program-boundary.v1","status":"NATIVE_SOURCE_MECHANISM_PASS", "normal_commands":3,
        "actual_frozen_qwen_forwards":2,"actual_selected_programs":1,"feature_cost":cost,"native_result":actual,
        "neural_training_updates":0,"independent_science_n":0,"adoption":"NO_ADOPTION"});
    save(&config.output.join("RESULT.json"),&serde_json::to_vec(&result)?)?;File::open(&config.output)?.sync_all()?;
    println!("{}",serde_json::to_string(&result)?);Ok(())
}
