//! Retain the original observation guard until the service settles its operation.
use super::*;

impl LearningArtifactOwnerService {
    pub(super) fn ensure_observation_guard(
        &mut self,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        if self.observation_guard.is_none() {
            self.observation_guard = Some(self.host.acquire_current_observation_exclusive()?);
        }
        Ok(())
    }
}
