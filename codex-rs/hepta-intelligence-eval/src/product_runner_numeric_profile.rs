//! Implementation-owned numeric identity, separate from historical integrity.
//! Legacy seals are verified literally; no decoder upgrades or reissues them.

use super::ProductEvaluationError;
use super::ProductQualificationReceiptV1;
use super::ProductTemporalEvaluationReceiptV1;
use super::product_qualification_evidence_digest;
use super::push_ids;
use super::push_metric;
use codex_hepta_types::Digest32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum TemporalNumericProfile {
    LegacySnipsV1,
    SnipsQ64V2,
    StrictSupportV3,
}

impl TemporalNumericProfile {
    pub(super) const fn input_compute_profile(self) -> &'static [u8] {
        match self {
            Self::LegacySnipsV1 => b"input-codec-v1;temporal-q32-v1;product-execution-v1",
            Self::SnipsQ64V2 => b"input-codec-v1;temporal-q32-snips-q64-v2;product-execution-v1",
            Self::StrictSupportV3 => {
                b"input-codec-v1;temporal-q32-snips-q64-strict-support-v3;product-execution-v1"
            }
        }
    }

    pub(super) const fn result_compute_profile(self) -> &'static [u8] {
        match self {
            Self::LegacySnipsV1 => b"input-codec-v1;temporal-q32-v1;product-execution-v1;result-codec-v1;result-journal-v2",
            Self::SnipsQ64V2 => b"input-codec-v1;temporal-q32-snips-q64-v2;product-execution-v1;result-codec-v1;result-journal-v2",
            Self::StrictSupportV3 => b"input-codec-v1;temporal-q32-snips-q64-strict-support-v3;product-execution-v1;result-codec-v1;result-journal-v2",
        }
    }
}

impl ProductTemporalEvaluationReceiptV1 {
    /// Classify only a matching implementation-owned private seal. Callers must
    /// also validate the original receipt, source and independent authority.
    pub(super) fn numeric_profile(&self) -> Result<TemporalNumericProfile, ProductEvaluationError> {
        for profile in [
            TemporalNumericProfile::StrictSupportV3,
            TemporalNumericProfile::SnipsQ64V2,
            TemporalNumericProfile::LegacySnipsV1,
        ] {
            if self.receipt_seal == temporal_seal(self, profile)? {
                return Ok(profile);
            }
        }
        Err(ProductEvaluationError::Integrity("product evaluation"))
    }

    pub(super) fn validate_current_numeric_profile(&self) -> Result<(), ProductEvaluationError> {
        self.validate_integrity()?;
        if self.numeric_profile()? != TemporalNumericProfile::StrictSupportV3 {
            return Err(ProductEvaluationError::Binding(
                "legacy numeric profile is historical only",
            ));
        }
        Ok(())
    }
}

impl ProductQualificationReceiptV1 {
    pub(super) fn numeric_profile(&self) -> Result<TemporalNumericProfile, ProductEvaluationError> {
        for profile in [
            TemporalNumericProfile::StrictSupportV3,
            TemporalNumericProfile::SnipsQ64V2,
            TemporalNumericProfile::LegacySnipsV1,
        ] {
            if self.receipt_seal == qualification_seal(self, profile) {
                return Ok(profile);
            }
        }
        Err(ProductEvaluationError::Integrity(
            "qualification receipt seal",
        ))
    }

    pub(crate) fn validate_current_numeric_profile(&self) -> Result<(), ProductEvaluationError> {
        self.validate_integrity()?;
        if self.numeric_profile()? != TemporalNumericProfile::StrictSupportV3 {
            return Err(ProductEvaluationError::Binding(
                "legacy numeric profile is historical only",
            ));
        }
        Ok(())
    }
}

pub(super) fn product_evaluation_seal(
    receipt: &ProductTemporalEvaluationReceiptV1,
) -> Result<Digest32, ProductEvaluationError> {
    temporal_seal(receipt, TemporalNumericProfile::StrictSupportV3)
}

pub(super) fn product_qualification_seal(receipt: &ProductQualificationReceiptV1) -> Digest32 {
    qualification_seal(receipt, TemporalNumericProfile::StrictSupportV3)
}

fn temporal_seal(
    receipt: &ProductTemporalEvaluationReceiptV1,
    profile: TemporalNumericProfile,
) -> Result<Digest32, ProductEvaluationError> {
    let domain: &[u8] = match profile {
        TemporalNumericProfile::LegacySnipsV1 => {
            b"hepta.intelligence-eval.product-evaluation-receipt.v1"
        }
        TemporalNumericProfile::SnipsQ64V2 => {
            b"hepta.intelligence-eval.product-evaluation-receipt.v2"
        }
        TemporalNumericProfile::StrictSupportV3 => {
            b"hepta.intelligence-eval.product-evaluation-receipt.v3"
        }
    };
    let mut bytes = domain.to_vec();
    for digest in [
        receipt.holdout.record_digest,
        receipt.product_plan.frozen_plan.plan_digest,
        receipt.candidate.evidence_digest,
        receipt.baseline.evidence_digest,
        receipt.estimate_receipt_digest,
        receipt.support_audit_digest,
        receipt.confidence_receipt_digest,
        receipt.execution_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for metric in &receipt.metrics {
        push_metric(&mut bytes, metric);
    }
    push_ids(&mut bytes, &receipt.snapshot_ids);
    push_ids(&mut bytes, &receipt.future_window_ids);
    bytes.push(u8::from(receipt.authority.grants_any()));
    Ok(Digest32::of_bytes(&bytes))
}

fn qualification_seal(
    receipt: &ProductQualificationReceiptV1,
    profile: TemporalNumericProfile,
) -> Digest32 {
    let domain: &[u8] = match profile {
        TemporalNumericProfile::LegacySnipsV1 => {
            b"hepta.intelligence-eval.product-qualification-receipt.v2"
        }
        TemporalNumericProfile::SnipsQ64V2 => {
            b"hepta.intelligence-eval.product-qualification-receipt.v3"
        }
        TemporalNumericProfile::StrictSupportV3 => {
            b"hepta.intelligence-eval.product-qualification-receipt.v4"
        }
    };
    let mut bytes = domain.to_vec();
    bytes.extend_from_slice(product_qualification_evidence_digest(receipt).as_array());
    bytes.extend_from_slice(receipt.evidence_digest.as_array());
    Digest32::of_bytes(&bytes)
}
