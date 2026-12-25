//! Typed winner-only calibration projected onto the existing policy engine.
//! The other program keeps its descriptive service estimate and full source, but has
//! no calibrated status and is excluded before the legacy numeric field is read.

use crate::BoundedExecutionQualificationV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;
use codex_hepta_intuition::AssignmentModeV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::canonical_candidate_order_digest_v1;
use codex_hepta_intuition::canonical_candidate_set_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum SoftwareCandidateCalibrationV1 {
    QualifiedSelectedPolicy {
        confidence: ProbabilityQ32,
        qualification: Digest32,
        selector: Digest32,
    },
    UnqualifiedNotSelectedByFrozenRawRule,
}

#[derive(Clone, Debug)]
pub struct SelectedSoftwareCandidateV1 {
    candidate_id: StableId,
    evidence: Digest32,
    raw_goal_error: f64,
    source_estimated_success: f64,
    calibration: SoftwareCandidateCalibrationV1,
}

impl SelectedSoftwareCandidateV1 {
    pub fn candidate_id(&self) -> &StableId {
        &self.candidate_id
    }
    pub fn raw_goal_error_score(&self) -> f64 {
        self.raw_goal_error
    }
    pub fn source_estimated_success(&self) -> f64 {
        self.source_estimated_success
    }
    pub fn calibration(&self) -> &SoftwareCandidateCalibrationV1 {
        &self.calibration
    }
}

/// Private construction requires the actual live source and complete measured
/// host qualification. This value carries no effect or adoption authority.
pub struct SelectedSoftwarePolicyInputV1 {
    candidates: [SelectedSoftwareCandidateV1; 2],
    winner: usize,
    policy_digest: Digest32,
    filter_digest: Digest32,
    decision_id: StableId,
}

impl BoundedExecutionQualificationV1 {
    pub fn selected_policy_input(
        &self,
        prediction: &SoftwarePredictionObservationV1,
    ) -> SemanticPredictionResultV1<SelectedSoftwarePolicyInputV1> {
        let scope = self
            .selected_policy_scope()
            .ok_or("selected-policy host qualification missing")?;
        self.registered_episode(prediction.request())?;
        if prediction.encoder() != self.encoder()
            || prediction.checkpoint_digest() != scope.checkpoint_digest()
            || prediction.implementation_digest() != self.implementation_digest()
        {
            return Err("actual live predictor differs from selected-policy host evidence".into());
        }
        let activations = prediction.activations();
        let left = activations[0].raw_goal_error_score();
        let right = activations[1].raw_goal_error_score();
        let winner = usize::from(
            right < left
                || (right == left
                    && activations[1].evidence_digest().to_string()
                        < activations[0].evidence_digest().to_string()),
        );
        let mut values = Vec::new();
        for (index, activation) in activations.iter().enumerate() {
            let estimate = activation.estimated_success();
            let confidence = ProbabilityQ32::from_raw((estimate * 4_294_967_296.0).round() as u64)?;
            values.push(SelectedSoftwareCandidateV1 {
                candidate_id: StableId::new(activation.candidate_id())?,
                evidence: activation.evidence_digest(),
                raw_goal_error: activation.raw_goal_error_score(),
                source_estimated_success: estimate,
                calibration: if index == winner {
                    SoftwareCandidateCalibrationV1::QualifiedSelectedPolicy {
                        confidence,
                        qualification: self.pins().qualification,
                        selector: scope.selector_digest(),
                    }
                } else {
                    SoftwareCandidateCalibrationV1::UnqualifiedNotSelectedByFrozenRawRule
                },
            });
        }
        let filter_digest = Digest32::of_parts(&[
            b"hepta.only-qualified-raw-software-winner-eligible.v1",
            self.source_digest().as_array(),
            scope.selector_digest().as_array(),
            prediction.source_digest().as_array(),
            values[winner].candidate_id.as_str().as_bytes(),
            values[winner].evidence.as_array(),
        ]);
        Ok(SelectedSoftwarePolicyInputV1 {
            candidates: values.try_into().map_err(|_| "actual pair width changed")?,
            winner,
            policy_digest: scope.policy_digest(),
            filter_digest,
            decision_id: StableId::new(&prediction.request().request_id)?,
        })
    }

    #[cfg(unix)]
    pub(crate) fn require_selected_policy_input(
        &self,
        prediction: &SoftwarePredictionObservationV1,
        request: &CalibratedDecisionRequestV1,
    ) -> SemanticPredictionResultV1<StableId> {
        prediction.require_policy_input(request)?;
        let typed = self.selected_policy_input(prediction)?;
        typed.require_request(request)?;
        Ok(typed.winner().clone())
    }
}

impl SelectedSoftwarePolicyInputV1 {
    pub fn candidates(&self) -> &[SelectedSoftwareCandidateV1; 2] {
        &self.candidates
    }
    pub fn winner(&self) -> &StableId {
        &self.candidates[self.winner].candidate_id
    }
    pub fn policy_digest(&self) -> Digest32 {
        self.policy_digest
    }

    /// Called before the original Generator/Evaluator/Observer sign their
    /// complete request. Minimum confidence, risk rules and all authority stay
    /// unchanged. The loser is explicitly Unqualified above. Its legacy
    /// numeric slot preserves the service mapping output as an unqualified value;
    /// it is never read for admission
    /// because the exact hard filter veto is checked again before effect use.
    pub fn project_before_owner_signatures(
        &self,
        request: &mut CalibratedDecisionRequestV1,
    ) -> SemanticPredictionResultV1<()> {
        if request.decision_id != self.decision_id
            || request.policy_digest != self.policy_digest
            || request.candidates.len() != 2
            || request.assignment != AssignmentModeV1::Deterministic
        {
            return Err(
                "fixed raw selected-policy identity and deterministic pair required".into(),
            );
        }
        if request
            .candidates
            .iter()
            .zip(&self.candidates)
            .any(|(candidate, actual)| {
                candidate.candidate_id != actual.candidate_id
                    || candidate.support_digest != actual.evidence
                    || !candidate.legal
                    || candidate.hard_veto
            })
        {
            return Err("original legal program pair changed before signing".into());
        }
        for (index, (candidate, actual)) in request
            .candidates
            .iter_mut()
            .zip(&self.candidates)
            .enumerate()
        {
            candidate.hard_veto = index != self.winner;
            let score = (actual.source_estimated_success * 4_294_967_296.0).round() as u64;
            candidate.utility = FixedQ32::from_raw(score as i64);
            candidate.calibrated_confidence = ProbabilityQ32::from_raw(score)?;
        }
        request.completeness.hard_filter_digest = self.filter_digest;
        request.completeness.candidate_set_digest =
            canonical_candidate_set_digest_v1(&request.candidates)?;
        request.completeness.canonical_order_digest =
            canonical_candidate_order_digest_v1(&request.candidates)?;
        request.completeness.candidate_count = 2;
        self.require_request(request)
    }

    pub(crate) fn require_request(
        &self,
        request: &CalibratedDecisionRequestV1,
    ) -> SemanticPredictionResultV1<()> {
        if request.decision_id != self.decision_id
            || request.policy_digest != self.policy_digest
            || request.assignment != AssignmentModeV1::Deterministic
            || request.candidates.len() != 2
            || request.completeness.hard_filter_digest != self.filter_digest
        {
            return Err(
                "selected-policy scope, original generation policy or eligibility filter changed"
                    .into(),
            );
        }
        for (index, (candidate, actual)) in
            request.candidates.iter().zip(&self.candidates).enumerate()
        {
            let raw = (actual.source_estimated_success * 4_294_967_296.0).round() as u64;
            if candidate.candidate_id != actual.candidate_id
                || candidate.support_digest != actual.evidence
                || !candidate.legal
                || candidate.hard_veto != (index != self.winner)
                || candidate.calibrated_confidence.raw() != raw
                || candidate.utility.raw() != raw as i64
            {
                return Err("changed/adopted selector or unqualified candidate cannot reuse winner calibration".into());
            }
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "bounded_execution_policy_tests.rs"]
mod tests;
