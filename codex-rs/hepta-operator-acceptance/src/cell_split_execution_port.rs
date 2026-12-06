use crate::CellSplitExecutionIntentV1;
use crate::CellSplitExecutionReceiptV1;

/// The deployment's *real* CAS, child migration, CNS and Supervisor owners.
/// execute must use intent.idempotency_key as its durable effect key. reconcile
/// must read back an already committed result, not re-execute an uncertain
/// effect. verify_committed must authenticate and revalidate owner state.
/// Source-only mocks must never be wired to production activation.
pub trait CellSplitExecutionPortV1 {
    type Error: std::fmt::Display;

    /// Side-effect-free, nonce-bound negative observation of the original
    /// owner. This must reject a committed effect for the exact intent; it
    /// never dispatches, reserves, consumes Final-use or reconciles anything.
    /// Both execution preparation and verified incomplete-status inspection
    /// require this check. There is no default allow-all implementation.
    fn preflight_uncommitted(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), Self::Error>;

    fn execute(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<CellSplitExecutionReceiptV1, Self::Error>;

    fn reconcile(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<Option<CellSplitExecutionReceiptV1>, Self::Error>;

    fn verify_committed(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
        receipt: &CellSplitExecutionReceiptV1,
    ) -> Result<(), Self::Error>;
}
