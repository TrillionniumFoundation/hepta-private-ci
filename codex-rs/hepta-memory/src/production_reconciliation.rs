//! Bounded reconciliation retains destination-scoped cursor discovery and native HOS2 ownership.

use super::*;

impl ProductionDurableWriter {
    /// Discover and reconcile a bounded batch of operations whose latest
    /// durable source state is indeterminate. Discovery is destination-scoped
    /// and reconciliation calls only the target observer, never dispatch.
    pub async fn reconcile_target_batch<T>(
        &self,
        target: &T,
        limit: usize,
    ) -> Result<usize, ProductionWriterError>
    where
        T: FinalUseProductionOutboxTarget + ?Sized,
    {
        self.reconcile_target_batch_with_cursor(
            target,
            limit,
            &reconciliation_cursor::ReconciliationCursor::default(),
        )
        .await
    }

    pub(super) async fn reconcile_target_batch_with_cursor<T>(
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
        if target.destination_id() != crate::HOS2_DESTINATION_V1 {
            return self
                .reconcile_target_batch_with_cursor_and_owner(
                    target, limit, cursor, /*hos2_owner*/ None,
                )
                .await;
        }
        // Clones of the retained writer must exclude native dispatch from
        // observation. A busy bounded pass yields without changing its cursor.
        let Some(mut owner) = self._writer_lock.hos2_uses.observe()? else {
            return Ok(0);
        };
        let result = self
            .reconcile_target_batch_with_cursor_and_owner(target, limit, cursor, Some(&mut owner))
            .await;
        owner.complete();
        result
    }

    async fn reconcile_target_batch_with_cursor_and_owner<T>(
        &self,
        target: &T,
        limit: usize,
        cursor: &reconciliation_cursor::ReconciliationCursor,
        mut hos2_owner: Option<&mut Hos2OwnerUse<'_>>,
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
            // A short cycle cannot amplify the observer calls in one pass.
            if !observed.insert(operation_id.clone()) {
                break;
            }
            let request = self
                .reconciliation_request(&operation_id, target.destination_id())
                .await?;
            if request.topic == crate::HOS2_INSTALL_TOPIC_V1
                && operation_claims::has_rejection_proof(
                    &self.store,
                    &self.reauthorization_binding(&request),
                )
                .await?
            {
                continue;
            }
            match target.observe_terminal(&request).await {
                ProductionTerminalObservation::Hos2ProtocolConflict { evidence } => {
                    if let Some(owner) = hos2_owner.as_deref_mut() {
                        owner.contradiction_observed();
                    }
                    self.settle_hos2_protocol_conflict(request, &evidence)
                        .await?;
                    if let Some(owner) = hos2_owner.as_deref_mut() {
                        owner.contradiction_recorded();
                    }
                    reconciled += 1;
                }
                ProductionTerminalObservation::Applied { receipt } => {
                    if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                        self.settle_hos2_terminal(
                            &request,
                            &receipt,
                            LocalReconcileOutcome::Committed,
                        )
                        .await?;
                    } else {
                        self.reconcile_terminal_observation(
                            &request,
                            TerminalObservation::Committed { receipt: &receipt },
                        )
                        .await?;
                    }
                    reconciled += 1;
                }
                ProductionTerminalObservation::NotApplied { reason } => {
                    if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                        self.settle_hos2_terminal(
                            &request,
                            &reason,
                            LocalReconcileOutcome::Rejected,
                        )
                        .await?;
                    } else {
                        self.reconcile_terminal_observation(
                            &request,
                            TerminalObservation::NotApplied { reason: &reason },
                        )
                        .await?;
                    }
                    reconciled += 1;
                }
                ProductionTerminalObservation::Quarantined { reason } => {
                    if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                        self.reconcile(&operation_id, LocalReconcileOutcome::StillIndeterminate)
                            .await?;
                    } else {
                        self.reconcile_terminal_observation(
                            &request,
                            TerminalObservation::Quarantined { reason: &reason },
                        )
                        .await?;
                    }
                    reconciled += 1;
                }
                ProductionTerminalObservation::Indeterminate { .. } => {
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
