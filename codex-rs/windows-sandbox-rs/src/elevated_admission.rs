//! Compatibility admission for the dedicated-account Windows sandbox backend.
//!
//! Both public token entrypoints and session selection use the same current
//! filesystem-isolation refusal. Keeping one error identity also preserves
//! downcasts from the capture path and the standalone command-runner guard.

pub use crate::legacy_boundary::WindowsFilesystemIsolationUnavailable as ElevatedWindowsSandboxIsolationUnavailable;

/// Refuse unqualified elevated execution before token creation or provisioning.
pub fn require_elevated_filesystem_isolation() -> anyhow::Result<()> {
    crate::legacy_boundary::require_qualified_windows_filesystem().map_err(anyhow::Error::from)
}
