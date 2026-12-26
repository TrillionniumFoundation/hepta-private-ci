//! Explicit opt-in for the independently operated development Memory owner.
use std::path::Path;
use std::path::PathBuf;

use super::AgentdConfig;
use crate::AgentdError;

impl AgentdConfig {
    /// Explicit development operator descriptor. This never grants ordinary
    /// AppServer mutation authority or derives authority from a turn-start grant.
    pub fn with_dev_memory_owner_file(mut self, path: PathBuf) -> Self {
        self.dev_memory_owner_file = Some(path);
        self
    }

    pub(crate) fn dev_memory_owner_file(&self) -> Option<&Path> {
        self.dev_memory_owner_file.as_deref()
    }

    // The current composition has an additional independently selected Memory
    // service and Linux process owner. They cannot share this private writer.
    pub(crate) fn require_dev_memory_owner_compatibility(
        &self,
        memory_service_attached: bool,
    ) -> Result<(), AgentdError> {
        if self.dev_memory_owner_file.is_none() {
            return Ok(());
        }
        if !cfg!(unix) {
            return Err(AgentdError::Invalid(
                "dev Memory owner requires Unix peer credentials".to_string(),
            ));
        }
        if cfg!(feature = "qualification-cognitive-write")
            || self.production_writer_host.is_some()
            || self.production_operations.is_some()
            || memory_service_attached
        {
            return Err(AgentdError::Invalid(
                "dev native Memory owner excludes other Memory mutation owners and qualification writes".to_string(),
            ));
        }
        #[cfg(target_os = "linux")]
        if self.native_memory_process_host.is_some() {
            return Err(AgentdError::Invalid(
                "dev native Memory owner excludes the native Memory process owner".to_string(),
            ));
        }
        Ok(())
    }
}
