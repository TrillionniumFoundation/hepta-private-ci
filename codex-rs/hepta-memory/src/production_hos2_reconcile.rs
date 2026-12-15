//! HOS2 observation retains the current bounded fair cursor and source fence.

use super::*;

impl ProductionDurableWriter {
    pub(super) async fn reconcile_hos2_target_batch<T>(
        &self,
        target: &T,
        limit: usize,
        cursor: &reconciliation_cursor::ReconciliationCursor,
    ) -> Result<usize, ProductionWriterError>
    where
        T: FinalUseProductionOutboxTarget + ?Sized,
    {
        self.verify_authority().await?;
        if !(1..=256).contains(&limit) {
            return Err(ProductionWriterError::Invalid(
                "reconcile batch limit must be 1..=256".to_string(),
            ));
        }
        // Writer clones share the retained OS owner and this observation gate.
        // Busy observation yields; cancellation cannot enable a new dispatch.
        let Some(mut owner) = self._writer_lock.hos2_uses.observe()? else {
            return Ok(0);
        };
        let result = self
            .reconcile_hos2_target_batch_with_owner(target, limit, cursor, &mut owner)
            .await;
        owner.complete();
        result
    }

    async fn reconcile_hos2_target_batch_with_owner<T>(
        &self,
        target: &T,
        limit: usize,
        cursor: &reconciliation_cursor::ReconciliationCursor,
        owner: &mut Hos2OwnerUse<'_>,
    ) -> Result<usize, ProductionWriterError>
    where
        T: FinalUseProductionOutboxTarget + ?Sized,
    {
        let mut observed = std::collections::BTreeSet::new();
        let mut reconciled = 0;
        for _ in 0..limit {
            let Some(operation_id) = cursor.reserve_next(self, target.destination_id()).await?
            else {
                break;
            };
            if !observed.insert(operation_id.clone()) {
                break;
            }
            let request = self
                .reconciliation_request(&operation_id, target.destination_id())
                .await?;
            if operation_claims::has_rejection_proof(
                &self.store,
                &self.reauthorization_binding(&request),
            )
            .await?
            {
                continue;
            }
            match target.observe_terminal(&request).await {
                ProductionTerminalObservation::Hos2ProtocolConflict { evidence } => {
                    owner.contradiction_observed();
                    self.settle_hos2_protocol_conflict(request, &evidence).await?;
                    owner.contradiction_recorded();
                    reconciled += 1;
                }
                ProductionTerminalObservation::Applied { receipt } => {
                    self.settle_hos2_terminal(
                        &request,
                        &receipt,
                        LocalReconcileOutcome::Committed,
                    )
                    .await?;
                    reconciled += 1;
                }
                ProductionTerminalObservation::NotApplied { reason } => {
                    self.settle_hos2_terminal(
                        &request,
                        &reason,
                        LocalReconcileOutcome::Rejected,
                    )
                    .await?;
                    reconciled += 1;
                }
                ProductionTerminalObservation::Quarantined { .. }
                | ProductionTerminalObservation::Indeterminate { .. } => {
                    self.reconcile(&operation_id, LocalReconcileOutcome::StillIndeterminate)
                        .await?;
                    reconciled += 1;
                }
                ProductionTerminalObservation::Unavailable { .. } => {}
            }
        }
        Ok(reconciled)
    }
}
