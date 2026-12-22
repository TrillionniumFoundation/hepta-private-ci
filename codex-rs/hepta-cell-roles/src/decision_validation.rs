use std::collections::BTreeSet;
use codex_hepta_intuition::AbstentionReasonV1;
use codex_hepta_intuition::CalibratedDispositionV1;
use codex_hepta_intuition::CalibratedIntuitionReceiptV1;
use codex_hepta_intuition::SlowPathReasonV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use crate::DecisionAdapterErrorV1;
use crate::DecisionExecutionBindingV1;

pub(super) fn validate_intuition_receipt(
    intuition: &CalibratedIntuitionReceiptV1,
    binding: &DecisionExecutionBindingV1,
) -> Result<(), DecisionAdapterErrorV1> {
    if intuition.decision_id.as_str().is_empty() {
        return Err(DecisionAdapterErrorV1::EmptyId("decision"));
    }
    for (label, digest) in [
        (
            "completeness receipt",
            intuition.completeness_receipt_digest,
        ),
        (
            "calibration artifact",
            intuition.calibration_artifact_digest,
        ),
        ("OOD artifact", intuition.ood_artifact_digest),
        ("decision receipt", intuition.receipt_digest),
    ] {
        if digest.is_zero() {
            return Err(DecisionAdapterErrorV1::EmptyDigest(label));
        }
    }
    if intuition.authority != AuthorityPosture::DENY_ALL {
        return Err(DecisionAdapterErrorV1::AuthorityGrant);
    }
    if intuition.completeness_receipt_digest != binding.completeness_receipt_digest {
        return Err(DecisionAdapterErrorV1::BindingMismatch(
            "completeness receipt",
        ));
    }
    if intuition.propensities.is_empty() {
        return Err(DecisionAdapterErrorV1::InvalidCandidateSet);
    }
    let mut ids = BTreeSet::new();
    let mut total = u128::from(intuition.abstain_probability.raw())
        .checked_add(u128::from(intuition.slow_path_probability.raw()))
        .ok_or(DecisionAdapterErrorV1::InvalidPropensityDistribution)?;
    for propensity in &intuition.propensities {
        if propensity.candidate_id.as_str().is_empty()
            || !ids.insert(propensity.candidate_id.clone())
        {
            return Err(DecisionAdapterErrorV1::DuplicateCandidate);
        }
        total = total
            .checked_add(u128::from(propensity.probability.raw()))
            .ok_or(DecisionAdapterErrorV1::InvalidPropensityDistribution)?;
    }
    if total != u128::from(ProbabilityQ32::ONE.raw()) {
        return Err(DecisionAdapterErrorV1::InvalidPropensityDistribution);
    }
    if let CalibratedDispositionV1::Selected(candidate) = &intuition.disposition
        && !intuition.propensities.iter().any(|propensity| {
            &propensity.candidate_id == candidate && propensity.probability != ProbabilityQ32::ZERO
        })
    {
        return Err(DecisionAdapterErrorV1::SelectedCandidateMissing);
    }
    Ok(())
}

pub(super) fn selected_propensity(
    intuition: &CalibratedIntuitionReceiptV1,
) -> Result<Option<(StableId, ProbabilityQ32)>, DecisionAdapterErrorV1> {
    let CalibratedDispositionV1::Selected(selected) = &intuition.disposition else {
        return Ok(None);
    };
    let propensity = intuition
        .propensities
        .iter()
        .find(|candidate| &candidate.candidate_id == selected)
        .map(|candidate| candidate.probability)
        .ok_or(DecisionAdapterErrorV1::SelectedCandidateMissing)?;
    Ok(Some((selected.clone(), propensity)))
}

pub(super) fn digest_propensities(intuition: &CalibratedIntuitionReceiptV1) -> Digest32 {
    let mut fields = Vec::with_capacity(intuition.propensities.len() * 48 + 16);
    for propensity in &intuition.propensities {
        fields.extend_from_slice(&(propensity.candidate_id.as_str().len() as u64).to_be_bytes());
        fields.extend_from_slice(propensity.candidate_id.as_str().as_bytes());
        fields.extend_from_slice(&propensity.probability.raw().to_be_bytes());
    }
    fields.extend_from_slice(&intuition.abstain_probability.raw().to_be_bytes());
    fields.extend_from_slice(&intuition.slow_path_probability.raw().to_be_bytes());
    Digest32::of_bytes(
        &[
            b"hepta.cell-role.decision-propensities.v1".as_slice(),
            fields.as_slice(),
        ]
        .concat(),
    )
}

pub(super) fn digest_disposition(intuition: &CalibratedIntuitionReceiptV1) -> Digest32 {
    let mut fields = Vec::from(b"hepta.cell-role.decision-disposition.v1".as_slice());
    match &intuition.disposition {
        CalibratedDispositionV1::Selected(candidate) => {
            fields.push(0);
            fields.extend_from_slice(candidate.as_str().as_bytes());
        }
        CalibratedDispositionV1::SlowPath(reason) => {
            fields.push(1);
            fields.push(slow_path_tag(*reason));
        }
        CalibratedDispositionV1::Abstained(reason) => {
            fields.push(2);
            fields.push(abstention_tag(*reason));
        }
    }
    Digest32::of_bytes(&fields)
}

const fn slow_path_tag(reason: SlowPathReasonV1) -> u8 {
    match reason {
        SlowPathReasonV1::HighRisk => 0,
        SlowPathReasonV1::OutOfDistribution => 1,
        SlowPathReasonV1::LowConfidence => 2,
        SlowPathReasonV1::Unsupported => 3,
    }
}

const fn abstention_tag(reason: AbstentionReasonV1) -> u8 {
    match reason {
        AbstentionReasonV1::NoLegalCandidate => 0,
        AbstentionReasonV1::RandomizedAbstain => 1,
    }
}

