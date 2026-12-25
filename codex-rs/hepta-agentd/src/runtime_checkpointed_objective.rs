//! Startup of the independently configured checkpointed Objective owner.

use std::sync::Arc;

use crate::AgentdError;
use crate::AgentdState;
use crate::checkpointed_objective_host::ObjectiveRuntimeHost;
use crate::config::CheckpointedCanonicalIntelligenceConfig;
use crate::config::CheckpointedObjectiveOwnerConfig;

pub(crate) fn start(
    state: &AgentdState,
    owner: CheckpointedObjectiveOwnerConfig,
    canonical: Option<CheckpointedCanonicalIntelligenceConfig>,
) -> Result<(), AgentdError> {
    state.refresh_generation()?;
    let host = Arc::new(ObjectiveRuntimeHost::open(
        state.identity(),
        &owner.profile_file,
        owner.checkpoint_file,
    )?);
    state
        .checkpointed_objective_runtime
        .set(Arc::clone(&host))
        .map_err(|_| {
            AgentdError::Protocol("checkpointed objective owner already attached".to_string())
        })?;
    if let Some(canonical) = canonical {
        state.install_checkpointed_canonical_intelligence(canonical.runner, canonical.provider)?;
    }
    // A ready-state reconciliation seals the composition, including an absent
    // pair. Installation must precede this first reconciliation.
    host.reconcile(
        state,
        state.current_generation()?,
        crate::authbus_ingress::now_ms()?,
    )?;
    state.refresh_generation()?;
    Ok(())
}
