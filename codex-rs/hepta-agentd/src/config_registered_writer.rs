//! Explicit attachment of a recovered owner with independently authenticated
//! process and local lease generations. Ordinary attachment keeps its equality gate.

use super::AgentdConfig;
use crate::AgentdError;
use crate::AgentdProductionWriterHost;
use codex_hepta_memory::ObjectiveSenderCheckpoint;
use codex_hepta_memory::ProductionObjectiveSender;
use std::sync::Arc;
use std::time::Duration;

impl AgentdConfig {
    /// Install this factory's original writer after rechecking its retained
    /// registration. No operation target, grant issuer or checkpoint is created.
    /// The ordinary equal-generation builder remains a separate unchanged API.
    pub async fn with_registered_production_writer_host(
        mut self,
        host: Arc<AgentdProductionWriterHost>,
    ) -> Result<Self, AgentdError> {
        if self.production_writer_host.is_some() || self.production_operations.is_some() {
            return Err(AgentdError::Invalid(
                "registered production writer requires unconfigured production hosts".to_string(),
            ));
        }
        host.verify_registered_attachment(&self).await?;
        // No callback, await or fallible step follows the final binding check.
        self.production_writer_host = Some(host);
        Ok(self)
    }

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
