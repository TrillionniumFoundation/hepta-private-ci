//! Synchronous borrowing of actual current trust for direct-pair verification.

use std::sync::Arc;
use std::sync::RwLock;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_learning_ledger::ActivatedLearningTrustV1;

use crate::DirectPairErrorV1;
use crate::DirectPairVerificationTimeV1;

/// The host supplies its actual current trust owner, not a caller-asserted
/// digest or copied activation. Implementations must fence their current host,
/// sample the real owner clock while holding that owner's lock, and invoke the
/// callback synchronously. They must not hold that lock over a Memory await.
///
/// Callbacks in this composition perform bounded verification only: no model,
/// provider action, persistence, recursive writer acquisition, or asynchronous
/// work. Returned values cannot borrow the temporary activated-trust reference.
/// The trait alone does not authenticate its implementer or authorize rewards.
pub trait DirectPairTrustOwnerV1: Send + Sync {
    fn with_current_trust<T>(
        &self,
        operation: impl FnOnce(
            &ActivatedLearningTrustV1,
            DirectPairVerificationTimeV1,
        ) -> Result<T, DirectPairErrorV1>,
    ) -> Result<T, DirectPairErrorV1>;
}

/// Preserve the existing trusted-library owner and its Unix-second evidence
/// convention. Native Agentd uses a separate concrete owner implementation.
impl DirectPairTrustOwnerV1 for Arc<RwLock<ActivatedLearningTrustV1>> {
    fn with_current_trust<T>(
        &self,
        operation: impl FnOnce(
            &ActivatedLearningTrustV1,
            DirectPairVerificationTimeV1,
        ) -> Result<T, DirectPairErrorV1>,
    ) -> Result<T, DirectPairErrorV1> {
        let trust = self
            .read()
            .map_err(|_| DirectPairErrorV1::Binding("poisoned current trust owner"))?;
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| DirectPairErrorV1::Binding("actual host clock"))?
            .as_secs();
        operation(&trust, DirectPairVerificationTimeV1::unix_seconds(now))
    }
}
