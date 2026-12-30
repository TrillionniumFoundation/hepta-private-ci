//! Original-owner recovery, with an explicit trusted destination boundary.
use super::*;

#[derive(Clone, Copy)]
enum ReconcileLane<'a> {
    PreviousNotes(&'a codex_hepta_memory::ProductionNotesRecoveryTarget),
    PreviousCalculator(&'a codex_hepta_memory::ProductionCalculatorRecoveryTarget),
    Current(&'a ProductionFinalUseOutboxDispatcher),
}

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
        // Reserve observer attempts, not successful settlements. Unavailable
        // observations leave their quota spent; no later lane gets that quota.
        // Prior receipts are read-side lanes of their registered destination,
        // never extra dispatchers or grant recipients.
        let mut lanes = Vec::new();
        if let Some((current_destination, previous)) = &self.previous_notes
            && scope.includes(current_destination)
        {
            lanes.push(ReconcileLane::PreviousNotes(previous.as_ref()));
        }
        if let Some((current_destination, previous)) = &self.previous_calculator
            && scope.includes(current_destination)
        {
            lanes.push(ReconcileLane::PreviousCalculator(previous.as_ref()));
        }
        lanes.extend(
            self.dispatchers
                .values()
                .filter(|dispatcher| scope.includes(dispatcher.destination_id()))
                .map(ReconcileLane::Current),
        );
        // Fixed destinations do not rotate each other's prior-receipt cursor.
        // The first fixed call still observes its attached old receipt first.
        let schedule = match scope {
            DestinationScope::All => &self.reconcile_schedule,
            DestinationScope::Fixed(destination) => self
                .reconcile_destination_schedules
                .get(destination)
                .ok_or_else(|| {
                    AgentdError::Protocol(
                        "fixed recovery destination schedule is not attached".into(),
                    )
                })?,
        };
        let plan = schedule.reserve(lanes.len(), limit)?;
        let mut total = 0_usize;
        for (offset, quota) in plan.quotas.into_iter().enumerate() {
            let lane = lanes[(plan.start + offset) % lanes.len()];
            total += match lane {
                ReconcileLane::PreviousNotes(previous) => {
                    self.writer.reconcile_target_batch(previous, quota).await?
                }
                ReconcileLane::PreviousCalculator(previous) => {
                    self.writer.reconcile_target_batch(previous, quota).await?
                }
                ReconcileLane::Current(dispatcher) => {
                    dispatcher.reconcile(self.writer.as_ref(), quota).await?
                }
            };
        }
        Ok(total)
    }

    /// Retry only an internally proved pre-boundary rejection, with a fresh
    /// grant from the already attached external issuer. Source-unknown rows
    /// are absent from this discovery path and can only use `reconcile`.
    pub async fn reauthorize_pending(&self, limit: usize) -> Result<usize, AgentdError> {
        self.reauthorize_scope(DestinationScope::All, limit).await
    }

    /// Renew only internally proved pre-boundary work for a fixed destination.
    /// This selector comes from trusted composition, never an IPC request.
    #[cfg(any(not(windows), test))]
    pub(crate) async fn reauthorize_pending_for_destination(
        &self,
        destination: &str,
        limit: usize,
    ) -> Result<usize, AgentdError> {
        self.reauthorize_scope(DestinationScope::Fixed(destination), limit)
            .await
    }

    async fn reauthorize_scope(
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
                    Ok(_) | Err(codex_hepta_memory::ProductionWriterError::FinalUse(_)) => {}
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
}
