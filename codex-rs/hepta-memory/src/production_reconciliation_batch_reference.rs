// Original 29407 reconciliation loop, retained only as an independent test oracle.
// The method body is byte-for-byte unchanged; only its name and test visibility differ.

use super::super::FinalUseProductionOutboxTarget;
use super::super::ProductionDurableWriter;
use super::super::ProductionTerminalObservation;
use super::super::ProductionWriterError;
use super::super::reconciliation_cursor;
use super::super::terminal_journal::TerminalObservation;
use crate::LocalReconcileOutcome;

impl ProductionDurableWriter {
    pub(super) async fn reconcile_target_batch_with_cursor_original<T>(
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
            match target.observe_terminal(&request).await {
                ProductionTerminalObservation::Applied { receipt } => {
                    self.reconcile_terminal_observation(
                        &request,
                        TerminalObservation::Committed { receipt: &receipt },
                    )
                    .await?;
                    reconciled += 1;
                }
                ProductionTerminalObservation::NotApplied { reason } => {
                    self.reconcile_terminal_observation(
                        &request,
                        TerminalObservation::NotApplied { reason: &reason },
                    )
                    .await?;
                    reconciled += 1;
                }
                ProductionTerminalObservation::Quarantined { reason } => {
                    self.reconcile_terminal_observation(
                        &request,
                        TerminalObservation::Quarantined { reason: &reason },
                    )
                    .await?;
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
