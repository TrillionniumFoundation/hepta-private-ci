//! Explicit compatibility owner selection. No environment default enables it.

use std::path::PathBuf;
use std::sync::Arc;

use super::AgentdConfig;
use crate::AgentdError;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct CheckpointedObjectiveOwnerConfig {
    pub(crate) profile_file: PathBuf,
    pub(crate) checkpoint_file: PathBuf,
}

pub(crate) struct CheckpointedCanonicalIntelligenceConfig {
    pub(crate) runner: Arc<crate::AgentdIntelligenceProductRunnerV1>,
    pub(crate) provider: Arc<dyn crate::AgentdCheckpointedIntelligenceInvocationProviderV1>,
}

impl AgentdConfig {
    /// Attach the complete in-process pair to an explicitly selected checkpointed
    /// owner. Startup retains the existing serving-profile and owner-isolation
    /// checks; no wire request or default product field selects this composition.
    pub fn with_checkpointed_canonical_intelligence(
        mut self,
        runner: Arc<crate::AgentdIntelligenceProductRunnerV1>,
        provider: Arc<dyn crate::AgentdCheckpointedIntelligenceInvocationProviderV1>,
    ) -> Result<Self, AgentdError> {
        if self.checkpointed_objective_owner.is_none() {
            return Err(AgentdError::Invalid(
                "checkpointed canonical composition requires an explicit checkpointed owner".into(),
            ));
        }
        if self.checkpointed_canonical_intelligence.is_some() {
            return Err(AgentdError::Invalid(
                "checkpointed canonical composition already configured".into(),
            ));
        }
        self.require_checkpointed_objective_compatibility()?;
        self.checkpointed_canonical_intelligence =
            Some(CheckpointedCanonicalIntelligenceConfig { runner, provider });
        Ok(self)
    }

    pub(crate) fn take_checkpointed_canonical_intelligence(
        &mut self,
    ) -> Option<CheckpointedCanonicalIntelligenceConfig> {
        self.checkpointed_canonical_intelligence.take()
    }

    /// Select the independent checkpointed compatibility owner as a complete
    /// pair. The default RunStart owner and its retained history remain separate.
    /// The checkpoint must be provisioned outside the registered Agent home.
    pub fn with_checkpointed_objective_owner(
        mut self,
        profile_file: PathBuf,
        checkpoint_file: PathBuf,
    ) -> Result<Self, AgentdError> {
        if self.checkpointed_objective_owner.is_some() {
            return Err(AgentdError::Invalid(
                "checkpointed objective owner already configured".into(),
            ));
        }
        let home = self.identity.layout.home_root();
        if !profile_file.is_absolute()
            || profile_file.parent() != Some(home)
            || !checkpoint_file.is_absolute()
            || checkpoint_file.file_name().is_none()
            || checkpoint_file.starts_with(home)
        {
            return Err(AgentdError::Invalid(
                "checkpointed objective requires a direct private profile and an external checkpoint"
                    .into(),
            ));
        }
        self.checkpointed_objective_owner = Some(CheckpointedObjectiveOwnerConfig {
            profile_file,
            checkpoint_file,
        });
        self.require_checkpointed_objective_compatibility()?;
        Ok(self)
    }

    pub(crate) fn checkpointed_objective_owner(&self) -> Option<CheckpointedObjectiveOwnerConfig> {
        self.checkpointed_objective_owner.clone()
    }

    /// Recheck at startup as callers may attach other owners after this builder.
    /// This is a runtime compatibility inlet, not a default physical history or
    /// canonical/finite/circuit product owner.
    pub(crate) fn require_checkpointed_objective_compatibility(&self) -> Result<(), AgentdError> {
        if self.checkpointed_objective_owner.is_none() {
            if self.checkpointed_canonical_intelligence.is_some() {
                return Err(AgentdError::Invalid(
                    "checkpointed canonical composition requires an explicit checkpointed owner"
                        .into(),
                ));
            }
            return Ok(());
        }
        let conflicting = self.objective_profile_file.is_some()
            || self.notes_objective.is_some()
            || self.desktop_objective.is_some()
            || self.objective_input_owner.is_some()
            || self.predecision_input_owner.is_some()
            || self.cell_learning_observation_owner.is_some()
            || self.intuition_policy_host.is_some()
            || self.intelligence_product_runner.is_some()
            || self.intelligence_invocation_provider.is_some()
            || self.intelligence_physical_host.is_some()
            || self.circuit_task_bootstrap.is_some()
            || self.circuit_task_invocation.is_some()
            || self.native_memory_registration.is_some();
        #[cfg(target_os = "linux")]
        let conflicting = conflicting
            || self.original_run_start_retention.is_some()
            || self.original_source_capture.is_some()
            || self.original_source_close.is_some()
            || self.original_q24_outcome_control.is_some()
            || self.original_q24_completed_history.is_some()
            || self.root_learning_inputs.is_some()
            || self.resident_learning_delivery.is_some();
        if conflicting {
            return Err(AgentdError::Invalid(
                "checkpointed compatibility owner cannot replace default, retained, canonical, finite or circuit owners"
                    .into(),
            ));
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "config_checkpointed_objective_tests.rs"]
pub(crate) mod tests;
