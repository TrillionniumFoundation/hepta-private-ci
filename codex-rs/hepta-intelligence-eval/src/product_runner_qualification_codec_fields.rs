//! Literal principal, signature and decision fields for the private capsule.

use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;

use super::MAX_FAILED_METRICS;
use crate::IndependentEvaluationDecisionV1;
use crate::IndependentEvaluationDispositionV1;
use crate::SignedEvaluationDecisionV1;
use crate::product_result_codec_io::Reader;
use crate::product_result_codec_io::ResultCodecErrorV1;
use crate::product_result_codec_io::Writer;

pub(super) fn write_principal(
    writer: &mut Writer,
    value: &AuthenticatedPrincipalV1,
) -> Result<(), ResultCodecErrorV1> {
    writer.id(&value.principal_id)?;
    writer.digest(value.credential_chain_digest)?;
    writer.digest(value.signing_key_digest)?;
    writer.digest(value.scope_digest)?;
    writer.u64(value.authority_epoch)?;
    writer.u64(value.authenticated_at)?;
    writer.u64(value.expires_at)
}

pub(super) fn read_principal(
    reader: &mut Reader<'_>,
) -> Result<AuthenticatedPrincipalV1, ResultCodecErrorV1> {
    Ok(AuthenticatedPrincipalV1 {
        principal_id: reader.id()?,
        credential_chain_digest: reader.digest()?,
        signing_key_digest: reader.digest()?,
        scope_digest: reader.digest()?,
        authority_epoch: reader.u64()?,
        authenticated_at: reader.u64()?,
        expires_at: reader.u64()?,
    })
}

pub(super) fn write_evidence(
    writer: &mut Writer,
    value: &SignedLearningEvidenceV1,
) -> Result<(), ResultCodecErrorV1> {
    writer.id(&value.evidence_id)?;
    writer.id(&value.principal_id)?;
    writer.byte(match value.role {
        LearningEvidenceRoleV1::Generator => 0,
        LearningEvidenceRoleV1::Observer => 1,
        LearningEvidenceRoleV1::Evaluator => 2,
        LearningEvidenceRoleV1::CreditAllocator => 3,
        LearningEvidenceRoleV1::UnlearningAuthority => 4,
        LearningEvidenceRoleV1::Selector => 5,
    })?;
    writer.digest(value.trust_digest)?;
    writer.digest(value.scope_digest)?;
    writer.digest(value.objective_digest)?;
    writer.u64(value.authority_epoch)?;
    writer.u64(value.issued_at)?;
    writer.u64(value.expires_at)?;
    writer.digest(value.payload_digest)?;
    writer.put(&value.signature)
}

pub(super) fn read_evidence(
    reader: &mut Reader<'_>,
) -> Result<SignedLearningEvidenceV1, ResultCodecErrorV1> {
    Ok(SignedLearningEvidenceV1 {
        evidence_id: reader.id()?,
        principal_id: reader.id()?,
        role: match reader.byte()? {
            0 => LearningEvidenceRoleV1::Generator,
            1 => LearningEvidenceRoleV1::Observer,
            2 => LearningEvidenceRoleV1::Evaluator,
            3 => LearningEvidenceRoleV1::CreditAllocator,
            4 => LearningEvidenceRoleV1::UnlearningAuthority,
            5 => LearningEvidenceRoleV1::Selector,
            _ => return Err(ResultCodecErrorV1::Encoding),
        },
        trust_digest: reader.digest()?,
        scope_digest: reader.digest()?,
        objective_digest: reader.digest()?,
        authority_epoch: reader.u64()?,
        issued_at: reader.u64()?,
        expires_at: reader.u64()?,
        payload_digest: reader.digest()?,
        signature: reader.take::<64>()?,
    })
}

pub(super) fn write_decision(
    writer: &mut Writer,
    value: &SignedEvaluationDecisionV1,
) -> Result<(), ResultCodecErrorV1> {
    let decision = &value.decision;
    writer.id(&decision.evaluation_id)?;
    writer.id(&decision.candidate_id)?;
    writer.id(&decision.baseline_id)?;
    writer.byte(match decision.disposition {
        IndependentEvaluationDispositionV1::EligibleForIndependentSelection => 0,
        IndependentEvaluationDispositionV1::Ineligible => 1,
        IndependentEvaluationDispositionV1::InsufficientEvidence => 2,
    })?;
    writer.rows(&decision.failed_metrics, MAX_FAILED_METRICS, Writer::id)?;
    writer.digest(decision.evidence_digest)?;
    writer.authority(decision.authority)?;
    writer.digest(value.trust_digest)?;
    writer.digest(value.authentication_digest)
}

pub(super) fn read_decision(
    reader: &mut Reader<'_>,
) -> Result<SignedEvaluationDecisionV1, ResultCodecErrorV1> {
    Ok(SignedEvaluationDecisionV1 {
        decision: IndependentEvaluationDecisionV1 {
            evaluation_id: reader.id()?,
            candidate_id: reader.id()?,
            baseline_id: reader.id()?,
            disposition: match reader.byte()? {
                0 => IndependentEvaluationDispositionV1::EligibleForIndependentSelection,
                1 => IndependentEvaluationDispositionV1::Ineligible,
                2 => IndependentEvaluationDispositionV1::InsufficientEvidence,
                _ => return Err(ResultCodecErrorV1::Encoding),
            },
            failed_metrics: reader.rows(
                MAX_FAILED_METRICS,
                /*minimum_bytes*/ 3,
                Reader::id,
            )?,
            evidence_digest: reader.digest()?,
            authority: reader.authority()?,
        },
        trust_digest: reader.digest()?,
        authentication_digest: reader.digest()?,
    })
}
