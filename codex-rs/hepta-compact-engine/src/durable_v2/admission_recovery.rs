//! Bounded metadata recovery for original compaction admission identities.
//!
//! The durable sequence is not authority. Each positive repair re-verifies the
//! original signed artifact in the same FULL, BEGIN IMMEDIATE transaction.
//! A finite sequence high-water makes progress independent of later inserts.

use codex_state::SqliteConfig;
use sqlx::Row;
use sqlx::SqliteConnection;
use sqlx::sqlite::SqliteRow;

use super::MemoryCheckpointCoordinatorV2;
use super::admission_query::CompactionOperationStatusV1;
use super::admission_query::observe_operation_tx;
use super::corrupt;
use super::fenced;
use super::sql_error;
use super::to_i64;
use crate::durable_v2::coordinator::CompactionCoordinatorErrorV2;
use crate::durable_v2::durable::ClaimOperationClockV3;
use crate::durable_v2::durable::CompactionClaimReconciliationSummaryV1;
use crate::durable_v2::durable::validate_text_identity;
use crate::durable_v2::durable::verify_publication_fence;
use crate::durable_v2::mutation_journal;
use crate::durable_v2::mutation_journal::EffectStateV4;
use crate::durable_v2::mutation_journal::transaction as mutation_transaction;
use codex_hepta_types::Digest32;

const MAX_RECOVERY_BATCH: u32 = 1_000;

type SchemaObject = (String, String, String);

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct CompactionAdmissionReconciliationSummaryV1 {
    pub inspected: u64,
    pub no_artifact: u64,
    pub committed_unfinalized: u64,
    pub already_committed: u64,
    pub indeterminate: u64,
    pub terminal_failure: u64,
    /// New durable negative transitions in this batch, not a COUNT label.
    pub quarantined: u64,
    /// A previously recorded negative disposition still blocks product use.
    pub quarantine_present: bool,
    pub round_complete: bool,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct CompactionRecoveryStartupSummaryV1 {
    pub claims: CompactionClaimReconciliationSummaryV1,
    pub admissions: CompactionAdmissionReconciliationSummaryV1,
}

// Canonicalize only the immutable embedded expected DDL with this same SQLite
// engine. Actual sqlite_schema SQL is compared byte-for-byte, never normalized
// or pattern-matched. This private in-memory database contains schema only.
async fn schema_objects(
    connection: &mut SqliteConnection,
) -> Result<Vec<(String, String, String)>, CompactionCoordinatorErrorV2> {
    sqlx::query_as(
        "SELECT type, name, sql FROM sqlite_schema
         WHERE sql IS NOT NULL AND (
             tbl_name IN ('compaction_admission_recovery_v3',
                          'compaction_admission_sequence_v4',
                          'compaction_admission_scan_v4')
             OR name = 'compaction_admission_register_sequence_v4'
         ) ORDER BY type, name",
    )
    .fetch_all(&mut *connection)
    .await
    .map_err(sql_error)
}

pub(super) async fn migrate(
    transaction: &mut SqliteConnection,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let (legacy_objects, new_objects): (i64, i64) = sqlx::query_as(
        "SELECT (SELECT COUNT(*) FROM sqlite_schema WHERE name IN (
            'compaction_admission_recovery_v3',
            'compaction_admission_recovery_state_v3',
            'compaction_admission_recovery_identity_v3',
            'compaction_admission_recovery_no_delete_v3'
         )), (SELECT COUNT(*) FROM sqlite_schema WHERE name IN (
            'compaction_admission_sequence_v4',
            'compaction_admission_sequence_owner_v4',
            'compaction_admission_sequence_no_update_v4',
            'compaction_admission_sequence_no_delete_v4',
            'compaction_admission_register_sequence_v4',
            'compaction_admission_scan_v4',
            'compaction_admission_scan_no_delete_v4',
            'compaction_admission_scan_forward_v4'
         ))",
    )
    .fetch_one(&mut *transaction)
    .await
    .map_err(sql_error)?;
    if !matches!((legacy_objects, new_objects), (0, 0) | (4, 0) | (4, 8)) {
        return Err(corrupt(
            "partial admission recovery schema is not a supported migration",
        ));
    }
    sqlx::raw_sql(include_str!("admission_recovery_schema.sql"))
        .execute(&mut *transaction)
        .await
        .map_err(sql_error)?;

    // Only the immutable reference DDL uses this independently named memory
    // database. The actual owner transaction above stays on its FULL pool.
    let expected_pool = SqliteConfig::open_durable_evidence_url("sqlite::memory:")
        .await
        .map_err(sql_error)?;
    let mut expected = expected_pool.acquire().await.map_err(sql_error)?;
    sqlx::query(
        "CREATE TABLE compaction_publication_admissions_v2 (
            owner_id TEXT NOT NULL, idempotency_key TEXT NOT NULL,
            PRIMARY KEY (owner_id, idempotency_key)
         ) WITHOUT ROWID",
    )
    .execute(&mut *expected)
    .await
    .map_err(sql_error)?;
    sqlx::raw_sql(include_str!("admission_recovery_schema.sql"))
        .execute(&mut *expected)
        .await
        .map_err(sql_error)?;
    let expected_objects = schema_objects(&mut expected).await?;
    expected.close().await.map_err(sql_error)?;
    expected_pool.close().await;
    // Only these three complete producer representations are supported: all
    // embedded LF, all embedded CRLF, or the original Rust-literal LF recovery
    // objects followed by CRLF embedded scan objects. Canonicalize the immutable
    // reference only; actual database SQL remains an exact, unmodified vector.
    let known = known_schema_representations(expected_objects);
    let actual = schema_objects(transaction).await?;
    if !known.iter().any(|expected| actual == *expected) {
        return Err(corrupt("unknown admission recovery or scan schema"));
    }

    if new_objects == 0 {
        // One-time metadata-only backfill. It copies keys, never payloads or
        // admission timestamps. New admissions receive larger sequence numbers
        // from the trigger in their own publication-reservation transaction.
        sqlx::query(
            "INSERT INTO compaction_admission_sequence_v4(owner_id, idempotency_key)
             SELECT owner_id, idempotency_key FROM compaction_publication_admissions_v2
             ORDER BY reserved_at_unix_seconds, owner_id, idempotency_key",
        )
        .execute(&mut *transaction)
        .await
        .map_err(sql_error)?;
    }
    let broken: bool = sqlx::query_scalar(
        "SELECT EXISTS(
             SELECT 1 FROM compaction_publication_admissions_v2 AS a
             LEFT JOIN compaction_admission_sequence_v4 AS s
               ON s.owner_id = a.owner_id AND s.idempotency_key = a.idempotency_key
             WHERE s.sequence IS NULL
         ) OR EXISTS(
             SELECT 1 FROM compaction_admission_sequence_v4 AS s
             LEFT JOIN compaction_publication_admissions_v2 AS a
               ON a.owner_id = s.owner_id AND a.idempotency_key = s.idempotency_key
             WHERE a.owner_id IS NULL OR s.sequence <= 0
         )",
    )
    .fetch_one(&mut *transaction)
    .await
    .map_err(sql_error)?;
    if broken {
        return Err(corrupt(
            "admission scan order is not exactly bound to original keys",
        ));
    }
    Ok(())
}

fn known_schema_representations(
    embedded: Vec<SchemaObject>,
) -> [Vec<SchemaObject>; 3] {
    let lf: Vec<_> = embedded
        .into_iter()
        .map(|(kind, name, sql)| (kind, name, sql.replace("\r\n", "\n")))
        .collect();
    let crlf = lf
        .iter()
        .map(|(kind, name, sql)| (kind.clone(), name.clone(), sql.replace('\n', "\r\n")))
        .collect();
    let legacy_lf_scan_crlf = lf
        .iter()
        .map(|(kind, name, sql)| {
            let sql = if matches!(
                name.as_str(),
                "compaction_admission_recovery_v3"
                    | "compaction_admission_recovery_state_v3"
                    | "compaction_admission_recovery_identity_v3"
                    | "compaction_admission_recovery_no_delete_v3"
            ) {
                sql.clone()
            } else {
                sql.replace('\n', "\r\n")
            };
            (kind.clone(), name.clone(), sql)
        })
        .collect();
    [lf, crlf, legacy_lf_scan_crlf]
}

#[derive(Clone, Copy)]
struct ScanCursor {
    round: i64,
    last: i64,
    high: i64,
}

async fn next_cursor(
    connection: &mut SqliteConnection,
    owner_id: &str,
) -> Result<(Option<ScanCursor>, ScanCursor), CompactionCoordinatorErrorV2> {
    let stored: Option<(i64, i64, i64)> = sqlx::query_as(
        "SELECT round, last_sequence, high_sequence
         FROM compaction_admission_scan_v4 WHERE owner_id = ?",
    )
    .bind(owner_id)
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?;
    let previous = stored.map(|(round, last, high)| ScanCursor { round, last, high });
    if let Some(cursor) = previous {
        if cursor.round <= 0 || cursor.last < 0 || cursor.high < cursor.last {
            return Err(corrupt("invalid admission scan cursor"));
        }
        let identities: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM compaction_admission_sequence_v4
             WHERE owner_id = ? AND sequence IN (?, ?)",
        )
        .bind(owner_id)
        .bind(cursor.last)
        .bind(cursor.high)
        .fetch_one(&mut *connection)
        .await
        .map_err(sql_error)?;
        let required =
            i64::from(cursor.last > 0) + i64::from(cursor.high > 0 && cursor.high != cursor.last);
        if identities != required {
            return Err(corrupt(
                "admission scan cursor lost its exact owner sequence",
            ));
        }
        if cursor.last < cursor.high {
            return Ok((previous, cursor));
        }
    }
    let high: i64 = sqlx::query_scalar(
        "SELECT COALESCE(MAX(sequence), 0) FROM compaction_admission_sequence_v4
         WHERE owner_id = ?",
    )
    .bind(owner_id)
    .fetch_one(&mut *connection)
    .await
    .map_err(sql_error)?;
    let round = previous
        .map_or(Some(1), |old| old.round.checked_add(1))
        .ok_or(CompactionCoordinatorErrorV2::Invalid(
            "admission scan round overflow",
        ))?;
    if previous.is_some_and(|old| high < old.high) {
        return Err(corrupt("admission scan high-water moved backwards"));
    }
    Ok((
        previous,
        ScanCursor {
            round,
            last: 0,
            high,
        },
    ))
}

async fn save_cursor(
    connection: &mut SqliteConnection,
    owner_id: &str,
    previous: Option<ScanCursor>,
    current: ScanCursor,
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let changed = if let Some(old) = previous {
        sqlx::query(
            "UPDATE compaction_admission_scan_v4
             SET round = ?, last_sequence = ?, high_sequence = ?, observed_at_unix_seconds = ?
             WHERE owner_id = ? AND round = ? AND last_sequence = ? AND high_sequence = ?",
        )
        .bind(current.round)
        .bind(current.last)
        .bind(current.high)
        .bind(to_i64(now, "admission scan time")?)
        .bind(owner_id)
        .bind(old.round)
        .bind(old.last)
        .bind(old.high)
        .execute(&mut *connection)
        .await
        .map_err(sql_error)?
    } else {
        sqlx::query(
            "INSERT INTO compaction_admission_scan_v4
             (owner_id, round, last_sequence, high_sequence, observed_at_unix_seconds)
             VALUES (?, ?, ?, ?, ?)",
        )
        .bind(owner_id)
        .bind(current.round)
        .bind(current.last)
        .bind(current.high)
        .bind(to_i64(now, "admission scan time")?)
        .execute(&mut *connection)
        .await
        .map_err(sql_error)?
    };
    if changed.rows_affected() != 1 {
        return Err(fenced("admission scan cursor lost its durable CAS"));
    }
    Ok(())
}

struct Admission {
    sequence: i64,
    key: String,
    checkpoint: Digest32,
    request: String,
    archive: String,
    root: String,
    manifest: String,
    retention: i64,
    reserved_at: i64,
}

impl Admission {
    fn from_row(row: SqliteRow) -> Result<Self, CompactionCoordinatorErrorV2> {
        let key: String = row.try_get("idempotency_key").map_err(sql_error)?;
        validate_text_identity("admission recovery key", &key)?;
        let checkpoint_text: String = row.try_get("checkpoint_digest").map_err(sql_error)?;
        let checkpoint = checkpoint_text
            .parse()
            .map_err(|_| corrupt("admission recovery checkpoint is invalid"))?;
        let value = Self {
            sequence: row.try_get("sequence").map_err(sql_error)?,
            key,
            checkpoint,
            request: row.try_get("request_digest").map_err(sql_error)?,
            archive: row.try_get("archive_digest").map_err(sql_error)?,
            root: row.try_get("root_key_digest").map_err(sql_error)?,
            manifest: row.try_get("manifest_digest").map_err(sql_error)?,
            retention: row
                .try_get("retain_source_until_unix_seconds")
                .map_err(sql_error)?,
            reserved_at: row.try_get("reserved_at_unix_seconds").map_err(sql_error)?,
        };
        if value.sequence <= 0 || value.retention < 0 || value.reserved_at < 0 {
            return Err(corrupt("admission recovery ordering or time is invalid"));
        }
        Ok(value)
    }
}

struct RecoveryObservation {
    checkpoint: String,
    state: String,
    publication: Option<String>,
    detail: String,
    revision: i64,
}

impl RecoveryObservation {
    fn blocking(&self) -> bool {
        matches!(
            self.state.as_str(),
            "indeterminate" | "terminal-failure" | "quarantined"
        )
    }
}

async fn prior_observation(
    connection: &mut SqliteConnection,
    owner_id: &str,
    key: &str,
) -> Result<Option<RecoveryObservation>, CompactionCoordinatorErrorV2> {
    sqlx::query(
        "SELECT checkpoint_digest, recovery_state, observed_publication_digest,
                detail_digest, observation_revision
         FROM compaction_admission_recovery_v3 WHERE owner_id = ? AND idempotency_key = ?",
    )
    .bind(owner_id)
    .bind(key)
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?
    .map(|row| {
        let value = RecoveryObservation {
            checkpoint: row.try_get("checkpoint_digest").map_err(sql_error)?,
            state: row.try_get("recovery_state").map_err(sql_error)?,
            publication: row
                .try_get("observed_publication_digest")
                .map_err(sql_error)?,
            detail: row.try_get("detail_digest").map_err(sql_error)?,
            revision: row.try_get("observation_revision").map_err(sql_error)?,
        };
        if value.revision <= 0
            || !matches!(
                value.state.as_str(),
                "no-artifact"
                    | "committed-unfinalized"
                    | "indeterminate"
                    | "terminal-failure"
                    | "quarantined"
                    | "committed"
            )
        {
            return Err(corrupt("unknown admission recovery observation"));
        }
        Ok(value)
    })
    .transpose()
}

struct Observation<'a> {
    admission: &'a Admission,
    state: &'static str,
    reason: &'static str,
    publication: Option<Digest32>,
    prior: Option<&'a RecoveryObservation>,
}

async fn record_observation(
    connection: &mut SqliteConnection,
    owner_id: &str,
    observed: Observation<'_>,
    now: u64,
) -> Result<u64, CompactionCoordinatorErrorV2> {
    let checkpoint = observed.admission.checkpoint.to_string();
    let publication = observed.publication.map(|digest| digest.to_string());
    let detail = Digest32::of_bytes(
        format!(
            "{owner_id}\0{}\0{checkpoint}\0{}\0{}\0{}",
            observed.admission.key,
            observed.state,
            publication.as_deref().unwrap_or(""),
            observed.reason
        )
        .as_bytes(),
    )
    .to_string();
    if let Some(prior) = observed.prior {
        if prior.checkpoint != checkpoint {
            return Err(corrupt(
                "admission recovery observation has another checkpoint",
            ));
        }
        // Legacy negative observations retain all eight original columns.
        // No cached or newly verified positive fact silently clears the hold.
        if prior.blocking()
            || (prior.state == observed.state
                && prior.publication == publication
                && prior.detail == detail)
        {
            return Ok(0);
        }
    }
    let revision = observed
        .prior
        .map_or(Some(1), |prior| prior.revision.checked_add(1))
        .ok_or(CompactionCoordinatorErrorV2::Invalid(
            "admission observation revision overflow",
        ))?;
    let changed = sqlx::query(
        "INSERT INTO compaction_admission_recovery_v3
         (owner_id, idempotency_key, checkpoint_digest, recovery_state,
          observed_publication_digest, detail_digest, observation_revision, observed_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?)
         ON CONFLICT(owner_id, idempotency_key) DO UPDATE SET
           recovery_state = excluded.recovery_state,
           observed_publication_digest = excluded.observed_publication_digest,
           detail_digest = excluded.detail_digest,
           observation_revision = excluded.observation_revision,
           observed_at_unix_seconds = excluded.observed_at_unix_seconds
         WHERE compaction_admission_recovery_v3.checkpoint_digest = excluded.checkpoint_digest
           AND compaction_admission_recovery_v3.observation_revision = ?
           AND compaction_admission_recovery_v3.recovery_state NOT IN
               ('indeterminate', 'terminal-failure', 'quarantined')",
    )
    .bind(owner_id).bind(&observed.admission.key).bind(&checkpoint)
    .bind(observed.state).bind(&publication).bind(&detail).bind(revision)
    .bind(to_i64(now, "admission recovery observation time")?)
    .bind(observed.prior.map(|prior| prior.revision))
    .execute(&mut *connection).await.map_err(sql_error)?.rows_affected();
    if changed != 1 {
        return Err(fenced("admission recovery observation lost its CAS"));
    }
    Ok(u64::from(observed.state == "quarantined"))
}

async fn finalize_original_admission(
    connection: &mut SqliteConnection,
    owner: &MemoryCheckpointCoordinatorV2,
    admission: &Admission,
    publication: Digest32,
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let owner_id = owner.owner_id();
    let retention =
        u64::try_from(admission.retention).map_err(|_| corrupt("negative original retention"))?;
    let signed = owner
        .inner
        .verify_historical_operation_tx(connection, &admission.key, admission.checkpoint, retention)
        .await?
        .ok_or_else(|| corrupt("admission repair lost its actual signed artifact"))?;
    if signed.publication_digest != publication
        || signed.checkpoint_digest != admission.checkpoint
        || signed.request_digest.to_string() != admission.request
        || signed.archive_digest.to_string() != admission.archive
        || signed.root_key_digest.to_string() != admission.root
        || signed.manifest_digest.to_string() != admission.manifest
    {
        return Err(corrupt(
            "admission repair differs from the actual original signed operation",
        ));
    }
    let fence = owner.publication_fence(now);
    let mutation = signed
        .mutation_identity
        .prepare(connection, &fence, EffectStateV4::Pending)
        .await?;
    let authorization = mutation_transaction::issue(
        connection,
        &mutation,
        &fence,
        mutation_transaction::finalization_phase(&mutation, &fence)?,
    )
    .await?;
    let publication = publication.to_string();
    let finalized_at = to_i64(now, "admission recovery finalization time")?;
    // This timestamp records recovery finalization, not the earlier artifact's
    // physical SQLite commit. Known committed_at is never rewritten.
    let changed = sqlx::query(
        "UPDATE compaction_publication_admissions_v2
         SET state = 'committed', publication_digest = ?, committed_at_unix_seconds = ?
         WHERE owner_id = ? AND idempotency_key = ? AND checkpoint_digest = ?
           AND request_digest = ? AND archive_digest = ? AND root_key_digest = ?
           AND manifest_digest = ? AND retain_source_until_unix_seconds = ?
           AND reserved_at_unix_seconds = ?
           AND state = 'reserved' AND publication_digest IS NULL
           AND committed_at_unix_seconds IS NULL AND released_at_unix_seconds IS NULL",
    )
    .bind(&publication)
    .bind(finalized_at)
    .bind(owner_id)
    .bind(&admission.key)
    .bind(admission.checkpoint.to_string())
    .bind(&admission.request)
    .bind(&admission.archive)
    .bind(&admission.root)
    .bind(&admission.manifest)
    .bind(admission.retention)
    .bind(admission.reserved_at)
    .execute(&mut *connection)
    .await
    .map_err(sql_error)?
    .rows_affected();
    if changed != 1 {
        return Err(fenced(
            "verified admission finalization lost its original identity",
        ));
    }
    let actual: (String, Option<String>, Option<i64>) = sqlx::query_as(
        "SELECT state, publication_digest, committed_at_unix_seconds
         FROM compaction_publication_admissions_v2 WHERE owner_id = ? AND idempotency_key = ?",
    )
    .bind(owner_id)
    .bind(&admission.key)
    .fetch_one(&mut *connection)
    .await
    .map_err(sql_error)?;
    if actual
        != (
            "committed".to_owned(),
            Some(publication),
            Some(finalized_at),
        )
    {
        return Err(corrupt(
            "admission finalization did not retain the verified outcome",
        ));
    }
    mutation_journal::complete(connection, &mutation, &fence, now).await?;
    authorization.finish(connection, &fence).await?;
    Ok(())
}

async fn complete_original_terminal_journal(
    connection: &mut SqliteConnection,
    owner: &MemoryCheckpointCoordinatorV2,
    admission: &Admission,
    publication: Digest32,
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    let retention =
        u64::try_from(admission.retention).map_err(|_| corrupt("negative original retention"))?;
    let signed = owner
        .inner
        .verify_historical_operation_tx(connection, &admission.key, admission.checkpoint, retention)
        .await?
        .ok_or_else(|| corrupt("terminal journal recovery lost its actual signed artifact"))?;
    if signed.publication_digest != publication
        || signed.checkpoint_digest != admission.checkpoint
        || signed.request_digest.to_string() != admission.request
        || signed.archive_digest.to_string() != admission.archive
        || signed.root_key_digest.to_string() != admission.root
        || signed.manifest_digest.to_string() != admission.manifest
    {
        return Err(corrupt(
            "terminal journal recovery differs from the signed original operation",
        ));
    }
    let committed: i64 = sqlx::query_scalar(
        "SELECT committed_at_unix_seconds FROM compaction_publication_admissions_v2
         WHERE owner_id = ? AND idempotency_key = ? AND checkpoint_digest = ?
           AND state = 'committed' AND publication_digest = ?
           AND committed_at_unix_seconds IS NOT NULL",
    )
    .bind(owner.owner_id())
    .bind(&admission.key)
    .bind(admission.checkpoint.to_string())
    .bind(publication.to_string())
    .fetch_optional(&mut *connection)
    .await
    .map_err(sql_error)?
    .ok_or_else(|| corrupt("terminal journal recovery lost the original commit relation"))?;
    let committed =
        u64::try_from(committed).map_err(|_| corrupt("negative original admission commit time"))?;
    let fence = owner.publication_fence(now);
    let mutation = signed
        .mutation_identity
        .prepare(connection, &fence, EffectStateV4::Committed(committed))
        .await?;
    // This only completes an imported V3 preparation's real crash window.
    // Existing terminal journal and admission columns remain byte-for-byte.
    mutation_journal::complete_observed(connection, &mutation, &fence, committed).await?;
    Ok(())
}

async fn fresh_fence(
    owner: &MemoryCheckpointCoordinatorV2,
    connection: &mut SqliteConnection,
    clock: &mut ClaimOperationClockV3<'_>,
) -> Result<u64, CompactionCoordinatorErrorV2> {
    let now = clock.sample_seconds()?;
    verify_publication_fence(connection, owner.owner_id(), &owner.publication_fence(now)).await?;
    Ok(now)
}

pub(super) async fn reconcile_admissions(
    owner: &MemoryCheckpointCoordinatorV2,
    limit: u32,
    clock: &mut ClaimOperationClockV3<'_>,
) -> Result<CompactionAdmissionReconciliationSummaryV1, CompactionCoordinatorErrorV2> {
    if limit == 0 || limit > MAX_RECOVERY_BATCH {
        return Err(CompactionCoordinatorErrorV2::Invalid(
            "admission recovery batch must contain 1..=1000 rows",
        ));
    }
    clock.sample_seconds()?;
    let mut transaction = owner
        .metadata
        .begin_with("BEGIN IMMEDIATE")
        .await
        .map_err(sql_error)?;
    fresh_fence(owner, &mut transaction, clock).await?;
    let (previous, mut cursor) = next_cursor(&mut transaction, owner.owner_id()).await?;
    let rows = sqlx::query(
        "SELECT s.sequence, a.idempotency_key, a.checkpoint_digest,
                a.request_digest, a.archive_digest, a.root_key_digest, a.manifest_digest,
                a.retain_source_until_unix_seconds, a.reserved_at_unix_seconds
         FROM compaction_admission_sequence_v4 AS s
         JOIN compaction_publication_admissions_v2 AS a
           ON a.owner_id = s.owner_id AND a.idempotency_key = s.idempotency_key
         WHERE s.owner_id = ? AND s.sequence > ? AND s.sequence <= ?
         ORDER BY s.sequence LIMIT ?",
    )
    .bind(owner.owner_id())
    .bind(cursor.last)
    .bind(cursor.high)
    .bind(i64::from(limit))
    .fetch_all(&mut *transaction)
    .await
    .map_err(sql_error)?;
    if rows.is_empty() && cursor.last != cursor.high {
        return Err(corrupt("admission scan has a missing bounded page"));
    }
    let mut summary = CompactionAdmissionReconciliationSummaryV1::default();
    for row in rows {
        fresh_fence(owner, &mut transaction, clock).await?;
        let admission = Admission::from_row(row)?;
        if admission.sequence <= cursor.last || admission.sequence > cursor.high {
            return Err(corrupt("admission scan returned an out-of-order identity"));
        }
        let prior = prior_observation(&mut transaction, owner.owner_id(), &admission.key).await?;
        if let Some(prior) = &prior
            && prior.checkpoint != admission.checkpoint.to_string()
        {
            return Err(corrupt(
                "admission recovery observation has another checkpoint",
            ));
        }
        summary.inspected += 1;
        // A preserved negative is a hold, never authority. It still advances
        // the cursor so a first-page hold cannot indefinitely hide later keys.
        if prior.as_ref().is_some_and(RecoveryObservation::blocking) {
            cursor.last = admission.sequence;
            continue;
        }
        let status = observe_operation_tx(owner, &mut transaction, &admission.key).await?;
        let now = fresh_fence(owner, &mut transaction, clock).await?;
        let (state, reason, publication) = match status {
            CompactionOperationStatusV1::Reserved { checkpoint_digest }
            | CompactionOperationStatusV1::NoArtifact { checkpoint_digest } => {
                if checkpoint_digest != admission.checkpoint {
                    return Err(corrupt("reserved admission observation identity differs"));
                }
                summary.no_artifact += 1;
                ("no-artifact", "exact-original-has-no-artifact", None)
            }
            CompactionOperationStatusV1::CommittedUnfinalized {
                checkpoint_digest,
                publication_digest,
            } => {
                if checkpoint_digest != admission.checkpoint {
                    return Err(corrupt(
                        "unfinalized admission observation identity differs",
                    ));
                }
                finalize_original_admission(
                    &mut transaction,
                    owner,
                    &admission,
                    publication_digest,
                    now,
                )
                .await?;
                summary.committed_unfinalized += 1;
                (
                    "committed",
                    "verified-original-commit",
                    Some(publication_digest),
                )
            }
            CompactionOperationStatusV1::Committed {
                checkpoint_digest,
                publication_digest,
            } => {
                if checkpoint_digest != admission.checkpoint {
                    return Err(corrupt("committed admission observation identity differs"));
                }
                complete_original_terminal_journal(
                    &mut transaction,
                    owner,
                    &admission,
                    publication_digest,
                    now,
                )
                .await?;
                summary.already_committed += 1;
                (
                    "committed",
                    "verified-original-commit",
                    Some(publication_digest),
                )
            }

            CompactionOperationStatusV1::Indeterminate { checkpoint_digest }
            | CompactionOperationStatusV1::Quarantined { checkpoint_digest } => {
                if checkpoint_digest != admission.checkpoint {
                    return Err(corrupt(
                        "indeterminate admission observation identity differs",
                    ));
                }
                summary.indeterminate += 1;
                (
                    "quarantined",
                    "exact-original-relation-is-indeterminate",
                    None,
                )
            }
            CompactionOperationStatusV1::TerminalFailure { checkpoint_digest } => {
                if checkpoint_digest != admission.checkpoint {
                    return Err(corrupt("terminal admission observation identity differs"));
                }
                summary.terminal_failure += 1;
                ("quarantined", "committed-original-has-no-artifact", None)
            }
            CompactionOperationStatusV1::Absent => {
                return Err(corrupt("selected original admission disappeared"));
            }
        };
        summary.quarantined += record_observation(
            &mut transaction,
            owner.owner_id(),
            Observation {
                admission: &admission,
                state,
                reason,
                publication,
                prior: prior.as_ref(),
            },
            now,
        )
        .await?;
        cursor.last = admission.sequence;
    }
    summary.round_complete = cursor.last == cursor.high;
    summary.quarantine_present = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM compaction_admission_recovery_v3
         WHERE owner_id = ? AND recovery_state IN ('indeterminate', 'terminal-failure', 'quarantined'))",
    )
    .bind(owner.owner_id()).fetch_one(&mut *transaction).await.map_err(sql_error)?;
    let expiry = owner.current_lease_expiry_tx(&mut transaction).await?;
    let now = fresh_fence(owner, &mut transaction, clock).await?;
    if now >= expiry {
        return Err(fenced("admission recovery outlived its owner lease"));
    }
    save_cursor(&mut transaction, owner.owner_id(), previous, cursor, now).await?;
    // Cursor, observations and exact metadata repairs commit together.
    fresh_fence(owner, &mut transaction, clock).await?;
    transaction.commit().await.map_err(sql_error)?;
    if clock.sample_seconds()? >= expiry {
        return Err(fenced("admission recovery outlived its owner lease"));
    }
    Ok(summary)
}

/// Only refine a freshly observed nonpositive status. A cached recovery label
/// can never establish a committed artifact, bypass its revalidation or grant
/// current payload use. Verified historical commit facts remain visible even
/// while an old negative disposition separately blocks startup.
pub(super) async fn refine_observed_status(
    connection: &mut SqliteConnection,
    owner_id: &str,
    key: &str,
    status: CompactionOperationStatusV1,
) -> Result<CompactionOperationStatusV1, CompactionCoordinatorErrorV2> {
    let checkpoint = match &status {
        CompactionOperationStatusV1::Absent
        | CompactionOperationStatusV1::Committed { .. }
        | CompactionOperationStatusV1::CommittedUnfinalized { .. } => return Ok(status),
        CompactionOperationStatusV1::Reserved { checkpoint_digest }
        | CompactionOperationStatusV1::NoArtifact { checkpoint_digest }
        | CompactionOperationStatusV1::Indeterminate { checkpoint_digest }
        | CompactionOperationStatusV1::TerminalFailure { checkpoint_digest }
        | CompactionOperationStatusV1::Quarantined { checkpoint_digest } => *checkpoint_digest,
    };
    let Some(prior) = prior_observation(connection, owner_id, key).await? else {
        return Ok(status);
    };
    if prior.checkpoint != checkpoint.to_string() {
        return Err(corrupt(
            "operation recovery disposition has another checkpoint",
        ));
    }
    if prior.blocking() {
        return Ok(CompactionOperationStatusV1::Quarantined {
            checkpoint_digest: checkpoint,
        });
    }
    if prior.state == "no-artifact"
        && matches!(status, CompactionOperationStatusV1::Reserved { .. })
    {
        return Ok(CompactionOperationStatusV1::NoArtifact {
            checkpoint_digest: checkpoint,
        });
    }
    Ok(status)
}

#[cfg(test)]
#[path = "admission_recovery_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "admission_recovery_schema_tests.rs"]
mod schema_tests;
