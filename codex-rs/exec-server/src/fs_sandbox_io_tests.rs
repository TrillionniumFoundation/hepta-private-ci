use std::collections::HashMap;
use std::os::unix::process::ExitStatusExt;
use std::time::Duration;

use codex_protocol::config_types::WindowsSandboxLevel;
use codex_protocol::models::PermissionProfile;
use codex_sandboxing::SandboxExecRequest;
use codex_sandboxing::SandboxType;
use codex_utils_path_uri::PathUri;
use pretty_assertions::assert_eq;

use super::run_command;
use crate::fs_helper::FsHelperOpenResponse;
use crate::fs_helper::FsHelperPayload;
use crate::fs_helper::FsHelperResponse;
use crate::rpc::internal_error;

fn helper_command(script: &str) -> std::io::Result<SandboxExecRequest> {
    let cwd = PathUri::from_host_native_path(std::env::current_dir()?)?;
    Ok(SandboxExecRequest {
        command: vec!["/bin/sh".to_string(), "-c".to_string(), script.to_string()],
        cwd: cwd.clone(),
        sandbox_policy_cwd: cwd,
        env: HashMap::new(),
        network: None,
        network_environment_id: None,
        sandbox: SandboxType::None,
        windows_sandbox_level: WindowsSandboxLevel::Disabled,
        windows_sandbox_private_desktop: false,
        permission_profile: PermissionProfile::Disabled,
        arg0: None,
    })
}

#[tokio::test]
async fn early_helper_refusal_preserves_exit_status_and_stderr() -> std::io::Result<()> {
    let command = helper_command(
        "exec 0<&-; printf '%s\n' 'fixture refused before reading stdin' >&2; exit 7",
    )?;
    // Exceed the pipe capacity so an early close cannot be hidden by buffering.
    let error = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        run_command(command, vec![b'x'; 1024 * 1024]),
    )
    .await
    .expect("refusing helper must settle")
    .expect_err("refusing helper must not succeed");

    let status = std::process::ExitStatus::from_raw(/*raw*/ 7 << 8);
    assert_eq!(
        error,
        internal_error(format!(
            "fs sandbox helper failed with status {status}: fixture refused before reading stdin"
        ))
    );
    Ok(())
}

#[tokio::test]
async fn successful_helper_exit_cannot_hide_failed_request_delivery() -> std::io::Result<()> {
    let response = serde_json::to_string(&FsHelperResponse::Ok(FsHelperPayload::Open(
        FsHelperOpenResponse {},
    )))
    .expect("serialize fixture response");
    let command = helper_command(&format!("exec 0<&-; printf '%s' '{response}'; exit 0"))?;

    tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        run_command(command, vec![b'x'; 1024 * 1024]),
    )
    .await
    .expect("closed-stdin helper must settle")
    .expect_err("a valid response must not hide failed request delivery");
    Ok(())
}
