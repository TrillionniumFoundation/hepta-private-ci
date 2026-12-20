//! Adapt the current root-signed activation window to an inclusive deadline.

use super::ActivatedLearningTrustV1;
use super::LearningTrustDistributionError;
use crate::SignedEvidenceError;

impl ActivatedLearningTrustV1 {
    pub(crate) fn current_valid_until(&self, now: u64) -> Result<u64, SignedEvidenceError> {
        self.revalidate_at(now).map_err(|error| match error {
            LearningTrustDistributionError::InvalidRoot => SignedEvidenceError::Revoked,
            LearningTrustDistributionError::ClockRegression
            | LearningTrustDistributionError::DistributionWindow => {
                SignedEvidenceError::ValidityWindow
            }
            LearningTrustDistributionError::Evidence(error) => error,
            LearningTrustDistributionError::InvalidSignature => {
                SignedEvidenceError::InvalidSignature
            }
            LearningTrustDistributionError::RootMismatch
            | LearningTrustDistributionError::RootRotationRequiresCeremony
            | LearningTrustDistributionError::InvalidGeneration
            | LearningTrustDistributionError::NonMonotonicRotation => {
                SignedEvidenceError::InvalidTrust
            }
        })?;
        // Activation bounds this distribution by the root window. Revalidation
        // preserves activation/issuance/effectivity floors and exclusive expiry.
        self.expires_at()
            .checked_sub(/*rhs*/ 1)
            .ok_or(SignedEvidenceError::ValidityWindow)
    }
}
