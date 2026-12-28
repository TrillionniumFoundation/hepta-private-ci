//! Explicit original physical read-view startup profile.
//!
//! The current default may recover its compatibility frontier. This entry point
//! instead requires the caller's supplied authenticated frontier to satisfy the
//! mandatory local floor; a newer complete disk snapshot cannot supply that input.
//! Current observation locks and ACK-only historical readback remain unchanged.

use super::*;

impl LearningArtifactOwnerService {
    /// Open the original read-view profile with the sole current writer and its
    /// mandatory withdrawal floor. This does not enable full provenance mode or
    /// authenticate a caller-provided frontier.
    pub fn open_with_original_read_view(
        config: LearningArtifactOwnerServiceConfigV1,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_with_original_withdrawal_floor(config)
    }

    /// Retain complete V2 provenance and the independently supplied withdrawal
    /// floor while exposing the same original exact-operation read view.
    pub fn open_with_complete_provenance_and_original_read_view(
        config: LearningArtifactOwnerServiceConfigV1,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_with_complete_provenance(config)
    }
}
