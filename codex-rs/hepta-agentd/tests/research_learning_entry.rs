#![cfg(unix)]
//! Two ordinary binary invocations: real initialization followed by cold open.
//! No compiled fixture key, virtual clock, task, learner or model is supplied.
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde_json::{Value,json};
use std::path::Path;
use std::process::Command;

type Result<T>=std::result::Result<T,Box<dyn std::error::Error+Send+Sync>>;
fn command(binary:&Path,root:&Path,name:&str,request:Value) -> Result<Value> {
    let bytes=serde_json::to_vec(&request)?;
    let request_path=root.join(format!("{name}-request.json"));
    let receipt_path=root.join(format!("{name}-receipt.json"));
    std::fs::write(&request_path,&bytes)?;
    let output=Command::new(binary).args([request_path.as_os_str(),std::ffi::OsStr::new(&Digest32::of_bytes(&bytes).to_string()),receipt_path.as_os_str()]).output()?;
    if !output.status.success() { return Err(format!("normal research command failed: {}",String::from_utf8_lossy(&output.stderr)).into()); }
    let original=std::fs::read(receipt_path)?;
    let receipt:Value=serde_json::from_slice(&original)?;
    assert_eq!(serde_json::from_slice::<Value>(&output.stdout)?,receipt);
    Ok(receipt)
}
#[test]
fn normal_entry_creates_and_cold_opens_original_research_learning_owners() -> Result<()> {
    let temporary=tempfile::tempdir()?;
    let root=std::fs::canonicalize(temporary.path())?;
    let binary=codex_utils_cargo_bin::cargo_bin("hepta-learning-research")?;
    let policy=json!({"maximum_anchor_age_ms":300000,"maximum_wall_clock_skew_ms":5000});
    let first=command(&binary,&root,"create",json!({"schema":"hepta.research-learning-command.v1","operation":"create",
        "data_directory":root.join("data"),"custody_directory":root.join("custody"),"namespace":"research:normal-cli-cold-owner",
        "purpose_sha256":Digest32::of_bytes(b"ordinary explicit owner initialization").to_string(),"objective_sha256":Digest32::of_bytes(b"no task executed").to_string(),
        "authority_lifetime_ms":300000,"clock_policy":policy}))?;
    let second=command(&binary,&root,"open",json!({"schema":"hepta.research-learning-command.v1","operation":"open",
        "data_directory":root.join("data"),"custody_directory":root.join("custody"),"expected_pin":first["external_pin"],"clock_policy":policy}))?;
    assert_eq!((&first["external_pin"],&first["actual_observer_principal"],&first["actual_learning_trust_sha256"]),
        (&second["external_pin"],&second["actual_observer_principal"],&second["actual_learning_trust_sha256"]));
    assert_eq!((&first["operation"],&second["operation"]),(&json!("created"),&json!("opened")));
    assert_eq!((&first["model_updates"],&second["model_updates"]),(&json!(0),&json!(0)));
    Ok(())
}

#[test]
fn normal_entry_explicitly_enrolls_and_cold_opens_distinct_selector_without_changing_old_create() -> Result<()> {
    let temporary=tempfile::tempdir()?;let root=std::fs::canonicalize(temporary.path())?;
    let binary=codex_utils_cargo_bin::cargo_bin("hepta-learning-research")?;
    let policy=json!({"maximum_anchor_age_ms":300000,"maximum_wall_clock_skew_ms":5000});
    let first=command(&binary,&root,"selector-create",json!({"schema":"hepta.research-learning-selector-command.v2","operation":"create_with_independent_selector",
        "data_directory":root.join("data"),"custody_directory":root.join("custody"),"namespace":"research:normal-selector-cli",
        "purpose_sha256":Digest32::of_bytes(b"explicit four-role namespace").to_string(),"objective_sha256":Digest32::of_bytes(b"no evaluation executed").to_string(),
        "authority_lifetime_ms":300000,"clock_policy":policy}))?;
    let second=command(&binary,&root,"selector-open",json!({"schema":"hepta.research-learning-command.v1","operation":"open",
        "data_directory":root.join("data"),"custody_directory":root.join("custody"),"expected_pin":first["external_pin"],"clock_policy":policy}))?;
    assert_eq!(first["external_pin"],second["external_pin"]);
    assert_eq!(first["operation"],"created_with_independent_selector");
    let identity:Value=serde_json::from_slice(&std::fs::read(root.join("data/IDENTITY.json"))?)?;
    assert_eq!(identity["schema"],"hepta.research-learning-namespace.independent-selector.v2");
    assert_eq!(identity["enrollments"].as_array().ok_or("enrollment array absent")?.len(),4);
    assert_eq!(first["adoption_status"],"NO_ADOPTION");
    Ok(())
}
