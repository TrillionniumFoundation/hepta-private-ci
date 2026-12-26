//! The existing request binding uses the protocol's fallible policy seam codec.
use anyhow::Result;
use codex_protocol::permissions::FileSystemSandboxPolicy;
use codex_protocol::permissions::NetworkSandboxPolicy;
use codex_protocol::permissions::RawFileSystemSandboxPolicy;

pub(crate) fn value(
    policy: &FileSystemSandboxPolicy,
    network: NetworkSandboxPolicy,
) -> Result<serde_json::Value> {
    // Runtime policies intentionally do not implement Serialize. Refuse a path
    // the existing protocol codec cannot represent; never omit its permissions.
    let file_system =
        RawFileSystemSandboxPolicy::try_from(policy.clone()).map_err(anyhow::Error::msg)?;
    Ok(serde_json::json!({"file_system": file_system, "network": network}))
}

#[cfg(test)]
#[path = "permission_binding_tests.rs"]
mod tests;
