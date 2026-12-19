//! Automatic storage attachment on the existing, already authorized config path.
use crate::{AgentdConfig, AgentdError, SharedTerminalRuntimeBootstrapV1};

impl AgentdConfig {
    pub(super) fn attach_terminal_attempt_storage_v1(
        &self, bootstrap: SharedTerminalRuntimeBootstrapV1,
    ) -> Result<SharedTerminalRuntimeBootstrapV1, AgentdError> {
        // Explicit host-owned upgrade/recovery files retain their original scope.
        if bootstrap.terminal_attempt_storage_attached_v1() { return Ok(bootstrap); }
        #[cfg(not(unix))]
        { Ok(bootstrap) } // Legacy non-Unix composition is unchanged; settled requests remain unavailable.
        #[cfg(unix)]
        {
            use std::fs::{File, OpenOptions};
            use std::os::unix::fs::{DirBuilderExt, OpenOptionsExt, PermissionsExt};
            use crate::TerminalAttemptOpenV1;
            let agent = self.identity.layout.agent_root();
            if agent.canonicalize()? != agent {
                return Err(AgentdError::Invalid("terminal attempt agent path".into()));
            }
            let root = agent.join("terminal-attempt-facts-v1");
            let fresh = match std::fs::symlink_metadata(&root) {
                Ok(metadata) => {
                    if !metadata.is_dir() || root.canonicalize()? != root
                        || metadata.permissions().mode() & 0o077 != 0
                    { return Err(AgentdError::Invalid("terminal attempt private directory".into())); }
                    false
                }
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                    // Absence after any earlier Running generation cannot be called new.
                    let snapshot = self.registry.load()?;
                    let record = snapshot.agent(&self.identity.agent_id)
                        .ok_or_else(|| AgentdError::Invalid("terminal attempt fleet owner".into()))?;
                    if self.identity.spawn_generation != 1 || record.lifecycle.generation != 1
                        || record.lifecycle.lifecycle != codex_hepta_fleet::AgentLifecycle::Starting
                    { return Err(AgentdError::Invalid("terminal attempt history missing; explicit host migration required".into())); }
                    std::fs::DirBuilder::new().mode(0o700).create(&root)?;
                    true
                }
                Err(error) => return Err(error.into()),
            };
            let directory = OpenOptions::new().read(true)
                .custom_flags((rustix::fs::OFlags::NOFOLLOW | rustix::fs::OFlags::DIRECTORY).bits() as i32)
                .open(&root)?;
            let open = |name: &str| -> std::io::Result<File> {
                let path = root.join(name);
                let file = OpenOptions::new().read(true).write(true).create_new(fresh)
                    .mode(0o600).custom_flags(rustix::fs::OFlags::NOFOLLOW.bits() as i32).open(&path)?;
                if file.metadata()?.permissions().mode() & 0o077 != 0 {
                    return Err(std::io::Error::new(std::io::ErrorKind::PermissionDenied,
                        "terminal attempt file permissions"));
                }
                Ok(file)
            };
            let attached = bootstrap.with_terminal_attempt_settlement_v1(
                &self.identity, open("journal")?, open("witness")?,
                if fresh { TerminalAttemptOpenV1::CreateEmptyV3 } else { TerminalAttemptOpenV1::RecoverVersionedV3 },
            ).map_err(|error| AgentdError::Invalid(error.to_string()))?;
            directory.sync_all()?;
            if fresh { File::open(agent)?.sync_all()?; }
            Ok(attached)
        }
    }
}
