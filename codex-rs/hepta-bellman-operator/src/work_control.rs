//! Compatibility facade over the shared pure Bellman computations.

pub use codex_hepta_bellman_core::work_control::WorkCancellationV1;
pub use codex_hepta_bellman_core::work_control::WorkControlError;
pub use codex_hepta_bellman_core::work_control::WorkControlV1;

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cancellation_is_monotonic() {
        let (control, cancellation) = WorkControlV1::new(
            /*max_duration_millis*/ 1_000, /*max_operations*/ 10,
        )
        .unwrap();
        control.checkpoint(/*completed_operations*/ 10).unwrap();
        cancellation.cancel();
        assert_eq!(
            control.checkpoint(/*completed_operations*/ 0),
            Err(WorkControlError::Cancelled)
        );
        assert!(cancellation.is_cancelled());
    }

    #[test]
    fn operation_budget_is_enforced() {
        let (control, _) = WorkControlV1::new(
            /*max_duration_millis*/ 1_000, /*max_operations*/ 10,
        )
        .unwrap();
        assert_eq!(
            control.checkpoint(/*completed_operations*/ 11),
            Err(WorkControlError::OperationBudgetExceeded)
        );
    }
}
