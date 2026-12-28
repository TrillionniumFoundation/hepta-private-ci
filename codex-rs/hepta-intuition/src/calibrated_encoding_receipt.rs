use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::ProbabilityQ32;

use super::Frame;
use super::risk_tag;
use super::transport::ITEMS_PER_CHUNK;
use super::transport::count;
use crate::calibrated::AbstentionReasonV1;
use crate::calibrated::CalibratedCandidatePropensityV1;
use crate::calibrated::CalibratedDecisionRequestV1;
use crate::calibrated::CalibratedDispositionV1;
use crate::calibrated::CalibratedError;
use crate::calibrated::CalibratedIntuitionReceiptV1;
use crate::calibrated::RiskClass;
use crate::calibrated::SlowPathReasonV1;
use crate::production::ProductionDispositionV1;
use crate::production::ProductionPolicyError;
use crate::production::ProductionSlowPathReasonV1;
use crate::qualified::CanonicalRiskRuleV1;

pub(crate) fn receipt(
    request: &CalibratedDecisionRequestV1,
    disposition: &CalibratedDispositionV1,
    propensities: &[CalibratedCandidatePropensityV1],
    abstain_probability: ProbabilityQ32,
    slow_path_probability: ProbabilityQ32,
    encoded_risk: RiskClass,
) -> Result<Digest32, CalibratedError> {
    // The historical helper permits empty, duplicate and >128 lists. Only its
    // original u32 length conversion limits the complete stream.
    let total = count(propensities.len())?;
    let mut prefix = Frame::new(3, total, 0);
    prefix.identifier(Some(&request.decision_id));
    prefix.words(&[
        request.policy_generation,
        request.sequence,
        request.minimum_confidence.raw(),
        u64::from(request.maximum_ece_ppm),
        u64::from(request.maximum_ood_false_acceptance_ppm),
        risk_tag(encoded_risk),
    ]);
    legacy_disposition(&mut prefix, disposition);
    prefix.digests(&[
        request.objective_digest,
        request.objective_class_digest,
        request.state_digest,
        request.policy_digest,
        request.completeness.receipt_digest,
        request.calibration.artifact_digest,
        request.ood.artifact_digest,
    ]);
    stream(
        prefix,
        propensities,
        total,
        abstain_probability,
        slow_path_probability,
    )
}

pub(crate) fn production_receipt(
    request_digest: Digest32,
    profile_digest: Digest32,
    legacy: &CalibratedIntuitionReceiptV1,
    risk: RiskClass,
    rule: CanonicalRiskRuleV1,
    disposition: &ProductionDispositionV1,
) -> Result<Digest32, ProductionPolicyError> {
    let total =
        u32::try_from(legacy.propensities.len()).map_err(|_| ProductionPolicyError::Arithmetic)?;
    let mut prefix = Frame::new(8, total, 0);
    prefix.digests(&[request_digest, profile_digest, legacy.receipt_digest]);
    prefix.words(&[
        risk_tag(risk),
        match rule {
            CanonicalRiskRuleV1::HighOnlySlowPath => 13001,
            CanonicalRiskRuleV1::ElevatedAndHighSlowPath => 13002,
            CanonicalRiskRuleV1::AlwaysSlowPath => 13003,
        },
    ]);
    production_disposition(&mut prefix, disposition);
    stream(
        prefix,
        &legacy.propensities,
        total,
        legacy.abstain_probability,
        legacy.slow_path_probability,
    )
    .map_err(|_| ProductionPolicyError::Arithmetic)
}

fn stream(
    prefix: Frame,
    propensities: &[CalibratedCandidatePropensityV1],
    total: u32,
    abstain: ProbabilityQ32,
    slow: ProbabilityQ32,
) -> Result<Digest32, CalibratedError> {
    let mut digest = Digest32Builder::default();
    digest.update(&prefix.encode());
    let mut cursor = 0_u32;
    for chunk in propensities.chunks(ITEMS_PER_CHUNK) {
        let mut frame = Frame::new(4, total, cursor);
        for propensity in chunk {
            frame.identifier(Some(&propensity.candidate_id));
            frame.words(&[propensity.probability.raw()]);
        }
        digest.update(&frame.encode());
        cursor = cursor
            .checked_add(count(chunk.len())?)
            .ok_or(CalibratedError::Arithmetic)?;
    }
    assert_eq!(cursor, total, "HIA Intuition receipt stream ended early");
    let mut tail = Frame::new(5, total, cursor);
    tail.words(&[abstain.raw(), slow.raw()]);
    digest.update(&tail.encode());
    Ok(digest.finish())
}

fn legacy_disposition(frame: &mut Frame, disposition: &CalibratedDispositionV1) {
    match disposition {
        CalibratedDispositionV1::Selected(id) => {
            frame.words(&[10001, 0]);
            frame.identifier(Some(id));
        }
        CalibratedDispositionV1::SlowPath(reason) => {
            let tag = match reason {
                SlowPathReasonV1::HighRisk => 11001,
                SlowPathReasonV1::OutOfDistribution => 11002,
                SlowPathReasonV1::LowConfidence => 11003,
                SlowPathReasonV1::Unsupported => 11004,
            };
            frame.words(&[10002, tag]);
            frame.identifier(None);
        }
        CalibratedDispositionV1::Abstained(reason) => {
            frame.words(&[10003, abstention_tag(*reason)]);
            frame.identifier(None);
        }
    }
}

fn production_disposition(frame: &mut Frame, disposition: &ProductionDispositionV1) {
    match disposition {
        ProductionDispositionV1::Selected(id) => {
            frame.words(&[10001, 0]);
            frame.identifier(Some(id));
        }
        ProductionDispositionV1::SlowPath(reason) => {
            let tag = match reason {
                ProductionSlowPathReasonV1::RequestHighRisk => 14001,
                ProductionSlowPathReasonV1::ProfileRiskRule => 14002,
                ProductionSlowPathReasonV1::OutOfDistribution => 14003,
                ProductionSlowPathReasonV1::LowConfidence => 14004,
                ProductionSlowPathReasonV1::Unsupported => 14005,
            };
            frame.words(&[10002, tag]);
            frame.identifier(None);
        }
        ProductionDispositionV1::Abstained(reason) => {
            frame.words(&[10003, abstention_tag(*reason)]);
            frame.identifier(None);
        }
    }
}

const fn abstention_tag(reason: AbstentionReasonV1) -> u64 {
    match reason {
        AbstentionReasonV1::NoLegalCandidate => 12001,
        AbstentionReasonV1::RandomizedAbstain => 12002,
    }
}
