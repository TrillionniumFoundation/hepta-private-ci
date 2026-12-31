use codex_hepta_types::Digest32;

use super::Frame;
use super::risk_tag;
use super::transport::count;
use crate::calibrated::AssignmentModeV1;
use crate::calibrated::CalibratedDecisionRequestV1;
use crate::calibrated::CalibratedError;
use crate::calibrated::RiskClass;
use crate::calibrated::canonical_candidate_set_digest_v1;
use crate::calibrated::validate_candidate_count;

pub(crate) fn request(
    request: &CalibratedDecisionRequestV1,
    encoded_risk: RiskClass,
) -> Result<Digest32, CalibratedError> {
    validate_candidate_count(request.candidates.len())?;
    let candidate_set = canonical_candidate_set_digest_v1(&request.candidates)?;
    let (assignment, stream, draw, abstain) = match request.assignment {
        AssignmentModeV1::Deterministic => (2001, Digest32::ZERO, 0, 0),
        AssignmentModeV1::CounterBased {
            random_stream_digest,
            draw,
            abstain_probability,
        } => (
            2002,
            random_stream_digest,
            draw.raw(),
            abstain_probability.raw(),
        ),
    };
    let mut frame = Frame::new(2, count(request.candidates.len())?, 0);
    frame.identifier(Some(&request.decision_id));
    frame.words(&[
        request.policy_generation,
        request.sequence,
        request.minimum_confidence.raw(),
        u64::from(request.maximum_ece_ppm),
        u64::from(request.maximum_ood_false_acceptance_ppm),
        risk_tag(encoded_risk),
        u64::from(request.completeness.candidate_count),
        u64::from(request.completeness.omitted_count_bound),
        request.calibration.generation,
        request.calibration.valid_from_sequence,
        request.calibration.expires_after_sequence,
        u64::from(request.calibration.measured_ece_ppm),
        request.ood.generation,
        request.ood.valid_from_sequence,
        request.ood.expires_after_sequence,
        request.ood.maximum_in_domain_score.raw(),
        u64::from(request.ood.measured_false_acceptance_ppm),
        assignment,
        draw,
        abstain,
        0,
    ]);
    frame.digests(&[
        request.objective_digest,
        request.objective_class_digest,
        request.state_digest,
        request.policy_digest,
        candidate_set,
        request.completeness.receipt_digest,
        request.completeness.generator_digest,
        request.completeness.grammar_digest,
        request.completeness.hard_filter_digest,
        request.completeness.truncation_digest,
        request.completeness.candidate_set_digest,
        request.completeness.canonical_order_digest,
        request.calibration.artifact_digest,
        request.calibration.policy_digest,
        request.calibration.objective_class_digest,
        request.calibration.subgroup_audit_digest,
        request.ood.artifact_digest,
        request.ood.policy_digest,
        request.ood.detector_digest,
        request.ood.support_digest,
        stream,
    ]);
    Ok(Digest32::of_bytes(&frame.encode()))
}
