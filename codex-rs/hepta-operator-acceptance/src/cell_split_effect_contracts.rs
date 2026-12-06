//! Original durable effect backend contracts.

use crate::CellSplitExecutionIntentV1;

/// Original mutation evidence recovered from the authoritative component.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitOwnedEffectV1 {
    pub owner_sequence: u64,
    pub owner_receipt_bytes: Vec<u8>,
}

/// A production implementation MUST delegate to the respective real durable
/// owner, not a map of digests or in-memory receipt store. Read-back must be
/// side-effect free and verify_current must inspect live component state,
/// including the actual artifact, migrated child state, CNS route, or fence.
/// Final-use authorization (including NDU and generation) is the backend's
/// responsibility and cannot be delegated to the RPC client's assertions.
pub trait CellSplitDurableEffectBackendV1 {
    type Error: std::fmt::Display;

    /// Side-effect-free check of the independently owned *current*
    /// NDU/Selector/final-use frontier. Called immediately before commit and
    /// again before signing the acknowledgement. It MUST NOT claim or consume
    /// a one-shot nonce. The original owner's commit_once must independently
    /// enforce/consume final-use atomically with its physical mutation.
    fn authorize_execute(&mut self, intent: &CellSplitExecutionIntentV1)
    -> Result<(), Self::Error>;
    fn commit_once(&mut self, intent: &CellSplitExecutionIntentV1) -> Result<(), Self::Error>;
    fn read_committed(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<Option<CellSplitOwnedEffectV1>, Self::Error>;
    fn verify_current(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
        effect: &CellSplitOwnedEffectV1,
    ) -> Result<bool, Self::Error>;
    /// The original durable owner frontier, not an in-memory call counter.
    fn current_sequence(&mut self) -> Result<u64, Self::Error>;

    /// An intent-scoped frontier is needed for create-only CAS and migration
    /// owners: their immutable commit marker advances the committed revision
    /// although the predecessor artifact/checkpoint remains unchanged.
    /// Owners with a globally monotonic durable journal can use the default.
    fn current_sequence_for_intent(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<u64, Self::Error> {
        let _ = intent;
        self.current_sequence()
    }
}
