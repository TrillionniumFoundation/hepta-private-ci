//! Original private wire implementations used by the authenticated transfers.
use crate::CrossFoldPlanReceiptV1;
use crate::EvaluationIntervalV1;
use crate::HoldoutUseDispositionV1;
use crate::IndependentEvaluationBundleV1;
use crate::MetricGateV1;
use crate::MetricRoleContractV2;
use crate::SignedEvaluationEvidenceV1;
use crate::qualification_archive_codec::*;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;

structure!(AuthenticatedPrincipalV1 {
    principal_id,
    credential_chain_digest,
    signing_key_digest,
    scope_digest,
    authority_epoch,
    authenticated_at,
    expires_at,
});

structure!(SignedLearningEvidenceV1 {
    evidence_id,
    principal_id,
    role,
    trust_digest,
    scope_digest,
    objective_digest,
    authority_epoch,
    issued_at,
    expires_at,
    payload_digest,
    signature,
});

structure!(SignedEvaluationEvidenceV1 {
    generator_plan,
    evaluator_bundle
});

structure!(MetricRoleContractV2 { metric_id, role });

structure!(EvaluationIntervalV1 { lower, upper });

structure!(MetricGateV1 {
    metric_id,
    direction,
    candidate,
    baseline,
    safety_floor,
    support_digest
});

structure!(IndependentEvaluationBundleV1 {
    evaluation_id,
    candidate_id,
    baseline_id,
    claim_scope,
    generator,
    evaluator,
    frozen_plan,
    holdout_use,
    objective_digest,
    dataset_digest,
    estimand_digest,
    estimate_receipt_digest,
    support_audit_digest,
    confidence_receipt_digest,
    retention_receipt_digests,
    unlearning_receipt_digest,
    snapshot_ids,
    future_window_ids,
    family_alpha_ppm,
    simultaneous_comparisons,
    metrics,
});

impl Wire for CrossFoldPlanReceiptV1 {
    fn write(&self, output: &mut Writer) -> Result<()> {
        crate::closure::encode_holdout_plan(self)?.write(output)
    }
    fn read(input: &mut Reader<'_>) -> Result<Self> {
        Ok(crate::closure::decode_holdout_plan(&Vec::<u8>::read(
            input,
        )?)?)
    }
}

impl Wire for HoldoutUseDispositionV1 {
    fn write(&self, output: &mut Writer) -> Result<()> {
        match self {
            Self::Recorded => 0_u8.write(output),
            Self::IdempotentReplay => 1_u8.write(output),
        }
    }
    fn read(input: &mut Reader<'_>) -> Result<Self> {
        match u8::read(input)? {
            0 => Ok(Self::Recorded),
            1 => Ok(Self::IdempotentReplay),
            _ => Err(invalid()),
        }
    }
}

impl Wire for LearningEvidenceRoleV1 {
    fn write(&self, output: &mut Writer) -> Result<()> {
        match self {
            Self::Generator => 0_u8.write(output),
            Self::Evaluator => 1_u8.write(output),
            Self::Observer => 2_u8.write(output),
            _ => Err(invalid()),
        }
    }
    fn read(input: &mut Reader<'_>) -> Result<Self> {
        match u8::read(input)? {
            0 => Ok(Self::Generator),
            1 => Ok(Self::Evaluator),
            2 => Ok(Self::Observer),
            _ => Err(invalid()),
        }
    }
}
