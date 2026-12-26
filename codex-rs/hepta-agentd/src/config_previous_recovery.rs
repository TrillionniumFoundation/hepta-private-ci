//! Explicit original old-operation recovery selection for an installed runtime.

use super::AgentdConfig;
use super::AgentdError;

impl AgentdConfig {
    /// Explicit old-incarnation recovery from the trusted sealed deployment.
    /// The actual current target is taken from the already installed Session
    /// observer; no UI command supplies either target or a helper path.
    #[cfg(target_os = "linux")]
    pub fn with_original_notes_previous_recovery(
        mut self,
        launch: crate::AgentdNotesPreviousRecoveryLaunch,
    ) -> Result<Self, AgentdError> {
        self.production_operations
            .as_mut()
            .ok_or(AgentdError::CognitiveWriteRuntimeUnavailable)?
            .select_previous_notes_process(launch)?;
        Ok(self)
    }

    /// Attach a sealed old Calculator operation to the same recovered runtime.
    /// The supplied current identity must already be an actual attached target.
    #[cfg(target_os = "linux")]
    pub fn with_original_calculator_previous_recovery(
        mut self,
        current: &codex_hepta_memory::CalculatorTargetIdentity,
        launch: crate::AgentdCalculatorPreviousRecoveryLaunch,
    ) -> Result<Self, AgentdError> {
        self.production_operations
            .as_mut()
            .ok_or(AgentdError::CognitiveWriteRuntimeUnavailable)?
            .select_previous_calculator_process(current, launch)?;
        Ok(self)
    }
}
