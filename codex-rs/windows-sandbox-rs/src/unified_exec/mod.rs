//! Unified exec session spawner for Windows sandboxing.
//!
//! This module is the thin orchestration layer for Windows unified-exec sessions.
//! Backend-specific mechanics live in sibling modules:
//! - `backends::legacy` adapts the direct restricted-token spawn path into a live session.
//! - `backends::elevated` adapts the elevated command-runner IPC path into the same session API.
//! - `backends::windows_common` holds the small shared Windows backend helpers
//!   used by both.

mod backends;

use crate::resolved_permissions::ResolvedWindowsSandboxPermissions;
use anyhow::Result;
use anyhow::bail;
use codex_protocol::config_types::WindowsSandboxLevel;
use codex_protocol::models::PermissionProfile;
use codex_utils_absolute_path::AbsolutePathBuf;
use codex_utils_pty::SpawnedProcess;
use std::collections::HashMap;
use std::path::Path;
use std::path::PathBuf;

/// Fully resolved Windows sandbox session launch request.
///
/// Callers should parse their own input shape first, then use this request to
/// share the elevated-vs-legacy backend selection and session launch path.
pub struct WindowsSandboxSessionRequest<'a> {
    pub permission_profile: &'a PermissionProfile,
    pub workspace_roots: &'a [AbsolutePathBuf],
    pub codex_home: &'a Path,
    pub command: Vec<String>,
    pub cwd: &'a Path,
    pub env_map: HashMap<String, String>,
    pub windows_sandbox_level: WindowsSandboxLevel,
    pub proxy_enforced: bool,
    pub network_proxy_restricting_sid: Option<String>,
    pub proxy_settings_mode: crate::WindowsSandboxProxySettingsMode,
    pub timeout_ms: Option<u64>,
    pub read_roots_override: Option<&'a [PathBuf]>,
    pub read_roots_include_platform_defaults: bool,
    pub write_roots_override: Option<&'a [PathBuf]>,
    pub deny_read_paths_override: &'a [AbsolutePathBuf],
    pub deny_write_paths_override: &'a [AbsolutePathBuf],
    pub tty: bool,
    pub stdin_open: bool,
    pub use_private_desktop: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum WindowsSandboxBackend {
    RestrictedToken,
    Elevated,
}

/// Historical policy-to-backend mapping, evaluated only after public level admission.
/// RestrictedToken and Disabled requests are rejected before this mapping runs.
///
/// A `WRITE_RESTRICTED` token limits ordinary write access through restricting
/// SIDs, but Windows can authorize deletion through a parent directory's
/// `FILE_DELETE_CHILD` right. That alternate authorization path means the
/// restricted-token backend cannot prove that deletion stays inside the
/// declared writable roots. Explicit filesystem overrides have the same
/// problem because their effective parent ACLs are not part of the token.
///
/// This mapping is retained for policy classification tests. It does not qualify
/// the direct token backend, or authorize changing a RestrictedToken request into
/// an Elevated one. Public admission requires the explicit Elevated level. If
/// that broker is unavailable, launch still fails without a legacy fallback.
fn select_windows_sandbox_backend(
    request: &WindowsSandboxSessionRequest<'_>,
) -> Result<WindowsSandboxBackend> {
    if matches!(request.windows_sandbox_level, WindowsSandboxLevel::Elevated) {
        return Ok(WindowsSandboxBackend::Elevated);
    }
    if request.proxy_enforced {
        bail!("managed networking requires the elevated Windows sandbox backend");
    }
    if request.network_proxy_restricting_sid.is_some() {
        bail!("network proxy restricting SID requires the elevated Windows sandbox backend");
    }

    let permissions =
        ResolvedWindowsSandboxPermissions::try_from_permission_profile_for_workspace_roots(
            request.permission_profile,
            request.workspace_roots,
        )?;
    let has_overrides = request.read_roots_override.is_some()
        || request.write_roots_override.is_some()
        || !request.deny_read_paths_override.is_empty()
        || !request.deny_write_paths_override.is_empty();

    Ok(if permissions.requires_elevated_filesystem(has_overrides) {
        WindowsSandboxBackend::Elevated
    } else {
        WindowsSandboxBackend::RestrictedToken
    })
}

pub async fn spawn_windows_sandbox_session_for_level(
    request: WindowsSandboxSessionRequest<'_>,
) -> Result<SpawnedProcess> {
    match request.windows_sandbox_level {
        WindowsSandboxLevel::RestrictedToken => {
            crate::legacy_admission::require_legacy_filesystem_isolation()?;
        }
        WindowsSandboxLevel::Elevated => {
            crate::elevated_admission::require_elevated_filesystem_isolation()?;
        }
        WindowsSandboxLevel::Disabled => {
            bail!("disabled Windows sandbox level cannot launch a sandbox session");
        }
    }
    match select_windows_sandbox_backend(&request)? {
        WindowsSandboxBackend::Elevated => {
            backends::elevated::spawn_windows_sandbox_session_elevated_for_permission_profile(
                request.permission_profile,
                request.workspace_roots,
                request.codex_home,
                request.command,
                request.cwd,
                request.env_map,
                request.proxy_enforced,
                request.network_proxy_restricting_sid,
                request.proxy_settings_mode,
                request.timeout_ms,
                request.read_roots_override,
                request.read_roots_include_platform_defaults,
                request.write_roots_override,
                request.deny_read_paths_override,
                request.deny_write_paths_override,
                request.tty,
                request.stdin_open,
                request.use_private_desktop,
            )
            .await
        }
        WindowsSandboxBackend::RestrictedToken => {
            spawn_windows_sandbox_session_legacy(
                request.permission_profile,
                request.workspace_roots,
                request.codex_home,
                request.command,
                request.cwd,
                request.env_map,
                request.timeout_ms,
                request.deny_read_paths_override,
                request.deny_write_paths_override,
                request.tty,
                request.stdin_open,
                request.use_private_desktop,
            )
            .await
        }
    }
}

#[allow(clippy::too_many_arguments)]
pub async fn spawn_windows_sandbox_session_legacy(
    permission_profile: &PermissionProfile,
    workspace_roots: &[AbsolutePathBuf],
    codex_home: &Path,
    command: Vec<String>,
    cwd: &Path,
    env_map: HashMap<String, String>,
    timeout_ms: Option<u64>,
    additional_deny_read_paths: &[AbsolutePathBuf],
    additional_deny_write_paths: &[AbsolutePathBuf],
    tty: bool,
    stdin_open: bool,
    use_private_desktop: bool,
) -> Result<SpawnedProcess> {
    crate::legacy_admission::require_legacy_filesystem_isolation()?;
    backends::legacy::spawn_windows_sandbox_session_legacy(
        permission_profile,
        workspace_roots,
        codex_home,
        command,
        cwd,
        env_map,
        timeout_ms,
        additional_deny_read_paths,
        additional_deny_write_paths,
        tty,
        stdin_open,
        use_private_desktop,
    )
    .await
}

#[allow(clippy::too_many_arguments)]
pub async fn spawn_windows_sandbox_session_elevated_for_permission_profile(
    permission_profile: &PermissionProfile,
    workspace_roots: &[AbsolutePathBuf],
    codex_home: &Path,
    command: Vec<String>,
    cwd: &Path,
    env_map: HashMap<String, String>,
    proxy_enforced: bool,
    network_proxy_restricting_sid: Option<String>,
    timeout_ms: Option<u64>,
    read_roots_override: Option<&[PathBuf]>,
    read_roots_include_platform_defaults: bool,
    write_roots_override: Option<&[PathBuf]>,
    deny_read_paths_override: &[AbsolutePathBuf],
    deny_write_paths_override: &[AbsolutePathBuf],
    tty: bool,
    stdin_open: bool,
    use_private_desktop: bool,
) -> Result<SpawnedProcess> {
    backends::elevated::spawn_windows_sandbox_session_elevated_for_permission_profile(
        permission_profile,
        workspace_roots,
        codex_home,
        command,
        cwd,
        env_map,
        proxy_enforced,
        network_proxy_restricting_sid,
        crate::WindowsSandboxProxySettingsMode::Reconcile,
        timeout_ms,
        read_roots_override,
        read_roots_include_platform_defaults,
        write_roots_override,
        deny_read_paths_override,
        deny_write_paths_override,
        tty,
        stdin_open,
        use_private_desktop,
    )
    .await
}

#[cfg(test)]
pub(crate) use backends::windows_common::finish_driver_spawn;
#[cfg(test)]
pub(crate) use backends::windows_common::make_runner_resizer;
#[cfg(test)]
pub(crate) use backends::windows_common::start_runner_pipe_writer;
#[cfg(test)]
pub(crate) use backends::windows_common::start_runner_stdin_writer;

#[cfg(test)]
mod backend_selection_tests;
#[cfg(test)]
mod tests;

// The original source classifier remains a non-admitting test profile.
#[cfg(test)]
/// Map a requested filesystem policy to its backend, without admitting execution.
///
/// A `WRITE_RESTRICTED` token limits ordinary write access through restricting
/// SIDs, but Windows can authorize deletion through a parent directory's
/// `FILE_DELETE_CHILD` right. That alternate authorization path means the
/// restricted-token backend cannot prove that deletion stays inside the
/// declared writable roots. Explicit filesystem overrides have the same
/// problem because their effective parent ACLs are not part of the token.
///
/// Explicit Elevated requests map to the broker's separate provisioning path.
/// The public entry refuses both unqualified backends before this selector,
/// including profiles this mapping would otherwise redirect to the broker. Disabled is an
/// invalid level for this sandbox-session API; ordinary disabled execution uses
/// SandboxType::None outside it. Neither backend selection nor a read-only profile
/// qualifies a deletion boundary under ambient parent rights. There is no fallback
/// from a failed backend to unrestricted execution.
fn select_windows_sandbox_backend_source16d(
    request: &WindowsSandboxSessionRequest<'_>,
) -> Result<WindowsSandboxBackend> {
    if matches!(request.windows_sandbox_level, WindowsSandboxLevel::Elevated) {
        return Ok(WindowsSandboxBackend::Elevated);
    }
    if request.proxy_enforced {
        bail!("managed networking requires the elevated Windows sandbox backend");
    }
    if request.network_proxy_restricting_sid.is_some() {
        bail!("network proxy restricting SID requires the elevated Windows sandbox backend");
    }

    let permissions =
        ResolvedWindowsSandboxPermissions::try_from_permission_profile_for_workspace_roots(
            request.permission_profile,
            request.workspace_roots,
        )?;
    let requires_elevated_filesystem = !permissions.has_full_disk_read_access()
        || permissions.uses_write_capabilities_for_cwd(request.cwd, &request.env_map)
        || request.read_roots_override.is_some()
        || request.write_roots_override.is_some()
        || !request.deny_read_paths_override.is_empty()
        || !request.deny_write_paths_override.is_empty();

    Ok(if requires_elevated_filesystem {
        WindowsSandboxBackend::Elevated
    } else {
        WindowsSandboxBackend::RestrictedToken
    })
}

#[cfg(test)]
#[path = "backend_selection_source16d_tests.rs"]
mod backend_selection_source16d_tests;
#[cfg(test)]
#[path = "lifecycle_fixture.rs"]
mod lifecycle_fixture;
#[cfg(test)]
#[path = "source16d_tests.rs"]
mod source16d_tests;
