// Independent source observer loop retained only as a test oracle.
// It uses the fixed source owner/typed-settlement wrapper and Rust loop;
// the production HIA interpreter remains a separate implementation.

use super::super::FinalUseProductionOutboxTarget;
use super::super::ProductionDurableWriter;
use super::super::ProductionWriterError;
use super::super::reconciliation_cursor;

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
        let notes_retirement_operation = None;
        self.verify_observation_authority().await?;
        if !(1..=256).contains(&limit) {
            return Err(ProductionWriterError::Invalid(
                "reconcile batch limit must be 1..=256".to_string(),
            ));
        }
        if target.destination_id() != crate::HOS2_DESTINATION_V1 {
            return self
                .reconcile_target_batch_with_owner(
                    target,
                    limit,
                    cursor,
                    /*hos2_owner*/ None,
                    notes_retirement_operation,
                )
                .await;
        }
        // Every current caller enters through this cursor wrapper. Keep the
        // cross-process writer fence and serialize HOS2 observation against
        // live dispatch by this owner's clones.
        let Some(mut owner) = self._writer_lock.hos2_uses.observe()? else {
            return Ok(0);
        };
        let result = self
            .reconcile_target_batch_with_owner(
                target,
                limit,
                cursor,
                Some(&mut owner),
                notes_retirement_operation,
            )
            .await;
        owner.complete();
        result
    }
}
