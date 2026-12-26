//! Historical recovery facts do not authorize effects, training or promotion.
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CanonicalProviderOutputCaptureAttemptV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CanonicalProviderOutputPendingIntentV1 {
    pub attempt: CanonicalProviderOutputCaptureAttemptV1,
    pub ledger_binding_digest: Digest32,
    pub originally_verified_unix_ms: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CanonicalProviderOutputRecoveryV1 {
    /// Output may have completed before signed intent persistence. This remains
    /// an explicit incomplete recovery cut; it is never an implicit success.
    MissingIntent {
        run_id: StableId,
        host_attempt_id: String,
    },
    /// Original bounded signed intent exists, but no complete Ledger ACK exists.
    Pending(Box<CanonicalProviderOutputPendingIntentV1>),
    /// The existing Ledger/witness owner authenticated the exact original append.
    /// LedgerCommittedUnacknowledged is deliberately retained as that state.
    Historical {
        attempt: Box<CanonicalProviderOutputCaptureAttemptV1>,
        receipt: Box<HistoricalAppendReceiptV1>,
    },
}
