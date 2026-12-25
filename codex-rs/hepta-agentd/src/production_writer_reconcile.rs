//! Original-owner recovery, with an explicit trusted destination boundary.
use super::*;
use std::sync::atomic::Ordering;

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

    /// Retry only an internally proved pre-boundary rejection, with a fresh
    /// grant from the already attached external issuer. Source-unknown rows
    /// are absent from this discovery path and can only use `reconcile`.
    pub async fn reauthorize_pending(&self, limit: usize) -> Result<usize, AgentdError> {
        self.reauthorize_pending_scope(DestinationScope::All, limit)
            .await
    }

    /// Renew only an original pre-boundary proof for this attached destination.
    /// Unknown effects remain on its observer-only reconciliation path.
    pub(crate) async fn reauthorize_pending_for_destination(
        &self,
        destination: &str,
        limit: usize,
    ) -> Result<usize, AgentdError> {
        self.reauthorize_pending_scope(DestinationScope::Fixed(destination), limit)
            .await
    }

    async fn reauthorize_pending_scope(
        &self,
        scope: DestinationScope<'_>,
        limit: usize,
    ) -> Result<usize, AgentdError> {
        self.require_reconciliation_scope(scope)?;
        if !(1..=256).contains(&limit) {
            return Err(AgentdError::Protocol(
                "reauthorization limit must be 1..=256".to_string(),
            ));
        }
        let grants = self.grants.as_ref().ok_or_else(|| {
            AgentdError::Protocol("production grant provider is not attached".to_string())
        })?;
        let mut attempted = 0;
        for dispatcher in self
            .dispatchers
            .values()
            .filter(|dispatcher| scope.includes(dispatcher.destination_id()))
        {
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
                // An issuer refusal does not mutate the original operation or
                // manufacture a grant. The same proof remains pending.
                let Ok(signed) = grants.signed_grant(&binding).await else {
                    continue;
                };
                match dispatcher
                    .dispatch(self.writer.as_ref(), &signed, &binding, receipt)
                    .await
                {
                    Ok(_)
                    | Err(codex_hepta_memory::ProductionWriterError::FinalUse(_))
                    | Err(codex_hepta_memory::ProductionWriterError::ConsumerEntryRejected(_)) => {}
                    Err(codex_hepta_memory::ProductionWriterError::Local(
                        codex_hepta_memory::LocalLeaseOutboxError::StaleFence(_)
                        | codex_hepta_memory::LocalLeaseOutboxError::IllegalTransition(_),
                    ))
                    | Err(codex_hepta_memory::ProductionWriterError::StaleReceipt) => {}
                    Err(error) => return Err(error.into()),
                }
            }
        }
        Ok(attempted)
    }

    /// Bounded observer-only reconciliation. This never invokes target
    /// dispatch, so an acknowledgement-loss/restart cannot become a resend.
    pub async fn reconcile(&self, limit: usize) -> Result<usize, AgentdError> {
        self.reconcile_scope(DestinationScope::All, limit).await
    }

    /// Reconcile only this deployment-fixed destination and its explicitly
    /// attached old application receipt, without entering an effect channel.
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
        if let Some((current_destination, previous)) = &self.previous_calculator
            && scope.includes(current_destination)
            && total < limit
        {
            total += self
                .writer
                .reconcile_target_batch(previous.as_ref(), limit - total)
                .await?;
        }
        let mut dispatchers = self
            .dispatchers
            .values()
            .filter(|dispatcher| scope.includes(dispatcher.destination_id()))
            .collect::<Vec<_>>();
        if dispatchers.len() > 1 && total < limit {
            let start = self
                .reconcile_cursor
                .fetch_add(/*val*/ 1, Ordering::Relaxed)
                % dispatchers.len();
            dispatchers.rotate_left(start);
        }
        for dispatcher in dispatchers {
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
