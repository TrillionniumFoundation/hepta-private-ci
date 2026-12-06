//! Fenced coordinator publication storage.

use super::*;

#[allow(clippy::too_many_arguments)]
pub(super) async fn reserve_publication_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    root: Digest32,
    manifest: Digest32,
    lease_token: Digest32,
    lease_epoch: u64,
    idempotency_key: &str,
    publication: &VerifiedCompactionPublicationV1,
    retain_source_until: u64,
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    if idempotency_key.trim().is_empty() || idempotency_key.len() > 128 {
        return Err(CompactionCoordinatorErrorV2::Invalid(
            "idempotency key must contain 1..=128 bytes",
        ));
    }
    verify_fence_tx(connection, owner_id, root, lease_token, lease_epoch, now).await?;
    let checkpoint_digest = publication.candidate().checkpoint().checkpoint_digest;
    let existing = sqlx::query(
        "SELECT request_digest, archive_digest, checkpoint_digest,
                root_key_digest, manifest_digest,
                retain_source_until_unix_seconds
         FROM compaction_publication_admissions_v2
         WHERE owner_id = ? AND idempotency_key = ?",
    )
    .bind(owner_id)
    .bind(idempotency_key)
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?;
    if let Some(row) = existing {
        let request: String = row.try_get("request_digest").map_err(sql_error)?;
        let archive: String = row.try_get("archive_digest").map_err(sql_error)?;
        let checkpoint: String = row.try_get("checkpoint_digest").map_err(sql_error)?;
        let stored_root: String = row.try_get("root_key_digest").map_err(sql_error)?;
        let stored_manifest: String = row.try_get("manifest_digest").map_err(sql_error)?;
        let retain: i64 = row
            .try_get("retain_source_until_unix_seconds")
            .map_err(sql_error)?;
        if request != publication.request_digest().to_string()
            || archive != publication.archive_digest().to_string()
            || checkpoint != checkpoint_digest.to_string()
            || stored_root != root.to_string()
            || stored_manifest != manifest.to_string()
            || u64::try_from(retain).ok() != Some(retain_source_until)
        {
            return Err(fenced(
                "idempotency key was reserved with different semantics",
            ));
        }
    } else {
        sqlx::query(
            "INSERT INTO compaction_publication_admissions_v2
             (owner_id, idempotency_key, request_digest, archive_digest,
              checkpoint_digest, root_key_digest, manifest_digest,
              publication_digest, state,
              retain_source_until_unix_seconds, reserved_at_unix_seconds,
              committed_at_unix_seconds, released_at_unix_seconds)
             VALUES (?, ?, ?, ?, ?, ?, ?, NULL, 'reserved', ?, ?, NULL, NULL)",
        )
        .bind(owner_id)
        .bind(idempotency_key)
        .bind(publication.request_digest().to_string())
        .bind(publication.archive_digest().to_string())
        .bind(checkpoint_digest.to_string())
        .bind(root.to_string())
        .bind(manifest.to_string())
        .bind(to_i64(retain_source_until, "source retention deadline")?)
        .bind(to_i64(now, "publication reservation time")?)
        .execute(&mut *connection)
        .await
        .map_err(sql_error)?;
    }

    for binding in publication.nonce_bindings() {
        let role = role_label(binding.role);
        let changed = sqlx::query(
            "INSERT OR IGNORE INTO compaction_nonce_reservations_v2
             (owner_id, role, key_id, trust_epoch, nonce_digest,
              request_digest, idempotency_key, reserved_at_unix_seconds)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        )
        .bind(owner_id)
        .bind(role)
        .bind(binding.key_id.as_str())
        .bind(to_i64(binding.trust_epoch, "trust epoch")?)
        .bind(binding.nonce.to_string())
        .bind(publication.request_digest().to_string())
        .bind(idempotency_key)
        .bind(to_i64(now, "nonce reservation time")?)
        .execute(&mut *connection)
        .await
        .map_err(sql_error)?
        .rows_affected();
        if changed == 0 {
            let row = sqlx::query(
                "SELECT request_digest, idempotency_key
                 FROM compaction_nonce_reservations_v2
                 WHERE owner_id = ? AND role = ? AND key_id = ?
                   AND trust_epoch = ? AND nonce_digest = ?",
            )
            .bind(owner_id)
            .bind(role)
            .bind(binding.key_id.as_str())
            .bind(to_i64(binding.trust_epoch, "trust epoch")?)
            .bind(binding.nonce.to_string())
            .fetch_one(&mut *connection)
            .await
            .map_err(sql_error)?;
            let request: String = row.try_get("request_digest").map_err(sql_error)?;
            let key: String = row.try_get("idempotency_key").map_err(sql_error)?;
            if request != publication.request_digest().to_string() || key != idempotency_key {
                return Err(fenced("signed compaction nonce replay detected"));
            }
        }
    }
    Ok(())
}

pub(super) async fn finalize_publication_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    idempotency_key: &str,
    publication_digest: Digest32,
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let changed = sqlx::query(
        "UPDATE compaction_publication_admissions_v2
         SET publication_digest = ?, state = 'committed',
             committed_at_unix_seconds = COALESCE(committed_at_unix_seconds, ?)
         WHERE owner_id = ? AND idempotency_key = ?
           AND (publication_digest IS NULL OR publication_digest = ?)",
    )
    .bind(publication_digest.to_string())
    .bind(to_i64(now, "publication commit time")?)
    .bind(owner_id)
    .bind(idempotency_key)
    .bind(publication_digest.to_string())
    .execute(&mut *connection)
    .await
    .map_err(sql_error)?
    .rows_affected();
    if changed != 1 {
        return Err(corrupt(
            "durable publication admission did not finalize exactly once",
        ));
    }
    Ok(())
}

pub(super) async fn reconcile_admission_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    checkpoint_digest: Digest32,
    publication_digest: Digest32,
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let row = sqlx::query(
        "SELECT idempotency_key, publication_digest, state
         FROM compaction_publication_admissions_v2
         WHERE owner_id = ? AND checkpoint_digest = ?",
    )
    .bind(owner_id)
    .bind(checkpoint_digest.to_string())
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?
    .ok_or_else(|| corrupt("checkpoint has no root-bound publication admission"))?;
    let key: String = row.try_get("idempotency_key").map_err(sql_error)?;
    let stored: Option<String> = row.try_get("publication_digest").map_err(sql_error)?;
    let state: String = row.try_get("state").map_err(sql_error)?;
    if stored
        .as_ref()
        .is_some_and(|value| value != &publication_digest.to_string())
    {
        return Err(corrupt(
            "publication admission digest differs from checkpoint",
        ));
    }
    if state == "reserved" {
        finalize_publication_tx(connection, owner_id, &key, publication_digest, now).await?;
    } else if state != "committed" {
        return Err(corrupt("unknown publication admission state"));
    }
    Ok(())
}

pub(super) async fn release_source_retention_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    checkpoint_digest: Digest32,
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let admission = sqlx::query(
        "SELECT publication_digest, retain_source_until_unix_seconds,
                released_at_unix_seconds, state
         FROM compaction_publication_admissions_v2
         WHERE owner_id = ? AND checkpoint_digest = ?",
    )
    .bind(owner_id)
    .bind(checkpoint_digest.to_string())
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?
    .ok_or_else(|| corrupt("source retention admission is absent"))?;
    let publication: Option<String> = admission.try_get("publication_digest").map_err(sql_error)?;
    let deadline: i64 = admission
        .try_get("retain_source_until_unix_seconds")
        .map_err(sql_error)?;
    let released: Option<i64> = admission
        .try_get("released_at_unix_seconds")
        .map_err(sql_error)?;
    let state: String = admission.try_get("state").map_err(sql_error)?;
    if released.is_some() {
        return Ok(());
    }
    if state != "committed" || u64::try_from(deadline).ok().is_none_or(|value| value > now) {
        return Err(fenced("source retention is not releasable yet"));
    }
    let publication =
        publication.ok_or_else(|| corrupt("committed admission lacks publication digest"))?;
    let revoked: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM compaction_checkpoint_revocations
         WHERE owner_id = ? AND checkpoint_digest = ?",
    )
    .bind(owner_id)
    .bind(checkpoint_digest.to_string())
    .fetch_one(&mut *connection)
    .await
    .map_err(sql_error)?;
    if revoked != 1 {
        return Err(fenced("source retention requires checkpoint revocation"));
    }
    let undelivered: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM compaction_outbox
         WHERE owner_id = ? AND publication_digest = ?
           AND state NOT IN ('delivered', 'terminal-failure')",
    )
    .bind(owner_id)
    .bind(publication)
    .fetch_one(&mut *connection)
    .await
    .map_err(sql_error)?;
    if undelivered != 0 {
        return Err(fenced("source retention waits for outbox settlement"));
    }
    let dependent: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM compaction_checkpoints child
         LEFT JOIN compaction_checkpoint_revocations revoked
           ON revoked.owner_id = child.owner_id
          AND revoked.checkpoint_digest = child.checkpoint_digest
         WHERE child.owner_id = ?
           AND child.predecessor_checkpoint_digest = ?
           AND revoked.checkpoint_digest IS NULL",
    )
    .bind(owner_id)
    .bind(checkpoint_digest.to_string())
    .fetch_one(&mut *connection)
    .await
    .map_err(sql_error)?;
    if dependent != 0 {
        return Err(fenced(
            "an unrevoked child still depends on the source checkpoint",
        ));
    }
    let changed = sqlx::query(
        "UPDATE compaction_publication_admissions_v2
         SET released_at_unix_seconds = ?
         WHERE owner_id = ? AND checkpoint_digest = ?
           AND released_at_unix_seconds IS NULL",
    )
    .bind(to_i64(now, "source release time")?)
    .bind(owner_id)
    .bind(checkpoint_digest.to_string())
    .execute(&mut *connection)
    .await
    .map_err(sql_error)?
    .rows_affected();
    if changed != 1 {
        return Err(fenced("source retention release CAS lost"));
    }
    Ok(())
}

pub(super) async fn verify_fence_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    root: Digest32,
    token: Digest32,
    epoch: u64,
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM compaction_owner_fence_v2
         WHERE owner_id = ? AND root_key_digest = ?
           AND lease_token_digest = ? AND lease_epoch = ?
           AND lease_expires_at_unix_seconds > ?",
    )
    .bind(owner_id)
    .bind(root.to_string())
    .bind(token.to_string())
    .bind(to_i64(epoch, "lease epoch")?)
    .bind(to_i64(now, "lease verification time")?)
    .fetch_one(&mut *connection)
    .await
    .map_err(sql_error)?;
    if count != 1 {
        return Err(fenced("publication lost its durable owner fence"));
    }
    Ok(())
}
