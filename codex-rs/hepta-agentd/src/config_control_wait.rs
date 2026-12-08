//! Explicit host wait configuration; no control request can extend itself.

use super::AgentdConfig;
use crate::AgentdError;
use std::time::Duration;

impl AgentdConfig {
    /// Retain the default two-second control response budget, or explicitly
    /// allow 1..=600 seconds for a host's bounded inference work. This changes
    /// transport waiting only, never a source, objective, lease or FinalUse.
    pub fn with_control_response_timeout(mut self, timeout: Duration) -> Result<Self, AgentdError> {
        crate::control::validate_response_timeout(timeout)?;
        self.control_response_timeout = timeout;
        Ok(self)
    }

    pub(crate) fn control_response_timeout(&self) -> Duration {
        self.control_response_timeout
    }
}
