//! Fenced coordinator operations.

use super::*;

impl MemoryCheckpointCoordinatorV2 {
    #[allow(clippy::too_many_arguments)]
    pub async fn open_with_manifest_chain(
        database_url: &str,
        owner_id: &str,
        pinned_root_key: [u8; 32],
        manifest_chain: &[Vec<u8>],
        lease_token: &str,
        lease_epoch: u64,
        lease_expires_at_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<Self, CompactionCoordinatorErrorV2> {
        validate_lease(
            lease_token,
            lease_epoch,
            lease_expires_at_unix_seconds,
            now_unix_seconds,
        )?;
        let root_key_digest = Digest32::of_bytes(&pinned_root_key);
        let lease_token_digest = Digest32::of_bytes(lease_token.as_bytes());
        let metadata = open_pool(database_url).await?;
        sqlx::raw_sql(FENCE_SCHEMA)
            .execute(&metadata)
            .await
            .map_err(sql_error)?;
        let write_fence = OwnerWriteFenceV2 {
            root_key_digest,
            lease_token_digest,
            lease_epoch,
            minimum_expiry_unix_seconds: lease_expires_at_unix_seconds,
        };
        let mut transaction = metadata
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sql_error)?;
        acquire_fence_tx(
            &mut transaction,
            owner_id,
            root_key_digest,
            lease_token_digest,
            lease_epoch,
            lease_expires_at_unix_seconds,
            now_unix_seconds,
        )
        .await?;
        let active_manifest = persist_manifest_chain_tx(
            &mut transaction,
            owner_id,
            pinned_root_key,
            manifest_chain,
            now_unix_seconds,
        )
        .await?;
        write_fence
            .verify_tx(
                &mut transaction,
                owner_id,
                active_manifest,
                now_unix_seconds,
            )
            .await?;
        transaction.commit().await.map_err(sql_error)?;
        let inner = CoreCoordinator::open_with_manifest_chain(
            database_url,
            owner_id,
            pinned_root_key,
            manifest_chain,
            now_unix_seconds,
            write_fence,
        )
        .await?;
        let value = Self {
            inner,
            metadata,
            pinned_root_key,
            root_key_digest,
            lease_token_digest,
            lease_epoch,
            minimum_lease_expiry_unix_seconds: lease_expires_at_unix_seconds,
        };
        value.verify_fence(now_unix_seconds).await?;
        Ok(value)
    }

    #[must_use]
    pub fn owner_id(&self) -> &str {
        self.inner.owner_id()
    }

    #[must_use]
    pub fn active_registry_digest(&self) -> Digest32 {
        self.inner.active_registry_digest()
    }

    pub async fn renew_lease(
        &self,
        lease_expires_at_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        if lease_expires_at_unix_seconds <= now_unix_seconds {
            return Err(CompactionCoordinatorErrorV2::Invalid(
                "renewed owner lease must expire in the future",
            ));
        }
        let mut transaction = self.begin_write(now_unix_seconds).await?;
        let changed = sqlx::query(
            "UPDATE compaction_owner_fence_v2
             SET lease_expires_at_unix_seconds = ?, updated_at_unix_seconds = ?
             WHERE owner_id = ? AND root_key_digest = ?
               AND lease_token_digest = ? AND lease_epoch = ?
               AND lease_expires_at_unix_seconds > ?
               AND lease_expires_at_unix_seconds <= ?",
        )
        .bind(to_i64(lease_expires_at_unix_seconds, "lease expiry")?)
        .bind(to_i64(now_unix_seconds, "lease update time")?)
        .bind(self.owner_id())
        .bind(self.root_key_digest.to_string())
        .bind(self.lease_token_digest.to_string())
        .bind(to_i64(self.lease_epoch, "lease epoch")?)
        .bind(to_i64(now_unix_seconds, "lease verification time")?)
        .bind(to_i64(lease_expires_at_unix_seconds, "lease expiry")?)
        .execute(&mut *transaction)
        .await
        .map_err(sql_error)?
        .rows_affected();
        if changed != 1 {
            return Err(fenced("owner lease renewal lost its durable fence"));
        }
        transaction.commit().await.map_err(sql_error)?;
        Ok(())
    }

    pub async fn install_successor_manifest(
        &mut self,
        manifest_bytes: &[u8],
        now_unix_seconds: u64,
    ) -> Result<Digest32, CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        let mut candidate = self.inner.clone();
        let digest = candidate.install_successor_manifest(manifest_bytes, now_unix_seconds)?;
        let registry =
            VerifiedCompactionTrustRegistryV1::verify(self.pinned_root_key, manifest_bytes)?;
        let mut transaction = self.begin_write(now_unix_seconds).await?;
        persist_one_manifest_tx(
            &mut transaction,
            self.owner_id(),
            &registry,
            manifest_bytes,
            now_unix_seconds,
        )
        .await?;
        transaction.commit().await.map_err(sql_error)?;
        self.inner = candidate;
        Ok(digest)
    }

    pub async fn publish_verified_checkpoint(
        &self,
        idempotency_key: &str,
        publication: &VerifiedCompactionPublicationV1,
        retain_source_until_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<CompactionPublicationReceiptV2, CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        let mut reservation = self.begin_write(now_unix_seconds).await?;
        reserve_publication_tx(
            &mut reservation,
            self.owner_id(),
            self.root_key_digest,
            self.active_registry_digest(),
            self.lease_token_digest,
            self.lease_epoch,
            idempotency_key,
            publication,
            retain_source_until_unix_seconds,
            now_unix_seconds,
        )
        .await?;
        reservation.commit().await.map_err(sql_error)?;
        let receipt = self
            .inner
            .publish_verified_checkpoint(
                idempotency_key,
                publication,
                retain_source_until_unix_seconds,
                now_unix_seconds,
            )
            .await?;
        let mut finalization = self.begin_write(now_unix_seconds).await?;
        finalize_publication_tx(
            &mut finalization,
            self.owner_id(),
            idempotency_key,
            receipt.publication_digest,
            now_unix_seconds,
        )
        .await?;
        finalization.commit().await.map_err(sql_error)?;
        Ok(receipt)
    }

    pub async fn recover_current_checkpoint(
        &self,
        scope_id: &str,
        purpose_id: &str,
        now_unix_seconds: u64,
    ) -> Result<Option<VerifiedCompactionSelectionV2>, CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        let Some(selection) = self
            .inner
            .recover_current_checkpoint(scope_id, purpose_id, now_unix_seconds)
            .await?
        else {
            return Ok(None);
        };
        let mut transaction = self.begin_write(now_unix_seconds).await?;
        reconcile_admission_tx(
            &mut transaction,
            self.owner_id(),
            selection.checkpoint_digest(),
            selection.publication_digest(),
            now_unix_seconds,
        )
        .await?;
        transaction.commit().await.map_err(sql_error)?;
        Ok(Some(selection))
    }

    pub async fn revoke_checkpoint(
        &self,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
    ) -> Result<Digest32, CompactionCoordinatorErrorV2> {
        self.verify_fence(revoked_at_unix_seconds).await?;
        self.inner
            .revoke_checkpoint(checkpoint_digest, reason_digest, revoked_at_unix_seconds)
            .await
    }

    /// Release the parent-source reservation only after the checkpoint is
    /// revoked, its outbox is settled, its retention deadline has elapsed and
    /// no live child checkpoint still depends on it.
    pub async fn release_source_retention(
        &self,
        checkpoint_digest: Digest32,
        now_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        let mut transaction = self.begin_write(now_unix_seconds).await?;
        release_source_retention_tx(
            &mut transaction,
            self.owner_id(),
            checkpoint_digest,
            now_unix_seconds,
        )
        .await?;
        transaction.commit().await.map_err(sql_error)?;
        Ok(())
    }

    pub async fn claim_next_outbox(
        &self,
        now_unix_seconds: u64,
        claim_token: &str,
    ) -> Result<Option<DurableCompactionOutboxEventV1>, CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        self.inner
            .claim_next_outbox(now_unix_seconds, claim_token)
            .await
    }

    pub async fn complete_outbox(
        &self,
        event: &DurableCompactionOutboxEventV1,
        delivered_at_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        self.verify_fence(delivered_at_unix_seconds).await?;
        self.inner
            .complete_outbox(event, delivered_at_unix_seconds)
            .await
    }

    pub async fn reconcile_claims(
        &self,
        retry_at_unix_seconds: u64,
    ) -> Result<u64, CompactionCoordinatorErrorV2> {
        self.verify_fence(retry_at_unix_seconds).await?;
        self.inner.reconcile_claims(retry_at_unix_seconds).await
    }

    pub async fn verify_integrity(
        &self,
        now_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        self.verify_fence(now_unix_seconds).await?;
        self.inner.verify_integrity().await?;
        let result: String = sqlx::query_scalar("PRAGMA integrity_check")
            .fetch_one(&self.metadata)
            .await
            .map_err(sql_error)?;
        if result != "ok" {
            return Err(corrupt(
                "SQLite integrity_check rejected compaction metadata",
            ));
        }
        Ok(())
    }

    pub(super) async fn begin_write(
        &self,
        now: u64,
    ) -> Result<Transaction<'static, Sqlite>, CompactionCoordinatorErrorV2> {
        let fence = OwnerWriteFenceV2 {
            root_key_digest: self.root_key_digest,
            lease_token_digest: self.lease_token_digest,
            lease_epoch: self.lease_epoch,
            minimum_expiry_unix_seconds: self.minimum_lease_expiry_unix_seconds,
        };
        Ok(fence
            .begin(
                &self.metadata,
                self.owner_id(),
                self.active_registry_digest(),
                now,
            )
            .await?)
    }

    pub(super) async fn verify_fence(
        &self,
        now_unix_seconds: u64,
    ) -> Result<(), CompactionCoordinatorErrorV2> {
        let row = sqlx::query(
            "SELECT root_key_digest, lease_token_digest, lease_epoch,
                    lease_expires_at_unix_seconds
             FROM compaction_owner_fence_v2 WHERE owner_id = ?",
        )
        .bind(self.owner_id())
        .fetch_optional(&self.metadata)
        .await
        .map_err(sql_error)?
        .ok_or_else(|| fenced("durable owner fence is absent"))?;
        let root: String = row.try_get("root_key_digest").map_err(sql_error)?;
        let token: String = row.try_get("lease_token_digest").map_err(sql_error)?;
        let epoch: i64 = row.try_get("lease_epoch").map_err(sql_error)?;
        let expires: i64 = row
            .try_get("lease_expires_at_unix_seconds")
            .map_err(sql_error)?;
        if root != self.root_key_digest.to_string()
            || token != self.lease_token_digest.to_string()
            || u64::try_from(epoch).ok() != Some(self.lease_epoch)
            || u64::try_from(expires)
                .ok()
                .is_none_or(|value| value <= now_unix_seconds)
        {
            return Err(fenced("durable owner lease is stale, replaced or expired"));
        }
        Ok(())
    }
}
