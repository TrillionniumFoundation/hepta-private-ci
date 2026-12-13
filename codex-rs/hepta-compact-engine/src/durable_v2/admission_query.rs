//! Read-only, exact-identity status for an original publication operation.
//!
//! A historical commit is not current-source authorization. This boundary
//! returns only status/digests, never a recovered payload or a validator receipt.

use super::MemoryCheckpointCoordinatorV2;
use super::corrupt;
use super::fenced;
use super::sql_error;
use crate::durable_v2::coordinator::CompactionCoordinatorErrorV2;
use crate::durable_v2::durable::ClaimOperationClockV3;
use crate::durable_v2::durable::validate_text_identity;
use crate::durable_v2::durable::verify_publication_fence;
use crate::durable_v2::mutation_journal;
use crate::durable_v2::mutation_journal::OperationIdentityV4;
use codex_hepta_types::Digest32;
use sqlx::Row;
use sqlx::SqliteConnection;

#[derive(Clone, Debug, Eq, PartialEq)]
#[non_exhaustive]
pub enum CompactionOperationStatusV1 {
    Absent,
    Reserved {
        checkpoint_digest: Digest32,
    },
    /// No artifact in the fresh relation and a persisted recovery observation.
    NoArtifact {
        checkpoint_digest: Digest32,
    },
    CommittedUnfinalized {
        checkpoint_digest: Digest32,
        publication_digest: Digest32,
    },
    Committed {
        checkpoint_digest: Digest32,
        publication_digest: Digest32,
    },
    Indeterminate {
        checkpoint_digest: Digest32,
    },
    TerminalFailure {
        checkpoint_digest: Digest32,
    },
    /// A persisted negative observation still holds the original operation.
    Quarantined {
        checkpoint_digest: Digest32,
    },
}

pub(super) async fn query_operation(
    owner: &MemoryCheckpointCoordinatorV2,
    idempotency_key: &str,
    clock: &mut ClaimOperationClockV3<'_>,
) -> Result<CompactionOperationStatusV1, CompactionCoordinatorErrorV2> {
    validate_text_identity("operation idempotency key", idempotency_key)?;
    clock.sample_seconds()?;
    let mut transaction = owner
        .metadata
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(sql_error)?;
    let now = clock.sample_seconds()?;
    verify_publication_fence(
        &mut transaction,
        owner.owner_id(),
        &owner.publication_fence(now),
    )
    .await?;
    let status = observe_operation_tx(owner, &mut transaction, idempotency_key).await?;
    let status = super::admission_recovery::refine_observed_status(
        &mut transaction,
        owner.owner_id(),
        idempotency_key,
        status,
    )
    .await?;
    // This same snapshot supplies both the historical relation and the lease.
    // Waiting for SQLite or rebuilding the immutable archive never restarts time.
    let expiry = owner.current_lease_expiry_tx(&mut transaction).await?;
    let now = clock.sample_seconds()?;
    verify_publication_fence(
        &mut transaction,
        owner.owner_id(),
        &owner.publication_fence(now),
    )
    .await?;
    if now >= expiry {
        return Err(fenced("operation query outlived its owner lease"));
    }
    transaction.commit().await.map_err(sql_error)?;
    if clock.sample_seconds()? >= expiry {
        return Err(fenced("operation query outlived its owner lease"));
    }
    Ok(status)
}

pub(super) async fn observe_operation_tx(
    owner: &MemoryCheckpointCoordinatorV2,
    connection: &mut SqliteConnection,
    idempotency_key: &str,
) -> Result<CompactionOperationStatusV1, CompactionCoordinatorErrorV2> {
    let row = sqlx::query(
        "SELECT a.checkpoint_digest, a.request_digest, a.archive_digest,
                a.root_key_digest, a.manifest_digest, a.publication_digest,
                a.state, a.committed_at_unix_seconds,
                a.retain_source_until_unix_seconds,
                c.candidate_digest,
                c.retain_source_until_unix_seconds AS candidate_retention,
                p.candidate_digest AS checkpoint_candidate_digest,
                p.publication_digest AS checkpoint_publication_digest
         FROM compaction_publication_admissions_v2 AS a
         LEFT JOIN compaction_candidates AS c
           ON c.owner_id = a.owner_id AND c.idempotency_key = a.idempotency_key
         LEFT JOIN compaction_checkpoints AS p
           ON p.owner_id = a.owner_id AND p.checkpoint_digest = a.checkpoint_digest
         WHERE a.owner_id = ? AND a.idempotency_key = ?",
    )
    .bind(owner.owner_id())
    .bind(idempotency_key)
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?;
    let Some(row) = row else {
        let orphan: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM compaction_candidates
             WHERE owner_id = ? AND idempotency_key = ?",
        )
        .bind(owner.owner_id())
        .bind(idempotency_key)
        .fetch_one(&mut *connection)
        .await
        .map_err(sql_error)?;
        if orphan != 0 {
            return Err(corrupt("publication candidate lacks its exact admission"));
        }
        return Ok(CompactionOperationStatusV1::Absent);
    };
    let checkpoint_text: String = row.try_get("checkpoint_digest").map_err(sql_error)?;
    let checkpoint_digest: Digest32 = checkpoint_text
        .parse()
        .map_err(|_| corrupt("operation checkpoint digest is invalid"))?;
    let state: String = row.try_get("state").map_err(sql_error)?;
    let publication: Option<String> = row.try_get("publication_digest").map_err(sql_error)?;
    let committed_at: Option<i64> = row
        .try_get("committed_at_unix_seconds")
        .map_err(sql_error)?;
    let candidate: Option<String> = row.try_get("candidate_digest").map_err(sql_error)?;
    let checkpoint_candidate: Option<String> = row
        .try_get("checkpoint_candidate_digest")
        .map_err(sql_error)?;
    let checkpoint_publication: Option<String> = row
        .try_get("checkpoint_publication_digest")
        .map_err(sql_error)?;
    if !matches!(state.as_str(), "reserved" | "committed") {
        return Err(corrupt("operation admission has an unknown state"));
    }
    if committed_at.is_some_and(|value| value < 0) {
        return Err(corrupt("operation commit timestamp is negative"));
    }
    let request: Digest32 = row
        .try_get::<&str, _>("request_digest")
        .map_err(sql_error)?
        .parse()
        .map_err(|_| corrupt("invalid original request digest"))?;
    let root: Digest32 = row
        .try_get::<&str, _>("root_key_digest")
        .map_err(sql_error)?
        .parse()
        .map_err(|_| corrupt("invalid original root digest"))?;
    let manifest: Digest32 = row
        .try_get::<&str, _>("manifest_digest")
        .map_err(sql_error)?
        .parse()
        .map_err(|_| corrupt("invalid original manifest digest"))?;
    mutation_journal::require_publication_record(
        connection,
        &OperationIdentityV4::publication(
            owner.owner_id(),
            idempotency_key,
            checkpoint_digest,
            request,
        ),
        root,
        manifest,
    )
    .await?;
    if candidate.is_none() && checkpoint_candidate.is_none() {
        return Ok(
            if state == "reserved" && publication.is_none() && committed_at.is_none() {
                CompactionOperationStatusV1::Reserved { checkpoint_digest }
            } else if state == "committed" {
                CompactionOperationStatusV1::TerminalFailure { checkpoint_digest }
            } else {
                CompactionOperationStatusV1::Indeterminate { checkpoint_digest }
            },
        );
    }
    if candidate.is_none() || candidate != checkpoint_candidate {
        return Ok(CompactionOperationStatusV1::Indeterminate { checkpoint_digest });
    }
    if state == "reserved" && (publication.is_some() || committed_at.is_some()) {
        return Ok(CompactionOperationStatusV1::Indeterminate { checkpoint_digest });
    }
    let retained: i64 = row
        .try_get("retain_source_until_unix_seconds")
        .map_err(sql_error)?;
    let candidate_retained: Option<i64> = row.try_get("candidate_retention").map_err(sql_error)?;
    if candidate_retained != Some(retained) {
        return Ok(CompactionOperationStatusV1::Indeterminate { checkpoint_digest });
    }
    let retain_source_until_unix_seconds =
        u64::try_from(retained).map_err(|_| corrupt("operation source retention is negative"))?;
    let verified = owner
        .inner
        .verify_historical_operation_tx(
            connection,
            idempotency_key,
            checkpoint_digest,
            retain_source_until_unix_seconds,
        )
        .await?
        .ok_or_else(|| corrupt("operation has a partial immutable artifact relation"))?;
    // Rebuild the signed archive and exact durable images, then bind all of
    // its identities to the admission selected in this same transaction.
    for (field, expected) in [
        ("request_digest", verified.request_digest),
        ("archive_digest", verified.archive_digest),
        ("root_key_digest", verified.root_key_digest),
        ("manifest_digest", verified.manifest_digest),
    ] {
        let stored: String = row.try_get(field).map_err(sql_error)?;
        if stored != expected.to_string() {
            return Ok(CompactionOperationStatusV1::Indeterminate { checkpoint_digest });
        }
    }
    let candidate_text = verified.candidate_digest.to_string();
    let publication_text = verified.publication_digest.to_string();
    if verified.root_key_digest != owner.root_key_digest
        || verified.checkpoint_digest != checkpoint_digest
        || candidate.as_deref() != Some(candidate_text.as_str())
        || checkpoint_publication.as_deref() != Some(publication_text.as_str())
        || publication
            .as_ref()
            .is_some_and(|value| value != &publication_text)
    {
        return Ok(CompactionOperationStatusV1::Indeterminate { checkpoint_digest });
    }
    match state.as_str() {
        "reserved" => Ok(CompactionOperationStatusV1::CommittedUnfinalized {
            checkpoint_digest,
            publication_digest: verified.publication_digest,
        }),
        "committed" if publication.is_some() && committed_at.is_some() => {
            Ok(CompactionOperationStatusV1::Committed {
                checkpoint_digest,
                publication_digest: verified.publication_digest,
            })
        }
        _ => Ok(CompactionOperationStatusV1::Indeterminate { checkpoint_digest }),
    }
}

#[cfg(test)]
#[path = "admission_query_tests.rs"]
mod tests;
