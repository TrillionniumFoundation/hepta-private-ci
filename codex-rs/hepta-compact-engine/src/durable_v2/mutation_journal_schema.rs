//! Atomic enrollment and exact legacy V3 migration of private mutation protocols.
use super::schema_objects::SchemaState;
use super::*;

async fn checked_data(
    connection: &mut SqliteConnection,
    state: SchemaState,
) -> Result<(), DurableCompactionError> {
    if state == SchemaState::OriginalActive {
        return original::validate_before_import(connection).await;
    }
    if state == SchemaState::Empty {
        return Ok(());
    }
    let versions: Vec<(i64, i64)> =
        sqlx::query_as("SELECT singleton, schema_version FROM compaction_mutation_schema_v4")
            .fetch_all(&mut *connection)
            .await?;
    if versions != vec![(1, 4)] {
        return Err(corrupt("mutation journal version row is absent or invalid"));
    }
    let foreign = sqlx::query("PRAGMA foreign_key_check")
        .fetch_all(&mut *connection)
        .await?;
    if !foreign.is_empty() {
        return Err(corrupt("mutation schema has a broken foreign key"));
    }
    if state == SchemaState::EnforcedWithArchive {
        original::verify_archive(connection).await?;
    } else {
        let imported: bool = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM compaction_mutation_keys_v4 WHERE origin_version = 3)",
        )
        .fetch_one(&mut *connection)
        .await?;
        if imported {
            return Err(corrupt("managed V3 provenance is absent"));
        }
    }
    if matches!(
        state,
        SchemaState::Enforced | SchemaState::EnforcedWithArchive
    ) {
        transaction::ensure_empty(connection).await?;
    }
    Ok(())
}

pub(in crate::durable_v2) async fn preflight(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    let inspection = schema_objects::inspect(connection).await?;
    checked_data(connection, inspection.state).await
}

pub(in crate::durable_v2) async fn migrate(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    let inspection = schema_objects::inspect(connection).await?;
    checked_data(connection, inspection.state).await?;
    if matches!(
        inspection.state,
        SchemaState::Empty | SchemaState::OriginalActive
    ) {
        sqlx::raw_sql(include_str!("mutation_journal_schema.sql"))
            .execute(&mut *connection)
            .await?;
        sqlx::query(
            "INSERT INTO compaction_mutation_schema_v4(singleton, schema_version) VALUES (1, 4)",
        )
        .execute(&mut *connection)
        .await?;
        sqlx::query(
            "INSERT INTO compaction_mutation_owners_v4(owner_id, protocol_version)
             SELECT owner_id, 4 FROM compaction_owner_fence_v2 ORDER BY owner_id",
        )
        .execute(&mut *connection)
        .await?;
        if inspection.state == SchemaState::OriginalActive {
            sqlx::raw_sql(include_str!("mutation_original_import.sql"))
                .execute(&mut *connection)
                .await?;
        }
        classify_original_keys(connection).await?;
    }
    if inspection.state == SchemaState::OriginalActive {
        // No original authority guard is dropped unless its complete exact
        // schema and all copied data passed. The replacement is in this same
        // BEGIN IMMEDIATE; any error rolls back DDL, data and old guards.
        sqlx::raw_sql(include_str!("mutation_original_retire.sql"))
            .execute(&mut *connection)
            .await?;
    }
    if !matches!(
        inspection.state,
        SchemaState::Enforced | SchemaState::EnforcedWithArchive
    ) {
        sqlx::raw_sql(include_str!("mutation_transaction_schema.sql"))
            .execute(&mut *connection)
            .await?;
        sqlx::raw_sql(include_str!("mutation_business_guards.sql"))
            .execute(&mut *connection)
            .await?;
        sqlx::query("INSERT INTO compaction_mutation_write_schema_v4(singleton, schema_version) VALUES (1, 1)")
            .execute(&mut *connection).await?;
    }
    if schema_objects::objects(connection).await? != inspection.expected {
        return Err(corrupt(
            "mutation protocol differs from its complete canonical schema",
        ));
    }
    let final_state = if matches!(
        inspection.state,
        SchemaState::OriginalActive | SchemaState::EnforcedWithArchive
    ) {
        SchemaState::EnforcedWithArchive
    } else {
        SchemaState::Enforced
    };
    checked_data(connection, final_state).await
}

pub(in crate::durable_v2) struct OwnerEnrollmentV4 {
    owner: String,
    absent: bool,
}

pub(in crate::durable_v2) async fn observe_owner(
    connection: &mut SqliteConnection,
    owner: &str,
) -> Result<OwnerEnrollmentV4, DurableCompactionError> {
    let exists: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM compaction_owner_fence_v2 WHERE owner_id = ?)",
    )
    .bind(owner)
    .fetch_one(&mut *connection)
    .await?;
    if exists {
        require_owner(connection, owner).await?;
    }
    Ok(OwnerEnrollmentV4 {
        owner: owner.to_owned(),
        absent: !exists,
    })
}

pub(in crate::durable_v2) async fn enroll_new_owner(
    connection: &mut SqliteConnection,
    original: OwnerEnrollmentV4,
) -> Result<(), DurableCompactionError> {
    if original.absent {
        sqlx::query(
            "INSERT INTO compaction_mutation_owners_v4(owner_id, protocol_version) VALUES (?, 4)",
        )
        .bind(&original.owner)
        .execute(&mut *connection)
        .await?;
    }
    require_owner(connection, &original.owner).await
}

async fn insert_legacy(
    connection: &mut SqliteConnection,
    identity: &OperationIdentityV4,
    terminal: Option<u64>,
) -> Result<(), DurableCompactionError> {
    identity.validate()?;
    if read_registry(connection, identity).await?.is_some() {
        if !original::is_imported(connection, identity).await? {
            return Err(corrupt(
                "pre-upgrade fact collides with an unrelated mutation key",
            ));
        }
        return Ok(());
    }
    sqlx::query(
        "INSERT INTO compaction_mutation_keys_v4
         (owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
          origin_version, management, legacy_terminal_at_unix_seconds, journal_owner_id, journal_operation_id)
         VALUES (?, ?, ?, ?, ?, 2, 'legacy', ?, NULL, NULL)",
    ).bind(&identity.owner).bind(&identity.operation).bind(identity.kind.label())
        .bind(identity.target.to_string()).bind(identity.auxiliary.to_string())
        .bind(terminal.map(integer).transpose()?).execute(&mut *connection).await?;
    Ok(())
}

async fn classify_original_keys(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    // This one-time classification records provenance, not a successful
    // artifact verification. Product replay/recovery still verifies the fact.
    let admissions = sqlx::query(
        "SELECT a.owner_id, a.idempotency_key, a.checkpoint_digest, a.request_digest,
                a.state, a.publication_digest, a.committed_at_unix_seconds, a.released_at_unix_seconds
         FROM compaction_publication_admissions_v2 a
         JOIN compaction_owner_fence_v2 f ON f.owner_id = a.owner_id
         ORDER BY a.owner_id, a.idempotency_key",
    ).fetch_all(&mut *connection).await?;
    for row in admissions {
        let identity = OperationIdentityV4 {
            owner: row.try_get("owner_id")?,
            operation: row.try_get("idempotency_key")?,
            kind: Kind::Publish,
            target: digest(row.try_get("checkpoint_digest")?)?,
            auxiliary: digest(row.try_get("request_digest")?)?,
        };
        let terminal: Option<i64> = row.try_get("committed_at_unix_seconds")?;
        let released: Option<i64> = row.try_get("released_at_unix_seconds")?;
        let publication: Option<String> = row.try_get("publication_digest")?;
        let state: &str = row.try_get("state")?;
        match state {
            "reserved" if terminal.is_none() && released.is_none() && publication.is_none() => {}
            "committed"
                if terminal.is_some_and(|time| time >= 0)
                    && released.is_none_or(|time| time >= 0)
                    && publication.is_some() =>
            {
                digest(
                    publication
                        .as_deref()
                        .ok_or_else(|| corrupt("legacy publication is absent"))?,
                )?;
            }
            _ => {
                return Err(corrupt(
                    "legacy admission has inconsistent terminal metadata",
                ));
            }
        }
        insert_legacy(
            connection,
            &identity,
            terminal.map(nonnegative).transpose()?,
        )
        .await?;
        if let Some(released) = released {
            insert_legacy(
                connection,
                &OperationIdentityV4::release(&identity.owner, identity.target),
                Some(nonnegative(released)?),
            )
            .await?;
        }
    }
    let revocations = sqlx::query(
        "SELECT r.owner_id, r.checkpoint_digest, r.reason_digest, r.revoked_at_unix_seconds
         FROM compaction_checkpoint_revocations r
         JOIN compaction_owner_fence_v2 f ON f.owner_id = r.owner_id
         ORDER BY r.owner_id, r.checkpoint_digest",
    )
    .fetch_all(&mut *connection)
    .await?;
    for row in revocations {
        let owner: &str = row.try_get("owner_id")?;
        let checkpoint = digest(row.try_get("checkpoint_digest")?)?;
        let reason = digest(row.try_get("reason_digest")?)?;
        let at = nonnegative(row.try_get("revoked_at_unix_seconds")?)?;
        insert_legacy(
            connection,
            &OperationIdentityV4::revocation(owner, checkpoint, reason, at),
            Some(at),
        )
        .await?;
    }
    Ok(())
}
