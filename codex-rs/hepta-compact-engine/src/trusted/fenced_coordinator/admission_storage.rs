//! Fenced coordinator admission storage.

use super::*;

pub(super) async fn persist_manifest_chain_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    pinned_root_key: [u8; 32],
    chain: &[Vec<u8>],
    now: u64,
) -> Result<Digest32, CompactionCoordinatorErrorV2> {
    let mut previous: Option<VerifiedCompactionTrustRegistryV1> = None;
    for bytes in chain {
        let registry = VerifiedCompactionTrustRegistryV1::verify(pinned_root_key, bytes)?;
        if registry.owner_id().as_str() != owner_id {
            return Err(CompactionCoordinatorErrorV2::Invalid(
                "signed manifest owner differs from owner fence",
            ));
        }
        if let Some(prior) = &previous {
            registry.validate_successor_of(prior)?;
        }
        persist_one_manifest_tx(connection, owner_id, &registry, bytes, now).await?;
        previous = Some(registry);
    }
    previous.map(|registry| registry.manifest_digest()).ok_or(
        CompactionCoordinatorErrorV2::Invalid("signed trust manifest chain is empty"),
    )
}

pub(super) async fn persist_one_manifest_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    registry: &VerifiedCompactionTrustRegistryV1,
    bytes: &[u8],
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let existing = sqlx::query(
        "SELECT manifest_bytes, sequence, predecessor_manifest_digest,
                root_key_digest
         FROM compaction_manifest_log_v2
         WHERE owner_id = ? AND manifest_digest = ?",
    )
    .bind(owner_id)
    .bind(registry.manifest_digest().to_string())
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?;
    if let Some(row) = existing {
        let stored: Vec<u8> = row.try_get("manifest_bytes").map_err(sql_error)?;
        let sequence: i64 = row.try_get("sequence").map_err(sql_error)?;
        let predecessor: Option<String> = row
            .try_get("predecessor_manifest_digest")
            .map_err(sql_error)?;
        let root: String = row.try_get("root_key_digest").map_err(sql_error)?;
        if stored != bytes
            || u64::try_from(sequence).ok() != Some(registry.manifest().sequence)
            || predecessor
                != registry
                    .manifest()
                    .predecessor_manifest_digest
                    .map(|value| value.to_string())
            || root != registry.root_key_digest().to_string()
        {
            return Err(corrupt("signed manifest identity drift"));
        }
    } else {
        sqlx::query(
            "INSERT INTO compaction_manifest_log_v2
             (owner_id, manifest_digest, sequence,
              predecessor_manifest_digest, root_key_digest, manifest_bytes,
              activated_at_unix_seconds)
             VALUES (?, ?, ?, ?, ?, ?, ?)",
        )
        .bind(owner_id)
        .bind(registry.manifest_digest().to_string())
        .bind(to_i64(registry.manifest().sequence, "manifest sequence")?)
        .bind(
            registry
                .manifest()
                .predecessor_manifest_digest
                .map(|value| value.to_string()),
        )
        .bind(registry.root_key_digest().to_string())
        .bind(bytes)
        .bind(to_i64(now, "manifest activation time")?)
        .execute(&mut *connection)
        .await
        .map_err(sql_error)?;
    }

    let active = sqlx::query(
        "SELECT manifest_digest, sequence FROM active_compaction_manifest_v2
         WHERE owner_id = ?",
    )
    .bind(owner_id)
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?;
    match active {
        None => {
            if registry.manifest().sequence != 1
                || registry.manifest().predecessor_manifest_digest.is_some()
            {
                return Err(corrupt(
                    "active manifest history does not begin at sequence one",
                ));
            }
            sqlx::query(
                "INSERT INTO active_compaction_manifest_v2
                 (owner_id, manifest_digest, sequence, updated_at_unix_seconds)
                 VALUES (?, ?, 1, ?)",
            )
            .bind(owner_id)
            .bind(registry.manifest_digest().to_string())
            .bind(to_i64(now, "manifest activation time")?)
            .execute(&mut *connection)
            .await
            .map_err(sql_error)?;
        }
        Some(row) => {
            let active_digest: String = row.try_get("manifest_digest").map_err(sql_error)?;
            let active_sequence: i64 = row.try_get("sequence").map_err(sql_error)?;
            let active_sequence = u64::try_from(active_sequence)
                .map_err(|_| corrupt("negative active manifest sequence"))?;
            if active_digest == registry.manifest_digest().to_string() {
                if active_sequence != registry.manifest().sequence {
                    return Err(corrupt("active manifest sequence drift"));
                }
            } else {
                let predecessor_matches = registry
                    .manifest()
                    .predecessor_manifest_digest
                    .map(|value| value.to_string())
                    .is_some_and(|value| value == active_digest);
                if active_sequence.checked_add(1) == Some(registry.manifest().sequence)
                    && predecessor_matches
                {
                    let changed = sqlx::query(
                        "UPDATE active_compaction_manifest_v2
                         SET manifest_digest = ?, sequence = ?,
                             updated_at_unix_seconds = ?
                         WHERE owner_id = ? AND manifest_digest = ?
                           AND sequence = ?",
                    )
                    .bind(registry.manifest_digest().to_string())
                    .bind(to_i64(registry.manifest().sequence, "manifest sequence")?)
                    .bind(to_i64(now, "manifest activation time")?)
                    .bind(owner_id)
                    .bind(active_digest)
                    .bind(to_i64(active_sequence, "active manifest sequence")?)
                    .execute(&mut *connection)
                    .await
                    .map_err(sql_error)?
                    .rows_affected();
                    if changed != 1 {
                        return Err(fenced("active manifest CAS lost"));
                    }
                } else if registry.manifest().sequence > active_sequence {
                    return Err(corrupt("signed manifest history contains a gap or fork"));
                }
            }
        }
    }
    Ok(())
}

#[allow(clippy::too_many_arguments)]
pub(super) async fn acquire_fence_tx(
    connection: &mut SqliteConnection,
    owner_id: &str,
    root: Digest32,
    token: Digest32,
    epoch: u64,
    expires: u64,
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let existing = sqlx::query(
        "SELECT root_key_digest, lease_token_digest, lease_epoch,
                lease_expires_at_unix_seconds
         FROM compaction_owner_fence_v2 WHERE owner_id = ?",
    )
    .bind(owner_id)
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?;
    match existing {
        None => {
            if epoch != 1 {
                return Err(fenced("first owner lease must use epoch one"));
            }
            sqlx::query(
                "INSERT INTO compaction_owner_fence_v2
                 (owner_id, root_key_digest, lease_token_digest, lease_epoch,
                  lease_expires_at_unix_seconds, updated_at_unix_seconds)
                 VALUES (?, ?, ?, ?, ?, ?)",
            )
            .bind(owner_id)
            .bind(root.to_string())
            .bind(token.to_string())
            .bind(to_i64(epoch, "lease epoch")?)
            .bind(to_i64(expires, "lease expiry")?)
            .bind(to_i64(now, "lease activation time")?)
            .execute(&mut *connection)
            .await
            .map_err(sql_error)?;
        }
        Some(row) => {
            let old_root: String = row.try_get("root_key_digest").map_err(sql_error)?;
            let old_token: String = row.try_get("lease_token_digest").map_err(sql_error)?;
            let old_epoch: i64 = row.try_get("lease_epoch").map_err(sql_error)?;
            let old_expires: i64 = row
                .try_get("lease_expires_at_unix_seconds")
                .map_err(sql_error)?;
            let old_epoch =
                u64::try_from(old_epoch).map_err(|_| corrupt("negative owner lease epoch"))?;
            let old_expires =
                u64::try_from(old_expires).map_err(|_| corrupt("negative owner lease expiry"))?;
            if old_root != root.to_string() {
                return Err(fenced("root pin substitution at durable owner"));
            }
            if old_token == token.to_string() && old_epoch == epoch {
                if expires < old_expires {
                    return Err(fenced("owner lease expiry cannot move backwards"));
                }
            } else if old_expires > now || old_epoch.checked_add(1) != Some(epoch) {
                return Err(fenced("live owner lease cannot be replaced"));
            }
            let changed = sqlx::query(
                "UPDATE compaction_owner_fence_v2
                 SET lease_token_digest = ?, lease_epoch = ?,
                     lease_expires_at_unix_seconds = ?,
                     updated_at_unix_seconds = ?
                 WHERE owner_id = ? AND root_key_digest = ?
                   AND lease_token_digest = ? AND lease_epoch = ?
                   AND lease_expires_at_unix_seconds = ?",
            )
            .bind(token.to_string())
            .bind(to_i64(epoch, "lease epoch")?)
            .bind(to_i64(expires, "lease expiry")?)
            .bind(to_i64(now, "lease activation time")?)
            .bind(owner_id)
            .bind(old_root)
            .bind(old_token)
            .bind(to_i64(old_epoch, "old lease epoch")?)
            .bind(to_i64(old_expires, "old lease expiry")?)
            .execute(&mut *connection)
            .await
            .map_err(sql_error)?
            .rows_affected();
            if changed != 1 {
                return Err(fenced("owner lease CAS lost"));
            }
        }
    }
    Ok(())
}
