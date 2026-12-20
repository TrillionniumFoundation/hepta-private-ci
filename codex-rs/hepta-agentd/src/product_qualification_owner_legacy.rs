//! Read the retained HPQPUB01 contract without upgrading its authority.
//! No legacy publication, provider, signer, execution claim or completion is
//! available here. The current Trainer-bound qualification owner is unrelated.

use codex_hepta_intelligence_eval::LegacyProductEvaluationExecutionRequestV1;
use codex_hepta_intelligence_eval::LegacyProductEvaluationPlanV1;
use codex_hepta_types::AuthorityPosture;

use super::*;

/// Host-pinned old fields and current trust. A legacy plan is deliberately a
/// different type from the current cohort/paired-comparison execution plan.
pub struct OriginalLegacyProductQualificationSourceV1<'a> {
    pub plan: &'a LegacyProductEvaluationPlanV1,
    pub candidate_plan: &'a TemporalEvaluationPlan,
    pub baseline_plan: &'a TemporalEvaluationPlan,
    pub evaluator: &'a AuthenticatedPrincipalV1,
    pub verifier: &'a LearningEvidenceVerifierV1,
}

impl OriginalLegacyProductQualificationSourceV1<'_> {
    fn execution(&self) -> LegacyProductEvaluationExecutionRequestV1<'_> {
        LegacyProductEvaluationExecutionRequestV1 {
            plan: self.plan,
            candidate_plan: self.candidate_plan,
            baseline_plan: self.baseline_plan,
            evaluator: self.evaluator,
            verifier: self.verifier,
        }
    }
}

/// A verified old publication, not a current ProductQualificationReceiptV1.
/// The full original bytes and decision are available for historical readback;
/// there is no conversion to current temporal/cohort/consumption capabilities.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LegacyProductQualificationReadbackV1 {
    recorded_at: u64,
    temporal_execution_digest: Digest32,
    decision: SignedEvaluationDecisionV1,
    publication_digest: Digest32,
    record: Vec<u8>,
}

impl LegacyProductQualificationReadbackV1 {
    #[must_use]
    pub fn recorded_at(&self) -> u64 {
        self.recorded_at
    }

    #[must_use]
    pub fn temporal_execution_digest(&self) -> Digest32 {
        self.temporal_execution_digest
    }

    #[must_use]
    pub fn decision(&self) -> &SignedEvaluationDecisionV1 {
        &self.decision
    }

    #[must_use]
    pub fn publication_digest(&self) -> Digest32 {
        self.publication_digest
    }

    #[must_use]
    pub fn original_record(&self) -> &[u8] {
        &self.record
    }

    #[must_use]
    pub const fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl<W: AnchorWitnessStore> OriginalProductQualificationOwnerV1<W> {
    /// Explicit legacy-only readback. Version dispatch never falls back after a
    /// current-format error, and old signatures do not authorize new fields.
    pub fn readback_legacy(
        &mut self,
        runner: &mut ProductEvaluationRunnerV1<LockedFileFinalHoldoutCasStoreV1>,
        executions: &mut LockedFileProductEvaluationExecutionStoreV1,
        source: &OriginalLegacyProductQualificationSourceV1<'_>,
    ) -> Result<LegacyProductQualificationReadbackV1, Error> {
        if source.plan.frozen_plan.claim_scope != EvaluationClaimScopeV1::Qualification {
            return Err(Error::Binding("Qualification/v2 scope"));
        }
        let material = runner.readback_legacy_temporal_comparison_material(
            &source.execution(),
            executions,
        )?;
        let key = publication_key(self.binding, material.key());
        let bytes = self.journal.read(&key)?;
        let saved = codec::decode(&bytes)?;
        if saved.version != codec::MaterialVersion::LegacyV1 {
            return Err(Error::Binding("legacy qualification record format"));
        }
        if saved.binding != self.binding || &saved.context.evaluator != source.evaluator {
            return Err(Error::Binding("original legacy publication binding"));
        }
        let current_time = now()?;
        if saved.recorded_at > current_time {
            return Err(Error::Binding("original publication time"));
        }
        let bundle = material.qualification_bundle(&saved.context)?;
        let expected = runner.original_legacy_qualification_decision(
            &material,
            &saved.context,
            &saved.evidence,
            source.verifier,
            current_time,
        )?;
        let full_material = material.qualification_record_bytes(
            &ProductQualificationPublicationMaterialV1 {
                candidate_plan: source.candidate_plan,
                baseline_plan: source.baseline_plan,
                bundle: &bundle,
                evidence: &saved.evidence,
                decision: &expected,
                publication_binding: self.binding,
                recorded_at: saved.recorded_at,
            },
        )?;
        let reconstructed = codec::encode(
            saved.recorded_at,
            self.binding,
            &saved.context,
            &saved.evidence,
            &full_material,
        )?;
        if reconstructed != bytes {
            return Err(Error::Binding("conflicting complete legacy material"));
        }
        let after = runner.readback_legacy_temporal_comparison_material(
            &source.execution(),
            executions,
        )?;
        if after != material {
            return Err(Error::Binding("source changed during legacy readback"));
        }
        if self.journal.read(&key)? != bytes {
            return Err(LearningOriginalOwnerErrorV1::CommitUncertain.into());
        }
        // This is the final operation: every physical source/witness read has
        // completed, so the original signature windows are checked once more.
        let final_decision = runner.original_legacy_qualification_decision(
            &after,
            &saved.context,
            &saved.evidence,
            source.verifier,
            now()?,
        )?;
        if final_decision != expected {
            return Err(Error::Binding("source changed during legacy readback"));
        }
        Ok(LegacyProductQualificationReadbackV1 {
            recorded_at: saved.recorded_at,
            temporal_execution_digest: after.execution_digest(),
            decision: final_decision,
            publication_digest: Digest32::of_bytes(&bytes),
            record: bytes,
        })
    }
}
