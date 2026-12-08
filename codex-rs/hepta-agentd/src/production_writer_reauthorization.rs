//! Bounded renewal of durable, privately proved pre-boundary rejections.

use codex_hepta_memory::LocalLeaseOutboxError;
use codex_hepta_memory::ProductionWriterError;

use super::AgentdProductionWriterHost;
use crate::AgentdError;

impl AgentdProductionWriterHost {
    /// Retry only an internally proved pre-boundary rejection, with a fresh
    /// grant from the already attached external issuer. Source-unknown rows
    /// are absent from this discovery path and can only use `reconcile`.
    pub async fn reauthorize_pending(&self, limit: usize) -> Result<usize, AgentdError> {
        if !(1..=256).contains(&limit) {
            return Err(AgentdError::Protocol(
                "reauthorization limit must be 1..=256".to_string(),
            ));
        }
        let grants = self.grants.as_ref().ok_or_else(|| {
            AgentdError::Protocol("production grant provider is not attached".to_string())
        })?;
        let mut attempted = 0;
        for dispatcher in self.dispatchers.values() {
            if attempted >= limit {
                break;
            }
            let receipts = self
                .writer
                .awaiting_authorization(dispatcher.destination_id(), limit - attempted)
                .await?;
            for receipt in receipts {
                attempted += 1;
                let binding = self
                    .writer
                    .final_use_binding(&receipt, dispatcher.destination_id())
                    .await?;
                // Keep the original blocking worker's capacity if this
                // waiting future is cancelled. Issuer refusal leaves the
                // durable rejection proof pending and never creates a grant.
                let Ok(signed) = grants.signed_grant(&binding).await else {
                    continue;
                };
                match dispatcher
                    .dispatch(self.writer.as_ref(), &signed, &binding, receipt)
                    .await
                {
                    Ok(_) | Err(ProductionWriterError::FinalUse(_)) => {}
                    Err(ProductionWriterError::Local(
                        LocalLeaseOutboxError::StaleFence(_)
                        | LocalLeaseOutboxError::IllegalTransition(_),
                    ))
                    | Err(ProductionWriterError::StaleReceipt) => {}
                    Err(error) => return Err(error.into()),
                }
            }
        }
        Ok(attempted)
    }
}
