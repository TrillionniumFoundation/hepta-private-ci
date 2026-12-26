//! Internal learner seam for the existing budgeted raw action-only profile.
//! This does not accept a new material, receipt, artifact or durability format.

use crate::CellActionHeadBindingV1;
use crate::CellActionHeadTrainingSpecV1;
use crate::CellExecutionError;
use crate::CellHeadArtifactV1;
use crate::CellHeadUpdateAttemptReceiptV1;
use crate::CellHeadUpdateLearnerV1;
use crate::CellUpdateOutcomeV1;
use crate::CellUpdatePortV1;
use crate::CellUpdateRequestV1;

/// The journal retains its original raw-profile validators and authorization.
/// Implementations must expose the same immutable material, original attempt,
/// and artifact used by their actual numerical call; no fabricated readbacks.
/// Internal visibility deliberately excludes new public learner profiles.
pub(super) trait RawActionOnlyLearnerPortV1 {
    fn check_raw_request(&self, request: &CellUpdateRequestV1) -> Result<(), CellExecutionError>;
    fn raw_admission_material(
        &self,
        binding: &CellActionHeadBindingV1,
        supervision: &CellActionHeadTrainingSpecV1,
        maximum_bytes: usize,
    ) -> Result<(&CellHeadArtifactV1, Vec<u8>), CellExecutionError>;
    fn original_attempt_receipt(&self) -> Option<&CellHeadUpdateAttemptReceiptV1>;
    fn raw_candidate_artifact(&self) -> Option<&CellHeadArtifactV1>;
    fn propose_raw(
        &mut self,
        request: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError>;
}

impl RawActionOnlyLearnerPortV1 for CellHeadUpdateLearnerV1<'_> {
    fn check_raw_request(&self, request: &CellUpdateRequestV1) -> Result<(), CellExecutionError> {
        self.check_request(request)
    }

    fn raw_admission_material(
        &self,
        binding: &CellActionHeadBindingV1,
        supervision: &CellActionHeadTrainingSpecV1,
        maximum_bytes: usize,
    ) -> Result<(&CellHeadArtifactV1, Vec<u8>), CellExecutionError> {
        self.training_admission_material(binding, supervision, maximum_bytes)
    }

    fn original_attempt_receipt(&self) -> Option<&CellHeadUpdateAttemptReceiptV1> {
        self.attempt_receipt()
    }

    fn raw_candidate_artifact(&self) -> Option<&CellHeadArtifactV1> {
        self.candidate_artifact()
    }

    fn propose_raw(
        &mut self,
        request: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        CellUpdatePortV1::propose(self, request)
    }
}
