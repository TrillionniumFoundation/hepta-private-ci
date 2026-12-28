//! A retained cold source closes every ordinary File before releasing admission.

use std::path::Path;

use codex_state::ExistingSqliteRecoveryGuard;
use codex_state::SqliteConfig;

use super::CognitiveRecoveryError;
use super::recovery_error;
use crate::cognitive_store::provider::ColdAdmission;
use crate::cognitive_store::provider::ColdAdmissionError;

pub(super) struct RetainedColdSource {
    // Rust drops fields in declaration order. The guard is never cloned or
    // exposed by value, so all source descriptors close before the admission.
    pub(super) guard: ExistingSqliteRecoveryGuard,
    _admission: ColdAdmission,
}

impl RetainedColdSource {
    pub(super) fn bind(config: &SqliteConfig, path: &Path) -> Result<Self, CognitiveRecoveryError> {
        let admission = ColdAdmission::acquire(path).map_err(|error| match error {
            ColdAdmissionError::Identity(error) => {
                CognitiveRecoveryError::Indeterminate(error.to_string())
            }
            ColdAdmissionError::Conflict(error) => {
                CognitiveRecoveryError::Unavailable(error.to_string())
            }
        })?;
        let guard = config
            .bind_existing_recovery_database(path)
            .map_err(recovery_error)?;
        Ok(Self {
            guard,
            _admission: admission,
        })
    }
}
