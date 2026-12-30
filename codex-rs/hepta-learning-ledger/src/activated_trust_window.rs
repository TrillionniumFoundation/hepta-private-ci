//! Continuing authority of the original root-authenticated activation.

use super::LearningEvidenceVerifierV1;
use super::SignedEvidenceError;
use super::VerifiedLearningEvidenceV1;

/// This immutable window is attached only after complete root/distribution
/// activation. The lower bound includes activation, issuance and effectivity;
/// expiry remains exclusive, matching the current production owner.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct ActivatedTrustWindow {
    effective_at: u64,
    expires_at: u64,
    root_revoked_at: Option<u64>,
}

impl ActivatedTrustWindow {
    pub(super) fn require_current(self, now: u64) -> Result<(), SignedEvidenceError> {
        if self.root_revoked_at.is_some_and(|at| now >= at) {
            return Err(SignedEvidenceError::Revoked);
        }
        if now < self.effective_at || now >= self.expires_at {
            return Err(SignedEvidenceError::ValidityWindow);
        }
        Ok(())
    }
}

impl LearningEvidenceVerifierV1 {
    pub(crate) fn with_activated_trust_window(
        mut self,
        effective_at: u64,
        expires_at: u64,
        root_revoked_at: Option<u64>,
    ) -> Self {
        self.activation_window = Some(ActivatedTrustWindow {
            effective_at,
            expires_at,
            root_revoked_at,
        });
        self
    }

    /// Recheck the original activation window at the host's current time.
    /// Signature, role, credential and source checks remain independently
    /// required; this check never refreshes an authority snapshot.
    pub fn require_current(&self, now: u64) -> Result<(), SignedEvidenceError> {
        if let Some(window) = self.activation_window {
            window.require_current(now)?;
        }
        Ok(())
    }
}

impl VerifiedLearningEvidenceV1 {
    pub(super) fn require_original_activation(&self, now: u64) -> Result<(), SignedEvidenceError> {
        if let Some(window) = self.activation_window {
            window.require_current(now)?;
        }
        Ok(())
    }
}
