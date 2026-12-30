//! Diagnostic retry guidance for the current fenced owner service.
//!
//! These values do not authenticate, schedule, or authorize an operation. A caller
//! must obtain fresh admission from the current owner, signer, lease, withdrawal
//! frontier and trusted clock before any write. A prepared request without a
//! complete audited result still requires reconciliation, not execution again.

use crate::ArtifactOwnerFailureClassV1;
use crate::LearningArtifactOwnerServiceError;

/// Diagnostic conditions to resolve before considering another request.
///
/// This retained enum does not prove a retry safe. The current service classifier
/// never infers `ExactSameRequest` solely from an error class. Capacity relief or
/// fresh authority still requires all current service and journal checks.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ArtifactOwnerRetryDispositionV1 {
    Never,
    ExactSameRequest,
    ReconcileThenRetryExact,
    AfterFreshAuthority,
    AfterCapacityRelief,
}

/// Classifies errors without replacing their detail or granting authority.
pub trait ArtifactOwnerErrorClassificationV1 {
    /// Returns the existing current failure class without collapsing its variants.
    fn failure_class_v1(&self) -> ArtifactOwnerFailureClassV1;

    /// Returns diagnostic prerequisites, never execution or replay permission.
    ///
    /// Recovery, uncertain persistence, and busy owners require reconciliation.
    /// This preserves the current journal contract instead of restoring the
    /// historical recovery-to-unconditional-exact-retry mapping.
    fn retry_disposition_v1(&self) -> ArtifactOwnerRetryDispositionV1 {
        match self.failure_class_v1() {
            ArtifactOwnerFailureClassV1::IdentityConflict
            | ArtifactOwnerFailureClassV1::Draining
            | ArtifactOwnerFailureClassV1::NotReady
            | ArtifactOwnerFailureClassV1::InvalidConfiguration
            | ArtifactOwnerFailureClassV1::CorruptDurableState
            | ArtifactOwnerFailureClassV1::UnauthorizedOrIntegrity
            | ArtifactOwnerFailureClassV1::PublicationRejected
            | ArtifactOwnerFailureClassV1::InternalInvariant => {
                ArtifactOwnerRetryDispositionV1::Never
            }
            ArtifactOwnerFailureClassV1::StaleOwner
            | ArtifactOwnerFailureClassV1::WithdrawalFrontier => {
                ArtifactOwnerRetryDispositionV1::AfterFreshAuthority
            }
            ArtifactOwnerFailureClassV1::PersistenceUnknown
            | ArtifactOwnerFailureClassV1::RecoveryRequired
            | ArtifactOwnerFailureClassV1::Busy => {
                ArtifactOwnerRetryDispositionV1::ReconcileThenRetryExact
            }
            ArtifactOwnerFailureClassV1::Capacity => {
                ArtifactOwnerRetryDispositionV1::AfterCapacityRelief
            }
        }
    }
}

impl ArtifactOwnerErrorClassificationV1 for LearningArtifactOwnerServiceError {
    fn failure_class_v1(&self) -> ArtifactOwnerFailureClassV1 {
        self.failure_class()
    }
}

#[cfg(test)]
#[path = "owner_observability_retry_tests.rs"]
mod tests;
