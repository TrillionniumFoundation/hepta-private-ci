//! Durable store.

use super::*;

impl DurableCompactionStoreV1 {
    pub async fn open(
        database_url: &str,
        owner_id: impl Into<String>,
    ) -> Result<Self, DurableCompactionError> {
        let owner_id = owner_id.into();
        validate_text_identity("owner id", &owner_id)?;
        let pool = codex_state::SqliteConfig::open_compaction_pool(database_url).await?;
        sqlx::raw_sql(include_str!("../compaction_schema.sql"))
            .execute(&pool)
            .await?;
        let store = Self { owner_id, pool };
        store.verify_integrity().await?;
        Ok(store)
    }

    #[must_use]
    pub fn owner_id(&self) -> &str {
        &self.owner_id
    }

    pub(super) async fn publish_tx(
        &self,
        connection: &mut SqliteConnection,
        bundle: &DurableCompactionBundleV1,
    ) -> Result<DurableCompactionPublicationReceiptV1, DurableCompactionError> {
        if let Some(row) = sqlx::query(
            "SELECT candidate_digest FROM compaction_candidates
             WHERE owner_id = ? AND idempotency_key = ?",
        )
        .bind(&self.owner_id)
        .bind(&bundle.idempotency_key)
        .fetch_optional(&mut *connection)
        .await?
        {
            let existing: String = row.try_get("candidate_digest")?;
            if existing != bundle.candidate_digest.to_string() {
                return Err(conflict(
                    "idempotency key was reused with different semantics",
                ));
            }
            let row = sqlx::query(
                "SELECT publication_digest FROM compaction_checkpoints
                 WHERE owner_id = ? AND checkpoint_digest = ?",
            )
            .bind(&self.owner_id)
            .bind(bundle.checkpoint_digest.to_string())
            .fetch_one(&mut *connection)
            .await?;
            let publication: String = row.try_get("publication_digest")?;
            if publication != bundle.publication_digest.to_string() {
                return Err(corrupt("idempotent checkpoint publication digest drift"));
            }
            return Ok(bundle.receipt(DurableCompactionDisposition::Unchanged));
        }

        for enrollment in [
            &bundle.trust.selector,
            &bundle.trust.generator,
            &bundle.trust.tokenizer,
            &bundle.trust.evaluator,
        ] {
            persist_trust_enrollment(
                connection,
                &self.owner_id,
                enrollment,
                bundle.accepted_at_unix_seconds,
            )
            .await?;
        }

        insert_payload(connection, bundle).await?;
        insert_candidate(connection, bundle).await?;
        insert_evaluation(connection, bundle).await?;
        insert_proof(connection, bundle).await?;
        insert_checkpoint(connection, bundle).await?;
        advance_active_checkpoint(connection, bundle).await?;
        insert_outbox(
            connection,
            bundle,
            "checkpoint-published",
            outbox_payload(bundle),
        )
        .await?;
        Ok(bundle.receipt(DurableCompactionDisposition::Inserted))
    }

    pub async fn select_current(
        &self,
        scope_id: &str,
        purpose_id: &str,
    ) -> Result<Option<DurableCompactionSelectionV1>, DurableCompactionError> {
        validate_text_identity("scope id", scope_id)?;
        validate_text_identity("purpose id", purpose_id)?;
        let active = sqlx::query(
            "SELECT generation, checkpoint_digest FROM active_compaction_checkpoint
             WHERE owner_id = ? AND scope_id = ? AND purpose_id = ?",
        )
        .bind(&self.owner_id)
        .bind(scope_id)
        .bind(purpose_id)
        .fetch_optional(&self.pool)
        .await?;
        let Some(active) = active else {
            return Ok(None);
        };
        let active_generation: i64 = active.try_get("generation")?;
        let active_digest: String = active.try_get("checkpoint_digest")?;
        let row = sqlx::query(
            "SELECT c.generation, c.checkpoint_digest, c.predecessor_checkpoint_digest,
                    c.source_snapshot_digest, c.source_memory_snapshot_digest,
                    c.candidate_digest, c.payload_digest, c.proof_digest,
                    c.publication_digest, c.checkpoint_image, c.checkpoint_image_digest,
                    p.payload_bytes, p.payload_bytes_digest,
                    r.proof_image, r.proof_image_digest
             FROM compaction_checkpoints c
             JOIN compaction_payloads p
               ON p.owner_id = c.owner_id AND p.payload_digest = c.payload_digest
             JOIN compaction_proofs r
               ON r.owner_id = c.owner_id AND r.proof_digest = c.proof_digest
             LEFT JOIN compaction_checkpoint_revocations v
               ON v.owner_id = c.owner_id AND v.checkpoint_digest = c.checkpoint_digest
             WHERE c.owner_id = ? AND c.scope_id = ? AND c.purpose_id = ?
               AND c.generation <= ? AND v.checkpoint_digest IS NULL
             ORDER BY c.generation DESC LIMIT 1",
        )
        .bind(&self.owner_id)
        .bind(scope_id)
        .bind(purpose_id)
        .bind(active_generation)
        .fetch_optional(&self.pool)
        .await?;
        let Some(row) = row else {
            return Ok(None);
        };
        decode_selection(row, &self.owner_id, scope_id, purpose_id, &active_digest)
    }

    pub(super) async fn revoke_checkpoint_tx(
        &self,
        connection: &mut SqliteConnection,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
    ) -> Result<Digest32, DurableCompactionError> {
        ensure_digest(checkpoint_digest, "checkpoint")?;
        ensure_digest(reason_digest, "revocation reason")?;
        let revocation_digest = digest_parts(
            REVOCATION_DOMAIN,
            &[
                self.owner_id.as_bytes(),
                checkpoint_digest.to_string().as_bytes(),
                reason_digest.to_string().as_bytes(),
                &revoked_at_unix_seconds.to_be_bytes(),
            ],
        );
        let inserted = sqlx::query(
            "INSERT OR IGNORE INTO compaction_checkpoint_revocations
             (owner_id, checkpoint_digest, revocation_digest, reason_digest, revoked_at_unix_seconds)
             VALUES (?, ?, ?, ?, ?)",
        )
        .bind(&self.owner_id)
        .bind(checkpoint_digest.to_string())
        .bind(revocation_digest.to_string())
        .bind(reason_digest.to_string())
        .bind(to_i64(revoked_at_unix_seconds, "revocation time")?)
        .execute(&mut *connection)
        .await?;
        if inserted.rows_affected() == 0 {
            let existing: String = sqlx::query_scalar(
                "SELECT revocation_digest FROM compaction_checkpoint_revocations
                 WHERE owner_id = ? AND checkpoint_digest = ?",
            )
            .bind(&self.owner_id)
            .bind(checkpoint_digest.to_string())
            .fetch_one(&mut *connection)
            .await?;
            if existing != revocation_digest.to_string() {
                return Err(conflict("checkpoint was revoked with different semantics"));
            }
        }
        let publication: String = sqlx::query_scalar(
            "SELECT publication_digest FROM compaction_checkpoints
             WHERE owner_id = ? AND checkpoint_digest = ?",
        )
        .bind(&self.owner_id)
        .bind(checkpoint_digest.to_string())
        .fetch_one(&mut *connection)
        .await?;
        let payload =
            format!("{checkpoint_digest}:{reason_digest}:{revoked_at_unix_seconds}").into_bytes();
        insert_outbox_raw(
            connection,
            &self.owner_id,
            &publication,
            "checkpoint-revoked",
            payload,
            revoked_at_unix_seconds,
        )
        .await?;
        Ok::<_, DurableCompactionError>(revocation_digest)
    }

    #[cfg(test)]
    pub async fn claim_next_outbox(
        &self,
        now_unix_seconds: u64,
        claim_token: &str,
    ) -> Result<Option<DurableCompactionOutboxEventV1>, DurableCompactionError> {
        validate_text_identity("outbox claim token", claim_token)?;
        let mut connection = self.pool.acquire().await?;
        sqlx::query("BEGIN IMMEDIATE")
            .execute(&mut *connection)
            .await?;
        let result = self
            .claim_next_outbox_tx(&mut connection, now_unix_seconds, claim_token)
            .await;
        match result {
            Ok(value) => {
                sqlx::query("COMMIT").execute(&mut *connection).await?;
                Ok(value)
            }
            Err(error) => {
                let _ = sqlx::query("ROLLBACK").execute(&mut *connection).await;
                Err(error)
            }
        }
    }

    pub(super) async fn claim_next_outbox_tx(
        &self,
        connection: &mut SqliteConnection,
        now_unix_seconds: u64,
        claim_token: &str,
    ) -> Result<Option<DurableCompactionOutboxEventV1>, DurableCompactionError> {
        validate_text_identity("outbox claim token", claim_token)?;
        let row = sqlx::query(
            "SELECT event_id, publication_digest, event_kind, payload, attempt_count
             FROM compaction_outbox
             WHERE owner_id = ? AND state = 'pending' AND next_attempt_at_unix_seconds <= ?
             ORDER BY created_at_unix_seconds, event_id LIMIT 1",
        )
        .bind(&self.owner_id)
        .bind(to_i64(now_unix_seconds, "outbox time")?)
        .fetch_optional(&mut *connection)
        .await?;
        let Some(row) = row else {
            return Ok(None);
        };
        let event_id_text: String = row.try_get("event_id")?;
        let updated = sqlx::query(
            "UPDATE compaction_outbox SET state = 'claimed', claim_token = ?,
                    attempt_count = attempt_count + 1
             WHERE owner_id = ? AND event_id = ? AND state = 'pending'",
        )
        .bind(claim_token)
        .bind(&self.owner_id)
        .bind(&event_id_text)
        .execute(&mut *connection)
        .await?;
        if updated.rows_affected() != 1 {
            return Err(conflict("outbox claim lost its CAS"));
        }
        let attempt_count: i64 = row.try_get("attempt_count")?;
        Ok(Some(DurableCompactionOutboxEventV1 {
            event_id: parse_digest(&event_id_text, "outbox event")?,
            publication_digest: parse_digest(
                &row.try_get::<String, _>("publication_digest")?,
                "outbox publication",
            )?,
            event_kind: row.try_get("event_kind")?,
            payload: row.try_get("payload")?,
            attempt_count: u32::try_from(attempt_count + 1)
                .map_err(|_| corrupt("outbox attempt count overflow"))?,
            claim_token: claim_token.to_string(),
        }))
    }

    #[cfg(test)]
    pub async fn complete_outbox(
        &self,
        event: &DurableCompactionOutboxEventV1,
        delivered_at_unix_seconds: u64,
    ) -> Result<(), DurableCompactionError> {
        let mut connection = self.pool.acquire().await?;
        self.complete_outbox_tx(&mut connection, event, delivered_at_unix_seconds)
            .await
    }

    pub(super) async fn complete_outbox_tx(
        &self,
        connection: &mut SqliteConnection,
        event: &DurableCompactionOutboxEventV1,
        delivered_at_unix_seconds: u64,
    ) -> Result<(), DurableCompactionError> {
        let updated = sqlx::query(
            "UPDATE compaction_outbox SET state = 'delivered', delivered_at_unix_seconds = ?,
                    claim_token = NULL
             WHERE owner_id = ? AND event_id = ? AND state = 'claimed' AND claim_token = ?
               AND attempt_count = ?",
        )
        .bind(to_i64(delivered_at_unix_seconds, "delivery time")?)
        .bind(&self.owner_id)
        .bind(event.event_id.to_string())
        .bind(&event.claim_token)
        .bind(i64::from(event.attempt_count))
        .execute(&mut *connection)
        .await?;
        if updated.rows_affected() != 1 {
            return Err(conflict("outbox completion lost its claim fence"));
        }
        Ok(())
    }

    #[cfg(test)]
    pub async fn reconcile_claims(
        &self,
        retry_at_unix_seconds: u64,
    ) -> Result<u64, DurableCompactionError> {
        let mut connection = self.pool.acquire().await?;
        self.reconcile_claims_tx(&mut connection, retry_at_unix_seconds)
            .await
    }

    pub(super) async fn reconcile_claims_tx(
        &self,
        connection: &mut SqliteConnection,
        retry_at_unix_seconds: u64,
    ) -> Result<u64, DurableCompactionError> {
        let result = sqlx::query(
            "UPDATE compaction_outbox SET state = 'pending', claim_token = NULL,
                    next_attempt_at_unix_seconds = ?
             WHERE owner_id = ? AND state = 'claimed'",
        )
        .bind(to_i64(retry_at_unix_seconds, "retry time")?)
        .bind(&self.owner_id)
        .execute(&mut *connection)
        .await?;
        Ok(result.rows_affected())
    }

    #[cfg(test)]
    pub async fn revoke_trust(
        &self,
        role: CompactionTrustRoleV1,
        key_id: &StableId,
        trust_epoch: u64,
        revoked_at_unix_seconds: u64,
    ) -> Result<(), DurableCompactionError> {
        let mut connection = self.pool.acquire().await?;
        self.revoke_trust_tx(
            &mut connection,
            role,
            key_id,
            trust_epoch,
            revoked_at_unix_seconds,
        )
        .await
    }

    #[cfg(test)]
    pub(super) async fn revoke_trust_tx(
        &self,
        connection: &mut SqliteConnection,
        role: CompactionTrustRoleV1,
        key_id: &StableId,
        trust_epoch: u64,
        revoked_at_unix_seconds: u64,
    ) -> Result<(), DurableCompactionError> {
        let updated = sqlx::query(
            "UPDATE compaction_trust_registry SET revoked_at_unix_seconds = ?
             WHERE owner_id = ? AND role = ? AND key_id = ? AND trust_epoch = ?
               AND revoked_at_unix_seconds IS NULL",
        )
        .bind(to_i64(revoked_at_unix_seconds, "trust revocation time")?)
        .bind(&self.owner_id)
        .bind(trust_role_name(role))
        .bind(key_id.as_str())
        .bind(to_i64(trust_epoch, "trust epoch")?)
        .execute(&mut *connection)
        .await?;
        if updated.rows_affected() != 1 {
            return Err(conflict("trust enrollment was absent or already revoked"));
        }
        Ok(())
    }

    pub async fn verify_integrity(&self) -> Result<(), DurableCompactionError> {
        let integrity: String = sqlx::query_scalar("PRAGMA integrity_check")
            .fetch_one(&self.pool)
            .await?;
        if integrity != "ok" {
            return Err(corrupt(format!(
                "SQLite integrity_check returned {integrity}"
            )));
        }
        let foreign: Vec<sqlx::sqlite::SqliteRow> = sqlx::query("PRAGMA foreign_key_check")
            .fetch_all(&self.pool)
            .await?;
        if !foreign.is_empty() {
            return Err(corrupt("SQLite foreign_key_check reported violations"));
        }
        for object in [
            "compaction_candidates",
            "compaction_payloads",
            "compaction_evaluations",
            "compaction_proofs",
            "compaction_checkpoints",
            "active_compaction_checkpoint",
            "compaction_outbox",
            "compaction_trust_registry",
        ] {
            let found: i64 = sqlx::query_scalar(
                "SELECT COUNT(*) FROM sqlite_schema WHERE type = 'table' AND name = ?",
            )
            .bind(object)
            .fetch_one(&self.pool)
            .await?;
            if found != 1 {
                return Err(corrupt(format!(
                    "required schema object {object} is missing"
                )));
            }
        }
        verify_payload_rows(&self.pool, &self.owner_id).await?;
        verify_active_rows(&self.pool, &self.owner_id).await?;
        Ok(())
    }
}
