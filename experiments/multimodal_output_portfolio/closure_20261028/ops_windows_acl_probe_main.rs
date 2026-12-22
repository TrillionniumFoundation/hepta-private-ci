//! Native Windows entry point for the production-crate ACL observation.

#[cfg(target_os = "windows")]
use codex_windows_sandbox as acl;
#[cfg(target_os = "windows")]
use codex_windows_sandbox as winutil;

#[cfg(target_os = "windows")]
#[path = "ops_windows_acl_probe.rs"]
mod probe;

#[cfg(target_os = "windows")]
fn main() -> anyhow::Result<()> {
    probe::run()
}

#[cfg(not(target_os = "windows"))]
fn main() -> anyhow::Result<()> {
    anyhow::bail!("This diagnostic requires native Windows; no substitute execution.")
}
