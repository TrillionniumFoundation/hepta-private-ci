//! Original sender access on the already installed, identity-bound writer.
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_memory::ObjectiveSenderCheckpoint;
use codex_hepta_memory::ProductionObjectiveSender;

use crate::AgentdConfig;
use crate::AgentdError;

impl AgentdConfig {
    /// Obtain the restricted Objective sender from the installed original owner.
    /// The trusted embedding must supply an independent current-cut checkpoint;
    /// no default checkpoint, new writer, database open or transport is created.
    pub fn original_objective_sender<C: ObjectiveSenderCheckpoint>(
        &self,
        checkpoint: Arc<C>,
        deadline: Duration,
    ) -> Result<ProductionObjectiveSender<C>, AgentdError> {
        let host = self
            .production_writer_host()
            .ok_or(AgentdError::CognitiveWriteRuntimeUnavailable)?;
        let writer = host.writer();
        if writer.owner_agent_id() != &self.identity().agent_id
            || host.spawn_generation() != self.identity().spawn_generation
        {
            return Err(AgentdError::GenerationFenced(
                "Objective sender owner differs from installed Agentd identity".to_string(),
            ));
        }
        writer
            .objective_sender_for_spawn_generation(
                checkpoint,
                deadline,
                self.identity().spawn_generation,
            )
            .map_err(|error| {
                AgentdError::Invalid(format!("original Objective sender unavailable: {error}"))
            })
    }
}
