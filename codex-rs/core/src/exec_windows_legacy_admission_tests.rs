use super::ExecCapturePolicy;
use super::ExecExpiration;
use super::ExecParams;
use super::SandboxPermissions;
use super::exec_windows_sandbox;
use anyhow::Result;
use codex_protocol::config_types::WindowsSandboxLevel;
use codex_protocol::error::CodexErrorDetails;
use codex_protocol::models::PermissionProfile;
use codex_utils_absolute_path::AbsolutePathBuf;
use codex_windows_sandbox::LegacyWindowsSandboxIsolationUnavailable;
use pretty_assertions::assert_eq;
use std::collections::HashMap;
use std::path::Path;
use std::time::Duration;

fn capture_request(cwd: AbsolutePathBuf, level: WindowsSandboxLevel, marker: &Path) -> ExecParams {
    ExecParams {
        command: vec![
            "C:\\Windows\\System32\\cmd.exe".to_string(),
            "/d".to_string(),
            "/c".to_string(),
            "echo started>\"%SPAWN_MARKER%\"".to_string(),
        ],
        cwd,
        expiration: ExecExpiration::Timeout(Duration::from_secs(/*secs*/ 5)),
        capture_policy: ExecCapturePolicy::ShellTool,
        env: HashMap::from([("SPAWN_MARKER".to_string(), marker.display().to_string())]),
        network: None,
        network_environment_id: None,
        sandbox_permissions: SandboxPermissions::UseDefault,
        windows_sandbox_level: level,
        windows_sandbox_private_desktop: true,
        justification: None,
        arg0: None,
    }
}

#[tokio::test]
async fn restricted_capture_refuses_before_automatic_elevation() -> Result<()> {
    for profile in [
        PermissionProfile::read_only(),
        PermissionProfile::workspace_write(),
    ] {
        let workspace = tempfile::tempdir()?;
        let cwd = AbsolutePathBuf::from_absolute_path(workspace.path())?;
        let marker = workspace.path().join("process-started.txt");
        let result = exec_windows_sandbox(
            capture_request(cwd.clone(), WindowsSandboxLevel::RestrictedToken, &marker),
            &profile,
            &cwd,
            std::slice::from_ref(&cwd),
            /*windows_sandbox_filesystem_overrides*/ None,
        )
        .await;
        let error = match result {
            Ok(_) => anyhow::bail!("legacy capture unexpectedly admitted the command"),
            Err(error) => error,
        };
        let CodexErrorDetails::Io(source) = error.details() else {
            anyhow::bail!("unexpected capture failure: {error}");
        };
        assert!(
            source
                .get_ref()
                .and_then(|error| error.downcast_ref::<LegacyWindowsSandboxIsolationUnavailable>())
                .is_some(),
            "unexpected capture failure: {source}"
        );
        assert!(!marker.try_exists()?);
        assert!(std::fs::read_dir(workspace.path())?.next().is_none());
    }
    Ok(())
}

#[tokio::test]
async fn disabled_capture_refuses_before_backend_provisioning() -> Result<()> {
    for profile in [
        PermissionProfile::read_only(),
        PermissionProfile::workspace_write(),
    ] {
        let workspace = tempfile::tempdir()?;
        let cwd = AbsolutePathBuf::from_absolute_path(workspace.path())?;
        let marker = workspace.path().join("process-started.txt");
        let result = exec_windows_sandbox(
            capture_request(cwd.clone(), WindowsSandboxLevel::Disabled, &marker),
            &profile,
            &cwd,
            std::slice::from_ref(&cwd),
            /*windows_sandbox_filesystem_overrides*/ None,
        )
        .await;
        let error = match result {
            Ok(_) => anyhow::bail!("Disabled capture unexpectedly admitted the command"),
            Err(error) => error,
        };
        let CodexErrorDetails::Io(source) = error.details() else {
            anyhow::bail!("unexpected capture failure: {error}");
        };
        assert_eq!(
            source.to_string(),
            "disabled Windows sandbox level cannot launch a sandbox capture"
        );
        assert!(!marker.try_exists()?);
        assert!(std::fs::read_dir(workspace.path())?.next().is_none());
    }
    Ok(())
}
