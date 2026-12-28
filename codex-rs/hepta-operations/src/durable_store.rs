#[cfg(unix)]
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_contracts::VerifiedUseToken;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::SqlitePool;
use sqlx::Transaction;

use crate::DestinationApplyReceipt;
use crate::DispatchClaim;
use crate::DispatchEffect;
use crate::DurableOperationError;
use crate::DurableOperationIntentV1 as OperationIntentV1;
use crate::DurableOperationRecord;
use crate::DurableOperationState;
use crate::DurableOutboxState;
use crate::MAX_DURABLE_CLAIM_BATCH;
use crate::MAX_DURABLE_LEASE_MS;
use crate::MAX_DURABLE_OUTBOX_ATTEMPTS;
use crate::MAX_DURABLE_PENDING_OPERATIONS;
use crate::OperationArchiveSegment;
use crate::OperationBacklogMetrics;
use crate::OutboxStatusV1;
use crate::PrepareDisposition;
use crate::PreparedIntent;
use crate::ReconciliationOutcome;
use crate::ReconciliationReceiptV1;

use crate::durable_model::standalone_semantic_digest;
use crate::schema_manifest::verify_source_schema;
use crate::sqlite::open_durable_pool;
#[path = "durable_recovery_scan.rs"]
mod recovery_scan;

static MIGRATOR: sqlx::migrate::Migrator = sqlx::migrate!("./migrations");

const OPERATION_SELECT: &str = r#"
SELECT scope_id, operation_id, semantic_digest, predecessor_operation_id,
       destination, payload_digest, owner_generation, revision, writer_fence,
       state, authority_epoch, authority_digest, dispatch_digest,
       indeterminate_digest, terminal_outcome, terminal_evidence_digest,
       terminal_observer_id, terminal_observer_generation,
       created_at_ms, updated_at_ms, terminal_at_ms
FROM operation_ledger
WHERE scope_id = ? AND operation_id = ?
"#;

const OUTBOX_SELECT: &str = r#"
SELECT destination, scope_id, operation_id, payload_digest, state, fence,
       attempts, worker_id, owner_generation, lease_until_ms,
       next_eligible_at_ms, acknowledgement_digest,
       created_at_ms, updated_at_ms, terminal_at_ms
FROM cross_owner_outbox
WHERE destination = ? AND scope_id = ? AND operation_id = ?
"#;

const RECOVERY_UNKNOWN_DIGEST_DOMAIN: &[u8] =
    b"hepta.kernel.operations.recovery-unknown-effect.v1\0";
const ACK_LOST_DIGEST_DOMAIN: &[u8] = b"hepta.kernel.operations.ack-lost.v1\0";
const OWNER_HANDOFF_UNKNOWN_DIGEST_DOMAIN: &[u8] =
    b"hepta.kernel.operations.owner-handoff-unknown-effect.v1\0";

#[derive(Clone)]
pub struct DurableOperationStore {
    pub(crate) pool: SqlitePool,
    path: PathBuf,
}

impl DurableOperationStore {
    pub async fn open(path: &Path) -> Result<Self, DurableOperationError> {
        let pool = crate::sqlite::open_durable_pool(path).await?;
        if let Err(error) = verify_quick_check(&pool).await {
            pool.close().await;
            return Err(error);
        }
        if let Err(error) = MIGRATOR.run(&pool).await {
            pool.close().await;
            return Err(DurableOperationError::Corrupt(format!(
                "migration failed: {error}"
            )));
        }
        if let Err(error) = verify_store(&pool).await {
            pool.close().await;
            return Err(error);
        }
        let store = Self {
            pool,
            path: path.to_path_buf(),
        };
        store.recover_expired_leases().await?;
        Ok(store)
    }

    pub fn path(&self) -> &Path {
        &self.path
    }

    pub async fn close(&self) {
        self.pool.close().await;
    }

    /// Create a consistent backup without replacing an existing destination.
    ///
    /// Build and verify the image in a newly created private staging directory.
    /// Legacy unknown tombstone semantics remain explicitly unverified. Only a
    /// verified image is linked into the requested name with no replacement.
    /// An error may leave owned staging evidence or a published-but-unsynced
    /// destination; no error path removes a caller-supplied destination.
    pub async fn checkpoint_and_backup(
        &self,
        destination: &Path,
    ) -> Result<(), DurableOperationError> {
        let parent = destination
            .parent()
            .filter(|value| !value.as_os_str().is_empty())
            .unwrap_or_else(|| Path::new("."));
        let parent = std::fs::canonicalize(parent)
            .map_err(|error| DurableOperationError::Unavailable(error.to_string()))?;
        let name = destination
            .file_name()
            .ok_or(DurableOperationError::Invalid("backup destination"))?;
        let destination = parent.join(name);
        let (busy, log_frames, checkpointed_frames): (i64, i64, i64) =
            sqlx::query_as("PRAGMA wal_checkpoint(FULL)")
                .fetch_one(&self.pool)
                .await
                .map_err(sqlx_error)?;
        if busy != 0 || checkpointed_frames < log_frames {
            return Err(DurableOperationError::Unavailable(
                "backup checkpoint remained busy".to_owned(),
            ));
        }
        let staging = create_backup_staging_directory(&parent)?;
        let image = staging.join("snapshot.sqlite3");
        let mut options = OpenOptions::new();
        options
            .read(/*read*/ true)
            .write(/*write*/ true)
            .create_new(/*create_new*/ true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.mode(/*mode*/ 0o600);
        }
        let output = options
            .open(&image)
            .map_err(|error| DurableOperationError::Unavailable(error.to_string()))?;
        let image_text = image
            .to_str()
            .ok_or(DurableOperationError::Invalid("backup path encoding"))?;
        sqlx::query("VACUUM INTO ?")
            .bind(image_text)
            .execute(&self.pool)
            .await
            .map_err(sqlx_error)?;
        let verification_pool = open_durable_pool(&image).await?;
        let verification = verify_store(&verification_pool).await;
        verification_pool.close().await;
        verification?;
        output
            .sync_all()
            .map_err(|error| DurableOperationError::Unavailable(error.to_string()))?;
        std::fs::hard_link(&image, &destination)
            .map_err(|error| DurableOperationError::Unavailable(error.to_string()))?;
        drop(output);
        // Publication never replaces a destination. Cleanup is limited to the
        // image and directory just created by this method, after publication.
        std::fs::remove_file(&image)
            .map_err(|error| DurableOperationError::Unavailable(error.to_string()))?;
        std::fs::remove_dir(&staging)
            .map_err(|error| DurableOperationError::Unavailable(error.to_string()))?;
        #[cfg(unix)]
        File::open(&parent)
            .and_then(|directory| directory.sync_all())
            .map_err(|error| DurableOperationError::Unavailable(error.to_string()))?;
        Ok(())
    }

    /// Atomically creates the operation ledger row and its source-side outbox.
    pub async fn prepare_intent(
        &self,
        intent: &OperationIntentV1,
    ) -> Result<PreparedIntent, DurableOperationError> {
        intent.validate()?;
        if intent.expected_predecessor.as_ref() == Some(&intent.operation_id) {
            return Err(DurableOperationError::Invalid("self predecessor"));
        }
        let semantic_digest = intent.semantic_digest();
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        ensure_clock_not_behind(&mut tx, now).await?;
        if tombstone_exists(&mut tx, intent, semantic_digest).await? {
            return Err(DurableOperationError::Retired(intent.operation_id.clone()));
        }
        if let Some(existing) =
            load_operation_tx(&mut tx, &intent.scope_id, &intent.operation_id).await?
        {
            if existing.semantic_digest != semantic_digest {
                return Err(DurableOperationError::Conflict(intent.operation_id.clone()));
            }
            tx.commit().await.map_err(sqlx_error)?;
            return Ok(PreparedIntent {
                disposition: PrepareDisposition::AlreadyPresent,
                record: existing,
            });
        }
        let active: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM operation_ledger WHERE terminal_at_ms IS NULL",
        )
        .fetch_one(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        if active >= MAX_DURABLE_PENDING_OPERATIONS {
            return Err(DurableOperationError::Capacity);
        }
        if let Some(predecessor) = intent.expected_predecessor.as_ref() {
            let exists: bool = sqlx::query_scalar(
                "SELECT EXISTS(SELECT 1 FROM operation_ledger WHERE scope_id = ? AND operation_id = ?
                 UNION SELECT 1 FROM operation_tombstones WHERE scope_id = ? AND operation_id = ?)",
            )
            .bind(intent.scope_id.as_str())
            .bind(predecessor.as_str())
            .bind(intent.scope_id.as_str())
            .bind(predecessor.as_str())
            .fetch_one(&mut *tx)
            .await
            .map_err(sqlx_error)?;
            if !exists {
                return Err(DurableOperationError::Missing(predecessor.clone()));
            }
        }
        sqlx::query(
            "INSERT INTO operation_ledger (
                scope_id, operation_id, semantic_digest, predecessor_operation_id,
                destination, payload_digest, owner_generation, revision, writer_fence,
                state, created_at_ms, updated_at_ms
             ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, 0, 'prepared', ?, ?)",
        )
        .bind(intent.scope_id.as_str())
        .bind(intent.operation_id.as_str())
        .bind(semantic_digest.as_array().as_slice())
        .bind(intent.expected_predecessor.as_ref().map(StableId::as_str))
        .bind(intent.destination.as_str())
        .bind(intent.payload_digest.as_array().as_slice())
        .bind(encode_u64(intent.owner_generation.get()))
        .bind(now)
        .bind(now)
        .execute(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        sqlx::query(
            "INSERT INTO cross_owner_outbox (
                destination, scope_id, operation_id, payload_digest, state, fence,
                attempts, owner_generation, next_eligible_at_ms, created_at_ms, updated_at_ms
             ) VALUES (?, ?, ?, ?, 'queued', 0, 0, ?, ?, ?, ?)",
        )
        .bind(intent.destination.as_str())
        .bind(intent.scope_id.as_str())
        .bind(intent.operation_id.as_str())
        .bind(intent.payload_digest.as_array().as_slice())
        .bind(encode_u64(intent.owner_generation.get()))
        .bind(now)
        .bind(now)
        .bind(now)
        .execute(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        let record = load_operation_tx(&mut tx, &intent.scope_id, &intent.operation_id)
            .await?
            .ok_or_else(|| DurableOperationError::Missing(intent.operation_id.clone()))?;
        tx.commit().await.map_err(sqlx_error)?;
        Ok(PreparedIntent {
            disposition: PrepareDisposition::Inserted,
            record,
        })
    }

    pub async fn operation(
        &self,
        scope_id: &StableId,
        operation_id: &StableId,
    ) -> Result<Option<DurableOperationRecord>, DurableOperationError> {
        let row = sqlx::query(OPERATION_SELECT)
            .bind(scope_id.as_str())
            .bind(operation_id.as_str())
            .fetch_optional(&self.pool)
            .await
            .map_err(sqlx_error)?;
        row.map(|row| decode_operation(&row)).transpose()
    }

    pub async fn outbox_status(
        &self,
        destination: &StableId,
        scope_id: &StableId,
        operation_id: &StableId,
    ) -> Result<Option<OutboxStatusV1>, DurableOperationError> {
        let mut tx = self.pool.begin().await.map_err(sqlx_error)?;
        let status = load_outbox_tx(&mut tx, destination, scope_id, operation_id).await?;
        if let Some(ref status) = status {
            let operation = load_operation_tx(&mut tx, scope_id, operation_id)
                .await?
                .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
            validate_outbox_status(status, &operation)?;
        }
        tx.commit().await.map_err(sqlx_error)?;
        Ok(status)
    }

    /// Claim one ready source-side outbox row. Expired leases are recovered
    /// first. A higher generation may take over; a lower generation is fenced.
    pub async fn claim_next(
        &self,
        destination: &StableId,
        worker_id: &StableId,
        owner_generation: Generation,
        lease: Duration,
    ) -> Result<Option<DispatchClaim>, DurableOperationError> {
        let lease_ms = validate_lease(lease)?;
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        ensure_clock_not_behind(&mut tx, now).await?;
        recover_expired_leases_tx(&mut tx, now).await?;
        let candidate = sqlx::query(
            "SELECT o.scope_id, o.operation_id, o.owner_generation, o.fence, o.attempts
             FROM cross_owner_outbox o
             JOIN operation_ledger l ON l.scope_id = o.scope_id AND l.operation_id = o.operation_id
             WHERE o.destination = ? AND o.state = 'queued' AND o.next_eligible_at_ms <= ?
               AND l.state = 'prepared'
             ORDER BY o.next_eligible_at_ms, o.operation_id LIMIT 1",
        )
        .bind(destination.as_str())
        .bind(now)
        .fetch_optional(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        let Some(candidate) = candidate else {
            tx.commit().await.map_err(sqlx_error)?;
            return Ok(None);
        };
        let scope = parse_id(candidate.try_get("scope_id").map_err(sqlx_error)?)?;
        let operation_id = parse_id(candidate.try_get("operation_id").map_err(sqlx_error)?)?;
        let current_generation = decode_generation(
            candidate
                .try_get::<Vec<u8>, _>("owner_generation")
                .map_err(sqlx_error)?,
        )?;
        if owner_generation.get() < current_generation.get() {
            return Err(DurableOperationError::StaleGeneration);
        }
        let attempts = to_u32(
            candidate
                .try_get::<i64, _>("attempts")
                .map_err(sqlx_error)?,
        )?;
        if attempts >= MAX_DURABLE_OUTBOX_ATTEMPTS {
            quarantine_attempt_limit_tx(&mut tx, destination, &scope, &operation_id, now).await?;
            tx.commit().await.map_err(sqlx_error)?;
            return Err(DurableOperationError::Capacity);
        }
        let fence = to_u64(candidate.try_get::<i64, _>("fence").map_err(sqlx_error)?)?
            .checked_add(1)
            .ok_or(DurableOperationError::Capacity)?;
        let next_attempts = attempts + 1;
        let lease_until = now
            .checked_add(i64::try_from(lease_ms).map_err(|_| DurableOperationError::Capacity)?)
            .ok_or(DurableOperationError::Capacity)?;
        let operation = load_operation_tx(&mut tx, &scope, &operation_id)
            .await?
            .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
        let revision = next_revision(operation.revision)?;
        sqlx::query(
            "UPDATE cross_owner_outbox SET state = 'leased', fence = ?, attempts = ?,
             worker_id = ?, owner_generation = ?, lease_until_ms = ?, updated_at_ms = ?
             WHERE destination = ? AND scope_id = ? AND operation_id = ?",
        )
        .bind(to_i64(fence)?)
        .bind(i64::from(next_attempts))
        .bind(worker_id.as_str())
        .bind(encode_u64(owner_generation.get()))
        .bind(lease_until)
        .bind(now)
        .bind(destination.as_str())
        .bind(scope.as_str())
        .bind(operation_id.as_str())
        .execute(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        sqlx::query(
            "UPDATE operation_ledger SET owner_generation = ?, writer_fence = ?, revision = ?,
             updated_at_ms = ? WHERE scope_id = ? AND operation_id = ?",
        )
        .bind(encode_u64(owner_generation.get()))
        .bind(to_i64(fence)?)
        .bind(to_i64(revision)?)
        .bind(now)
        .bind(scope.as_str())
        .bind(operation_id.as_str())
        .execute(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        let operation = load_operation_tx(&mut tx, &scope, &operation_id)
            .await?
            .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
        tx.commit().await.map_err(sqlx_error)?;
        Ok(Some(DispatchClaim {
            intent: operation.intent,
            worker_id: worker_id.clone(),
            owner_generation,
            fence,
            attempts: next_attempts,
            expires_at_unix_ms: to_u64(lease_until)?,
        }))
    }

    pub async fn renew_claim(
        &self,
        claim: &DispatchClaim,
        lease: Duration,
    ) -> Result<DispatchClaim, DurableOperationError> {
        let lease_ms = validate_lease(lease)?;
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        let status = require_current_lease(&mut tx, claim, now).await?;
        let fence = status
            .fence
            .checked_add(1)
            .ok_or(DurableOperationError::Capacity)?;
        let lease_until = now
            .checked_add(i64::try_from(lease_ms).map_err(|_| DurableOperationError::Capacity)?)
            .ok_or(DurableOperationError::Capacity)?;
        let operation =
            load_operation_tx(&mut tx, &claim.intent.scope_id, &claim.intent.operation_id)
                .await?
                .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
        let revision = next_revision(operation.revision)?;
        sqlx::query(
            "UPDATE cross_owner_outbox SET fence = ?, lease_until_ms = ?, updated_at_ms = ?
             WHERE destination = ? AND scope_id = ? AND operation_id = ?",
        )
        .bind(to_i64(fence)?)
        .bind(lease_until)
        .bind(now)
        .bind(claim.intent.destination.as_str())
        .bind(claim.intent.scope_id.as_str())
        .bind(claim.intent.operation_id.as_str())
        .execute(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        sqlx::query(
            "UPDATE operation_ledger SET writer_fence = ?, revision = ?, updated_at_ms = ?
             WHERE scope_id = ? AND operation_id = ?",
        )
        .bind(to_i64(fence)?)
        .bind(to_i64(revision)?)
        .bind(now)
        .bind(claim.intent.scope_id.as_str())
        .bind(claim.intent.operation_id.as_str())
        .execute(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        tx.commit().await.map_err(sqlx_error)?;
        Ok(DispatchClaim {
            intent: claim.intent.clone(),
            worker_id: claim.worker_id.clone(),
            owner_generation: claim.owner_generation,
            fence,
            attempts: claim.attempts,
            expires_at_unix_ms: to_u64(lease_until)?,
        })
    }

    /// Consume a real final-use grant and durably enter `dispatching` before the
    /// effect boundary. If the process dies after this commit, recovery becomes
    /// indeterminate and never blindly requeues the effect.
    pub async fn authorize_dispatch(
        &self,
        authority: &FinalUseAuthority,
        signed: &SignedFinalUseGrant,
        claim: &DispatchClaim,
    ) -> Result<AuthorizedDispatch, DurableOperationError> {
        let binding = claim.intent.final_use_binding();
        let signing_bytes = signed.grant.signing_bytes()?;
        let authority_digest = Digest32::of_bytes(&signing_bytes);
        let token = authority.claim(signed, &binding)?;
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        require_current_lease(&mut tx, claim, now).await?;
        let operation =
            load_operation_tx(&mut tx, &claim.intent.scope_id, &claim.intent.operation_id)
                .await?
                .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
        if operation.state != DurableOperationState::Prepared {
            return Err(DurableOperationError::InvalidTransition {
                from: operation.state,
                to: "dispatching",
            });
        }
        let revision = next_revision(operation.revision)?;
        sqlx::query(
            "UPDATE operation_ledger SET state = 'dispatching', authority_epoch = ?,
             authority_digest = ?, writer_fence = ?, revision = ?, updated_at_ms = ?
             WHERE scope_id = ? AND operation_id = ?",
        )
        .bind(encode_u64(signed.grant.authority_epoch))
        .bind(authority_digest.as_array().as_slice())
        .bind(to_i64(claim.fence)?)
        .bind(to_i64(revision)?)
        .bind(now)
        .bind(claim.intent.scope_id.as_str())
        .bind(claim.intent.operation_id.as_str())
        .execute(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        tx.commit().await.map_err(sqlx_error)?;
        Ok(AuthorizedDispatch {
            authority: authority.clone(),
            binding,
            claim: claim.clone(),
            token: Some(token),
        })
    }

    /// Validate both the durable owner lease and live final-use authority
    /// before entering a bounded synchronous effect. Keep the write
    /// transaction through classification so owner handoff cannot interleave
    /// an earlier owner's effect with a newer owner's settlement.
    ///
    /// Async providers must make their entry synchronous (such as enqueuing
    /// to an owner runtime) and reconcile later uncertainty via terminal proof.
    pub async fn execute_authorized<T>(
        &self,
        authorized: AuthorizedDispatch,
        effect: impl FnOnce(&OperationIntentV1) -> DispatchEffect<T>,
    ) -> Result<T, DurableOperationError> {
        let claim = authorized.claim.clone();
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let entry_now = now_millis()?;
        ensure_clock_not_behind(&mut tx, entry_now).await?;
        require_current_lease(&mut tx, &claim, entry_now).await?;
        let operation =
            load_operation_tx(&mut tx, &claim.intent.scope_id, &claim.intent.operation_id)
                .await?
                .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
        if operation.state != DurableOperationState::Dispatching {
            return Err(DurableOperationError::InvalidTransition {
                from: operation.state,
                to: "effect_entry",
            });
        }

        let entered = authorized.enter(effect);
        let settled_at = now_millis()?;
        if settled_at < entry_now {
            return Err(DurableOperationError::ClockRollback);
        }
        let result = match entered {
            Err(error) => {
                release_not_dispatched_tx(&mut tx, &claim, /*retry_ms*/ 0, settled_at).await?;
                Err(error)
            }
            Ok(DispatchEffect::Dispatched {
                value,
                dispatch_digest,
                acknowledgement_digest,
            }) => {
                if dispatch_digest.is_zero()
                    || acknowledgement_digest.is_some_and(Digest32::is_zero)
                {
                    mark_indeterminate_tx(
                        &mut tx,
                        &claim,
                        operation,
                        Digest32::of_bytes(ACK_LOST_DIGEST_DOMAIN),
                        settled_at,
                    )
                    .await?;
                    Err(DurableOperationError::Invalid("dispatch evidence digest"))
                } else {
                    let dispatched =
                        record_dispatch_tx(&mut tx, &claim, dispatch_digest, settled_at).await?;
                    if let Some(acknowledgement) = acknowledgement_digest {
                        acknowledge_outbox_tx(&mut tx, &claim, acknowledgement, settled_at).await?;
                    } else {
                        mark_indeterminate_tx(
                            &mut tx,
                            &claim,
                            dispatched,
                            Digest32::of_bytes(ACK_LOST_DIGEST_DOMAIN),
                            settled_at,
                        )
                        .await?;
                    }
                    Ok(value)
                }
            }
            Ok(DispatchEffect::NotDispatched {
                value,
                reason_digest,
                retry_after,
            }) => {
                let retry_ms = validated_retry_ms(reason_digest, retry_after)?;
                release_not_dispatched_tx(&mut tx, &claim, retry_ms, settled_at).await?;
                Ok(value)
            }
            Ok(DispatchEffect::Indeterminate {
                value,
                reason_digest,
            }) => {
                mark_indeterminate_tx(&mut tx, &claim, operation, reason_digest, settled_at)
                    .await?;
                Ok(value)
            }
        };
        tx.commit().await.map_err(sqlx_error)?;
        result
    }

    pub async fn record_dispatch(
        &self,
        claim: &DispatchClaim,
        dispatch_digest: Digest32,
    ) -> Result<DurableOperationRecord, DurableOperationError> {
        if dispatch_digest.is_zero() {
            return Err(DurableOperationError::Invalid("dispatch digest"));
        }
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        require_current_lease(&mut tx, claim, now).await?;
        let result = record_dispatch_tx(&mut tx, claim, dispatch_digest, now).await?;
        tx.commit().await.map_err(sqlx_error)?;
        Ok(result)
    }

    pub async fn acknowledge_outbox(
        &self,
        claim: &DispatchClaim,
        acknowledgement_digest: Digest32,
    ) -> Result<(), DurableOperationError> {
        if acknowledgement_digest.is_zero() {
            return Err(DurableOperationError::Invalid("acknowledgement digest"));
        }
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        let status = load_outbox_tx(
            &mut tx,
            &claim.intent.destination,
            &claim.intent.scope_id,
            &claim.intent.operation_id,
        )
        .await?
        .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
        if status.state == DurableOutboxState::Acknowledged {
            if status.acknowledgement_digest == Some(acknowledgement_digest) {
                tx.commit().await.map_err(sqlx_error)?;
                return Ok(());
            }
            return Err(DurableOperationError::Conflict(
                claim.intent.operation_id.clone(),
            ));
        }
        require_current_lease(&mut tx, claim, now).await?;
        acknowledge_outbox_tx(&mut tx, claim, acknowledgement_digest, now).await?;
        tx.commit().await.map_err(sqlx_error)
    }

    pub async fn mark_indeterminate(
        &self,
        claim: &DispatchClaim,
        reason_digest: Digest32,
    ) -> Result<DurableOperationRecord, DurableOperationError> {
        if reason_digest.is_zero() {
            return Err(DurableOperationError::Invalid("indeterminate digest"));
        }
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        let operation =
            load_operation_tx(&mut tx, &claim.intent.scope_id, &claim.intent.operation_id)
                .await?
                .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
        if operation.state == DurableOperationState::Indeterminate
            && operation.indeterminate_digest == Some(reason_digest)
        {
            tx.commit().await.map_err(sqlx_error)?;
            return Ok(operation);
        }
        require_current_lease(&mut tx, claim, now).await?;
        let result = mark_indeterminate_tx(&mut tx, claim, operation, reason_digest, now).await?;
        tx.commit().await.map_err(sqlx_error)?;
        Ok(result)
    }

    pub async fn release_not_dispatched(
        &self,
        claim: &DispatchClaim,
        reason_digest: Digest32,
        retry_after: Duration,
    ) -> Result<(), DurableOperationError> {
        let retry_ms = validated_retry_ms(reason_digest, retry_after)?;
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        require_current_lease(&mut tx, claim, now).await?;
        release_not_dispatched_tx(&mut tx, claim, retry_ms, now).await?;
        tx.commit().await.map_err(sqlx_error)
    }

    /// Settle a dispatched or unknown operation only from independently supplied
    /// terminal evidence under the current owner generation.
    pub async fn observe_terminal(
        &self,
        scope_id: &StableId,
        operation_id: &StableId,
        receipt: &ReconciliationReceiptV1,
    ) -> Result<DurableOperationRecord, DurableOperationError> {
        receipt.validate()?;
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        let operation = load_operation_tx(&mut tx, scope_id, operation_id)
            .await?
            .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
        if operation.intent.owner_generation != receipt.observer_generation {
            return Err(DurableOperationError::StaleGeneration);
        }
        if operation.state.is_terminal() {
            if operation.terminal_outcome == Some(receipt.outcome)
                && operation.terminal_evidence_digest == Some(receipt.evidence_digest)
                && operation.terminal_observer_id.as_ref() == Some(&receipt.observer_id)
                && operation.terminal_observer_generation == Some(receipt.observer_generation)
            {
                tx.commit().await.map_err(sqlx_error)?;
                return Ok(operation);
            }
            return Err(DurableOperationError::Conflict(operation_id.clone()));
        }
        if !matches!(
            operation.state,
            DurableOperationState::Dispatching
                | DurableOperationState::Dispatched
                | DurableOperationState::Indeterminate
        ) {
            return Err(DurableOperationError::InvalidTransition {
                from: operation.state,
                to: "terminal_observation",
            });
        }
        let state = match receipt.outcome {
            ReconciliationOutcome::Applied => DurableOperationState::Applied,
            ReconciliationOutcome::NotApplied => DurableOperationState::NotApplied,
            ReconciliationOutcome::Quarantined => DurableOperationState::Quarantined,
        };
        let revision = next_revision(operation.revision)?;
        sqlx::query(
            "UPDATE operation_ledger SET state = ?, terminal_outcome = ?,
             terminal_evidence_digest = ?, terminal_observer_id = ?,
             terminal_observer_generation = ?, revision = ?, updated_at_ms = ?, terminal_at_ms = ?
             WHERE scope_id = ? AND operation_id = ?",
        )
        .bind(state.as_str())
        .bind(state.as_str())
        .bind(receipt.evidence_digest.as_array().as_slice())
        .bind(receipt.observer_id.as_str())
        .bind(encode_u64(receipt.observer_generation.get()))
        .bind(to_i64(revision)?)
        .bind(now)
        .bind(now)
        .bind(scope_id.as_str())
        .bind(operation_id.as_str())
        .execute(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        if let Some(status) = load_outbox_tx(
            &mut tx,
            &operation.intent.destination,
            scope_id,
            operation_id,
        )
        .await?
            && status.state != DurableOutboxState::Acknowledged
        {
            let fence = status
                .fence
                .checked_add(1)
                .ok_or(DurableOperationError::Capacity)?;
            sqlx::query(
                "UPDATE cross_owner_outbox SET state = 'acked', fence = ?, worker_id = NULL,
                     lease_until_ms = NULL, acknowledgement_digest = ?, updated_at_ms = ?,
                     terminal_at_ms = COALESCE(terminal_at_ms, ?)
                     WHERE destination = ? AND scope_id = ? AND operation_id = ?",
            )
            .bind(to_i64(fence)?)
            .bind(receipt.evidence_digest.as_array().as_slice())
            .bind(now)
            .bind(now)
            .bind(operation.intent.destination.as_str())
            .bind(scope_id.as_str())
            .bind(operation_id.as_str())
            .execute(&mut *tx)
            .await
            .map_err(sqlx_error)?;
        }
        let operation = load_operation_tx(&mut tx, scope_id, operation_id)
            .await?
            .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
        tx.commit().await.map_err(sqlx_error)?;
        Ok(operation)
    }

    /// Adopt one unresolved operation into a newer owner generation without
    /// changing its logical semantic identity. A higher generation immediately
    /// fences the predecessor. If dispatch may already have crossed the effect
    /// boundary, handoff first converges the source truth to `indeterminate`;
    /// the new generation may then settle it only from destination-owned
    /// terminal evidence. Prepared work continues to use the normal claim path.
    pub async fn adopt_unsettled_generation(
        &self,
        scope_id: &StableId,
        operation_id: &StableId,
        owner_generation: Generation,
    ) -> Result<DurableOperationRecord, DurableOperationError> {
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        ensure_clock_not_behind(&mut tx, now).await?;
        let operation = load_operation_tx(&mut tx, scope_id, operation_id)
            .await?
            .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
        if operation.state.is_terminal() {
            return Err(DurableOperationError::InvalidTransition {
                from: operation.state,
                to: "owner_handoff",
            });
        }
        let current_generation = operation.intent.owner_generation;
        if owner_generation.get() < current_generation.get() {
            return Err(DurableOperationError::StaleGeneration);
        }
        if owner_generation == current_generation {
            tx.commit().await.map_err(sqlx_error)?;
            return Ok(operation);
        }
        if !matches!(
            operation.state,
            DurableOperationState::Dispatching
                | DurableOperationState::Dispatched
                | DurableOperationState::Indeterminate
        ) {
            return Err(DurableOperationError::InvalidTransition {
                from: operation.state,
                to: "owner_handoff",
            });
        }

        let status = load_outbox_tx(
            &mut tx,
            &operation.intent.destination,
            scope_id,
            operation_id,
        )
        .await?
        .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
        if !matches!(
            status.state,
            DurableOutboxState::Leased
                | DurableOutboxState::Acknowledged
                | DurableOutboxState::Indeterminate
        ) {
            return Err(DurableOperationError::Corrupt(format!(
                "unsettled operation {operation_id} has non-handoff outbox state {:?}",
                status.state
            )));
        }

        let next_fence = operation
            .writer_fence
            .max(status.fence)
            .checked_add(1)
            .ok_or(DurableOperationError::Capacity)?;
        let revision = next_revision(operation.revision)?;
        if matches!(
            operation.state,
            DurableOperationState::Dispatching | DurableOperationState::Dispatched
        ) {
            let unknown = Digest32::of_bytes(OWNER_HANDOFF_UNKNOWN_DIGEST_DOMAIN);
            sqlx::query(
                "UPDATE operation_ledger SET owner_generation = ?, writer_fence = ?,
                 state = 'indeterminate', indeterminate_digest = ?, revision = ?, updated_at_ms = ?
                 WHERE scope_id = ? AND operation_id = ?",
            )
            .bind(encode_u64(owner_generation.get()))
            .bind(to_i64(next_fence)?)
            .bind(unknown.as_array().as_slice())
            .bind(to_i64(revision)?)
            .bind(now)
            .bind(scope_id.as_str())
            .bind(operation_id.as_str())
            .execute(&mut *tx)
            .await
            .map_err(sqlx_error)?;
        } else {
            sqlx::query(
                "UPDATE operation_ledger SET owner_generation = ?, writer_fence = ?,
                 revision = ?, updated_at_ms = ?
                 WHERE scope_id = ? AND operation_id = ?",
            )
            .bind(encode_u64(owner_generation.get()))
            .bind(to_i64(next_fence)?)
            .bind(to_i64(revision)?)
            .bind(now)
            .bind(scope_id.as_str())
            .bind(operation_id.as_str())
            .execute(&mut *tx)
            .await
            .map_err(sqlx_error)?;
        }

        if status.state == DurableOutboxState::Leased {
            sqlx::query(
                "UPDATE cross_owner_outbox SET state = 'indeterminate', owner_generation = ?,
                 fence = ?, worker_id = NULL, lease_until_ms = NULL, updated_at_ms = ?,
                 terminal_at_ms = COALESCE(terminal_at_ms, ?)
                 WHERE destination = ? AND scope_id = ? AND operation_id = ?",
            )
            .bind(encode_u64(owner_generation.get()))
            .bind(to_i64(next_fence)?)
            .bind(now)
            .bind(now)
            .bind(operation.intent.destination.as_str())
            .bind(scope_id.as_str())
            .bind(operation_id.as_str())
            .execute(&mut *tx)
            .await
            .map_err(sqlx_error)?;
        } else {
            sqlx::query(
                "UPDATE cross_owner_outbox SET owner_generation = ?, fence = ?, updated_at_ms = ?
                 WHERE destination = ? AND scope_id = ? AND operation_id = ?",
            )
            .bind(encode_u64(owner_generation.get()))
            .bind(to_i64(next_fence)?)
            .bind(now)
            .bind(operation.intent.destination.as_str())
            .bind(scope_id.as_str())
            .bind(operation_id.as_str())
            .execute(&mut *tx)
            .await
            .map_err(sqlx_error)?;
        }

        let adopted = load_operation_tx(&mut tx, scope_id, operation_id)
            .await?
            .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
        tx.commit().await.map_err(sqlx_error)?;
        Ok(adopted)
    }

    pub async fn unsettled_operations(
        &self,
        destination: &StableId,
        limit: u32,
    ) -> Result<Vec<DurableOperationRecord>, DurableOperationError> {
        if limit == 0 || limit > MAX_DURABLE_CLAIM_BATCH {
            return Err(DurableOperationError::Invalid("unsettled limit"));
        }
        let rows = sqlx::query(
            "SELECT scope_id, operation_id FROM operation_ledger
             WHERE destination = ? AND state IN ('dispatching', 'dispatched', 'indeterminate')
             ORDER BY updated_at_ms, operation_id LIMIT ?",
        )
        .bind(destination.as_str())
        .bind(i64::from(limit))
        .fetch_all(&self.pool)
        .await
        .map_err(sqlx_error)?;
        let mut result = Vec::with_capacity(rows.len());
        for row in rows {
            let scope = parse_id(row.try_get("scope_id").map_err(sqlx_error)?)?;
            let operation_id = parse_id(row.try_get("operation_id").map_err(sqlx_error)?)?;
            let operation = self
                .operation(&scope, &operation_id)
                .await?
                .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
            result.push(operation);
        }
        Ok(result)
    }

    pub async fn backlog_metrics(&self) -> Result<OperationBacklogMetrics, DurableOperationError> {
        let now = now_millis()?;
        let active_operations: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM operation_ledger WHERE terminal_at_ms IS NULL",
        )
        .fetch_one(&self.pool)
        .await
        .map_err(sqlx_error)?;
        let terminal_operations: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM operation_ledger WHERE terminal_at_ms IS NOT NULL",
        )
        .fetch_one(&self.pool)
        .await
        .map_err(sqlx_error)?;
        let indeterminate_operations: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM operation_ledger WHERE state = 'indeterminate'",
        )
        .fetch_one(&self.pool)
        .await
        .map_err(sqlx_error)?;
        let queued_outbox = count_outbox(&self.pool, "queued").await?;
        let leased_outbox = count_outbox(&self.pool, "leased").await?;
        let acknowledged_outbox = count_outbox(&self.pool, "acked").await?;
        let oldest: Option<i64> = sqlx::query_scalar(
            "SELECT MIN(created_at_ms) FROM cross_owner_outbox WHERE state IN ('queued', 'leased')",
        )
        .fetch_one(&self.pool)
        .await
        .map_err(sqlx_error)?;
        Ok(OperationBacklogMetrics {
            active_operations: to_u64(active_operations)?,
            queued_outbox: to_u64(queued_outbox)?,
            leased_outbox: to_u64(leased_outbox)?,
            acknowledged_outbox: to_u64(acknowledged_outbox)?,
            indeterminate_operations: to_u64(indeterminate_operations)?,
            terminal_operations: to_u64(terminal_operations)?,
            oldest_active_outbox_age_ms: oldest
                .map(|created| to_u64(now.saturating_sub(created)))
                .transpose()?
                .unwrap_or(0),
        })
    }

    /// Compact settled source rows while retaining a permanent semantic
    /// tombstone so backup restore or identity reuse cannot resurrect an effect.
    pub async fn prune_terminal(
        &self,
        terminal_before_unix_ms: u64,
        limit: u32,
    ) -> Result<u32, DurableOperationError> {
        if limit == 0 || limit > MAX_DURABLE_CLAIM_BATCH {
            return Err(DurableOperationError::Invalid("prune limit"));
        }
        // This is an inclusive comparison bound, not a timestamp to persist.
        // Every stored terminal timestamp fits SQLite's signed integer domain,
        // so a larger unsigned cutoff is equivalent to its greatest value.
        // Keep checked conversion for identities, revisions and stored times.
        let before = i64::try_from(terminal_before_unix_ms).unwrap_or(i64::MAX);
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        let rows = sqlx::query(
            "SELECT l.scope_id, l.operation_id, l.semantic_digest,
                    l.predecessor_operation_id, l.destination, l.payload_digest,
                    l.terminal_outcome, l.terminal_evidence_digest
             FROM operation_ledger l
             JOIN cross_owner_outbox o ON o.scope_id = l.scope_id AND o.operation_id = l.operation_id
             WHERE l.terminal_at_ms IS NOT NULL AND l.terminal_at_ms <= ?
               AND o.state IN ('acked', 'indeterminate', 'quarantined')
             ORDER BY l.terminal_at_ms, l.operation_id LIMIT ?",
        )
        .bind(before)
        .bind(i64::from(limit))
        .fetch_all(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        for row in &rows {
            let scope: String = row.try_get("scope_id").map_err(sqlx_error)?;
            let operation_id: String = row.try_get("operation_id").map_err(sqlx_error)?;
            let semantic: Vec<u8> = row.try_get("semantic_digest").map_err(sqlx_error)?;
            let predecessor: Option<String> = row
                .try_get("predecessor_operation_id")
                .map_err(sqlx_error)?;
            let destination: String = row.try_get("destination").map_err(sqlx_error)?;
            let payload: Vec<u8> = row.try_get("payload_digest").map_err(sqlx_error)?;
            let outcome: String = row.try_get("terminal_outcome").map_err(sqlx_error)?;
            let evidence: Vec<u8> = row
                .try_get("terminal_evidence_digest")
                .map_err(sqlx_error)?;
            sqlx::query(
                "INSERT INTO operation_tombstones (
                    scope_id, operation_id, semantic_digest, destination, payload_digest,
                    terminal_outcome, terminal_evidence_digest, retired_at_ms
                 ) VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING",
            )
            .bind(&scope)
            .bind(&operation_id)
            .bind(&semantic)
            .bind(&destination)
            .bind(&payload)
            .bind(&outcome)
            .bind(&evidence)
            .bind(now)
            .execute(&mut *tx)
            .await
            .map_err(sqlx_error)?;
            sqlx::query(
                "INSERT INTO operation_tombstone_semantics (
                    scope_id, operation_id, predecessor_operation_id, predecessor_known
                 ) VALUES (?, ?, ?, 1) ON CONFLICT DO NOTHING",
            )
            .bind(&scope)
            .bind(&operation_id)
            .bind(&predecessor)
            .execute(&mut *tx)
            .await
            .map_err(sqlx_error)?;
            verify_tombstone_tx(
                &mut tx,
                ExpectedTombstone {
                    scope_id: &scope,
                    operation_id: &operation_id,
                    semantic_digest: &semantic,
                    predecessor: predecessor.as_deref(),
                    destination: &destination,
                    payload_digest: &payload,
                    outcome: &outcome,
                    evidence: &evidence,
                },
            )
            .await?;
            sqlx::query("DELETE FROM cross_owner_outbox WHERE scope_id = ? AND operation_id = ?")
                .bind(&scope)
                .bind(&operation_id)
                .execute(&mut *tx)
                .await
                .map_err(sqlx_error)?;
            sqlx::query("DELETE FROM operation_ledger WHERE scope_id = ? AND operation_id = ?")
                .bind(&scope)
                .bind(&operation_id)
                .execute(&mut *tx)
                .await
                .map_err(sqlx_error)?;
        }
        tx.commit().await.map_err(sqlx_error)?;
        u32::try_from(rows.len()).map_err(|_| DurableOperationError::Capacity)
    }

    /// Archive at most one bounded group with fully retained semantic fields.
    ///
    /// Legacy tombstones whose predecessor was never stored remain permanent
    /// anti-resurrection records. They are not assigned a fabricated predecessor
    /// and are not included in a verified archive segment. None means no eligible
    /// fully reconstructible entries, not that all legacy history was verified.
    pub async fn archive_tombstones(
        &self,
        retired_before_unix_ms: u64,
        limit: u32,
    ) -> Result<Option<OperationArchiveSegment>, DurableOperationError> {
        if limit == 0 || limit > MAX_DURABLE_CLAIM_BATCH {
            return Err(DurableOperationError::Invalid("archive limit"));
        }
        let before = i64::try_from(retired_before_unix_ms).unwrap_or(i64::MAX);
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        let rows = sqlx::query(
            "SELECT t.scope_id, t.operation_id, t.semantic_digest,
                    s.predecessor_operation_id, s.predecessor_known, t.destination, t.payload_digest,
                    t.terminal_outcome, t.terminal_evidence_digest, t.retired_at_ms
             FROM operation_tombstones t
             JOIN operation_tombstone_semantics s
               ON s.scope_id = t.scope_id AND s.operation_id = t.operation_id
             LEFT JOIN operation_tombstone_segment_membership m
               ON m.scope_id = t.scope_id AND m.operation_id = t.operation_id
             WHERE m.operation_id IS NULL AND s.predecessor_known = 1
               AND t.retired_at_ms <= ?
             ORDER BY t.retired_at_ms, t.scope_id, t.operation_id
             LIMIT ?",
        )
        .bind(before)
        .bind(i64::from(limit))
        .fetch_all(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        if rows.is_empty() {
            tx.commit().await.map_err(sqlx_error)?;
            return Ok(None);
        }
        let mut entries = Vec::with_capacity(rows.len());
        for row in &rows {
            entries.push(decode_archived_tombstone(row)?);
        }
        let retired_from = entries
            .first()
            .map(|entry| entry.retired_at_unix_ms)
            .ok_or(DurableOperationError::Capacity)?;
        let retired_through = entries
            .last()
            .map(|entry| entry.retired_at_unix_ms)
            .ok_or(DurableOperationError::Capacity)?;
        if to_u64(now)? < retired_through {
            return Err(DurableOperationError::ClockRollback);
        }
        let segment_digest = archive_segment_digest(&entries)?;
        let entry_count =
            u32::try_from(entries.len()).map_err(|_| DurableOperationError::Capacity)?;
        sqlx::query(
            "INSERT INTO operation_tombstone_segments (
                segment_digest, format_version, entry_count, retired_from_ms,
                retired_through_ms, created_at_ms
             ) VALUES (?, 1, ?, ?, ?, ?)",
        )
        .bind(segment_digest.as_array().as_slice())
        .bind(i64::from(entry_count))
        .bind(to_i64(retired_from)?)
        .bind(to_i64(retired_through)?)
        .bind(now)
        .execute(&mut *tx)
        .await
        .map_err(sqlx_error)?;
        for (ordinal, entry) in entries.iter().enumerate() {
            sqlx::query(
                "INSERT INTO operation_tombstone_segment_membership (
                    scope_id, operation_id, segment_digest, ordinal
                 ) VALUES (?, ?, ?, ?)",
            )
            .bind(entry.scope_id.as_str())
            .bind(entry.operation_id.as_str())
            .bind(segment_digest.as_array().as_slice())
            .bind(i64::try_from(ordinal).map_err(|_| DurableOperationError::Capacity)?)
            .execute(&mut *tx)
            .await
            .map_err(sqlx_error)?;
        }
        tx.commit().await.map_err(sqlx_error)?;
        Ok(Some(OperationArchiveSegment {
            segment_digest,
            entry_count,
            retired_from_unix_ms: retired_from,
            retired_through_unix_ms: retired_through,
            created_at_unix_ms: to_u64(now)?,
        }))
    }

    /// Resolve an authoritative destination dedupe receipt as terminal applied
    /// evidence. Absence is deliberately not treated as `NotApplied` here.
    pub async fn reconcile_destination_receipt(
        &self,
        receipt: &DestinationApplyReceipt,
        observer_id: StableId,
        observer_generation: Generation,
    ) -> Result<DurableOperationRecord, DurableOperationError> {
        if receipt.outcome_digest.is_zero() {
            return Err(DurableOperationError::Invalid("destination outcome digest"));
        }
        self.observe_terminal(
            &receipt.identity.scope_id,
            &receipt.identity.operation_id,
            &ReconciliationReceiptV1 {
                outcome: ReconciliationOutcome::Applied,
                evidence_digest: receipt.outcome_digest,
                observer_id,
                observer_generation,
            },
        )
        .await
    }

    pub async fn recover_expired_leases(&self) -> Result<(), DurableOperationError> {
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(sqlx_error)?;
        let now = now_millis()?;
        ensure_clock_not_behind(&mut tx, now).await?;
        recover_expired_leases_tx(&mut tx, now).await?;
        tx.commit().await.map_err(sqlx_error)
    }
}

pub struct AuthorizedDispatch {
    authority: FinalUseAuthority,
    binding: FinalUseBinding,
    claim: DispatchClaim,
    token: Option<VerifiedUseToken>,
}

impl AuthorizedDispatch {
    pub fn claim(&self) -> &DispatchClaim {
        &self.claim
    }

    pub fn binding(&self) -> &FinalUseBinding {
        &self.binding
    }

    fn enter<T>(
        mut self,
        effect: impl FnOnce(&OperationIntentV1) -> DispatchEffect<T>,
    ) -> Result<DispatchEffect<T>, DurableOperationError> {
        let token = self.token.take().ok_or(DurableOperationError::Unavailable(
            "final-use token already consumed".to_owned(),
        ))?;
        self.authority
            .with_verified_effect(token, &self.binding, || effect(&self.claim.intent))
            .map_err(DurableOperationError::Authority)
    }
}

async fn record_dispatch_tx(
    tx: &mut Transaction<'_, Sqlite>,
    claim: &DispatchClaim,
    dispatch_digest: Digest32,
    now: i64,
) -> Result<DurableOperationRecord, DurableOperationError> {
    let operation = load_operation_tx(tx, &claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    if operation.state == DurableOperationState::Dispatched
        && operation.dispatch_digest == Some(dispatch_digest)
    {
        return Ok(operation);
    }
    if operation.state != DurableOperationState::Dispatching {
        return Err(DurableOperationError::InvalidTransition {
            from: operation.state,
            to: "dispatched",
        });
    }
    let revision = next_revision(operation.revision)?;
    sqlx::query(
        "UPDATE operation_ledger SET state = 'dispatched', dispatch_digest = ?,
         revision = ?, updated_at_ms = ? WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(dispatch_digest.as_array().as_slice())
    .bind(to_i64(revision)?)
    .bind(now)
    .bind(claim.intent.scope_id.as_str())
    .bind(claim.intent.operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    let operation = load_operation_tx(tx, &claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    Ok(operation)
}

async fn acknowledge_outbox_tx(
    tx: &mut Transaction<'_, Sqlite>,
    claim: &DispatchClaim,
    acknowledgement_digest: Digest32,
    now: i64,
) -> Result<(), DurableOperationError> {
    let operation = load_operation_tx(tx, &claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    if operation.state != DurableOperationState::Dispatched {
        return Err(DurableOperationError::InvalidTransition {
            from: operation.state,
            to: "outbox_acknowledged",
        });
    }
    let fence = claim
        .fence
        .checked_add(1)
        .ok_or(DurableOperationError::Capacity)?;
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'acked', fence = ?, worker_id = NULL,
         lease_until_ms = NULL, acknowledgement_digest = ?, updated_at_ms = ?, terminal_at_ms = ?
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(to_i64(fence)?)
    .bind(acknowledgement_digest.as_array().as_slice())
    .bind(now)
    .bind(now)
    .bind(claim.intent.destination.as_str())
    .bind(claim.intent.scope_id.as_str())
    .bind(claim.intent.operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    Ok(())
}

async fn mark_indeterminate_tx(
    tx: &mut Transaction<'_, Sqlite>,
    claim: &DispatchClaim,
    operation: DurableOperationRecord,
    reason_digest: Digest32,
    now: i64,
) -> Result<DurableOperationRecord, DurableOperationError> {
    if reason_digest.is_zero() {
        return Err(DurableOperationError::Invalid("indeterminate digest"));
    }
    if !matches!(
        operation.state,
        DurableOperationState::Dispatching | DurableOperationState::Dispatched
    ) {
        return Err(DurableOperationError::InvalidTransition {
            from: operation.state,
            to: "indeterminate",
        });
    }
    let revision = next_revision(operation.revision)?;
    let fence = claim
        .fence
        .checked_add(1)
        .ok_or(DurableOperationError::Capacity)?;
    sqlx::query(
        "UPDATE operation_ledger SET state = 'indeterminate', indeterminate_digest = ?,
         revision = ?, updated_at_ms = ? WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(reason_digest.as_array().as_slice())
    .bind(to_i64(revision)?)
    .bind(now)
    .bind(claim.intent.scope_id.as_str())
    .bind(claim.intent.operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'indeterminate', fence = ?, worker_id = NULL,
         lease_until_ms = NULL, updated_at_ms = ?, terminal_at_ms = ?
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(to_i64(fence)?)
    .bind(now)
    .bind(now)
    .bind(claim.intent.destination.as_str())
    .bind(claim.intent.scope_id.as_str())
    .bind(claim.intent.operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    let operation = load_operation_tx(tx, &claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    Ok(operation)
}

fn validated_retry_ms(
    reason_digest: Digest32,
    retry_after: Duration,
) -> Result<u64, DurableOperationError> {
    if reason_digest.is_zero() {
        return Err(DurableOperationError::Invalid(
            "not-dispatched reason digest",
        ));
    }
    let retry_ms = u64::try_from(retry_after.as_millis())
        .map_err(|_| DurableOperationError::Invalid("retry duration"))?;
    if retry_ms > MAX_DURABLE_LEASE_MS {
        return Err(DurableOperationError::Invalid("retry duration"));
    }
    Ok(retry_ms)
}

async fn release_not_dispatched_tx(
    tx: &mut Transaction<'_, Sqlite>,
    claim: &DispatchClaim,
    retry_ms: u64,
    now: i64,
) -> Result<(), DurableOperationError> {
    let next_eligible = now
        .checked_add(i64::try_from(retry_ms).map_err(|_| DurableOperationError::Capacity)?)
        .ok_or(DurableOperationError::Capacity)?;
    let operation = load_operation_tx(tx, &claim.intent.scope_id, &claim.intent.operation_id)
        .await?
        .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    if operation.state != DurableOperationState::Dispatching {
        return Err(DurableOperationError::InvalidTransition {
            from: operation.state,
            to: "prepared",
        });
    }
    let revision = next_revision(operation.revision)?;
    let fence = claim
        .fence
        .checked_add(1)
        .ok_or(DurableOperationError::Capacity)?;
    sqlx::query(
        "UPDATE operation_ledger SET state = 'prepared', authority_epoch = NULL,
         authority_digest = NULL, dispatch_digest = NULL, indeterminate_digest = NULL,
         revision = ?, writer_fence = ?, updated_at_ms = ?
         WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(to_i64(revision)?)
    .bind(to_i64(fence)?)
    .bind(now)
    .bind(claim.intent.scope_id.as_str())
    .bind(claim.intent.operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'queued', fence = ?, worker_id = NULL,
         lease_until_ms = NULL, next_eligible_at_ms = ?, updated_at_ms = ?
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(to_i64(fence)?)
    .bind(next_eligible)
    .bind(now)
    .bind(claim.intent.destination.as_str())
    .bind(claim.intent.scope_id.as_str())
    .bind(claim.intent.operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    Ok(())
}

async fn require_current_lease(
    tx: &mut Transaction<'_, Sqlite>,
    claim: &DispatchClaim,
    now: i64,
) -> Result<OutboxStatusV1, DurableOperationError> {
    let status = load_outbox_tx(
        tx,
        &claim.intent.destination,
        &claim.intent.scope_id,
        &claim.intent.operation_id,
    )
    .await?
    .ok_or_else(|| DurableOperationError::Missing(claim.intent.operation_id.clone()))?;
    if status.updated_at_unix_ms > to_u64(now)? {
        return Err(DurableOperationError::ClockRollback);
    }
    if status.state != DurableOutboxState::Leased
        || status.worker_id.as_ref() != Some(&claim.worker_id)
        || status.fence != claim.fence
        || status.intent.owner_generation != claim.owner_generation
        || status
            .lease_until_unix_ms
            .is_none_or(|until| until <= to_u64(now).unwrap_or(u64::MAX))
    {
        return Err(DurableOperationError::StaleLease);
    }
    // A valid lease must still name the exact durable operation it owns.
    if status.intent != claim.intent {
        return Err(DurableOperationError::Conflict(
            claim.intent.operation_id.clone(),
        ));
    }
    Ok(status)
}

async fn recover_expired_leases_tx(
    tx: &mut Transaction<'_, Sqlite>,
    now: i64,
) -> Result<(), DurableOperationError> {
    let unknown = Digest32::of_bytes(RECOVERY_UNKNOWN_DIGEST_DOMAIN);
    sqlx::query(
        "UPDATE operation_ledger SET state = 'indeterminate', indeterminate_digest = ?,
         revision = revision + 1, updated_at_ms = ?
         WHERE state IN ('dispatching', 'dispatched') AND EXISTS (
             SELECT 1 FROM cross_owner_outbox o
             WHERE o.scope_id = operation_ledger.scope_id
               AND o.operation_id = operation_ledger.operation_id
               AND o.state = 'leased' AND o.lease_until_ms <= ?)",
    )
    .bind(unknown.as_array().as_slice())
    .bind(now)
    .bind(now)
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'indeterminate', fence = fence + 1,
         worker_id = NULL, lease_until_ms = NULL, updated_at_ms = ?, terminal_at_ms = ?
         WHERE state = 'leased' AND lease_until_ms <= ? AND EXISTS (
             SELECT 1 FROM operation_ledger l
             WHERE l.scope_id = cross_owner_outbox.scope_id
               AND l.operation_id = cross_owner_outbox.operation_id
               AND l.state = 'indeterminate')",
    )
    .bind(now)
    .bind(now)
    .bind(now)
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'queued', fence = fence + 1,
         worker_id = NULL, lease_until_ms = NULL, next_eligible_at_ms = ?, updated_at_ms = ?
         WHERE state = 'leased' AND lease_until_ms <= ? AND EXISTS (
             SELECT 1 FROM operation_ledger l
             WHERE l.scope_id = cross_owner_outbox.scope_id
               AND l.operation_id = cross_owner_outbox.operation_id
               AND l.state = 'prepared')",
    )
    .bind(now)
    .bind(now)
    .bind(now)
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    Ok(())
}

async fn quarantine_attempt_limit_tx(
    tx: &mut Transaction<'_, Sqlite>,
    destination: &StableId,
    scope: &StableId,
    operation_id: &StableId,
    now: i64,
) -> Result<(), DurableOperationError> {
    let evidence = Digest32::of_bytes(b"hepta.kernel.operations.attempt-limit.v1\0");
    let observer = "kernel.operations:attempt-limit";
    let generation = sqlx::query_scalar::<_, Vec<u8>>(
        "SELECT owner_generation FROM operation_ledger WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(scope.as_str())
    .bind(operation_id.as_str())
    .fetch_one(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    sqlx::query(
        "UPDATE operation_ledger SET state = 'quarantined', terminal_outcome = 'quarantined',
         terminal_evidence_digest = ?, terminal_observer_id = ?, terminal_observer_generation = ?,
         revision = revision + 1, updated_at_ms = ?, terminal_at_ms = ?
         WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(evidence.as_array().as_slice())
    .bind(observer)
    .bind(generation)
    .bind(now)
    .bind(now)
    .bind(scope.as_str())
    .bind(operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    sqlx::query(
        "UPDATE cross_owner_outbox SET state = 'quarantined', fence = fence + 1,
         worker_id = NULL, lease_until_ms = NULL, updated_at_ms = ?, terminal_at_ms = ?
         WHERE destination = ? AND scope_id = ? AND operation_id = ?",
    )
    .bind(now)
    .bind(now)
    .bind(destination.as_str())
    .bind(scope.as_str())
    .bind(operation_id.as_str())
    .execute(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    Ok(())
}

async fn tombstone_exists(
    tx: &mut Transaction<'_, Sqlite>,
    intent: &OperationIntentV1,
    semantic_digest: Digest32,
) -> Result<bool, DurableOperationError> {
    let row = sqlx::query(
        "SELECT semantic_digest FROM operation_tombstones WHERE scope_id = ? AND operation_id = ?",
    )
    .bind(intent.scope_id.as_str())
    .bind(intent.operation_id.as_str())
    .fetch_optional(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    let Some(row) = row else {
        return Ok(false);
    };
    let existing = decode_digest(row.try_get("semantic_digest").map_err(sqlx_error)?)?;
    if existing != semantic_digest {
        return Err(DurableOperationError::Conflict(intent.operation_id.clone()));
    }
    Ok(true)
}

async fn load_operation_tx(
    tx: &mut Transaction<'_, Sqlite>,
    scope_id: &StableId,
    operation_id: &StableId,
) -> Result<Option<DurableOperationRecord>, DurableOperationError> {
    sqlx::query(OPERATION_SELECT)
        .bind(scope_id.as_str())
        .bind(operation_id.as_str())
        .fetch_optional(&mut **tx)
        .await
        .map_err(sqlx_error)?
        .map(|row| decode_operation(&row))
        .transpose()
}

async fn load_outbox_tx(
    tx: &mut Transaction<'_, Sqlite>,
    destination: &StableId,
    scope_id: &StableId,
    operation_id: &StableId,
) -> Result<Option<OutboxStatusV1>, DurableOperationError> {
    let row = sqlx::query(OUTBOX_SELECT)
        .bind(destination.as_str())
        .bind(scope_id.as_str())
        .bind(operation_id.as_str())
        .fetch_optional(&mut **tx)
        .await
        .map_err(sqlx_error)?;
    let Some(row) = row else {
        return Ok(None);
    };
    let operation = load_operation_tx(tx, scope_id, operation_id)
        .await?
        .ok_or_else(|| DurableOperationError::Missing(operation_id.clone()))?;
    Ok(Some(decode_outbox(&row, &operation)?))
}

fn decode_operation(
    row: &sqlx::sqlite::SqliteRow,
) -> Result<DurableOperationRecord, DurableOperationError> {
    let scope_id = parse_id(row.try_get("scope_id").map_err(sqlx_error)?)?;
    let operation_id = parse_id(row.try_get("operation_id").map_err(sqlx_error)?)?;
    let expected_predecessor = row
        .try_get::<Option<String>, _>("predecessor_operation_id")
        .map_err(sqlx_error)?
        .map(parse_id)
        .transpose()?;
    let destination = parse_id(row.try_get("destination").map_err(sqlx_error)?)?;
    let payload_digest = decode_digest(row.try_get("payload_digest").map_err(sqlx_error)?)?;
    let owner_generation = decode_generation(row.try_get("owner_generation").map_err(sqlx_error)?)?;
    let state_text: String = row.try_get("state").map_err(sqlx_error)?;
    let terminal_outcome = row
        .try_get::<Option<String>, _>("terminal_outcome")
        .map_err(sqlx_error)?
        .map(|value| parse_outcome(&value))
        .transpose()?;
    let intent = OperationIntentV1 {
        scope_id,
        operation_id,
        expected_predecessor,
        destination,
        payload_digest,
        owner_generation,
    };
    intent.validate().map_err(|_| {
        DurableOperationError::Corrupt("invalid stored operation intent".to_owned())
    })?;
    if intent.expected_predecessor.as_ref() == Some(&intent.operation_id) {
        return Err(DurableOperationError::Corrupt(
            "stored operation has a self predecessor".to_owned(),
        ));
    }
    let record = DurableOperationRecord {
        semantic_digest: decode_digest(row.try_get("semantic_digest").map_err(sqlx_error)?)?,
        intent,
        revision: to_u64(row.try_get("revision").map_err(sqlx_error)?)?,
        writer_fence: to_u64(row.try_get("writer_fence").map_err(sqlx_error)?)?,
        state: DurableOperationState::parse(&state_text)?,
        authority_epoch: row
            .try_get::<Option<Vec<u8>>, _>("authority_epoch")
            .map_err(sqlx_error)?
            .map(decode_u64)
            .transpose()?,
        authority_digest: row
            .try_get::<Option<Vec<u8>>, _>("authority_digest")
            .map_err(sqlx_error)?
            .map(decode_digest)
            .transpose()?,
        dispatch_digest: row
            .try_get::<Option<Vec<u8>>, _>("dispatch_digest")
            .map_err(sqlx_error)?
            .map(decode_digest)
            .transpose()?,
        indeterminate_digest: row
            .try_get::<Option<Vec<u8>>, _>("indeterminate_digest")
            .map_err(sqlx_error)?
            .map(decode_digest)
            .transpose()?,
        terminal_outcome,
        terminal_evidence_digest: row
            .try_get::<Option<Vec<u8>>, _>("terminal_evidence_digest")
            .map_err(sqlx_error)?
            .map(decode_digest)
            .transpose()?,
        terminal_observer_id: row
            .try_get::<Option<String>, _>("terminal_observer_id")
            .map_err(sqlx_error)?
            .map(parse_id)
            .transpose()?,
        terminal_observer_generation: row
            .try_get::<Option<Vec<u8>>, _>("terminal_observer_generation")
            .map_err(sqlx_error)?
            .map(decode_generation)
            .transpose()?,
        created_at_unix_ms: to_u64(row.try_get("created_at_ms").map_err(sqlx_error)?)?,
        updated_at_unix_ms: to_u64(row.try_get("updated_at_ms").map_err(sqlx_error)?)?,
        terminal_at_unix_ms: row
            .try_get::<Option<i64>, _>("terminal_at_ms")
            .map_err(sqlx_error)?
            .map(to_u64)
            .transpose()?,
    };
    validate_operation_record(&record)?;
    Ok(record)
}

fn decode_outbox(
    row: &sqlx::sqlite::SqliteRow,
    operation: &DurableOperationRecord,
) -> Result<OutboxStatusV1, DurableOperationError> {
    let destination = parse_id(row.try_get("destination").map_err(sqlx_error)?)?;
    let scope_id = parse_id(row.try_get("scope_id").map_err(sqlx_error)?)?;
    let operation_id = parse_id(row.try_get("operation_id").map_err(sqlx_error)?)?;
    let payload_digest = decode_digest(row.try_get("payload_digest").map_err(sqlx_error)?)?;
    let owner_generation = decode_generation(row.try_get("owner_generation").map_err(sqlx_error)?)?;
    if destination != operation.intent.destination
        || scope_id != operation.intent.scope_id
        || operation_id != operation.intent.operation_id
        || payload_digest != operation.intent.payload_digest
        || owner_generation != operation.intent.owner_generation
    {
        return Err(DurableOperationError::Corrupt(format!(
            "outbox identity disagrees with operation {}",
            operation.intent.operation_id
        )));
    }
    let state_text: String = row.try_get("state").map_err(sqlx_error)?;
    let status = OutboxStatusV1 {
        intent: operation.intent.clone(),
        state: DurableOutboxState::parse(&state_text)?,
        fence: to_u64(row.try_get("fence").map_err(sqlx_error)?)?,
        attempts: to_u32(row.try_get("attempts").map_err(sqlx_error)?)?,
        worker_id: row
            .try_get::<Option<String>, _>("worker_id")
            .map_err(sqlx_error)?
            .map(parse_id)
            .transpose()?,
        lease_until_unix_ms: row
            .try_get::<Option<i64>, _>("lease_until_ms")
            .map_err(sqlx_error)?
            .map(to_u64)
            .transpose()?,
        next_eligible_unix_ms: to_u64(row.try_get("next_eligible_at_ms").map_err(sqlx_error)?)?,
        acknowledgement_digest: row
            .try_get::<Option<Vec<u8>>, _>("acknowledgement_digest")
            .map_err(sqlx_error)?
            .map(decode_digest)
            .transpose()?,
        created_at_unix_ms: to_u64(row.try_get("created_at_ms").map_err(sqlx_error)?)?,
        updated_at_unix_ms: to_u64(row.try_get("updated_at_ms").map_err(sqlx_error)?)?,
        terminal_at_unix_ms: row
            .try_get::<Option<i64>, _>("terminal_at_ms")
            .map_err(sqlx_error)?
            .map(to_u64)
            .transpose()?,
    };
    Ok(status)
}

async fn verify_store(pool: &SqlitePool) -> Result<(), DurableOperationError> {
    verify_quick_check(pool).await?;
    verify_migration_lineage(pool).await?;
    verify_source_schema(pool).await?;
    let foreign_key_rows = sqlx::query("PRAGMA foreign_key_check")
        .fetch_all(pool)
        .await
        .map_err(sqlx_error)?;
    if !foreign_key_rows.is_empty() {
        return Err(DurableOperationError::Corrupt(
            "foreign key check failed".to_owned(),
        ));
    }
    let mut tx = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(sqlx_error)?;
    verify_source_data(&mut tx).await?;
    tx.commit().await.map_err(sqlx_error)
}

async fn verify_quick_check(pool: &SqlitePool) -> Result<(), DurableOperationError> {
    let rows: Vec<String> = sqlx::query_scalar("PRAGMA quick_check")
        .fetch_all(pool)
        .await
        .map_err(sqlx_error)?;
    if rows.as_slice() != ["ok"] {
        return Err(DurableOperationError::Corrupt(format!(
            "sqlite quick_check failed: {}",
            rows.join("; ")
        )));
    }
    Ok(())
}

pub(super) async fn ensure_clock_not_behind(
    tx: &mut Transaction<'_, Sqlite>,
    now: i64,
) -> Result<(), DurableOperationError> {
    let latest: Option<i64> = sqlx::query_scalar(
        "SELECT MAX(updated_at_ms) FROM operation_ledger WHERE terminal_at_ms IS NULL",
    )
    .fetch_one(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    if latest.is_some_and(|value| value > now) {
        return Err(DurableOperationError::ClockRollback);
    }
    Ok(())
}

async fn count_outbox(pool: &SqlitePool, state: &str) -> Result<i64, DurableOperationError> {
    sqlx::query_scalar("SELECT COUNT(*) FROM cross_owner_outbox WHERE state = ?")
        .bind(state)
        .fetch_one(pool)
        .await
        .map_err(sqlx_error)
}

pub(super) fn validate_lease(lease: Duration) -> Result<u64, DurableOperationError> {
    let millis = u64::try_from(lease.as_millis())
        .map_err(|_| DurableOperationError::Invalid("lease duration"))?;
    if !(1..=MAX_DURABLE_LEASE_MS).contains(&millis) {
        return Err(DurableOperationError::Invalid("lease duration"));
    }
    Ok(millis)
}

fn next_revision(revision: u64) -> Result<u64, DurableOperationError> {
    revision
        .checked_add(1)
        .ok_or(DurableOperationError::Capacity)
}

pub(super) fn now_millis() -> Result<i64, DurableOperationError> {
    let millis = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|error| DurableOperationError::Unavailable(error.to_string()))?
        .as_millis();
    i64::try_from(millis).map_err(|_| DurableOperationError::Capacity)
}

fn encode_u64(value: u64) -> Vec<u8> {
    value.to_be_bytes().to_vec()
}

fn decode_u64(value: Vec<u8>) -> Result<u64, DurableOperationError> {
    let bytes: [u8; 8] = value
        .try_into()
        .map_err(|_| DurableOperationError::Corrupt("invalid u64 width".to_owned()))?;
    Ok(u64::from_be_bytes(bytes))
}

fn decode_generation(value: Vec<u8>) -> Result<Generation, DurableOperationError> {
    Generation::new(decode_u64(value)?)
        .map_err(|error| DurableOperationError::Corrupt(error.to_string()))
}

fn decode_digest(value: Vec<u8>) -> Result<Digest32, DurableOperationError> {
    let bytes: [u8; 32] = value
        .try_into()
        .map_err(|_| DurableOperationError::Corrupt("invalid digest width".to_owned()))?;
    Ok(Digest32::from_array(bytes))
}

fn parse_id(value: String) -> Result<StableId, DurableOperationError> {
    StableId::new(value).map_err(|error| DurableOperationError::Corrupt(error.to_string()))
}

fn parse_outcome(value: &str) -> Result<ReconciliationOutcome, DurableOperationError> {
    match value {
        "applied" => Ok(ReconciliationOutcome::Applied),
        "not_applied" => Ok(ReconciliationOutcome::NotApplied),
        "quarantined" => Ok(ReconciliationOutcome::Quarantined),
        _ => Err(DurableOperationError::Corrupt(format!(
            "unknown terminal outcome {value}"
        ))),
    }
}

fn to_u64(value: i64) -> Result<u64, DurableOperationError> {
    u64::try_from(value).map_err(|_| DurableOperationError::Corrupt("negative integer".to_owned()))
}

fn to_u32(value: i64) -> Result<u32, DurableOperationError> {
    u32::try_from(value).map_err(|_| DurableOperationError::Corrupt("invalid u32".to_owned()))
}

fn to_i64(value: u64) -> Result<i64, DurableOperationError> {
    i64::try_from(value).map_err(|_| DurableOperationError::Capacity)
}

fn sqlx_error(error: sqlx::Error) -> DurableOperationError {
    DurableOperationError::Unavailable(error.to_string())
}

#[cfg(test)]
#[path = "durable_store_tests.rs"]
mod tests;

#[derive(Clone)]
struct ArchivedTombstone {
    scope_id: StableId,
    operation_id: StableId,
    semantic_digest: Digest32,
    expected_predecessor: Option<StableId>,
    predecessor_known: bool,
    destination: StableId,
    payload_digest: Digest32,
    terminal_outcome: ReconciliationOutcome,
    terminal_evidence_digest: Digest32,
    retired_at_unix_ms: u64,
}

struct ExpectedTombstone<'a> {
    scope_id: &'a str,
    operation_id: &'a str,
    semantic_digest: &'a [u8],
    predecessor: Option<&'a str>,
    destination: &'a str,
    payload_digest: &'a [u8],
    outcome: &'a str,
    evidence: &'a [u8],
}

async fn verify_tombstone_tx(
    tx: &mut Transaction<'_, Sqlite>,
    expected: ExpectedTombstone<'_>,
) -> Result<(), DurableOperationError> {
    let ExpectedTombstone {
        scope_id: expected_scope,
        operation_id: expected_operation_id,
        semantic_digest: expected_semantic,
        predecessor: expected_predecessor,
        destination: expected_destination,
        payload_digest: expected_payload,
        outcome: expected_outcome,
        evidence: expected_evidence,
    } = expected;
    let row = sqlx::query(
        "SELECT t.scope_id, t.operation_id, t.semantic_digest,
                s.predecessor_operation_id, s.predecessor_known, t.destination, t.payload_digest,
                t.terminal_outcome, t.terminal_evidence_digest, t.retired_at_ms
         FROM operation_tombstones t
         JOIN operation_tombstone_semantics s
           ON s.scope_id = t.scope_id AND s.operation_id = t.operation_id
         WHERE t.scope_id = ? AND t.operation_id = ?",
    )
    .bind(expected_scope)
    .bind(expected_operation_id)
    .fetch_optional(&mut **tx)
    .await
    .map_err(sqlx_error)?
    .ok_or_else(|| {
        DurableOperationError::Corrupt(format!(
            "tombstone {expected_scope}/{expected_operation_id} is missing its semantic row"
        ))
    })?;
    let stored_semantic: Vec<u8> = row.try_get("semantic_digest").map_err(sqlx_error)?;
    let stored_predecessor: Option<String> = row
        .try_get("predecessor_operation_id")
        .map_err(sqlx_error)?;
    let stored_destination: String = row.try_get("destination").map_err(sqlx_error)?;
    let stored_payload: Vec<u8> = row.try_get("payload_digest").map_err(sqlx_error)?;
    let stored_outcome: String = row.try_get("terminal_outcome").map_err(sqlx_error)?;
    let stored_evidence: Vec<u8> = row
        .try_get("terminal_evidence_digest")
        .map_err(sqlx_error)?;
    if row
        .try_get::<i64, _>("predecessor_known")
        .map_err(sqlx_error)?
        != 1
        || stored_semantic != expected_semantic
        || stored_predecessor.as_deref() != expected_predecessor
        || stored_destination != expected_destination
        || stored_payload != expected_payload
        || stored_outcome != expected_outcome
        || stored_evidence != expected_evidence
    {
        return Err(DurableOperationError::Corrupt(format!(
            "tombstone {expected_scope}/{expected_operation_id} conflicts with terminal source truth"
        )));
    }
    decode_archived_tombstone(&row).map(|_| ())
}

fn decode_archived_tombstone(
    row: &sqlx::sqlite::SqliteRow,
) -> Result<ArchivedTombstone, DurableOperationError> {
    let scope_id = parse_id(row.try_get("scope_id").map_err(sqlx_error)?)?;
    let operation_id = parse_id(row.try_get("operation_id").map_err(sqlx_error)?)?;
    let expected_predecessor = row
        .try_get::<Option<String>, _>("predecessor_operation_id")
        .map_err(sqlx_error)?
        .map(parse_id)
        .transpose()?;
    let predecessor_known = match row
        .try_get::<i64, _>("predecessor_known")
        .map_err(sqlx_error)?
    {
        0 => false,
        1 => true,
        _ => {
            return Err(DurableOperationError::Corrupt(
                "invalid legacy semantic marker".to_owned(),
            ));
        }
    };
    if !predecessor_known && expected_predecessor.is_some() {
        return Err(DurableOperationError::Corrupt(
            "legacy unknown predecessor must not carry a fabricated value".to_owned(),
        ));
    }
    if expected_predecessor.as_ref() == Some(&operation_id) {
        return Err(DurableOperationError::Corrupt(format!(
            "tombstone {scope_id}/{operation_id} has a self predecessor"
        )));
    }
    let destination = parse_id(row.try_get("destination").map_err(sqlx_error)?)?;
    let payload_digest = decode_digest(row.try_get("payload_digest").map_err(sqlx_error)?)?;
    if payload_digest.is_zero() {
        return Err(DurableOperationError::Corrupt(format!(
            "tombstone {scope_id}/{operation_id} has a zero payload digest"
        )));
    }
    let semantic_digest = decode_digest(row.try_get("semantic_digest").map_err(sqlx_error)?)?;
    let expected_semantic = standalone_semantic_digest(
        &scope_id,
        &operation_id,
        expected_predecessor.as_ref(),
        &destination,
        payload_digest,
    );
    if predecessor_known && semantic_digest != expected_semantic {
        return Err(DurableOperationError::Corrupt(format!(
            "tombstone {scope_id}/{operation_id} semantic digest does not match its stored fields"
        )));
    }
    let terminal_outcome_text: String = row.try_get("terminal_outcome").map_err(sqlx_error)?;
    let terminal_outcome = parse_outcome(&terminal_outcome_text)?;
    let terminal_evidence_digest = decode_digest(
        row.try_get("terminal_evidence_digest")
            .map_err(sqlx_error)?,
    )?;
    if terminal_evidence_digest.is_zero() {
        return Err(DurableOperationError::Corrupt(format!(
            "tombstone {scope_id}/{operation_id} has zero terminal evidence"
        )));
    }
    Ok(ArchivedTombstone {
        scope_id,
        operation_id,
        semantic_digest,
        expected_predecessor,
        predecessor_known,
        destination,
        payload_digest,
        terminal_outcome,
        terminal_evidence_digest,
        retired_at_unix_ms: to_u64(row.try_get("retired_at_ms").map_err(sqlx_error)?)?,
    })
}

fn archive_segment_digest(
    entries: &[ArchivedTombstone],
) -> Result<Digest32, DurableOperationError> {
    let mut bytes = b"hepta.kernel.operations.tombstone-archive-segment.v1\0".to_vec();
    bytes.extend_from_slice(
        &u32::try_from(entries.len())
            .map_err(|_| DurableOperationError::Capacity)?
            .to_be_bytes(),
    );
    for entry in entries {
        if !entry.predecessor_known {
            return Err(DurableOperationError::Invalid(
                "legacy semantic identity is not reconstructible",
            ));
        }
        push_archive_text(&mut bytes, entry.scope_id.as_str())?;
        push_archive_text(&mut bytes, entry.operation_id.as_str())?;
        bytes.extend_from_slice(entry.semantic_digest.as_array());
        match entry.expected_predecessor.as_ref() {
            Some(predecessor) => {
                bytes.push(1);
                push_archive_text(&mut bytes, predecessor.as_str())?;
            }
            None => bytes.push(0),
        }
        push_archive_text(&mut bytes, entry.destination.as_str())?;
        bytes.extend_from_slice(entry.payload_digest.as_array());
        bytes.push(match entry.terminal_outcome {
            ReconciliationOutcome::Applied => 0,
            ReconciliationOutcome::NotApplied => 1,
            ReconciliationOutcome::Quarantined => 2,
        });
        bytes.extend_from_slice(entry.terminal_evidence_digest.as_array());
        bytes.extend_from_slice(&entry.retired_at_unix_ms.to_be_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
}

fn push_archive_text(bytes: &mut Vec<u8>, value: &str) -> Result<(), DurableOperationError> {
    let length = u32::try_from(value.len()).map_err(|_| DurableOperationError::Capacity)?;
    bytes.extend_from_slice(&length.to_be_bytes());
    bytes.extend_from_slice(value.as_bytes());
    Ok(())
}

fn validate_operation_record(record: &DurableOperationRecord) -> Result<(), DurableOperationError> {
    if record.semantic_digest != record.intent.semantic_digest() {
        return Err(DurableOperationError::Corrupt(format!(
            "operation {} semantic digest does not match its stored fields",
            record.intent.operation_id
        )));
    }
    if record.revision == 0
        || record.updated_at_unix_ms < record.created_at_unix_ms
        || record
            .terminal_at_unix_ms
            .is_some_and(|terminal| terminal < record.created_at_unix_ms)
    {
        return Err(DurableOperationError::Corrupt(format!(
            "operation {} has invalid revision or timestamps",
            record.intent.operation_id
        )));
    }
    for (name, digest) in [
        ("authority", record.authority_digest),
        ("dispatch", record.dispatch_digest),
        ("indeterminate", record.indeterminate_digest),
        ("terminal evidence", record.terminal_evidence_digest),
    ] {
        if digest.is_some_and(Digest32::is_zero) {
            return Err(DurableOperationError::Corrupt(format!(
                "operation {} has a zero {name} digest",
                record.intent.operation_id
            )));
        }
    }
    let terminal_fields_complete = record.terminal_outcome.is_some()
        && record.terminal_evidence_digest.is_some()
        && record.terminal_observer_id.is_some()
        && record.terminal_observer_generation.is_some()
        && record.terminal_at_unix_ms.is_some();
    if record.state.is_terminal() != terminal_fields_complete {
        return Err(DurableOperationError::Corrupt(format!(
            "operation {} terminal fields disagree with state {:?}",
            record.intent.operation_id, record.state
        )));
    }
    if record.state.is_terminal()
        && record.terminal_outcome
            != Some(match record.state {
                DurableOperationState::Applied => ReconciliationOutcome::Applied,
                DurableOperationState::NotApplied => ReconciliationOutcome::NotApplied,
                DurableOperationState::Quarantined => ReconciliationOutcome::Quarantined,
                _ => unreachable!("terminal state checked above"),
            })
    {
        return Err(DurableOperationError::Corrupt(format!(
            "operation {} terminal outcome disagrees with terminal state",
            record.intent.operation_id
        )));
    }
    match record.state {
        DurableOperationState::Prepared => {
            if record.authority_epoch.is_some()
                || record.authority_digest.is_some()
                || record.dispatch_digest.is_some()
                || record.indeterminate_digest.is_some()
            {
                return Err(DurableOperationError::Corrupt(format!(
                    "prepared operation {} carries dispatch evidence",
                    record.intent.operation_id
                )));
            }
        }
        DurableOperationState::Dispatching => {
            if record.authority_epoch.is_none()
                || record.authority_digest.is_none()
                || record.dispatch_digest.is_some()
                || record.indeterminate_digest.is_some()
            {
                return Err(DurableOperationError::Corrupt(format!(
                    "dispatching operation {} has incomplete authority evidence",
                    record.intent.operation_id
                )));
            }
        }
        DurableOperationState::Dispatched => {
            if record.authority_epoch.is_none()
                || record.authority_digest.is_none()
                || record.dispatch_digest.is_none()
                || record.indeterminate_digest.is_some()
            {
                return Err(DurableOperationError::Corrupt(format!(
                    "dispatched operation {} has incomplete dispatch evidence",
                    record.intent.operation_id
                )));
            }
        }
        DurableOperationState::Indeterminate => {
            if record.indeterminate_digest.is_none() {
                return Err(DurableOperationError::Corrupt(format!(
                    "indeterminate operation {} lacks uncertainty evidence",
                    record.intent.operation_id
                )));
            }
        }
        DurableOperationState::Applied
        | DurableOperationState::NotApplied
        | DurableOperationState::Quarantined => {}
    }
    Ok(())
}

fn validate_outbox_status(
    status: &OutboxStatusV1,
    operation: &DurableOperationRecord,
) -> Result<(), DurableOperationError> {
    if status.attempts > MAX_DURABLE_OUTBOX_ATTEMPTS
        || status.fence < operation.writer_fence
        || status.updated_at_unix_ms < status.created_at_unix_ms
        || status.created_at_unix_ms != operation.created_at_unix_ms
        || status.acknowledgement_digest.is_some_and(Digest32::is_zero)
    {
        return Err(DurableOperationError::Corrupt(format!(
            "outbox metadata is invalid for operation {}",
            operation.intent.operation_id
        )));
    }
    let pair_is_legal = matches!(
        (operation.state, status.state),
        (
            DurableOperationState::Dispatched,
            DurableOutboxState::Leased
        ) | (DurableOperationState::Prepared, DurableOutboxState::Queued)
            | (DurableOperationState::Prepared, DurableOutboxState::Leased)
            | (
                DurableOperationState::Dispatching,
                DurableOutboxState::Leased
            )
            | (
                DurableOperationState::Dispatched,
                DurableOutboxState::Acknowledged
            )
            | (
                DurableOperationState::Indeterminate,
                DurableOutboxState::Indeterminate
            )
            | (
                DurableOperationState::Indeterminate,
                DurableOutboxState::Acknowledged
            )
            | (
                DurableOperationState::Applied,
                DurableOutboxState::Acknowledged
            )
            | (
                DurableOperationState::NotApplied,
                DurableOutboxState::Acknowledged
            )
            | (
                DurableOperationState::Quarantined,
                DurableOutboxState::Acknowledged
            )
            | (
                DurableOperationState::Quarantined,
                DurableOutboxState::Quarantined
            )
    );
    if !pair_is_legal {
        return Err(DurableOperationError::Corrupt(format!(
            "illegal operation/outbox state pair {:?}/{:?} for {}",
            operation.state, status.state, operation.intent.operation_id
        )));
    }
    match status.state {
        DurableOutboxState::Queued => {
            if status.worker_id.is_some()
                || status.lease_until_unix_ms.is_some()
                || status.terminal_at_unix_ms.is_some()
                || status.acknowledgement_digest.is_some()
            {
                return Err(DurableOperationError::Corrupt(
                    "queued outbox carries lease or terminal evidence".to_owned(),
                ));
            }
        }
        DurableOutboxState::Leased => {
            if status.worker_id.is_none()
                || status.lease_until_unix_ms.is_none()
                || status.terminal_at_unix_ms.is_some()
                || status.acknowledgement_digest.is_some()
            {
                return Err(DurableOperationError::Corrupt(
                    "leased outbox has incomplete lease metadata".to_owned(),
                ));
            }
        }
        DurableOutboxState::Acknowledged => {
            if status.worker_id.is_some()
                || status.lease_until_unix_ms.is_some()
                || status.terminal_at_unix_ms.is_none()
                || status.acknowledgement_digest.is_none()
            {
                return Err(DurableOperationError::Corrupt(
                    "acknowledged outbox has incomplete terminal metadata".to_owned(),
                ));
            }
        }
        DurableOutboxState::Indeterminate | DurableOutboxState::Quarantined => {
            if status.worker_id.is_some()
                || status.lease_until_unix_ms.is_some()
                || status.terminal_at_unix_ms.is_none()
                || status.acknowledgement_digest.is_some()
            {
                return Err(DurableOperationError::Corrupt(
                    "terminal outbox state carries invalid lease or acknowledgement metadata"
                        .to_owned(),
                ));
            }
        }
    }
    Ok(())
}

async fn verify_migration_lineage(pool: &SqlitePool) -> Result<(), DurableOperationError> {
    let rows = sqlx::query(
        "SELECT version, description, success, checksum FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await
    .map_err(sqlx_error)?;
    if rows.len() != MIGRATOR.migrations.len() {
        return Err(DurableOperationError::Corrupt(
            "migration ledger count does not match current lineage".to_owned(),
        ));
    }
    for (row, migration) in rows.iter().zip(MIGRATOR.migrations.iter()) {
        let version: i64 = row.try_get("version").map_err(sqlx_error)?;
        let description: String = row.try_get("description").map_err(sqlx_error)?;
        let success: bool = row.try_get("success").map_err(sqlx_error)?;
        let checksum: Vec<u8> = row.try_get("checksum").map_err(sqlx_error)?;
        if version != migration.version
            || description != migration.description.as_ref()
            || !success
            || checksum.as_slice() != migration.checksum.as_ref()
        {
            return Err(DurableOperationError::Corrupt(format!(
                "migration ledger entry {version} differs from current lineage"
            )));
        }
    }
    Ok(())
}

async fn verify_source_data(tx: &mut Transaction<'_, Sqlite>) -> Result<(), DurableOperationError> {
    verify_ledger_outbox_parity(tx).await?;
    verify_predecessor_edges(tx).await?;
    verify_operation_rows(tx).await?;
    verify_tombstone_rows(tx).await?;
    verify_archive_segments(tx).await
}

async fn verify_ledger_outbox_parity(
    tx: &mut Transaction<'_, Sqlite>,
) -> Result<(), DurableOperationError> {
    let missing_outbox = sqlx::query(
        "SELECT l.scope_id, l.operation_id
         FROM operation_ledger l
         LEFT JOIN cross_owner_outbox o
           ON o.scope_id = l.scope_id AND o.operation_id = l.operation_id
         WHERE o.operation_id IS NULL
         LIMIT 1",
    )
    .fetch_optional(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    if let Some(row) = missing_outbox {
        let scope: String = row.try_get("scope_id").map_err(sqlx_error)?;
        let operation: String = row.try_get("operation_id").map_err(sqlx_error)?;
        return Err(DurableOperationError::Corrupt(format!(
            "operation {scope}/{operation} has no outbox row"
        )));
    }
    let orphan_outbox = sqlx::query(
        "SELECT o.scope_id, o.operation_id
         FROM cross_owner_outbox o
         LEFT JOIN operation_ledger l
           ON l.scope_id = o.scope_id AND l.operation_id = o.operation_id
         WHERE l.operation_id IS NULL
         LIMIT 1",
    )
    .fetch_optional(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    if let Some(row) = orphan_outbox {
        let scope: String = row.try_get("scope_id").map_err(sqlx_error)?;
        let operation: String = row.try_get("operation_id").map_err(sqlx_error)?;
        return Err(DurableOperationError::Corrupt(format!(
            "outbox {scope}/{operation} has no operation row"
        )));
    }
    let duplicate_outbox = sqlx::query(
        "SELECT scope_id, operation_id, COUNT(*) AS row_count
         FROM cross_owner_outbox
         GROUP BY scope_id, operation_id
         HAVING COUNT(*) != 1
         LIMIT 1",
    )
    .fetch_optional(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    if let Some(row) = duplicate_outbox {
        let scope: String = row.try_get("scope_id").map_err(sqlx_error)?;
        let operation: String = row.try_get("operation_id").map_err(sqlx_error)?;
        let count: i64 = row.try_get("row_count").map_err(sqlx_error)?;
        return Err(DurableOperationError::Corrupt(format!(
            "operation {scope}/{operation} has {count} outbox rows"
        )));
    }
    let active_tombstone_collision = sqlx::query(
        "SELECT l.scope_id, l.operation_id
         FROM operation_ledger l
         JOIN operation_tombstones t
           ON t.scope_id = l.scope_id AND t.operation_id = l.operation_id
         LIMIT 1",
    )
    .fetch_optional(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    if let Some(row) = active_tombstone_collision {
        let scope: String = row.try_get("scope_id").map_err(sqlx_error)?;
        let operation: String = row.try_get("operation_id").map_err(sqlx_error)?;
        return Err(DurableOperationError::Corrupt(format!(
            "operation {scope}/{operation} exists in both active and retired identity sets"
        )));
    }
    let missing_semantics = sqlx::query(
        "SELECT t.scope_id, t.operation_id
         FROM operation_tombstones t
         LEFT JOIN operation_tombstone_semantics s
           ON s.scope_id = t.scope_id AND s.operation_id = t.operation_id
         WHERE s.operation_id IS NULL
         LIMIT 1",
    )
    .fetch_optional(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    if let Some(row) = missing_semantics {
        let scope: String = row.try_get("scope_id").map_err(sqlx_error)?;
        let operation: String = row.try_get("operation_id").map_err(sqlx_error)?;
        return Err(DurableOperationError::Corrupt(format!(
            "tombstone {scope}/{operation} has no semantic continuation row"
        )));
    }
    let orphan_semantics = sqlx::query(
        "SELECT s.scope_id, s.operation_id
         FROM operation_tombstone_semantics s
         LEFT JOIN operation_tombstones t
           ON t.scope_id = s.scope_id AND t.operation_id = s.operation_id
         WHERE t.operation_id IS NULL
         LIMIT 1",
    )
    .fetch_optional(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    if let Some(row) = orphan_semantics {
        let scope: String = row.try_get("scope_id").map_err(sqlx_error)?;
        let operation: String = row.try_get("operation_id").map_err(sqlx_error)?;
        return Err(DurableOperationError::Corrupt(format!(
            "tombstone semantics {scope}/{operation} has no tombstone"
        )));
    }
    Ok(())
}

async fn verify_predecessor_edges(
    tx: &mut Transaction<'_, Sqlite>,
) -> Result<(), DurableOperationError> {
    let invalid = sqlx::query(
        "SELECT child.scope_id, child.operation_id, child.predecessor_operation_id
         FROM operation_ledger child
         LEFT JOIN operation_ledger predecessor
           ON predecessor.scope_id = child.scope_id
          AND predecessor.operation_id = child.predecessor_operation_id
         LEFT JOIN operation_tombstones retired
           ON retired.scope_id = child.scope_id
          AND retired.operation_id = child.predecessor_operation_id
         WHERE child.predecessor_operation_id IS NOT NULL
           AND retired.operation_id IS NULL
           AND predecessor.operation_id IS NULL
         LIMIT 1",
    )
    .fetch_optional(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    if let Some(row) = invalid {
        let scope: String = row.try_get("scope_id").map_err(sqlx_error)?;
        let operation: String = row.try_get("operation_id").map_err(sqlx_error)?;
        let predecessor: String = row
            .try_get("predecessor_operation_id")
            .map_err(sqlx_error)?;
        return Err(DurableOperationError::Corrupt(format!(
            "operation {scope}/{operation} has missing predecessor {predecessor}"
        )));
    }
    let invalid_retired = sqlx::query(
        "SELECT child.scope_id, child.operation_id, child.predecessor_operation_id
         FROM operation_tombstone_semantics child
         LEFT JOIN operation_ledger predecessor
           ON predecessor.scope_id = child.scope_id
          AND predecessor.operation_id = child.predecessor_operation_id
         LEFT JOIN operation_tombstones retired
           ON retired.scope_id = child.scope_id
          AND retired.operation_id = child.predecessor_operation_id
         WHERE child.predecessor_operation_id IS NOT NULL
           AND retired.operation_id IS NULL
           AND predecessor.operation_id IS NULL
         LIMIT 1",
    )
    .fetch_optional(&mut **tx)
    .await
    .map_err(sqlx_error)?;
    if let Some(row) = invalid_retired {
        let scope: String = row.try_get("scope_id").map_err(sqlx_error)?;
        let operation: String = row.try_get("operation_id").map_err(sqlx_error)?;
        let predecessor: String = row
            .try_get("predecessor_operation_id")
            .map_err(sqlx_error)?;
        return Err(DurableOperationError::Corrupt(format!(
            "retired operation {scope}/{operation} has missing predecessor {predecessor}"
        )));
    }
    Ok(())
}

async fn verify_operation_rows(
    tx: &mut Transaction<'_, Sqlite>,
) -> Result<(), DurableOperationError> {
    let mut after: Option<(String, String)> = None;
    loop {
        let rows = match after.as_ref() {
            Some((scope, operation)) => sqlx::query(
                "SELECT scope_id, operation_id, semantic_digest, predecessor_operation_id,
                        destination, payload_digest, owner_generation, revision, writer_fence,
                        state, authority_epoch, authority_digest, dispatch_digest,
                        indeterminate_digest, terminal_outcome, terminal_evidence_digest,
                        terminal_observer_id, terminal_observer_generation,
                        created_at_ms, updated_at_ms, terminal_at_ms
                 FROM operation_ledger
                 WHERE scope_id > ? OR (scope_id = ? AND operation_id > ?)
                 ORDER BY scope_id, operation_id LIMIT 256",
            )
            .bind(scope)
            .bind(scope)
            .bind(operation)
            .fetch_all(&mut **tx)
            .await
            .map_err(sqlx_error)?,
            None => sqlx::query(
                "SELECT scope_id, operation_id, semantic_digest, predecessor_operation_id,
                        destination, payload_digest, owner_generation, revision, writer_fence,
                        state, authority_epoch, authority_digest, dispatch_digest,
                        indeterminate_digest, terminal_outcome, terminal_evidence_digest,
                        terminal_observer_id, terminal_observer_generation,
                        created_at_ms, updated_at_ms, terminal_at_ms
                 FROM operation_ledger
                 ORDER BY scope_id, operation_id LIMIT 256",
            )
            .fetch_all(&mut **tx)
            .await
            .map_err(sqlx_error)?,
        };
        if rows.is_empty() {
            return Ok(());
        }
        for row in &rows {
            let operation = decode_operation(row)?;
            let outbox = sqlx::query(OUTBOX_SELECT)
                .bind(operation.intent.destination.as_str())
                .bind(operation.intent.scope_id.as_str())
                .bind(operation.intent.operation_id.as_str())
                .fetch_optional(&mut **tx)
                .await
                .map_err(sqlx_error)?
                .ok_or_else(|| {
                    DurableOperationError::Corrupt(format!(
                        "operation {}/{} has no exact outbox identity",
                        operation.intent.scope_id, operation.intent.operation_id
                    ))
                })?;
            let status = decode_outbox(&outbox, &operation)?;
            validate_outbox_status(&status, &operation)?;
        }
        let last = rows.last().ok_or(DurableOperationError::Capacity)?;
        after = Some((
            last.try_get("scope_id").map_err(sqlx_error)?,
            last.try_get("operation_id").map_err(sqlx_error)?,
        ));
    }
}

async fn verify_tombstone_rows(
    tx: &mut Transaction<'_, Sqlite>,
) -> Result<(), DurableOperationError> {
    let mut after: Option<(String, String)> = None;
    loop {
        let rows = match after.as_ref() {
            Some((scope, operation)) => sqlx::query(
                "SELECT t.scope_id, t.operation_id, t.semantic_digest,
                        s.predecessor_operation_id, s.predecessor_known, t.destination, t.payload_digest,
                        t.terminal_outcome, t.terminal_evidence_digest, t.retired_at_ms
                 FROM operation_tombstones t
                 JOIN operation_tombstone_semantics s
                   ON s.scope_id = t.scope_id AND s.operation_id = t.operation_id
                 WHERE t.scope_id > ? OR (t.scope_id = ? AND t.operation_id > ?)
                 ORDER BY t.scope_id, t.operation_id LIMIT 256",
            )
            .bind(scope)
            .bind(scope)
            .bind(operation)
            .fetch_all(&mut **tx)
            .await
            .map_err(sqlx_error)?,
            None => sqlx::query(
                "SELECT t.scope_id, t.operation_id, t.semantic_digest,
                        s.predecessor_operation_id, s.predecessor_known, t.destination, t.payload_digest,
                        t.terminal_outcome, t.terminal_evidence_digest, t.retired_at_ms
                 FROM operation_tombstones t
                 JOIN operation_tombstone_semantics s
                   ON s.scope_id = t.scope_id AND s.operation_id = t.operation_id
                 ORDER BY t.scope_id, t.operation_id LIMIT 256",
            )
            .fetch_all(&mut **tx)
            .await
            .map_err(sqlx_error)?,
        };
        if rows.is_empty() {
            return Ok(());
        }
        for row in &rows {
            decode_archived_tombstone(row)?;
        }
        let last = rows.last().ok_or(DurableOperationError::Capacity)?;
        after = Some((
            last.try_get("scope_id").map_err(sqlx_error)?,
            last.try_get("operation_id").map_err(sqlx_error)?,
        ));
    }
}

async fn verify_archive_segments(
    tx: &mut Transaction<'_, Sqlite>,
) -> Result<(), DurableOperationError> {
    let mut after_digest: Option<Vec<u8>> = None;
    loop {
        let rows = match after_digest.as_ref() {
            Some(digest) => sqlx::query(
                "SELECT segment_digest, format_version, entry_count, retired_from_ms,
                        retired_through_ms, created_at_ms
                 FROM operation_tombstone_segments
                 WHERE segment_digest > ?
                 ORDER BY segment_digest LIMIT 128",
            )
            .bind(digest)
            .fetch_all(&mut **tx)
            .await
            .map_err(sqlx_error)?,
            None => sqlx::query(
                "SELECT segment_digest, format_version, entry_count, retired_from_ms,
                        retired_through_ms, created_at_ms
                 FROM operation_tombstone_segments
                 ORDER BY segment_digest LIMIT 128",
            )
            .fetch_all(&mut **tx)
            .await
            .map_err(sqlx_error)?,
        };
        if rows.is_empty() {
            return Ok(());
        }
        for row in &rows {
            let raw_segment_digest: Vec<u8> = row.try_get("segment_digest").map_err(sqlx_error)?;
            let segment_digest = decode_digest(raw_segment_digest.clone())?;
            let format_version: i64 = row.try_get("format_version").map_err(sqlx_error)?;
            let entry_count = to_u32(row.try_get("entry_count").map_err(sqlx_error)?)?;
            let retired_from = to_u64(row.try_get("retired_from_ms").map_err(sqlx_error)?)?;
            let retired_through = to_u64(row.try_get("retired_through_ms").map_err(sqlx_error)?)?;
            let created_at = to_u64(row.try_get("created_at_ms").map_err(sqlx_error)?)?;
            if format_version != 1
                || entry_count == 0
                || entry_count > MAX_DURABLE_CLAIM_BATCH
                || retired_through < retired_from
                || created_at < retired_through
            {
                return Err(DurableOperationError::Corrupt(format!(
                    "archive segment {segment_digest} has invalid metadata"
                )));
            }
            let membership = sqlx::query(
                "SELECT m.ordinal, t.scope_id, t.operation_id, t.semantic_digest,
                        s.predecessor_operation_id, s.predecessor_known, t.destination, t.payload_digest,
                        t.terminal_outcome, t.terminal_evidence_digest, t.retired_at_ms
                 FROM operation_tombstone_segment_membership m
                 JOIN operation_tombstones t
                   ON t.scope_id = m.scope_id AND t.operation_id = m.operation_id
                 JOIN operation_tombstone_semantics s
                   ON s.scope_id = t.scope_id AND s.operation_id = t.operation_id
                 WHERE m.segment_digest = ?
                 ORDER BY m.ordinal",
            )
            .bind(segment_digest.as_array().as_slice())
            .fetch_all(&mut **tx)
            .await
            .map_err(sqlx_error)?;
            if membership.len()
                != usize::try_from(entry_count).map_err(|_| DurableOperationError::Capacity)?
            {
                return Err(DurableOperationError::Corrupt(format!(
                    "archive segment {segment_digest} entry count disagrees with membership"
                )));
            }
            let mut entries = Vec::with_capacity(membership.len());
            for (expected_ordinal, member) in membership.iter().enumerate() {
                let ordinal = to_u64(member.try_get("ordinal").map_err(sqlx_error)?)?;
                if ordinal
                    != u64::try_from(expected_ordinal)
                        .map_err(|_| DurableOperationError::Capacity)?
                {
                    return Err(DurableOperationError::Corrupt(format!(
                        "archive segment {segment_digest} has non-contiguous ordinals"
                    )));
                }
                entries.push(decode_archived_tombstone(member)?);
            }
            let first = entries.first().ok_or_else(|| {
                DurableOperationError::Corrupt(format!(
                    "archive segment {segment_digest} has no members"
                ))
            })?;
            let last = entries.last().ok_or_else(|| {
                DurableOperationError::Corrupt(format!(
                    "archive segment {segment_digest} has no members"
                ))
            })?;
            if first.retired_at_unix_ms != retired_from
                || last.retired_at_unix_ms != retired_through
                || archive_segment_digest(&entries)? != segment_digest
            {
                return Err(DurableOperationError::Corrupt(format!(
                    "archive segment {segment_digest} digest or retirement bounds are invalid"
                )));
            }
            after_digest = Some(raw_segment_digest);
        }
        if rows.len() < 128 {
            return Ok(());
        }
    }
}

fn create_backup_staging_directory(parent: &Path) -> Result<PathBuf, DurableOperationError> {
    let stamp = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| DurableOperationError::ClockRollback)?
        .as_nanos();
    for attempt in 0..16 {
        let path = parent.join(format!(
            ".hepta-operations-backup-{}-{stamp}-{attempt}",
            std::process::id(),
        ));
        let mut builder = std::fs::DirBuilder::new();
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            builder.mode(/*mode*/ 0o700);
        }
        match builder.create(&path) {
            Ok(()) => return Ok(path),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => continue,
            Err(error) => return Err(DurableOperationError::Unavailable(error.to_string())),
        }
    }
    Err(DurableOperationError::Capacity)
}

#[cfg(test)]
#[path = "durable_store_constructor_tests.rs"]
mod constructor_tests;
