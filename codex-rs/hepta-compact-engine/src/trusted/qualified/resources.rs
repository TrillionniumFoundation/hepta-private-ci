//! Qualified resources.

use super::*;

impl CompactionPolicyV3 {
    pub fn validate(&self) -> Result<(), QualifiedCompactionError> {
        ensure_digest("algorithm", self.algorithm_digest)?;
        ensure_digest("compatibility", self.compatibility_digest)?;
        ensure_digest("tokenizer", self.tokenizer_digest)?;
        ensure_digest(
            "tokenizer_implementation",
            self.tokenizer_implementation_digest,
        )?;
        let maximum = usize::try_from(self.maximum_retained_records).unwrap_or(usize::MAX);
        if maximum == 0 || maximum > MAX_QUALIFIED_COMPACTION_INPUTS {
            return Err(QualifiedCompactionError::InvalidRetentionLimit);
        }
        if self.maximum_retained_bytes == 0
            || self.maximum_retained_bytes > MAX_QUALIFIED_COMPACTION_BYTES
            || self.maximum_retained_tokens == 0
            || self.maximum_retained_tokens > MAX_QUALIFIED_COMPACTION_TOKENS
            || self.maximum_payload_bytes == 0
            || self.maximum_payload_bytes > MAX_QUALIFIED_COMPACTION_BYTES
            || self.maximum_payload_tokens == 0
            || self.maximum_payload_tokens > MAX_QUALIFIED_COMPACTION_TOKENS
        {
            return Err(QualifiedCompactionError::InvalidBudget);
        }
        if self.protected_record_ids.len() > MAX_PROTECTED_COMPACTION_REFS {
            return Err(QualifiedCompactionError::ProtectedReferenceLimitExceeded);
        }
        ensure_unique_ids(&self.protected_record_ids)?;
        Ok(())
    }

    #[must_use]
    pub fn digest(&self) -> Digest32 {
        let mut protected = self.protected_record_ids.iter().collect::<Vec<_>>();
        protected.sort();
        let mut bytes = Vec::new();
        bytes.extend_from_slice(POLICY_DOMAIN);
        push_id(&mut bytes, &self.policy_id);
        push_digest(&mut bytes, self.algorithm_digest);
        push_digest(&mut bytes, self.compatibility_digest);
        push_digest(&mut bytes, self.tokenizer_digest);
        push_digest(&mut bytes, self.tokenizer_implementation_digest);
        push_u64(&mut bytes, u64::from(self.maximum_retained_records));
        push_u64(&mut bytes, self.maximum_retained_bytes);
        push_u64(&mut bytes, self.maximum_retained_tokens);
        push_u64(&mut bytes, self.maximum_payload_bytes);
        push_u64(&mut bytes, self.maximum_payload_tokens);
        push_len(&mut bytes, protected.len());
        for record_id in protected {
            push_id(&mut bytes, record_id);
        }
        Digest32::of_bytes(&bytes)
    }
}

impl TrustedTokenizerV1 {
    pub fn validate(
        &self,
        source_snapshot: &CognitiveSnapshotKeyV1,
        policy: &CompactionPolicyV3,
    ) -> Result<(), QualifiedCompactionError> {
        for (name, digest) in [
            ("trusted_tokenizer", self.tokenizer_digest),
            (
                "trusted_tokenizer_implementation",
                self.implementation_digest,
            ),
            ("trusted_tokenizer_attestation", self.attestation_digest),
        ] {
            ensure_digest(name, digest)?;
        }
        if self.tokenizer_digest != source_snapshot.vector.tokenizer_digest
            || self.tokenizer_digest != policy.tokenizer_digest
            || self.implementation_digest != policy.tokenizer_implementation_digest
        {
            return Err(QualifiedCompactionError::TokenizerMismatch);
        }
        let key = VerifyingKey::from_bytes(&self.verifying_key)
            .map_err(|_| QualifiedCompactionError::InvalidTokenizerKey)?;
        if key.is_weak() {
            return Err(QualifiedCompactionError::InvalidTokenizerKey);
        }
        Ok(())
    }

    #[must_use]
    pub fn key_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.verifying_key)
    }
}

impl TokenizationReceiptV1 {
    #[must_use]
    pub fn signing_bytes(&self) -> Vec<u8> {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(TOKENIZATION_RECEIPT_DOMAIN);
        push_digest(&mut bytes, self.subject_digest);
        push_digest(&mut bytes, self.tokenizer_digest);
        push_digest(&mut bytes, self.tokenizer_implementation_digest);
        push_u64(&mut bytes, self.encoded_bytes);
        push_u64(&mut bytes, self.token_count);
        bytes
    }

    #[must_use]
    pub fn receipt_digest(&self) -> Digest32 {
        let mut bytes = self.signing_bytes();
        bytes.extend_from_slice(&self.signature);
        Digest32::of_bytes(&bytes)
    }

    pub(super) fn verify(
        &self,
        trusted: &TrustedTokenizerV1,
        expected_subject: Digest32,
    ) -> Result<(), QualifiedCompactionError> {
        for (name, digest) in [
            ("tokenization_subject", self.subject_digest),
            ("tokenization_tokenizer", self.tokenizer_digest),
            (
                "tokenization_tokenizer_implementation",
                self.tokenizer_implementation_digest,
            ),
        ] {
            ensure_digest(name, digest)?;
        }
        if self.subject_digest != expected_subject {
            return Err(QualifiedCompactionError::TokenizationSubjectMismatch);
        }
        if self.tokenizer_digest != trusted.tokenizer_digest
            || self.tokenizer_implementation_digest != trusted.implementation_digest
        {
            return Err(QualifiedCompactionError::TokenizerMismatch);
        }
        if self.encoded_bytes == 0
            || self.encoded_bytes > MAX_QUALIFIED_COMPACTION_BYTES
            || self.token_count == 0
            || self.token_count > MAX_QUALIFIED_COMPACTION_TOKENS
        {
            return Err(QualifiedCompactionError::InvalidTokenizationCost);
        }
        VerifyingKey::from_bytes(&trusted.verifying_key)
            .map_err(|_| QualifiedCompactionError::InvalidTokenizerKey)?
            .verify_strict(
                &self.signing_bytes(),
                &Signature::from_bytes(&self.signature),
            )
            .map_err(|_| QualifiedCompactionError::InvalidTokenizerSignature)
    }
}

impl CompactionInputRecordV3 {
    pub(super) fn validate(
        &self,
        tokenizer: &TrustedTokenizerV1,
    ) -> Result<(), QualifiedCompactionError> {
        self.record
            .validate()
            .map_err(|error| QualifiedCompactionError::InvalidRecord(error.to_string()))?;
        ensure_digest("retention_reason", self.retention_reason_digest)?;
        if self.encoded_bytes == 0
            || self.encoded_bytes > MAX_QUALIFIED_COMPACTION_BYTES
            || self.token_count == 0
            || self.token_count > MAX_QUALIFIED_COMPACTION_TOKENS
        {
            return Err(QualifiedCompactionError::InvalidInputCost(
                self.record.record_id.to_string(),
            ));
        }
        self.tokenization_receipt
            .verify(tokenizer, self.record.record_digest())?;
        if self.tokenization_receipt.encoded_bytes != self.encoded_bytes
            || self.tokenization_receipt.token_count != self.token_count
        {
            return Err(QualifiedCompactionError::TokenizationCostMismatch);
        }
        Ok(())
    }

    #[must_use]
    pub fn digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(INPUT_DOMAIN);
        push_digest(&mut bytes, self.record.record_digest());
        push_u64(&mut bytes, u64::from(self.retention_priority));
        push_digest(&mut bytes, self.retention_reason_digest);
        push_u64(&mut bytes, self.encoded_bytes);
        push_u64(&mut bytes, self.token_count);
        push_digest(&mut bytes, self.tokenization_receipt.receipt_digest());
        Digest32::of_bytes(&bytes)
    }
}

impl CompactionSemanticPayloadV2 {
    pub fn validate_shape(
        &self,
        source_snapshot: &CognitiveSnapshotKeyV1,
        source_memory_snapshot_digest: Digest32,
        policy: &CompactionPolicyV3,
    ) -> Result<(), QualifiedCompactionError> {
        for (name, digest) in [
            ("semantic_source_snapshot", self.source_snapshot_digest),
            (
                "semantic_source_memory_snapshot",
                self.source_memory_snapshot_digest,
            ),
            ("semantic_payload", self.payload_digest),
            (
                "semantic_generator_implementation",
                self.generator_implementation_digest,
            ),
            ("semantic_generator_receipt", self.generator_receipt_digest),
            ("semantic_tokenizer", self.tokenizer_digest),
        ] {
            ensure_digest(name, digest)?;
        }
        if self.source_snapshot_digest != source_snapshot.vector_digest {
            return Err(QualifiedCompactionError::SemanticSnapshotMismatch);
        }
        if self.source_memory_snapshot_digest != source_memory_snapshot_digest {
            return Err(QualifiedCompactionError::SemanticMemorySnapshotMismatch);
        }
        if self.tokenizer_digest != source_snapshot.vector.tokenizer_digest
            || self.tokenizer_digest != policy.tokenizer_digest
        {
            return Err(QualifiedCompactionError::TokenizerMismatch);
        }
        if Digest32::of_bytes(&self.payload) != self.payload_digest
            || u64::try_from(self.payload.len()).unwrap_or(u64::MAX) != self.encoded_bytes
        {
            return Err(QualifiedCompactionError::SemanticPayloadDigestMismatch);
        }
        if self.encoded_bytes == 0 || self.token_count == 0 {
            return Err(QualifiedCompactionError::InvalidSemanticPayloadCost);
        }
        if self.tokenization_receipt.subject_digest != self.payload_digest
            || self.tokenization_receipt.tokenizer_digest != self.tokenizer_digest
            || self.tokenization_receipt.encoded_bytes != self.encoded_bytes
            || self.tokenization_receipt.token_count != self.token_count
        {
            return Err(QualifiedCompactionError::TokenizationCostMismatch);
        }
        if self.encoded_bytes > policy.maximum_payload_bytes
            || self.token_count > policy.maximum_payload_tokens
        {
            return Err(QualifiedCompactionError::PayloadBudgetExceeded);
        }
        Ok(())
    }

    pub fn verify_tokenization(
        &self,
        trusted_tokenizer: &TrustedTokenizerV1,
    ) -> Result<(), QualifiedCompactionError> {
        self.tokenization_receipt
            .verify(trusted_tokenizer, self.payload_digest)
    }

    #[must_use]
    pub fn digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(SEMANTIC_PAYLOAD_DOMAIN);
        push_digest(&mut bytes, self.source_snapshot_digest);
        push_digest(&mut bytes, self.source_memory_snapshot_digest);
        push_digest(&mut bytes, self.payload_digest);
        push_digest(&mut bytes, self.generator_implementation_digest);
        push_digest(&mut bytes, self.generator_receipt_digest);
        push_digest(&mut bytes, self.tokenizer_digest);
        push_u64(&mut bytes, self.encoded_bytes);
        push_u64(&mut bytes, self.token_count);
        push_digest(&mut bytes, self.tokenization_receipt.receipt_digest());
        Digest32::of_bytes(&bytes)
    }
}
