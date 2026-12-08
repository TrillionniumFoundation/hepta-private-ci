//! Real archived public request plus explicitly authored no-execution fixtures.
use super::*;
use crate::policy_tool_state_process::PolicyToolStateProcessConfigV1;
use pretty_assertions::assert_eq;
use serde_json::{Value, json};
use std::path::{Path, PathBuf};
use std::time::Duration;

const ORIGINAL: &[u8] = include_bytes!("../tests/fixtures/policy_tool_state_process/request-migrate-v1.json");

fn configured() -> Result<EventMemoryProcessConfigV1> {
    let value: Value = serde_json::from_slice(ORIGINAL)?;
    let identity = &value["expected_identity"];
    Ok(EventMemoryProcessConfigV1 { python:PathBuf::from("/qualification-only/no-execution/python"),
        python_sha256:identity["runtime"]["executable_sha256"].as_str().ok_or("original runtime")?.parse()?,
        project_root:PathBuf::from("/qualification-only/no-execution/project"),
        source_pins:identity["project_module_sha256"].as_object().ok_or("original sources")?.iter()
            .map(|(name, digest)| Ok((PathBuf::from(name), digest.as_str().ok_or("source pin")?.parse()?))).collect::<Result<_>>()?,
        runtime_sha256:RawObject::parse(ORIGINAL)?.object("expected_identity")?.hash("runtime")?,maximum_elapsed:Duration::from_secs(2) })
}

#[test]
fn original_tool_request_binds_sources_runtime_and_closed_public_profile() -> Result<()> {
    let config = PolicyToolStateProcessConfigV1::new(configured()?)?;
    LearningProcessProfileV1::ToolState.validate_request(config.common(), ORIGINAL)?;
    for (field, changed) in [("scope", json!("caller authority")), ("derivation_profile", json!("other rule")),
        ("schema", json!("hepta.public-stage-cas-child-identity.v2")), ("runtime", json!({"caller":"runtime"}))] {
        let mut value: Value = serde_json::from_slice(ORIGINAL)?;
        value["expected_identity"][field] = changed;
        assert!(LearningProcessProfileV1::ToolState.validate_request(config.common(), &serde_json::to_vec(&value)?).is_err());
    }
    let mut value: Value = serde_json::from_slice(ORIGINAL)?;
    value["expected_identity"]["project_module_sha256"]["stage_child.py"] = json!(Digest32::of_bytes(b"changed actual child").to_string());
    assert!(LearningProcessProfileV1::ToolState.validate_request(config.common(), &serde_json::to_vec(&value)?).is_err());
    value = serde_json::from_slice(ORIGINAL)?; value["private_owner"] = json!("not public");
    assert!(LearningProcessProfileV1::ToolState.validate_request(config.common(), &serde_json::to_vec(&value)?).is_err());
    Ok(())
}

#[test]
fn original_count_request_shape_and_tool_profile_cannot_be_interchanged() -> Result<()> {
    let mut config = configured()?;
    config.source_pins = LearningProcessProfileV1::EventCounts.required_files().iter()
        .map(|name|(PathBuf::from(name), Digest32::of_bytes(name.as_bytes()))).collect();
    config.validate()?;
    let runtime = json!({"fixture":"authored request-shape test only"});
    config.runtime_sha256 = Digest32::of_bytes(&serde_json::to_vec(&runtime)?);
    let count = serde_json::to_vec(&json!({"schema":"hepta.event-memory-live-import-request.v1", "transaction_id":"profile-only",
        "mode":"identity", "legacy_checkpoint_sha256":"53d73457b8365511452e2a642221e3b2f474a452606572d35dd64203244c5f99",
        "expected_source_identity":{"sources":serde_json::from_slice::<Value>(&config.manifest_bytes()?)?, "runtime":runtime},
        "prior_checkpoint":null,"sources":[],"operations":[]}))?;
    LearningProcessProfileV1::EventCounts.validate_request(&config, &count)?;
    assert!(LearningProcessProfileV1::ToolState.validate_request(&config, &count).is_err());
    assert!(LearningProcessProfileV1::EventCounts.validate_request(&configured()?, ORIGINAL).is_err());
    Ok(())
}

#[test]
fn tool_source_staging_uses_exact_ten_files_and_rejects_extra_private_namespace() -> Result<()> {
    let temp = tempfile::tempdir()?;
    let mut config = configured()?;
    config.project_root = temp.path().join("source");
    config.python = temp.path().join("authored-not-executable");
    std::fs::write(&config.python, b"source-staging check only; never spawned")?;
    config.python_sha256 = Digest32::of_bytes(b"source-staging check only; never spawned");
    let root = config.project_root.join(LearningProcessProfileV1::ToolState.package());
    std::fs::create_dir_all(&root)?;
    for (name, digest) in &mut config.source_pins {
        let bytes = format!("# authored staging fixture: {}\n", name.display());
        std::fs::write(root.join(name), &bytes)?;
        *digest = Digest32::of_bytes(bytes.as_bytes());
    }
    let attempt = temp.path().join("original");
    config.stage_new_profile(&attempt, LearningProcessProfileV1::ToolState)?;
    config.check_original_package_profile(&attempt, LearningProcessProfileV1::ToolState)?;
    assert!(!attempt.join("package/experiments/__init__.py").exists());
    let manifest = std::fs::read(attempt.join("SOURCE.json"))?;
    assert!(config.stage_new_profile(&attempt, LearningProcessProfileV1::ToolState).is_err());
    assert_eq!(std::fs::read(attempt.join("SOURCE.json"))?, manifest);
    std::fs::write(attempt.join("package/experiments/private_owner.py"), b"private = True\n")?;
    assert!(config.check_original_package_profile(&attempt, LearningProcessProfileV1::ToolState).is_err());
    config.source_pins.insert(PathBuf::from("private_owner.py"), Digest32::of_bytes(b"never allowed"));
    assert!(config.validate_profile(LearningProcessProfileV1::ToolState).is_err());
    config.source_pins.remove(Path::new("private_owner.py"));
    config.source_pins.remove(Path::new("stage_child.py"));
    assert!(config.validate_profile(LearningProcessProfileV1::ToolState).is_err());
    Ok(())
}
