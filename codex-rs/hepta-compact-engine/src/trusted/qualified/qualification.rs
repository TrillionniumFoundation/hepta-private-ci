//! Qualified qualification.

use super::*;

impl TrustedCompactionEvaluatorV1 {
    pub fn validate(&self) -> Result<(), QualifiedCompactionError> {
        ensure_digest("evaluator_implementation", self.implementation_digest)?;
        ensure_digest("evaluator_attestation", self.attestation_digest)?;
        let key = VerifyingKey::from_bytes(&self.verifying_key)
            .map_err(|_| QualifiedCompactionError::InvalidEvaluatorKey)?;
        if key.is_weak() {
            return Err(QualifiedCompactionError::InvalidEvaluatorKey);
        }
        Ok(())
    }
}

impl CompactionQualificationV3 {
    #[must_use]
    pub fn signing_bytes(&self, candidate_digest: Digest32) -> Vec<u8> {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(QUALIFICATION_DOMAIN);
        push_digest(&mut bytes, candidate_digest);
        push_digest(&mut bytes, self.tokenizer_implementation_digest);
        push_digest(&mut bytes, self.tokenizer_attestation_digest);
        push_digest(&mut bytes, self.tokenizer_key_digest);
        push_id(&mut bytes, &self.evaluator_id);
        for digest in [
            self.evaluator_implementation_digest,
            self.evaluation_artifact_digest,
            self.attestation_digest,
            self.retained_query_suite_digest,
            self.reconstruction_obligation_digest,
            self.contradiction_holdout_digest,
        ] {
            push_digest(&mut bytes, digest);
        }
        bytes.push(u8::from(self.retained_queries_passed));
        bytes.push(u8::from(self.reconstruction_passed));
        bytes.push(u8::from(self.contradictions_preserved));
        bytes.push(u8::from(self.deletion_non_resurrection_passed));
        bytes
    }

    pub(super) fn validate_digests(&self) -> Result<(), QualifiedCompactionError> {
        for (name, digest) in [
            (
                "qualification_tokenizer_implementation",
                self.tokenizer_implementation_digest,
            ),
            (
                "qualification_tokenizer_attestation",
                self.tokenizer_attestation_digest,
            ),
            ("qualification_tokenizer_key", self.tokenizer_key_digest),
            (
                "evaluator_implementation",
                self.evaluator_implementation_digest,
            ),
            ("evaluation_artifact", self.evaluation_artifact_digest),
            ("attestation", self.attestation_digest),
            ("retained_query_suite", self.retained_query_suite_digest),
            (
                "reconstruction_obligation",
                self.reconstruction_obligation_digest,
            ),
            ("contradiction_holdout", self.contradiction_holdout_digest),
        ] {
            ensure_digest(name, digest)?;
        }
        Ok(())
    }
}

pub fn prove_compaction(
    candidate: &QualifiedCompactionCandidateV3,
    evaluator: &TrustedCompactionEvaluatorV1,
    qualification: CompactionQualificationV3,
) -> Result<CompactionProofV2, QualifiedCompactionError> {
    candidate.validate()?;
    evaluator.validate()?;
    qualification.validate_digests()?;
    if qualification.tokenizer_implementation_digest
        != candidate.policy.tokenizer_implementation_digest
        || qualification.tokenizer_attestation_digest != candidate.tokenizer_attestation_digest
        || qualification.tokenizer_key_digest != candidate.tokenizer_key_digest
    {
        return Err(QualifiedCompactionError::TokenizerMismatch);
    }
    if qualification.evaluator_id != evaluator.evaluator_id
        || qualification.evaluator_implementation_digest != evaluator.implementation_digest
        || qualification.attestation_digest != evaluator.attestation_digest
    {
        return Err(QualifiedCompactionError::EvaluatorMismatch);
    }
    if !qualification.retained_queries_passed {
        return Err(QualifiedCompactionError::RetainedQueryRegression);
    }
    if !qualification.reconstruction_passed {
        return Err(QualifiedCompactionError::ReconstructionFailed);
    }
    if !qualification.contradictions_preserved {
        return Err(QualifiedCompactionError::ContradictionLoss);
    }
    if !qualification.deletion_non_resurrection_passed {
        return Err(QualifiedCompactionError::DeletionNonResurrectionFailed);
    }

    VerifyingKey::from_bytes(&evaluator.verifying_key)
        .map_err(|_| QualifiedCompactionError::InvalidEvaluatorKey)?
        .verify_strict(
            &qualification.signing_bytes(candidate.candidate_digest),
            &Signature::from_bytes(&qualification.signature),
        )
        .map_err(|_| QualifiedCompactionError::InvalidEvaluatorSignature)?;

    let proof_witness = CompactionProofWitnessV1 {
        evaluator_verifying_key: evaluator.verifying_key,
        qualification_signature: qualification.signature,
    };
    let attestation_signature_digest = Digest32::of_bytes(&proof_witness.qualification_signature);
    let signature_verification_receipt_digest = proof_witness.verification_receipt_digest(
        candidate.candidate_digest,
        evaluator.implementation_digest,
        evaluator.attestation_digest,
    );

    let mut proof = CompactionProofV2 {
        checkpoint_digest: candidate.checkpoint.checkpoint_digest,
        candidate_digest: candidate.candidate_digest,
        tokenizer_implementation_digest: qualification.tokenizer_implementation_digest,
        tokenizer_attestation_digest: qualification.tokenizer_attestation_digest,
        tokenizer_key_digest: qualification.tokenizer_key_digest,
        evaluator_id: qualification.evaluator_id,
        evaluator_implementation_digest: qualification.evaluator_implementation_digest,
        evaluation_artifact_digest: qualification.evaluation_artifact_digest,
        attestation_digest: qualification.attestation_digest,
        attestation_signature_digest,
        signature_verification_receipt_digest,
        retained_query_suite_digest: qualification.retained_query_suite_digest,
        reconstruction_obligation_digest: qualification.reconstruction_obligation_digest,
        contradiction_holdout_digest: qualification.contradiction_holdout_digest,
        deletion_cutoff: candidate.checkpoint.tombstone_cutoff,
        source_count: candidate.loss_report.live_source_heads,
        retained_count: candidate.loss_report.retained_records,
        proof_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    proof.proof_digest = proof.compute_proof_digest();
    proof_witness
        .verify_proof(&proof)
        .map_err(QualifiedCompactionError::Contract)?;
    Ok(proof)
}
