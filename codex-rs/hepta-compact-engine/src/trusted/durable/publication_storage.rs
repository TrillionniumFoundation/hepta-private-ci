//! Durable publication storage.

use super::*;

pub(super) async fn persist_trust_enrollment(
    connection: &mut SqliteConnection,
    owner_id: &str,
    enrollment: &TrustEnrollmentV1,
    accepted_at: u64,
) -> Result<(), DurableCompactionError> {
    enrollment
        .validate_historical_at(accepted_at)
        .map_err(|error| invalid(format!("trust enrollment rejected: {error}")))?;
    let enrollment_digest = enrollment.identity_digest();
    let result = sqlx::query(
        "INSERT OR IGNORE INTO compaction_trust_registry
         (owner_id, role, key_id, trust_epoch, valid_from_unix_seconds,
          valid_until_unix_seconds, predecessor_key_digest, implementation_digest,
          attestation_digest, key_digest, verifying_key, enrollment_digest,
          enrolled_at_unix_seconds, revoked_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(owner_id)
    .bind(trust_role_name(enrollment.role))
    .bind(enrollment.key_id.as_str())
    .bind(to_i64(enrollment.trust_epoch, "trust epoch")?)
    .bind(to_i64(
        enrollment.valid_from_unix_seconds,
        "trust valid from",
    )?)
    .bind(to_i64(
        enrollment.valid_until_unix_seconds,
        "trust valid until",
    )?)
    .bind(
        enrollment
            .predecessor_key_digest
            .map(|value| value.to_string()),
    )
    .bind(enrollment.implementation_digest.to_string())
    .bind(enrollment.attestation_digest.to_string())
    .bind(enrollment.key_digest().to_string())
    .bind(enrollment.verifying_key.to_vec())
    .bind(enrollment_digest.to_string())
    .bind(to_i64(accepted_at, "trust enrollment time")?)
    .bind(
        enrollment
            .revoked_at_unix_seconds
            .map(|value| to_i64(value, "trust revoked at"))
            .transpose()?,
    )
    .execute(&mut *connection)
    .await?;
    if result.rows_affected() == 0 {
        let existing: String = sqlx::query_scalar(
            "SELECT enrollment_digest FROM compaction_trust_registry
             WHERE owner_id = ? AND role = ? AND key_id = ? AND trust_epoch = ?",
        )
        .bind(owner_id)
        .bind(trust_role_name(enrollment.role))
        .bind(enrollment.key_id.as_str())
        .bind(to_i64(enrollment.trust_epoch, "trust epoch")?)
        .fetch_one(&mut *connection)
        .await?;
        if existing != enrollment_digest.to_string() {
            return Err(conflict("trust enrollment identity was reused with drift"));
        }
    }
    Ok(())
}

pub(super) async fn insert_payload(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
) -> Result<(), DurableCompactionError> {
    let bytes_digest = Digest32::of_bytes(&bundle.payload);
    let result = sqlx::query(
        "INSERT OR IGNORE INTO compaction_payloads
         (owner_id, payload_digest, payload_bytes, payload_bytes_digest,
          encoded_bytes, token_count, generator_key_id, generator_trust_epoch,
          tokenizer_key_id, tokenizer_trust_epoch, created_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(&bundle.owner_id)
    .bind(bundle.payload_digest.to_string())
    .bind(&bundle.payload)
    .bind(bytes_digest.to_string())
    .bind(to_i64(bundle.payload.len() as u64, "payload bytes")?)
    .bind(to_i64(bundle.payload_tokens, "payload tokens")?)
    .bind(bundle.trust.generator.key_id.as_str())
    .bind(to_i64(
        bundle.trust.generator.trust_epoch,
        "generator epoch",
    )?)
    .bind(bundle.trust.tokenizer.key_id.as_str())
    .bind(to_i64(
        bundle.trust.tokenizer.trust_epoch,
        "tokenizer epoch",
    )?)
    .bind(to_i64(
        bundle.accepted_at_unix_seconds,
        "payload created at",
    )?)
    .execute(&mut *connection)
    .await?;
    if result.rows_affected() == 0 {
        let row = sqlx::query(
            "SELECT payload_bytes_digest, encoded_bytes, token_count
             FROM compaction_payloads WHERE owner_id = ? AND payload_digest = ?",
        )
        .bind(&bundle.owner_id)
        .bind(bundle.payload_digest.to_string())
        .fetch_one(&mut *connection)
        .await?;
        let existing: String = row.try_get("payload_bytes_digest")?;
        let encoded: i64 = row.try_get("encoded_bytes")?;
        let tokens: i64 = row.try_get("token_count")?;
        if existing != bytes_digest.to_string()
            || encoded != to_i64(bundle.payload.len() as u64, "payload bytes")?
            || tokens != to_i64(bundle.payload_tokens, "payload tokens")?
        {
            return Err(conflict(
                "payload digest was reused with different bytes or costs",
            ));
        }
    }
    Ok(())
}

pub(super) async fn insert_candidate(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
) -> Result<(), DurableCompactionError> {
    sqlx::query(
        "INSERT INTO compaction_candidates
         (owner_id, idempotency_key, scope_id, purpose_id, generation,
          predecessor_checkpoint_digest, source_snapshot_digest,
          source_memory_snapshot_digest, source_retention_fence_digest,
          retain_source_until_unix_seconds, policy_digest, candidate_digest,
          candidate_image, candidate_image_digest, payload_digest,
          selector_key_id, selector_trust_epoch, generator_key_id,
          generator_trust_epoch, tokenizer_key_id, tokenizer_trust_epoch,
          accepted_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(&bundle.owner_id)
    .bind(&bundle.idempotency_key)
    .bind(&bundle.scope_id)
    .bind(&bundle.purpose_id)
    .bind(to_i64(bundle.generation, "generation")?)
    .bind(
        bundle
            .predecessor_checkpoint_digest
            .map(|value| value.to_string()),
    )
    .bind(bundle.source_snapshot_digest.to_string())
    .bind(bundle.source_memory_snapshot_digest.to_string())
    .bind(bundle.source_retention_fence_digest.to_string())
    .bind(to_i64(
        bundle.retain_source_until_unix_seconds,
        "retention deadline",
    )?)
    .bind(bundle.policy_digest.to_string())
    .bind(bundle.candidate_digest.to_string())
    .bind(&bundle.images.candidate_image)
    .bind(Digest32::of_bytes(&bundle.images.candidate_image).to_string())
    .bind(bundle.payload_digest.to_string())
    .bind(bundle.trust.selector.key_id.as_str())
    .bind(to_i64(bundle.trust.selector.trust_epoch, "selector epoch")?)
    .bind(bundle.trust.generator.key_id.as_str())
    .bind(to_i64(
        bundle.trust.generator.trust_epoch,
        "generator epoch",
    )?)
    .bind(bundle.trust.tokenizer.key_id.as_str())
    .bind(to_i64(
        bundle.trust.tokenizer.trust_epoch,
        "tokenizer epoch",
    )?)
    .bind(to_i64(
        bundle.accepted_at_unix_seconds,
        "candidate accepted at",
    )?)
    .execute(&mut *connection)
    .await?;
    Ok(())
}

pub(super) async fn insert_evaluation(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
) -> Result<(), DurableCompactionError> {
    sqlx::query(
        "INSERT INTO compaction_evaluations
         (owner_id, evaluation_digest, candidate_digest, evaluator_key_id,
          evaluator_trust_epoch, evaluation_image, evaluation_image_digest,
          accepted_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(&bundle.owner_id)
    .bind(bundle.evaluation_digest.to_string())
    .bind(bundle.candidate_digest.to_string())
    .bind(bundle.trust.evaluator.key_id.as_str())
    .bind(to_i64(
        bundle.trust.evaluator.trust_epoch,
        "evaluator epoch",
    )?)
    .bind(&bundle.images.evaluation_image)
    .bind(Digest32::of_bytes(&bundle.images.evaluation_image).to_string())
    .bind(to_i64(
        bundle.accepted_at_unix_seconds,
        "evaluation accepted at",
    )?)
    .execute(&mut *connection)
    .await?;
    Ok(())
}

pub(super) async fn insert_proof(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
) -> Result<(), DurableCompactionError> {
    let mut witness = Vec::with_capacity(96);
    witness.extend_from_slice(&bundle.trusted_proof.witness.evaluator_verifying_key);
    witness.extend_from_slice(&bundle.trusted_proof.witness.qualification_signature);
    sqlx::query(
        "INSERT INTO compaction_proofs
         (owner_id, proof_digest, candidate_digest, checkpoint_digest,
          evaluation_digest, proof_image, proof_image_digest, proof_witness,
          accepted_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(&bundle.owner_id)
    .bind(bundle.proof_digest.to_string())
    .bind(bundle.candidate_digest.to_string())
    .bind(bundle.checkpoint_digest.to_string())
    .bind(bundle.evaluation_digest.to_string())
    .bind(&bundle.images.proof_image)
    .bind(Digest32::of_bytes(&bundle.images.proof_image).to_string())
    .bind(witness)
    .bind(to_i64(
        bundle.accepted_at_unix_seconds,
        "proof accepted at",
    )?)
    .execute(&mut *connection)
    .await?;
    Ok(())
}

pub(super) async fn insert_checkpoint(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
) -> Result<(), DurableCompactionError> {
    sqlx::query(
        "INSERT INTO compaction_checkpoints
         (owner_id, scope_id, purpose_id, generation, checkpoint_digest,
          predecessor_checkpoint_digest, source_snapshot_digest,
          source_memory_snapshot_digest, candidate_digest, payload_digest,
          proof_digest, checkpoint_image, checkpoint_image_digest,
          publication_digest, published_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(&bundle.owner_id)
    .bind(&bundle.scope_id)
    .bind(&bundle.purpose_id)
    .bind(to_i64(bundle.generation, "generation")?)
    .bind(bundle.checkpoint_digest.to_string())
    .bind(
        bundle
            .predecessor_checkpoint_digest
            .map(|value| value.to_string()),
    )
    .bind(bundle.source_snapshot_digest.to_string())
    .bind(bundle.source_memory_snapshot_digest.to_string())
    .bind(bundle.candidate_digest.to_string())
    .bind(bundle.payload_digest.to_string())
    .bind(bundle.proof_digest.to_string())
    .bind(&bundle.images.checkpoint_image)
    .bind(Digest32::of_bytes(&bundle.images.checkpoint_image).to_string())
    .bind(bundle.publication_digest.to_string())
    .bind(to_i64(bundle.accepted_at_unix_seconds, "published at")?)
    .execute(&mut *connection)
    .await?;
    Ok(())
}

pub(super) async fn advance_active_checkpoint(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
) -> Result<(), DurableCompactionError> {
    let active = sqlx::query(
        "SELECT generation, checkpoint_digest FROM active_compaction_checkpoint
         WHERE owner_id = ? AND scope_id = ? AND purpose_id = ?",
    )
    .bind(&bundle.owner_id)
    .bind(&bundle.scope_id)
    .bind(&bundle.purpose_id)
    .fetch_optional(&mut *connection)
    .await?;
    match active {
        None => {
            if bundle.generation != 1 || bundle.predecessor_checkpoint_digest.is_some() {
                return Err(conflict(
                    "first durable checkpoint must be generation one with no predecessor",
                ));
            }
            sqlx::query(
                "INSERT INTO active_compaction_checkpoint
                 (owner_id, scope_id, purpose_id, generation, checkpoint_digest,
                  predecessor_checkpoint_digest, publication_digest, updated_at_unix_seconds)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            )
            .bind(&bundle.owner_id)
            .bind(&bundle.scope_id)
            .bind(&bundle.purpose_id)
            .bind(to_i64(bundle.generation, "generation")?)
            .bind(bundle.checkpoint_digest.to_string())
            .bind(Option::<String>::None)
            .bind(bundle.publication_digest.to_string())
            .bind(to_i64(
                bundle.accepted_at_unix_seconds,
                "active updated at",
            )?)
            .execute(&mut *connection)
            .await?;
        }
        Some(row) => {
            let previous_generation: i64 = row.try_get("generation")?;
            let previous_digest: String = row.try_get("checkpoint_digest")?;
            if to_i64(bundle.generation, "generation")? != previous_generation + 1
                || bundle
                    .predecessor_checkpoint_digest
                    .map(|value| value.to_string())
                    != Some(previous_digest.clone())
            {
                return Err(conflict("checkpoint predecessor/generation CAS failed"));
            }
            let updated = sqlx::query(
                "UPDATE active_compaction_checkpoint
                 SET generation = ?, checkpoint_digest = ?, predecessor_checkpoint_digest = ?,
                     publication_digest = ?, updated_at_unix_seconds = ?
                 WHERE owner_id = ? AND scope_id = ? AND purpose_id = ?
                   AND generation = ? AND checkpoint_digest = ?",
            )
            .bind(to_i64(bundle.generation, "generation")?)
            .bind(bundle.checkpoint_digest.to_string())
            .bind(previous_digest.clone())
            .bind(bundle.publication_digest.to_string())
            .bind(to_i64(
                bundle.accepted_at_unix_seconds,
                "active updated at",
            )?)
            .bind(&bundle.owner_id)
            .bind(&bundle.scope_id)
            .bind(&bundle.purpose_id)
            .bind(previous_generation)
            .bind(previous_digest)
            .execute(&mut *connection)
            .await?;
            if updated.rows_affected() != 1 {
                return Err(conflict(
                    "active checkpoint CAS lost a concurrent writer race",
                ));
            }
        }
    }
    Ok(())
}
