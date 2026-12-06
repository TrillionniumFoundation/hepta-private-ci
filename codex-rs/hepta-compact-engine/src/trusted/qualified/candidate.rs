//! Qualified candidate.

use super::*;

impl CompactionLossReportV3 {
    pub fn validate(&self) -> Result<(), QualifiedCompactionError> {
        if self.live_source_heads.checked_add(self.deleted_records)
            != Some(self.source_current_heads)
        {
            return Err(QualifiedCompactionError::InvalidLossAccounting);
        }
        if self.retained_records.checked_add(self.omitted_live_records)
            != Some(self.live_source_heads)
            || self.retained_bytes.checked_add(self.omitted_live_bytes)
                != Some(self.live_source_bytes)
            || self.retained_tokens.checked_add(self.omitted_live_tokens)
                != Some(self.live_source_tokens)
        {
            return Err(QualifiedCompactionError::InvalidLossAccounting);
        }
        if self.protected_retained_records != self.protected_live_records
            || self
                .protected_live_records
                .checked_add(self.protected_deleted_records)
                .is_none_or(|value| value > self.source_current_heads)
        {
            return Err(QualifiedCompactionError::ProtectedReferenceLost);
        }
        if self.authority.grants_any() {
            return Err(QualifiedCompactionError::AuthorityGranted);
        }
        if self.loss_report_digest != self.compute_digest() {
            return Err(QualifiedCompactionError::DigestMismatch("loss_report"));
        }
        Ok(())
    }

    #[must_use]
    pub fn compute_digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(LOSS_REPORT_DOMAIN);
        for value in [
            self.source_current_heads,
            self.live_source_heads,
            self.retained_records,
            self.omitted_live_records,
            self.deleted_records,
            self.protected_live_records,
            self.protected_retained_records,
            self.protected_deleted_records,
            self.live_source_bytes,
            self.retained_bytes,
            self.omitted_live_bytes,
            self.live_source_tokens,
            self.retained_tokens,
            self.omitted_live_tokens,
        ] {
            push_u64(&mut bytes, value);
        }
        Digest32::of_bytes(&bytes)
    }
}

impl QualifiedCompactionCandidateV3 {
    #[must_use]
    pub fn source_snapshot(&self) -> &CognitiveSnapshotKeyV1 {
        &self.source_snapshot
    }

    #[must_use]
    pub fn source_memory_snapshot_digest(&self) -> Digest32 {
        self.source_memory_snapshot_digest
    }

    #[must_use]
    pub fn policy(&self) -> &CompactionPolicyV3 {
        &self.policy
    }

    #[must_use]
    pub fn semantic_payload(&self) -> &CompactionSemanticPayloadV2 {
        &self.semantic_payload
    }

    #[must_use]
    pub fn retained_records(&self) -> &[MemoryRecord] {
        &self.retained_records
    }

    #[must_use]
    pub fn checkpoint(&self) -> &CompactCheckpointV2 {
        &self.checkpoint
    }

    #[must_use]
    pub fn loss_report(&self) -> &CompactionLossReportV3 {
        &self.loss_report
    }

    #[must_use]
    pub fn candidate_digest(&self) -> Digest32 {
        self.candidate_digest
    }

    pub fn validate(&self) -> Result<(), QualifiedCompactionError> {
        self.source_snapshot
            .validate()
            .map_err(QualifiedCompactionError::Contract)?;
        self.policy.validate()?;
        ensure_digest("source_memory_snapshot", self.source_memory_snapshot_digest)?;
        ensure_digest(
            "candidate_tokenizer_attestation",
            self.tokenizer_attestation_digest,
        )?;
        ensure_digest("candidate_tokenizer_key", self.tokenizer_key_digest)?;
        // Signature verification occurs during construction against the host-trusted
        // tokenizer. Candidate revalidation remains structural/digest-only.
        self.semantic_payload.validate_shape(
            &self.source_snapshot,
            self.source_memory_snapshot_digest,
            &self.policy,
        )?;
        self.checkpoint
            .validate()
            .map_err(QualifiedCompactionError::Contract)?;
        self.loss_report.validate()?;
        if self.checkpoint.source_snapshot != self.source_snapshot {
            return Err(QualifiedCompactionError::SnapshotMismatch);
        }
        if self.checkpoint.source_memory_snapshot_digest != self.source_memory_snapshot_digest {
            return Err(QualifiedCompactionError::SourceMemorySnapshotMismatch);
        }
        let source_generation = self.source_snapshot.vector.compact_checkpoint_generation;
        let generation_matches = if self.checkpoint.predecessor_digest.is_none() {
            // Generation is nonzero: one is the explicit empty-lineage baseline.
            source_generation.get() == 1 && self.checkpoint.generation.get() == 1
        } else {
            source_generation.next().ok() == Some(self.checkpoint.generation)
        };
        if !generation_matches {
            return Err(QualifiedCompactionError::CheckpointGenerationMismatch);
        }
        if self.checkpoint.algorithm_digest != self.policy.algorithm_digest
            || self.checkpoint.compatibility_digest != self.policy.compatibility_digest
        {
            return Err(QualifiedCompactionError::PolicyCheckpointMismatch);
        }
        if self.checkpoint.payload_digest != self.semantic_payload.payload_digest {
            return Err(QualifiedCompactionError::SemanticPayloadMismatch);
        }
        if self.loss_report.retained_records
            != u64::try_from(self.retained_records.len()).unwrap_or(u64::MAX)
            || self.retained_records.len() != self.retained_input_digests.len()
            || self.loss_report.omitted_live_records
                != u64::try_from(self.omitted_input_digests.len()).unwrap_or(u64::MAX)
            || self.loss_report.deleted_records
                != u64::try_from(self.deleted_input_digests.len()).unwrap_or(u64::MAX)
        {
            return Err(QualifiedCompactionError::InvalidLossAccounting);
        }
        if self.loss_report.retained_records > u64::from(self.policy.maximum_retained_records)
            || self.loss_report.retained_bytes > self.policy.maximum_retained_bytes
            || self.loss_report.retained_tokens > self.policy.maximum_retained_tokens
        {
            return Err(QualifiedCompactionError::RetentionBudgetExceeded);
        }

        let mut all_inputs = self.retained_input_digests.clone();
        all_inputs.extend_from_slice(&self.omitted_input_digests);
        all_inputs.extend_from_slice(&self.deleted_input_digests);
        if self.checkpoint.support_manifest_digest
            != digest_digests(SUPPORT_MANIFEST_DOMAIN, &all_inputs)
            || self.checkpoint.omitted_information_digest
                != digest_digests(OMITTED_DOMAIN, &self.omitted_input_digests)
        {
            return Err(QualifiedCompactionError::DigestMismatch("support_manifest"));
        }

        if self.authority.grants_any() {
            return Err(QualifiedCompactionError::AuthorityGranted);
        }
        let mut identities = BTreeSet::new();
        for record in &self.retained_records {
            record
                .validate()
                .map_err(|error| QualifiedCompactionError::InvalidRecord(error.to_string()))?;
            if record.state != RecordState::Live {
                return Err(QualifiedCompactionError::TombstoneRetained(
                    record.record_id.to_string(),
                ));
            }
            if !identities.insert(record.record_id.clone()) {
                return Err(QualifiedCompactionError::DuplicateRetainedRecord(
                    record.record_id.to_string(),
                ));
            }
        }
        if self.candidate_digest != self.compute_candidate_digest() {
            return Err(QualifiedCompactionError::DigestMismatch("candidate"));
        }
        Ok(())
    }

    #[must_use]
    pub fn compute_candidate_digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(CANDIDATE_DOMAIN);
        push_digest(&mut bytes, self.source_snapshot.vector_digest);
        push_digest(&mut bytes, self.source_memory_snapshot_digest);
        push_digest(&mut bytes, self.policy.digest());
        push_digest(&mut bytes, self.semantic_payload.digest());
        push_digest(&mut bytes, self.tokenizer_attestation_digest);
        push_digest(&mut bytes, self.tokenizer_key_digest);
        push_digest(&mut bytes, self.checkpoint.checkpoint_digest);
        push_digest(&mut bytes, self.loss_report.loss_report_digest);
        push_len(&mut bytes, self.retained_records.len());
        for record in &self.retained_records {
            push_digest(&mut bytes, record.record_digest());
        }
        push_len(&mut bytes, self.retained_input_digests.len());
        for digest in &self.retained_input_digests {
            push_digest(&mut bytes, *digest);
        }
        push_len(&mut bytes, self.omitted_input_digests.len());
        for digest in &self.omitted_input_digests {
            push_digest(&mut bytes, *digest);
        }
        push_len(&mut bytes, self.deleted_input_digests.len());
        for digest in &self.deleted_input_digests {
            push_digest(&mut bytes, *digest);
        }
        Digest32::of_bytes(&bytes)
    }
}
