//! Durable validation.

use super::*;

impl CompactionArtifactImagesV1 {
    pub fn validate(&self) -> Result<(), DurableCompactionError> {
        for (name, bytes) in [
            ("candidate", self.candidate_image.as_slice()),
            ("evaluation", self.evaluation_image.as_slice()),
            ("proof", self.proof_image.as_slice()),
            ("checkpoint", self.checkpoint_image.as_slice()),
        ] {
            if bytes.is_empty() || bytes.len() > MAX_DURABLE_COMPACTION_ARTIFACT_BYTES {
                return Err(invalid(format!(
                    "{name} image must contain 1..={MAX_DURABLE_COMPACTION_ARTIFACT_BYTES} bytes"
                )));
            }
        }
        Ok(())
    }
}

impl DurableCompactionTrustSetV1 {
    pub fn validate_historical_at(&self, accepted_at: u64) -> Result<(), DurableCompactionError> {
        for (expected, enrollment) in [
            (CompactionTrustRoleV1::RetentionSelector, &self.selector),
            (CompactionTrustRoleV1::SemanticGenerator, &self.generator),
            (CompactionTrustRoleV1::Tokenizer, &self.tokenizer),
            (CompactionTrustRoleV1::Evaluator, &self.evaluator),
        ] {
            if enrollment.role != expected {
                return Err(invalid("trust set contains a role mismatch"));
            }
            enrollment
                .validate_historical_at(accepted_at)
                .map_err(|error| invalid(format!("trust enrollment rejected: {error}")))?;
        }
        Ok(())
    }
}

impl DurableCompactionBundleV1 {
    #[allow(clippy::too_many_arguments)]
    pub fn from_verified(
        owner_id: impl Into<String>,
        idempotency_key: impl Into<String>,
        candidate: &QualifiedCompactionCandidateV3,
        trusted_proof: TrustedCompactionProofV1,
        evaluator_subject_id: &StableId,
        selection_receipt_digest: Digest32,
        generation_receipt_digest: Digest32,
        trust: DurableCompactionTrustSetV1,
        images: CompactionArtifactImagesV1,
        retain_source_until_unix_seconds: u64,
    ) -> Result<Self, DurableCompactionError> {
        candidate
            .validate()
            .map_err(|error| invalid(format!("candidate rejected: {error}")))?;
        trusted_proof
            .proof
            .validate()
            .map_err(|error| invalid(format!("proof rejected: {error}")))?;
        trusted_proof
            .witness
            .verify_proof(&trusted_proof.proof)
            .map_err(|error| invalid(format!("proof witness rejected: {error}")))?;
        images.validate()?;

        let owner_id = owner_id.into();
        let idempotency_key = idempotency_key.into();
        validate_text_identity("owner id", &owner_id)?;
        validate_text_identity("idempotency key", &idempotency_key)?;
        ensure_digest(selection_receipt_digest, "selection receipt")?;
        ensure_digest(generation_receipt_digest, "generation receipt")?;
        if retain_source_until_unix_seconds < trusted_proof.accepted_at_unix_seconds {
            return Err(invalid(
                "source retention deadline precedes publication acceptance",
            ));
        }
        trust.validate_historical_at(trusted_proof.accepted_at_unix_seconds)?;
        if trusted_proof.evaluator_key_id != trust.evaluator.key_id
            || trusted_proof.evaluator_trust_epoch != trust.evaluator.trust_epoch
            || &trusted_proof.proof.evaluator_id != evaluator_subject_id
            || trusted_proof.proof.tokenizer_key_digest != trust.tokenizer.key_digest()
        {
            return Err(invalid("proof trust binding does not match the trust set"));
        }

        let checkpoint = candidate.checkpoint();
        if trusted_proof.proof.candidate_digest != candidate.candidate_digest()
            || trusted_proof.proof.checkpoint_digest != checkpoint.checkpoint_digest
        {
            return Err(invalid("proof does not bind the candidate checkpoint"));
        }
        let payload = candidate.semantic_payload().payload.clone();
        if payload.is_empty()
            || payload.len() > MAX_DURABLE_COMPACTION_ARTIFACT_BYTES
            || Digest32::of_bytes(&payload) != checkpoint.payload_digest
        {
            return Err(invalid(
                "semantic payload bytes fail digest or size validation",
            ));
        }

        let scope_id = checkpoint.source_snapshot.vector.scope_id.to_string();
        let purpose_id = checkpoint.source_snapshot.vector.purpose_id.to_string();
        let generation = checkpoint.generation.get();
        let source_snapshot_digest = checkpoint.source_snapshot.vector_digest;
        let source_memory_snapshot_digest = checkpoint.source_memory_snapshot_digest;
        let policy_digest = candidate.policy().digest();
        let candidate_digest = candidate.candidate_digest();
        let payload_digest = checkpoint.payload_digest;
        let evaluation_digest = trusted_proof.evaluation_receipt_digest;
        let proof_digest = trusted_proof.proof.proof_digest;
        let checkpoint_digest = checkpoint.checkpoint_digest;
        let predecessor_checkpoint_digest = checkpoint.predecessor_digest;
        let accepted_at_unix_seconds = trusted_proof.accepted_at_unix_seconds;
        let source_retention_fence_digest = source_retention_fence_digest(
            &owner_id,
            &scope_id,
            &purpose_id,
            source_snapshot_digest,
            source_memory_snapshot_digest,
            generation,
            retain_source_until_unix_seconds,
        );
        let publication_digest = publication_digest(
            &owner_id,
            &idempotency_key,
            &scope_id,
            &purpose_id,
            generation,
            predecessor_checkpoint_digest,
            source_snapshot_digest,
            source_memory_snapshot_digest,
            source_retention_fence_digest,
            policy_digest,
            candidate_digest,
            payload_digest,
            evaluation_digest,
            proof_digest,
            checkpoint_digest,
            selection_receipt_digest,
            generation_receipt_digest,
            &trust,
            &images,
            accepted_at_unix_seconds,
        );

        Ok(Self {
            owner_id,
            idempotency_key,
            scope_id,
            purpose_id,
            generation,
            predecessor_checkpoint_digest,
            source_snapshot_digest,
            source_memory_snapshot_digest,
            source_retention_fence_digest,
            retain_source_until_unix_seconds,
            policy_digest,
            candidate_digest,
            payload_digest,
            payload_tokens: candidate.semantic_payload().token_count,
            payload,
            evaluation_digest,
            proof_digest,
            checkpoint_digest,
            selection_receipt_digest,
            generation_receipt_digest,
            trusted_proof,
            trust,
            images,
            publication_digest,
            accepted_at_unix_seconds,
        })
    }
}

impl DurableCompactionBundleV1 {
    pub(super) fn receipt(
        &self,
        disposition: DurableCompactionDisposition,
    ) -> DurableCompactionPublicationReceiptV1 {
        DurableCompactionPublicationReceiptV1 {
            schema_version: DURABLE_COMPACTION_SCHEMA_VERSION,
            caller: MEMORY_CHECKPOINT_COORDINATOR_CALLER.to_string(),
            owner_id: self.owner_id.clone(),
            idempotency_key: self.idempotency_key.clone(),
            scope_id: self.scope_id.clone(),
            purpose_id: self.purpose_id.clone(),
            generation: self.generation,
            checkpoint_digest: self.checkpoint_digest,
            publication_digest: self.publication_digest,
            outbox_event_id: outbox_event_id(self.publication_digest, "checkpoint-published"),
            disposition,
        }
    }
}
