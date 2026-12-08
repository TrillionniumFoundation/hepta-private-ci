#![cfg(unix)]
//! Opt-in actual Qwen through ordinary CLI processes; no fake source/backend.
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::{Value,json};
use std::fs::{File,OpenOptions};
use std::io::Write;
use std::os::unix::fs::{OpenOptionsExt,PermissionsExt};
use std::path::{Path,PathBuf};
use std::process::Command;
type Result<T>=std::result::Result<T,Box<dyn std::error::Error+Send+Sync>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Config { schema:String,output:PathBuf,namespace:String,process:Value,public_request:Value }
fn write_new(path:&Path,bytes:&[u8]) -> Result<()> {
    let mut file=OpenOptions::new().write(true).create_new(true).mode(0o600).open(path)?;
    file.write_all(bytes)?;file.sync_all()?;Ok(())
}
fn command(binary:&Path,root:&Path,name:&str,request:Value) -> Result<Value> {
    let bytes=serde_json::to_vec(&request)?;
    let request_path=root.join(format!("{name}-REQUEST.json"));
    let receipt_path=root.join(format!("{name}-RECEIPT.json"));
    write_new(&request_path,&bytes)?;
    let output=Command::new(binary).args([request_path.as_os_str(),std::ffi::OsStr::new(&Digest32::of_bytes(&bytes).to_string()),receipt_path.as_os_str()]).output()?;
    write_new(&root.join(format!("{name}-STDOUT.bin")),&output.stdout)?;
    write_new(&root.join(format!("{name}-STDERR.bin")),&output.stderr)?;
    write_new(&root.join(format!("{name}-STATUS.json")),&serde_json::to_vec(&json!({"exit_code":output.status.code(),"success":output.status.success()}))?)?;
    File::open(root)?.sync_all()?;
    if !output.status.success() { return Err(format!("actual normal command {name} failed; original receipts retained").into()); }
    let receipt:Value=serde_json::from_slice(&std::fs::read(receipt_path)?)?;
    assert_eq!(serde_json::from_slice::<Value>(&output.stdout)?,receipt);
    Ok(receipt)
}

#[test]
#[ignore="performs two actual Qwen forwards through normal CLI, then cold recovery; requires exact original assets and seven-file implementation pins"]
fn normal_entry_runs_frozen_features_and_cold_recovers_without_legacy_readout() -> Result<()> {
    let path=std::env::var_os("HEPTA_FROZEN_FEATURE_NATIVE_CONFIG").ok_or("explicit actual native feature config required")?;
    let expected:Digest32=std::env::var("HEPTA_FROZEN_FEATURE_NATIVE_CONFIG_SHA256")?.parse()?;
    let bytes=std::fs::read(path)?;
    if bytes.len()>64*1024 || Digest32::of_bytes(&bytes)!=expected { return Err("exact bounded original experiment config required".into()); }
    let config:Config=serde_json::from_slice(&bytes)?;
    if config.schema!="hepta.actual-normal-frozen-feature-experiment.v1" || !config.output.is_absolute() {
        return Err("explicit normal frozen-feature experiment required".into());
    }
    std::fs::create_dir(&config.output)?;
    std::fs::set_permissions(&config.output,std::fs::Permissions::from_mode(0o700))?;
    write_new(&config.output.join("CONFIG.json"),&bytes)?;
    let binary=codex_utils_cargo_bin::cargo_bin("hepta-learning-research")?;
    let policy=json!({"maximum_anchor_age_ms":900000,"maximum_wall_clock_skew_ms":5000});
    let first=command(&binary,&config.output,"CREATE",json!({"schema":"hepta.research-learning-command.v1","operation":"create",
        "data_directory":config.output.join("owners-data"),"custody_directory":config.output.join("owners-custody"),"namespace":config.namespace,
        "purpose_sha256":Digest32::of_bytes(b"actual normal feature source, new authored readout, no training/adoption").to_string(),
        "objective_sha256":Digest32::of_bytes(&serde_json::to_vec(&config.public_request)?).to_string(),
        "authority_lifetime_ms":900000,"clock_policy":policy}))?;
    let mut request=json!({"schema":"hepta.research-frozen-feature-command.v1","operation":"features","mode":"execute",
        "data_directory":config.output.join("owners-data"),"custody_directory":config.output.join("owners-custody"),"expected_pin":first["external_pin"],
        "clock_policy":policy,"process":config.process,"request":config.public_request,"attempt":config.output.join("feature-attempt")});
    let executed=command(&binary,&config.output,"EXECUTE",request.clone())?;
    request["mode"]=json!("recover");
    // Reopen must be independent of the mutable development package. The
    // original private attempt supplies every actual source byte on recovery.
    request["process"]["project_root"]=json!(config.output.join("absent-development-checkout"));
    request["process"]["assets"]=json!(config.output.join("absent-current-assets"));
    request["process"]["basis"]=json!(config.output.join("absent-current-basis"));
    let recovered=command(&binary,&config.output,"RECOVER",request)?;
    assert_eq!(executed["capture"]["original"],recovered["capture"]["original"]);
    assert_eq!((&executed["capture"]["new_forwards_this_command"],&recovered["capture"]["new_forwards_this_command"]),(&json!(2),&json!(0)));
    assert_eq!((&executed["capture"]["current_postcheck"],&recovered["capture"]["current_postcheck"]),(&json!({"Ok":null}),&json!({"Ok":null})));
    let report=json!({"schema":"hepta.actual-normal-frozen-feature-result.v1","status":"MECHANICAL_SOURCE_BOUNDARY_PASS",
        "normal_cli_processes":3,"actual_qwen_forward_passes":2,"actual_programs":0,"readout_training_updates":0,"science_n":0,"adoption":"NO_ADOPTION",
        "original":executed["capture"]["original"]});
    write_new(&config.output.join("RESULT.json"),&serde_json::to_vec(&report)?)?;
    File::open(&config.output)?.sync_all()?;
    println!("{}",serde_json::to_string(&report)?);
    Ok(())
}
