//! Original-owner recovery, with an explicit trusted destination boundary.
use super::*;

#[derive(Clone, Copy)]
enum DestinationScope<'a> {
    All,
    Fixed(&'a str),
}

impl DestinationScope<'_> {
    fn includes(self, destination: &str) -> bool {
        match self {
            Self::All => true,
            Self::Fixed(expected) => expected == destination,
        }
    }
}

impl AgentdProductionWriterHost {
    fn require_reconciliation_scope(&self, scope: DestinationScope<'_>) -> Result<(), AgentdError> {
        if let DestinationScope::Fixed(destination) = scope
            && !self.dispatchers.contains_key(destination)
        {
            return Err(AgentdError::Protocol(
                "fixed recovery destination is not attached".into(),
            ));
        }
        Ok(())
    }

    /// Bounded observer-only reconciliation. This never invokes target
    /// dispatch, so an acknowledgement-loss/restart cannot become a resend.
    pub async fn reconcile(&self, limit: usize) -> Result<usize, AgentdError> {
        self.reconcile_scope(DestinationScope::All, limit).await
    }

    /// Reconcile only this deployment-fixed destination and any old Notes
    /// receipt attached through that same current Notes recovery channel.
    pub(crate) async fn reconcile_for_destination(
        &self,
        destination: &str,
        limit: usize,
    ) -> Result<usize, AgentdError> {
        self.reconcile_scope(DestinationScope::Fixed(destination), limit)
            .await
    }

    async fn reconcile_scope(
        &self,
        scope: DestinationScope<'_>,
        limit: usize,
    ) -> Result<usize, AgentdError> {
        self.require_reconciliation_scope(scope)?;
        if !(1..=256).contains(&limit) {
            return Err(AgentdError::Protocol(
                "production operation reconcile limit must be 1..=256".to_string(),
            ));
        }
        if self.dispatchers.is_empty() {
            return Err(AgentdError::Protocol(
                "production final-use outbox dispatcher is not explicitly attached".to_string(),
            ));
        }
        let mut total = 0_usize;
        if let Some((current_destination, previous)) = &self.previous_notes
            && scope.includes(current_destination)
        {
            total += previous.reconcile(self.writer.as_ref(), limit).await?;
        }
        for dispatcher in self
            .dispatchers
            .values()
            .filter(|dispatcher| scope.includes(dispatcher.destination_id()))
        {
            if total >= limit {
                break;
            }
            total += dispatcher
                .reconcile(self.writer.as_ref(), limit - total)
                .await?;
        }
        Ok(total)
    }
}
