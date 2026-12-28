use super::*;
use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;

use codex_hepta_contracts::AgentId;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnCaptureCapacityV1;

fn owner() -> Result<NativeTurnObservationOwnerV1> {
    NativeTurnObservationOwnerV1::new(
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")
            .map_err(|error| format!("observation fixture agent: {error:?}"))?,
        /*generation*/ 1,
        "fixture-model".to_string(),
        NativeTurnCaptureCapacityV1 {
            maximum_records: 1,
            maximum_payload_bytes: 1024,
        },
    )
    .map_err(|error| format!("observation fixture owner: {error:?}").into())
}

#[test]
fn unavailable_capture_is_explicit_private_and_does_not_decode_existing_state() -> Result<()> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let path = directory.path().canonicalize()?.join("observed.json");
    let mut output = ObservedTurnOutput::create(&path, "request-1")?;
    assert_eq!(
        std::fs::metadata(&path)?.permissions().mode() & 0o777,
        0o600
    );
    assert_eq!(
        output.finish(&owner()?),
        json!({
            "schema": "hepta.native.observed-turn-export-status.v1",
            "request_id": "request-1",
            "status": "unavailable",
            "observed_turn_digest": null,
            "reason": null
        })
    );
    assert_eq!(
        serde_json::from_slice::<Value>(&std::fs::read(&path)?)?,
        json!({
            "schema": "hepta.native.observed-turn-export.v1",
            "capture_status": "unavailable",
            "request_id": "request-1",
            "reason": "no_fresh_successful_observation",
            "authority": "deny_all"
        })
    );
    assert!(ObservedTurnOutput::create(&path, "request-1").is_err());
    Ok(())
}

#[test]
fn output_preflight_refuses_existing_paths_symlinks_and_public_parent() -> Result<()> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let root = directory.path().canonicalize()?;
    let existing = root.join("existing.json");
    std::fs::write(&existing, b"keep original")?;
    assert!(ObservedTurnOutput::create(&existing, "request-1").is_err());
    let link = root.join("alias.json");
    std::os::unix::fs::symlink(&existing, &link)?;
    assert!(ObservedTurnOutput::create(&link, "request-1").is_err());
    let parent_link = root.join("linked-parent");
    std::os::unix::fs::symlink(&root, &parent_link)?;
    assert!(ObservedTurnOutput::create(&parent_link.join("new.json"), "request-1").is_err());
    assert_eq!(std::fs::read(&existing)?, b"keep original");
    let public = root.join("public");
    std::fs::create_dir(&public)?;
    std::fs::set_permissions(&public, std::fs::Permissions::from_mode(0o755))?;
    assert!(ObservedTurnOutput::create(&public.join("new.json"), "request-1").is_err());
    assert!(!public.join("new.json").exists());
    assert!(ObservedTurnOutput::create(&root.join("public/../new.json"), "request-1").is_err());
    Ok(())
}

#[test]
fn replaced_output_reports_failure_without_overwriting_the_replacement() -> Result<()> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let root = directory.path().canonicalize()?;
    let path = root.join("observed.json");
    let mut output = ObservedTurnOutput::create(&path, "request-1")?;
    let original = std::fs::read(&path)?;
    let retained = root.join("original.json");
    std::fs::rename(&path, &retained)?;
    std::fs::write(&path, b"replacement must survive")?;
    assert_eq!(output.finish(&owner()?)["status"], "failed");
    assert_eq!(std::fs::read(&path)?, b"replacement must survive");
    assert_eq!(std::fs::read(&retained)?, original);
    Ok(())
}
