//! Durable recovery storage.

use super::*;

pub(super) async fn insert_outbox(
    connection: &mut SqliteConnection,
    bundle: &DurableCompactionBundleV1,
    event_kind: &str,
    payload: Vec<u8>,
) -> Result<(), DurableCompactionError> {
    insert_outbox_raw(
        connection,
        &bundle.owner_id,
        &bundle.publication_digest.to_string(),
        event_kind,
        payload,
        bundle.accepted_at_unix_seconds,
    )
    .await
}

pub(super) async fn insert_outbox_raw(
    connection: &mut SqliteConnection,
    owner_id: &str,
    publication_digest: &str,
    event_kind: &str,
    payload: Vec<u8>,
    created_at: u64,
) -> Result<(), DurableCompactionError> {
    if payload.is_empty() || payload.len() > MAX_DURABLE_COMPACTION_OUTBOX_PAYLOAD_BYTES {
        return Err(invalid("outbox payload is outside the durable bound"));
    }
    let publication = parse_digest(publication_digest, "outbox publication")?;
    let event_id = outbox_event_id(publication, event_kind);
    let payload_digest = Digest32::of_bytes(&payload);
    sqlx::query(
        "INSERT OR IGNORE INTO compaction_outbox
         (owner_id, event_id, publication_digest, event_kind, payload, payload_digest,
          state, attempt_count, claim_token, next_attempt_at_unix_seconds,
          created_at_unix_seconds, delivered_at_unix_seconds, terminal_error_digest)
         VALUES (?, ?, ?, ?, ?, ?, 'pending', 0, NULL, ?, ?, NULL, NULL)",
    )
    .bind(owner_id)
    .bind(event_id.to_string())
    .bind(publication_digest)
    .bind(event_kind)
    .bind(payload)
    .bind(payload_digest.to_string())
    .bind(to_i64(created_at, "outbox next attempt")?)
    .bind(to_i64(created_at, "outbox created at")?)
    .execute(&mut *connection)
    .await?;
    Ok(())
}

pub(super) fn decode_selection(
    row: sqlx::sqlite::SqliteRow,
    owner_id: &str,
    scope_id: &str,
    purpose_id: &str,
    active_digest: &str,
) -> Result<Option<DurableCompactionSelectionV1>, DurableCompactionError> {
    let payload: Vec<u8> = row.try_get("payload_bytes")?;
    let payload_digest_text: String = row.try_get("payload_digest")?;
    let payload_bytes_digest: String = row.try_get("payload_bytes_digest")?;
    if Digest32::of_bytes(&payload).to_string() != payload_bytes_digest
        || Digest32::of_bytes(&payload).to_string() != payload_digest_text
    {
        return Err(corrupt(
            "persisted payload fails content-address verification",
        ));
    }
    let proof_image: Vec<u8> = row.try_get("proof_image")?;
    let proof_image_digest: String = row.try_get("proof_image_digest")?;
    let checkpoint_image: Vec<u8> = row.try_get("checkpoint_image")?;
    let checkpoint_image_digest: String = row.try_get("checkpoint_image_digest")?;
    if Digest32::of_bytes(&proof_image).to_string() != proof_image_digest
        || Digest32::of_bytes(&checkpoint_image).to_string() != checkpoint_image_digest
    {
        return Err(corrupt("persisted proof/checkpoint image digest mismatch"));
    }
    let checkpoint_digest_text: String = row.try_get("checkpoint_digest")?;
    Ok(Some(DurableCompactionSelectionV1 {
        owner_id: owner_id.to_string(),
        scope_id: scope_id.to_string(),
        purpose_id: purpose_id.to_string(),
        generation: from_i64(row.try_get("generation")?, "generation")?,
        checkpoint_digest: parse_digest(&checkpoint_digest_text, "checkpoint")?,
        predecessor_checkpoint_digest: row
            .try_get::<Option<String>, _>("predecessor_checkpoint_digest")?
            .as_deref()
            .map(|value| parse_digest(value, "predecessor"))
            .transpose()?,
        source_snapshot_digest: parse_digest(
            &row.try_get::<String, _>("source_snapshot_digest")?,
            "source snapshot",
        )?,
        source_memory_snapshot_digest: parse_digest(
            &row.try_get::<String, _>("source_memory_snapshot_digest")?,
            "source memory snapshot",
        )?,
        candidate_digest: parse_digest(
            &row.try_get::<String, _>("candidate_digest")?,
            "candidate",
        )?,
        payload_digest: parse_digest(&payload_digest_text, "payload")?,
        proof_digest: parse_digest(&row.try_get::<String, _>("proof_digest")?, "proof")?,
        publication_digest: parse_digest(
            &row.try_get::<String, _>("publication_digest")?,
            "publication",
        )?,
        payload,
        proof_image,
        checkpoint_image,
        fell_back_from_revoked_head: checkpoint_digest_text != active_digest,
    }))
}

pub(super) async fn verify_payload_rows(
    pool: &SqlitePool,
    owner_id: &str,
) -> Result<(), DurableCompactionError> {
    // Keep one read snapshot while visiting immutable payloads in primary-key order.
    // Each query returns at most one BLOB, independent of retained history length.
    let mut transaction = pool.begin().await?;
    // Existing databases may have lost the declared primary-key constraint.
    // Reject duplicate keys before a strict cursor could skip an unverified row.
    if sqlx::query(
        "SELECT 1 FROM compaction_payloads WHERE owner_id = ?
         GROUP BY payload_digest HAVING COUNT(*) > 1 LIMIT 1",
    )
    .bind(owner_id)
    .fetch_optional(&mut *transaction)
    .await?
    .is_some()
    {
        return Err(corrupt("payload rows contain duplicate digests"));
    }
    let mut after: Option<String> = None;
    loop {
        let row = match after.as_ref() {
            Some(cursor) => {
                sqlx::query(
                    "SELECT payload_digest, payload_bytes, payload_bytes_digest, encoded_bytes
                     FROM compaction_payloads
                     WHERE owner_id = ? AND payload_digest > ?
                     ORDER BY payload_digest LIMIT 1",
                )
                .bind(owner_id)
                .bind(cursor)
                .fetch_optional(&mut *transaction)
                .await?
            }
            None => {
                sqlx::query(
                    "SELECT payload_digest, payload_bytes, payload_bytes_digest, encoded_bytes
                     FROM compaction_payloads WHERE owner_id = ?
                     ORDER BY payload_digest LIMIT 1",
                )
                .bind(owner_id)
                .fetch_optional(&mut *transaction)
                .await?
            }
        };
        let Some(row) = row else {
            break;
        };
        let payload: Vec<u8> = row.try_get("payload_bytes")?;
        let semantic_digest: String = row.try_get("payload_digest")?;
        let bytes_digest: String = row.try_get("payload_bytes_digest")?;
        let encoded: i64 = row.try_get("encoded_bytes")?;
        let actual = Digest32::of_bytes(&payload).to_string();
        if payload.is_empty()
            || payload.len() > MAX_DURABLE_COMPACTION_ARTIFACT_BYTES
            || actual != semantic_digest
            || actual != bytes_digest
            || encoded != i64::try_from(payload.len()).unwrap_or(i64::MAX)
        {
            return Err(corrupt("payload row fails digest/length verification"));
        }
        after = Some(semantic_digest);
    }
    transaction.commit().await?;
    Ok(())
}

pub(super) async fn verify_active_rows(
    pool: &SqlitePool,
    owner_id: &str,
) -> Result<(), DurableCompactionError> {
    let rows = sqlx::query(
        "SELECT a.scope_id, a.purpose_id, a.generation, a.checkpoint_digest,
                c.checkpoint_digest AS stored_digest, c.predecessor_checkpoint_digest
         FROM active_compaction_checkpoint a
         LEFT JOIN compaction_checkpoints c
           ON c.owner_id = a.owner_id AND c.scope_id = a.scope_id
          AND c.purpose_id = a.purpose_id AND c.generation = a.generation
         WHERE a.owner_id = ?",
    )
    .bind(owner_id)
    .fetch_all(pool)
    .await?;
    for row in rows {
        let active: String = row.try_get("checkpoint_digest")?;
        let stored: Option<String> = row.try_get("stored_digest")?;
        if stored.as_deref() != Some(active.as_str()) {
            return Err(corrupt(
                "active checkpoint pointer has no exact immutable target",
            ));
        }
    }
    Ok(())
}
