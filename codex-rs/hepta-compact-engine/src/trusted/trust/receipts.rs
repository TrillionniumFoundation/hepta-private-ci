//! Trust receipts.

use super::*;

impl SignedRetentionSelectionReceiptV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(SELECTION_RECEIPT_DOMAIN);
        push_u32(&mut bytes, self.schema_version);
        push_id(&mut bytes, &self.key_id);
        push_u64(&mut bytes, self.trust_epoch);
        push_u64(&mut bytes, self.issued_at_unix_seconds);
        push_u64(&mut bytes, self.expires_at_unix_seconds);
        for digest in [
            self.nonce,
            self.source_snapshot_digest,
            self.source_memory_snapshot_digest,
            self.policy_digest,
            self.input_manifest_digest,
        ] {
            push_digest(&mut bytes, digest);
        }
        push_id(&mut bytes, &self.tokenizer_key_id);
        push_u64(&mut bytes, self.tokenizer_trust_epoch);
        push_digest(&mut bytes, self.tokenizer_key_digest);
        bytes
    }

    #[must_use]
    pub fn receipt_digest(&self) -> Digest32 {
        signed_digest(&self.signing_bytes(), &self.signature)
    }

    #[allow(clippy::too_many_arguments)]
    pub fn verify_current(
        &self,
        selector: &TrustedRetentionSelectorV1,
        tokenizer: &TrustedTokenizerV1,
        source_snapshot: &CognitiveSnapshotKeyV1,
        source_memory_snapshot: &CognitiveSnapshot,
        policy: &CompactionPolicyV3,
        inputs: &[CompactionInputRecordV3],
        verification_time: u64,
    ) -> Result<(), TrustedCompactionError> {
        selector.validate()?;
        tokenizer.validate_current_at(verification_time)?;
        verify_receipt_header(
            &selector.enrollment,
            self.schema_version,
            &self.key_id,
            self.trust_epoch,
            self.issued_at_unix_seconds,
            self.expires_at_unix_seconds,
            self.nonce,
            verification_time,
            false,
        )?;
        self.verify_subject(
            tokenizer,
            source_snapshot,
            source_memory_snapshot,
            policy,
            inputs,
        )?;
        verify_signature(&selector.enrollment, &self.signing_bytes(), &self.signature)
    }

    #[allow(clippy::too_many_arguments)]
    pub fn verify_historical(
        &self,
        selector: &TrustedRetentionSelectorV1,
        tokenizer: &TrustedTokenizerV1,
        source_snapshot: &CognitiveSnapshotKeyV1,
        source_memory_snapshot: &CognitiveSnapshot,
        policy: &CompactionPolicyV3,
        inputs: &[CompactionInputRecordV3],
        accepted_at: u64,
    ) -> Result<(), TrustedCompactionError> {
        selector.validate()?;
        tokenizer.validate_historical_at(accepted_at)?;
        verify_receipt_header(
            &selector.enrollment,
            self.schema_version,
            &self.key_id,
            self.trust_epoch,
            self.issued_at_unix_seconds,
            self.expires_at_unix_seconds,
            self.nonce,
            accepted_at,
            true,
        )?;
        self.verify_subject(
            tokenizer,
            source_snapshot,
            source_memory_snapshot,
            policy,
            inputs,
        )?;
        verify_signature(&selector.enrollment, &self.signing_bytes(), &self.signature)
    }

    pub(super) fn verify_subject(
        &self,
        tokenizer: &TrustedTokenizerV1,
        source_snapshot: &CognitiveSnapshotKeyV1,
        source_memory_snapshot: &CognitiveSnapshot,
        policy: &CompactionPolicyV3,
        inputs: &[CompactionInputRecordV3],
    ) -> Result<(), TrustedCompactionError> {
        if self.source_snapshot_digest != source_snapshot.vector_digest
            || self.source_memory_snapshot_digest != source_memory_snapshot.snapshot_digest
            || self.policy_digest != policy.digest()
            || self.input_manifest_digest != compaction_input_manifest_digest(inputs)
            || self.tokenizer_key_id != tokenizer.enrollment.key_id
            || self.tokenizer_trust_epoch != tokenizer.enrollment.trust_epoch
            || self.tokenizer_key_digest != tokenizer.enrollment.key_digest()
        {
            return Err(TrustedCompactionError::BindingMismatch(
                "retention selection",
            ));
        }
        Ok(())
    }
}

impl SignedSemanticGenerationReceiptV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(GENERATION_RECEIPT_DOMAIN);
        push_u32(&mut bytes, self.schema_version);
        push_id(&mut bytes, &self.key_id);
        push_u64(&mut bytes, self.trust_epoch);
        push_u64(&mut bytes, self.issued_at_unix_seconds);
        push_u64(&mut bytes, self.expires_at_unix_seconds);
        for digest in [
            self.nonce,
            self.source_snapshot_digest,
            self.source_memory_snapshot_digest,
            self.policy_digest,
            self.selection_receipt_digest,
            self.payload_digest,
        ] {
            push_digest(&mut bytes, digest);
        }
        push_id(&mut bytes, &self.tokenizer_key_id);
        push_u64(&mut bytes, self.tokenizer_trust_epoch);
        push_digest(&mut bytes, self.tokenizer_key_digest);
        push_digest(&mut bytes, self.tokenization_receipt_digest);
        bytes
    }

    #[must_use]
    pub fn receipt_digest(&self) -> Digest32 {
        signed_digest(&self.signing_bytes(), &self.signature)
    }

    #[allow(clippy::too_many_arguments)]
    pub fn verify_current(
        &self,
        generator: &TrustedSemanticGeneratorV1,
        tokenizer: &TrustedTokenizerV1,
        selection_receipt: &SignedRetentionSelectionReceiptV1,
        source_snapshot: &CognitiveSnapshotKeyV1,
        source_memory_snapshot: &CognitiveSnapshot,
        policy: &CompactionPolicyV3,
        semantic_payload: &CompactionSemanticPayloadV2,
        verification_time: u64,
    ) -> Result<(), TrustedCompactionError> {
        generator.validate()?;
        tokenizer.validate_current_at(verification_time)?;
        verify_receipt_header(
            &generator.enrollment,
            self.schema_version,
            &self.key_id,
            self.trust_epoch,
            self.issued_at_unix_seconds,
            self.expires_at_unix_seconds,
            self.nonce,
            verification_time,
            false,
        )?;
        self.verify_subject(
            generator,
            tokenizer,
            selection_receipt,
            source_snapshot,
            source_memory_snapshot,
            policy,
            semantic_payload,
        )?;
        verify_signature(
            &generator.enrollment,
            &self.signing_bytes(),
            &self.signature,
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub fn verify_historical(
        &self,
        generator: &TrustedSemanticGeneratorV1,
        tokenizer: &TrustedTokenizerV1,
        selection_receipt: &SignedRetentionSelectionReceiptV1,
        source_snapshot: &CognitiveSnapshotKeyV1,
        source_memory_snapshot: &CognitiveSnapshot,
        policy: &CompactionPolicyV3,
        semantic_payload: &CompactionSemanticPayloadV2,
        accepted_at: u64,
    ) -> Result<(), TrustedCompactionError> {
        generator.validate()?;
        tokenizer.validate_historical_at(accepted_at)?;
        verify_receipt_header(
            &generator.enrollment,
            self.schema_version,
            &self.key_id,
            self.trust_epoch,
            self.issued_at_unix_seconds,
            self.expires_at_unix_seconds,
            self.nonce,
            accepted_at,
            true,
        )?;
        self.verify_subject(
            generator,
            tokenizer,
            selection_receipt,
            source_snapshot,
            source_memory_snapshot,
            policy,
            semantic_payload,
        )?;
        verify_signature(
            &generator.enrollment,
            &self.signing_bytes(),
            &self.signature,
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn verify_subject(
        &self,
        generator: &TrustedSemanticGeneratorV1,
        tokenizer: &TrustedTokenizerV1,
        selection_receipt: &SignedRetentionSelectionReceiptV1,
        source_snapshot: &CognitiveSnapshotKeyV1,
        source_memory_snapshot: &CognitiveSnapshot,
        policy: &CompactionPolicyV3,
        semantic_payload: &CompactionSemanticPayloadV2,
    ) -> Result<(), TrustedCompactionError> {
        if self.source_snapshot_digest != source_snapshot.vector_digest
            || self.source_memory_snapshot_digest != source_memory_snapshot.snapshot_digest
            || self.policy_digest != policy.digest()
            || self.selection_receipt_digest != selection_receipt.receipt_digest()
            || self.payload_digest != semantic_payload.payload_digest
            || self.tokenizer_key_id != tokenizer.enrollment.key_id
            || self.tokenizer_trust_epoch != tokenizer.enrollment.trust_epoch
            || self.tokenizer_key_digest != tokenizer.enrollment.key_digest()
            || self.tokenization_receipt_digest
                != semantic_payload.tokenization_receipt.receipt_digest()
            || semantic_payload.generator_implementation_digest
                != generator.enrollment.implementation_digest
            || semantic_payload.generator_receipt_digest != self.receipt_digest()
        {
            return Err(TrustedCompactionError::BindingMismatch(
                "semantic generation",
            ));
        }
        Ok(())
    }
}

impl SignedCompactionEvaluationReceiptV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(EVALUATION_RECEIPT_DOMAIN);
        push_u32(&mut bytes, self.schema_version);
        push_id(&mut bytes, &self.key_id);
        push_u64(&mut bytes, self.trust_epoch);
        push_u64(&mut bytes, self.issued_at_unix_seconds);
        push_u64(&mut bytes, self.expires_at_unix_seconds);
        push_digest(&mut bytes, self.nonce);
        push_digest(&mut bytes, self.candidate_digest);
        push_digest(&mut bytes, self.qualification_digest);
        bytes
    }

    #[must_use]
    pub fn receipt_digest(&self) -> Digest32 {
        signed_digest(&self.signing_bytes(), &self.signature)
    }

    pub fn verify_current(
        &self,
        evaluator: &TrustedCompactionEvaluatorV1,
        candidate: &QualifiedCompactionCandidateV3,
        qualification: &CompactionQualificationV3,
        verification_time: u64,
    ) -> Result<(), TrustedCompactionError> {
        evaluator.validate()?;
        verify_receipt_header(
            &evaluator.enrollment,
            self.schema_version,
            &self.key_id,
            self.trust_epoch,
            self.issued_at_unix_seconds,
            self.expires_at_unix_seconds,
            self.nonce,
            verification_time,
            false,
        )?;
        self.verify_subject(candidate, qualification)?;
        verify_signature(
            &evaluator.enrollment,
            &self.signing_bytes(),
            &self.signature,
        )
    }

    pub fn verify_historical(
        &self,
        evaluator: &TrustedCompactionEvaluatorV1,
        candidate: &QualifiedCompactionCandidateV3,
        qualification: &CompactionQualificationV3,
        accepted_at: u64,
    ) -> Result<(), TrustedCompactionError> {
        evaluator.validate()?;
        verify_receipt_header(
            &evaluator.enrollment,
            self.schema_version,
            &self.key_id,
            self.trust_epoch,
            self.issued_at_unix_seconds,
            self.expires_at_unix_seconds,
            self.nonce,
            accepted_at,
            true,
        )?;
        self.verify_subject(candidate, qualification)?;
        verify_signature(
            &evaluator.enrollment,
            &self.signing_bytes(),
            &self.signature,
        )
    }

    pub(super) fn verify_subject(
        &self,
        candidate: &QualifiedCompactionCandidateV3,
        qualification: &CompactionQualificationV3,
    ) -> Result<(), TrustedCompactionError> {
        if self.candidate_digest != candidate.candidate_digest()
            || self.qualification_digest
                != compaction_qualification_digest(candidate.candidate_digest(), qualification)
        {
            return Err(TrustedCompactionError::BindingMismatch(
                "compaction evaluation",
            ));
        }
        Ok(())
    }
}
