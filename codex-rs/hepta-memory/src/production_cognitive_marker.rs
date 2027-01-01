//! Private same-transaction evidence, never a generic journal annotation.
//!
//! Only `finish_prepared_mutation` inserts this row, after the original domain
//! mutation and terminal event and before their shared SQLite commit. Public
//! generic admission/reconciliation APIs cannot create it. This is a property
//! of the store API, not an attestation against arbitrary database-file writes.

use super::*;
use crate::cognitive_store::unavailable;
use sqlx::Row;

pub(super) async fn insert_in_transaction(
    transaction: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    receipt: &ProductionCognitiveMutationReceiptV1,
) -> Result<(), ProductionCognitiveMutationError> {
    receipt.validate()?;
    sqlx::query(
        "INSERT INTO cognitive_atomic_semantic_commits (
            operation_digest, owner_agent_id, lease_id, generation,
            provenance_event_id, provenance_outbox_id, provenance_commit_event_id,
            memory_id, memory_revision, source_id, source_revision,
            projection_scope, projection_generation, write_digest, receipt_sha256
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
    )
    .bind(receipt.operation_digest.as_str())
    .bind(receipt.owner_agent_id.as_str())
    .bind(&receipt.lease_id)
    .bind(integer(receipt.generation)?)
    .bind(&receipt.provenance_event_id)
    .bind(&receipt.provenance_outbox_id)
    .bind(&receipt.provenance_commit_event_id)
    .bind(receipt.write.memory.id.memory_id.as_str())
    .bind(integer(receipt.write.memory.id.revision)?)
    .bind(receipt.write.source.source_id.as_str())
    .bind(integer(receipt.write.source.revision)?)
    .bind(receipt.write.memory.scope.projection_key())
    .bind(integer(receipt.write.projection.generation.0)?)
    .bind(receipt.write_digest.as_str())
    .bind(receipt.receipt_sha256.as_str())
    .execute(&mut **transaction)
    .await
    .map_err(unavailable)?;
    Ok(())
}

pub(super) async fn verify_in_transaction(
    transaction: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    receipt: &ProductionCognitiveMutationReceiptV1,
) -> Result<(), ProductionCognitiveReadbackError> {
    receipt.validate()?;
    let row =
        sqlx::query("SELECT * FROM cognitive_atomic_semantic_commits WHERE operation_digest = ?")
            .bind(receipt.operation_digest.as_str())
            .fetch_optional(&mut **transaction)
            .await
            .map_err(unavailable)?
            .ok_or(ProductionCognitiveReadbackError::UnprovenHistoricalCommit)?;
    let text = |name: &str| -> Result<String, CognitiveStoreError> {
        row.try_get(name).map_err(unavailable)
    };
    let number =
        |name: &str| -> Result<i64, CognitiveStoreError> { row.try_get(name).map_err(unavailable) };
    if text("operation_digest")? != receipt.operation_digest.as_str()
        || text("owner_agent_id")? != receipt.owner_agent_id.as_str()
        || text("lease_id")? != receipt.lease_id
        || number("generation")? != integer(receipt.generation)?
        || text("provenance_event_id")? != receipt.provenance_event_id
        || text("provenance_outbox_id")? != receipt.provenance_outbox_id
        || text("provenance_commit_event_id")? != receipt.provenance_commit_event_id
        || text("memory_id")? != receipt.write.memory.id.memory_id.as_str()
        || number("memory_revision")? != integer(receipt.write.memory.id.revision)?
        || text("source_id")? != receipt.write.source.source_id.as_str()
        || number("source_revision")? != integer(receipt.write.source.revision)?
        || text("projection_scope")? != receipt.write.memory.scope.projection_key()
        || number("projection_generation")? != integer(receipt.write.projection.generation.0)?
        || text("write_digest")? != receipt.write_digest.as_str()
        || text("receipt_sha256")? != receipt.receipt_sha256.as_str()
    {
        return Err(CognitiveStoreError::Corrupt(
            "atomic semantic commit does not match the original mutation receipt".into(),
        )
        .into());
    }
    Ok(())
}

fn integer(value: u64) -> Result<i64, CognitiveStoreError> {
    i64::try_from(value).map_err(|_| {
        CognitiveStoreError::Corrupt("atomic semantic commit integer exceeds SQLite range".into())
    })
}
