//! Explicit atomic registration of the same recovered writer and operations.
//! Ordinary independent builders keep their original generation checks.
use super::*;

impl AgentdConfig {
    pub(crate) fn require_unconfigured_production_hosts(&self) -> Result<(), AgentdError> {
        if self.production_writer_host.is_some() || self.production_operations.is_some() {
            return Err(AgentdError::Invalid(
                "production host is already configured".to_string(),
            ));
        }
        Ok(())
    }

    /// Preserve both configuration fields on failure. Original durable recovery
    /// writes remain owned by their protected store and are never rolled back.
    /// The caller holds the exclusive configuration borrow through both awaits.
    pub(crate) async fn install_production_hosts(
        &mut self,
        host: std::sync::Arc<crate::AgentdProductionWriterHost>,
        mut operations: crate::AgentdProductionOperationRuntimeConfig,
    ) -> Result<(), AgentdError> {
        self.require_unconfigured_production_hosts()?;
        operations.validate_for(self)?;
        operations.verifier = self.retain_production_verifier(operations.verifier);
        // Require this exact configuration's original authenticated process and
        // recovered mutation owner; the ordinary builder is not relaxed.
        host.verify_registered_attachment(self).await?;
        // Recheck the live lease, same operation owner and runtime verifier.
        // Its final synchronous check is the retained factory's process binding,
        // after every prior await and metadata callback.
        operations
            .validate_recovered_host_for_publication(&host)
            .await?;
        // No fallible operation, await or external callback follows either write.
        self.production_writer_host = Some(host);
        self.production_operations = Some(operations);
        Ok(())
    }
}
