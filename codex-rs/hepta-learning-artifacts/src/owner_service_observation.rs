//! Keep the original observation lock through publication uncertainty.
//! Read-only Pending evidence is deliberately outside the settled-use barrier.

use super::*;
use crate::owner_host::owner_observation::CurrentObservationGuardV1;

impl LearningArtifactOwnerService {
    pub(super) fn ensure_observation_guard(
        &mut self,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        match self.observation_guard.as_ref() {
            Some(guard) => guard.validate()?,
            None => {
                self.observation_guard = Some(self.host.acquire_current_observation_exclusive()?)
            }
        }
        Ok(())
    }

    pub(super) fn release_settled_observation(
        &mut self,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        if self.recovery_required.is_none()
            && !self.withdrawal_persistence_uncertain
            && self.original_preparation_active.is_none()
            && !self.original_preparation_fenced.load(Ordering::Acquire)
        {
            if let Some(guard) = self.observation_guard.as_ref() {
                guard.validate()?;
            }
            self.observation_guard = None;
        }
        Ok(())
    }

    // The actual Service has already reconciled terminal dispositions with
    // their full owner proofs. It must not reinterpret a retired checkpoint as
    // ACK; only real ACK files receive the independent durability barrier.
    pub(super) fn observe_settled_current(
        &self,
    ) -> Result<CurrentObservationGuardV1, LearningArtifactOwnerServiceError> {
        if self.observation_guard.is_some() {
            return Err(ArtifactOwnerHostError::CurrentObservationUnsettled.into());
        }
        let guard = self.host.acquire_current_observation_exclusive()?;
        self.host.reconcile_readable_acknowledgements()?;
        guard.validate()?;
        Ok(guard)
    }
}
