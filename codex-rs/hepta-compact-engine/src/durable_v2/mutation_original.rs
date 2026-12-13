//! Exact V3 provenance. Archived metadata is history, never fresh authority.
use super::*;

async fn original_attempt(
    connection: &mut SqliteConnection,
    identity: &OperationIdentityV4,
) -> Result<Attempt, DurableCompactionError> {
    let row = sqlx::query(
        "SELECT * FROM compaction_mutation_fences_v3 WHERE owner_id = ? AND operation_id = ?",
    )
    .bind(&identity.owner)
    .bind(&identity.operation)
    .fetch_optional(&mut *connection)
    .await?
    .ok_or_else(|| corrupt("imported operation lost its exact original history"))?;
    let original = Attempt::from_row(&row)?;
    if original.identity != *identity {
        return Err(corrupt("original operation identity drift"));
    }
    Ok(original)
}

pub(super) async fn is_imported(
    connection: &mut SqliteConnection,
    identity: &OperationIdentityV4,
) -> Result<bool, DurableCompactionError> {
    let version: Option<i64> = sqlx::query_scalar(
        "SELECT origin_version FROM compaction_mutation_keys_v4 WHERE owner_id = ? AND operation_id = ?",
    ).bind(&identity.owner).bind(&identity.operation).fetch_optional(&mut *connection).await?;
    if version != Some(3) {
        return Ok(false);
    }
    original_attempt(connection, identity).await?;
    Ok(true)
}

pub(super) async fn original_terminal_is_unchanged(
    connection: &mut SqliteConnection,
    current: &Attempt,
) -> Result<bool, DurableCompactionError> {
    if !is_imported(connection, &current.identity).await? {
        return Ok(false);
    }
    let original = original_attempt(connection, &current.identity).await?;
    Ok(matches!(original.state, State::Committed(_)) && original == *current)
}

pub(super) async fn validate_before_import(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    let foreign = sqlx::query("PRAGMA foreign_key_check")
        .fetch_all(&mut *connection)
        .await?;
    if !foreign.is_empty() {
        return Err(corrupt("original mutation schema has a broken relation"));
    }
    let rows =
        sqlx::query("SELECT * FROM compaction_mutation_fences_v3 ORDER BY owner_id, operation_id")
            .fetch_all(&mut *connection)
            .await?;
    for raw in rows {
        // Reject invalid first-insert state/time combinations atomically. Do not
        // manufacture a success timestamp for an old prepared/quarantined row.
        let row = Attempt::from_row(&raw)?;
        let known: bool = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM compaction_owner_fence_v2 AS owner
             JOIN compaction_manifest_log_v2 AS manifest ON manifest.owner_id = owner.owner_id
             WHERE owner.owner_id = ? AND owner.root_key_digest = ?
               AND manifest.root_key_digest = ? AND manifest.manifest_digest = ?)",
        )
        .bind(&row.identity.owner)
        .bind(row.root.to_string())
        .bind(row.root.to_string())
        .bind(row.manifest.to_string())
        .fetch_one(&mut *connection)
        .await?;
        if !known {
            return Err(corrupt(
                "original mutation lost its owner and known root manifest",
            ));
        }
        let metadata = sqlx::query(
            "SELECT * FROM compaction_publication_mutations_v3 WHERE owner_id = ? AND idempotency_key = ?",
        ).bind(&row.identity.owner).bind(&row.identity.operation).fetch_optional(&mut *connection).await?;
        match (row.identity.kind, metadata) {
            (Kind::Publish, Some(metadata)) => validate_publication_columns(&row, &metadata)?,
            (Kind::Publish, None) => return Err(corrupt("original publication lost its metadata")),
            (_, Some(_)) => {
                return Err(corrupt(
                    "non-publication original operation has publication metadata",
                ));
            }
            (_, None) => {}
        }
        if row.identity.kind == Kind::Release
            && row.identity
                != OperationIdentityV4::release(&row.identity.owner, row.identity.target)
        {
            return Err(corrupt("original release operation identity is invalid"));
        }
        if row.identity.kind == Kind::Revoke
            && row.identity
                != OperationIdentityV4::revocation(
                    &row.identity.owner,
                    row.identity.target,
                    row.identity.auxiliary,
                    row.execution_now,
                )
        {
            return Err(corrupt("original revocation operation identity is invalid"));
        }
    }
    Ok(())
}

pub(super) async fn verify_archive(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    validate_before_import(connection).await?;
    let mismatch: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT owner_id, operation_id FROM compaction_mutation_fences_v3
                       EXCEPT SELECT owner_id, operation_id FROM compaction_mutation_keys_v4 WHERE origin_version = 3)
          OR EXISTS(SELECT owner_id, operation_id FROM compaction_mutation_keys_v4 WHERE origin_version = 3
                    EXCEPT SELECT owner_id, operation_id FROM compaction_mutation_fences_v3)
          OR EXISTS(SELECT * FROM compaction_publication_mutations_v3
                    EXCEPT SELECT publication.* FROM compaction_publication_mutations_v4 AS publication
                     JOIN compaction_mutation_keys_v4 AS registry ON registry.owner_id = publication.owner_id
                      AND registry.operation_id = publication.idempotency_key WHERE registry.origin_version = 3)
          OR EXISTS(SELECT publication.* FROM compaction_publication_mutations_v4 AS publication
                     JOIN compaction_mutation_keys_v4 AS registry ON registry.owner_id = publication.owner_id
                      AND registry.operation_id = publication.idempotency_key WHERE registry.origin_version = 3
                    EXCEPT SELECT * FROM compaction_publication_mutations_v3)",
    ).fetch_one(&mut *connection).await?;
    if mismatch {
        return Err(corrupt(
            "V3 provenance no longer covers its complete original key and publication sets",
        ));
    }
    let rows =
        sqlx::query("SELECT * FROM compaction_mutation_fences_v3 ORDER BY owner_id, operation_id")
            .fetch_all(&mut *connection)
            .await?;
    for raw in rows {
        let original = Attempt::from_row(&raw)?;
        if read_registry(connection, &original.identity).await? != Some(Management::Managed) {
            return Err(corrupt(
                "original managed operation lost its protocol classification",
            ));
        }
        let current = read_attempt(connection, &original.identity).await?;
        if original.state != State::Prepared {
            if current != original {
                return Err(corrupt("original terminal journal history was rewritten"));
            }
        } else if current.root != original.root
            || current.manifest != original.manifest
            || current.epoch < original.epoch
            || current.revision < original.revision
            || current.execution_now < original.execution_now
            || (current.epoch == original.epoch && current.token != original.token)
        {
            return Err(corrupt(
                "imported prepared operation lost its original immutable identity or monotone attempt",
            ));
        }
    }
    Ok(())
}

fn validate_publication_columns(
    row: &Attempt,
    metadata: &SqliteRow,
) -> Result<(), DurableCompactionError> {
    let request = digest(metadata.try_get("request_digest")?)?;
    let checkpoint = digest(metadata.try_get("checkpoint_digest")?)?;
    if request != row.identity.auxiliary || checkpoint != row.identity.target {
        return Err(corrupt(
            "original publication differs from its journal identity",
        ));
    }
    for field in [
        "archive_digest",
        "payload_digest",
        "candidate_digest",
        "evaluation_digest",
        "proof_digest",
    ] {
        digest(metadata.try_get(field)?)?;
    }
    for field in [
        "scope_id",
        "purpose_id",
        "selector_key_id",
        "generator_key_id",
        "tokenizer_key_id",
        "evaluator_key_id",
    ] {
        validate_text_identity(field, metadata.try_get(field)?)?;
    }
    for field in [
        "generation",
        "selector_trust_epoch",
        "generator_trust_epoch",
        "tokenizer_trust_epoch",
        "evaluator_trust_epoch",
    ] {
        positive(metadata.try_get(field)?)?;
    }
    nonnegative(metadata.try_get("retain_source_until_unix_seconds")?)?;
    Ok(())
}
