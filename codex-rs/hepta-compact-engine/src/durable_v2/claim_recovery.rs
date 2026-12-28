//! Worker-bound claims in the existing FULL-durability database.
//! Legacy entry points retain their explicit supplied-time contract. Worker
//! entry points carry one AuthorityClock through awaits and recheck the same
//! absolute deadline after BEGIN IMMEDIATE; no scheduler is activated here.

use codex_hepta_types::Digest32;
use sqlx::Row;
use sqlx::SqliteConnection;
use sqlx::sqlite::SqliteRow;

use super::DurableCompactionError;
use super::DurableCompactionOutboxEventV1;
use super::DurableCompactionStoreV1;
use super::MAX_DURABLE_COMPACTION_OUTBOX_PAYLOAD_BYTES;
use super::PublicationFenceV2;
use super::conflict;
use super::corrupt;
use super::invalid;
use super::outbox_event_id;
use super::parse_digest;
use super::to_i64;
use super::validate_text_identity;
use super::verify_publication_fence;

#[path = "claim_clock.rs"]
mod clock;
pub(in crate::durable_v2) use clock::ClaimOperationClockV3;

const LEGACY_OUTBOX_CLAIM_SECONDS: u64 = 300;
const DEFAULT_RECOVERY_BATCH: u32 = 256;
const MAX_RECOVERY_BATCH: u32 = 1_000;
const MAX_OUTBOX_CLAIM_SECONDS: u64 = 3_600;
const LEGACY_OUTBOX_WORKER_ID: &str = "legacy-product-worker";

/// Inputs select a worker and an absolute, exclusive deadline, not authority.
#[derive(Clone, Copy, Debug)]
pub struct CompactionOutboxClaimRequestV3<'a> {
    pub worker_id: &'a str,
    pub claim_token: &'a str,
    pub claim_deadline_unix_seconds: u64,
}

/// Only the durable claim path constructs this receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableCompactionOutboxClaimV2 {
    owner_id: String,
    worker_id: String,
    claim_deadline_unix_seconds: u64,
    claimed_at_unix_seconds: u64,
    lease_epoch: u64,
    event: DurableCompactionOutboxEventV1,
}

impl DurableCompactionOutboxClaimV2 {
    #[must_use]
    pub fn owner_id(&self) -> &str {
        &self.owner_id
    }
    #[must_use]
    pub fn worker_id(&self) -> &str {
        &self.worker_id
    }
    #[must_use]
    pub fn claim_deadline_unix_seconds(&self) -> u64 {
        self.claim_deadline_unix_seconds
    }
    #[must_use]
    pub fn claimed_at_unix_seconds(&self) -> u64 {
        self.claimed_at_unix_seconds
    }
    #[must_use]
    pub fn lease_epoch(&self) -> u64 {
        self.lease_epoch
    }
    #[must_use]
    pub fn event(&self) -> &DurableCompactionOutboxEventV1 {
        &self.event
    }
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct CompactionClaimReconciliationSummaryV1 {
    pub inspected: u64,
    pub requeued: u64,
    pub quarantined_orphans: u64,
    pub legacy_requeued: u64,
    /// Retained quarantine still blocks default recovery when the new-write
    /// count is zero. Repeated reconciliation does not count another write.
    pub quarantine_present: bool,
    /// Uninspected structural orphans remain after this bounded batch. They
    /// block default recovery without being counted as completed quarantine.
    pub quarantine_pending: bool,
}

pub(super) async fn migrate(
    transaction: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    let columns = sqlx::query("PRAGMA table_info(compaction_outbox)")
        .fetch_all(&mut *transaction)
        .await?;
    let protocol = columns
        .iter()
        .find(|row| row.get::<String, _>("name") == "claim_protocol_version");
    if let Some(column) = protocol {
        if column.try_get::<String, _>("type")? != "INTEGER"
            || column.try_get::<i64, _>("notnull")? != 1
            || column
                .try_get::<Option<String>, _>("dflt_value")?
                .as_deref()
                != Some("1")
        {
            return Err(corrupt(
                "claim protocol column has an unexpected definition",
            ));
        }
    } else {
        let had_v3: bool = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM sqlite_schema
             WHERE type = 'table' AND name = 'compaction_outbox_claim_leases_v3')",
        )
        .fetch_one(&mut *transaction)
        .await?;
        sqlx::query(
            "ALTER TABLE compaction_outbox ADD COLUMN claim_protocol_version
             INTEGER NOT NULL DEFAULT 1 CHECK (claim_protocol_version IN (1, 3))",
        )
        .execute(&mut *transaction)
        .await?;
        if had_v3 {
            // Existing V3 schema is not evidence that a missing lease was a
            // legacy claim. Attempted rows are conservatively adopted; missing
            // metadata will be quarantined, never renewed by this migration.
            sqlx::query(
                "UPDATE compaction_outbox SET claim_protocol_version = 3
                 WHERE state = 'claimed' OR attempt_count > 0
                    OR EXISTS (
                        SELECT 1 FROM compaction_outbox_claim_leases_v3 AS lease
                        WHERE lease.owner_id = compaction_outbox.owner_id
                          AND lease.event_id = compaction_outbox.event_id
                    )",
            )
            .execute(&mut *transaction)
            .await?;
        }
    }
    let invalid_protocol: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM compaction_outbox
         WHERE claim_protocol_version NOT IN (1, 3))",
    )
    .fetch_one(&mut *transaction)
    .await?;
    if invalid_protocol {
        return Err(corrupt("unknown durable outbox claim protocol"));
    }
    migrate_event_scoped_tokens(transaction).await?;
    sqlx::raw_sql(include_str!("claim_recovery_schema.sql"))
        .execute(&mut *transaction)
        .await?;
    Ok(())
}

/// The public compatibility API has always scoped a claim token to an event.
/// The historical V3 owner-wide UNIQUE also covered completed leases and
/// rejected the next independent event when callers reused their token.
/// Rebuild only that known table shape, without changing any stored claim.
async fn migrate_event_scoped_tokens(
    transaction: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    let indexes = sqlx::query(
        "SELECT name, origin, \"unique\" AS is_unique, partial
         FROM pragma_index_list('compaction_outbox_claim_leases_v3')",
    )
    .fetch_all(&mut *transaction)
    .await?;
    let mut legacy_token_unique = false;
    let mut unsupported_index = false;
    for index in indexes {
        let name: String = index.try_get("name")?;
        let origin: String = index.try_get("origin")?;
        if origin == "pk" {
            continue;
        }
        if origin == "u" && index.try_get::<i64, _>("is_unique")? == 1 {
            let columns: Vec<String> =
                sqlx::query_scalar("SELECT name FROM pragma_index_info(?) ORDER BY seqno")
                    .bind(&name)
                    .fetch_all(&mut *transaction)
                    .await?;
            if columns == ["owner_id", "claim_token_digest"] {
                legacy_token_unique = true;
            } else {
                unsupported_index = true;
            }
        } else if name == "compaction_outbox_claim_deadline_v3"
            && origin == "c"
            && index.try_get::<i64, _>("is_unique")? == 0
            && index.try_get::<i64, _>("partial")? == 0
        {
            let columns: Vec<(String, i64, String)> = sqlx::query_as(
                "SELECT name, \"desc\", coll FROM pragma_index_xinfo(?)
                 WHERE key = 1 ORDER BY seqno",
            )
            .bind(&name)
            .fetch_all(&mut *transaction)
            .await?;
            let expected = [
                "owner_id",
                "state",
                "claim_deadline_unix_seconds",
                "event_id",
            ];
            if columns.len() != expected.len()
                || columns
                    .iter()
                    .zip(expected)
                    .any(|((name, descending, collation), expected)| {
                        name != expected || *descending != 0 || collation != "BINARY"
                    })
            {
                unsupported_index = true;
            }
        } else {
            unsupported_index = true;
        }
    }
    if !legacy_token_unique {
        return Ok(());
    }
    if unsupported_index {
        return Err(corrupt("unknown index on legacy outbox claim leases"));
    }
    // SQLite removes IF NOT EXISTS and the final statement terminator from
    // sqlite_schema.sql. Normalize only our immutable expected DDL; compare
    // the actual SQL byte-for-byte so unknown CHECK/FK/collation rules are
    // never silently discarded by the table rebuild.
    let expected_ddl = include_str!("claim_lease_legacy_v3_fixture.sql")
        .trim()
        .strip_prefix("CREATE TABLE IF NOT EXISTS ")
        .and_then(|ddl| ddl.strip_suffix(';'))
        .ok_or_else(|| corrupt("invalid embedded legacy claim schema"))?;
    let expected_ddl = format!("CREATE TABLE {expected_ddl}");
    let actual_ddl: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema
         WHERE type = 'table' AND name = 'compaction_outbox_claim_leases_v3'",
    )
    .fetch_one(&mut *transaction)
    .await?;
    if actual_ddl != expected_ddl {
        return Err(corrupt("unknown legacy outbox claim table SQL"));
    }
    let columns = sqlx::query(
        "SELECT name, type, \"notnull\" AS required, dflt_value, pk, hidden
         FROM pragma_table_xinfo('compaction_outbox_claim_leases_v3') ORDER BY cid",
    )
    .fetch_all(&mut *transaction)
    .await?;
    let expected = [
        ("owner_id", "TEXT", 1, 1),
        ("event_id", "TEXT", 1, 2),
        ("worker_id", "TEXT", 1, 0),
        ("claim_token_digest", "TEXT", 1, 0),
        ("lease_epoch", "INTEGER", 1, 0),
        ("claim_deadline_unix_seconds", "INTEGER", 1, 0),
        ("claimed_at_unix_seconds", "INTEGER", 1, 0),
        ("completed_at_unix_seconds", "INTEGER", 0, 0),
        ("state", "TEXT", 1, 0),
    ];
    if columns.len() != expected.len() {
        return Err(corrupt("unknown legacy outbox claim lease columns"));
    }
    for (column, (name, kind, required, primary)) in columns.iter().zip(expected) {
        if column.try_get::<String, _>("name")? != name
            || column.try_get::<String, _>("type")? != kind
            || column.try_get::<i64, _>("required")? != required
            || column.try_get::<i64, _>("pk")? != primary
            || column.try_get::<i64, _>("hidden")? != 0
            || column.try_get::<Option<String>, _>("dflt_value")?.is_some()
        {
            return Err(corrupt("unknown legacy outbox claim lease definition"));
        }
    }
    let dependent_schema: bool = sqlx::query_scalar(
        "SELECT EXISTS(
            SELECT 1 FROM sqlite_schema
            WHERE type = 'trigger' AND tbl_name = 'compaction_outbox_claim_leases_v3'
         ) OR EXISTS(
            SELECT 1 FROM sqlite_schema AS schema
            JOIN pragma_foreign_key_list(schema.name) AS dependency
            WHERE schema.type = 'table'
              AND dependency.\"table\" = 'compaction_outbox_claim_leases_v3'
         )",
    )
    .fetch_one(&mut *transaction)
    .await?;
    if dependent_schema {
        return Err(corrupt(
            "unknown dependent schema on legacy outbox claim leases",
        ));
    }
    sqlx::raw_sql(include_str!("claim_token_scope_migration.sql"))
        .execute(&mut *transaction)
        .await?;
    Ok(())
}

struct StoredEvent {
    event_id: String,
    publication_digest: String,
    event_kind: String,
    payload: Vec<u8>,
    payload_digest: String,
    state: String,
    attempt_count: i64,
    claim_token: Option<String>,
    protocol: i64,
}

impl StoredEvent {
    fn from_row(row: SqliteRow) -> Result<Self, DurableCompactionError> {
        Ok(Self {
            event_id: row.try_get("event_id")?,
            publication_digest: row.try_get("publication_digest")?,
            event_kind: row.try_get("event_kind")?,
            payload: row.try_get("payload")?,
            payload_digest: row.try_get("payload_digest")?,
            state: row.try_get("state")?,
            attempt_count: row.try_get("attempt_count")?,
            claim_token: row.try_get("claim_token")?,
            protocol: row.try_get("claim_protocol_version")?,
        })
    }

    fn valid_identity(&self) -> bool {
        matches!(
            self.event_kind.as_str(),
            "checkpoint-published" | "checkpoint-revoked" | "payload-gc"
        ) && !self.payload.is_empty()
            && self.payload.len() <= MAX_DURABLE_COMPACTION_OUTBOX_PAYLOAD_BYTES
            && Digest32::of_bytes(&self.payload).to_string() == self.payload_digest
            && parse_digest(&self.publication_digest, "outbox publication").is_ok_and(|digest| {
                outbox_event_id(digest, &self.event_kind).to_string() == self.event_id
            })
            && (0..=1_000).contains(&self.attempt_count)
    }

    fn matches_event(&self, event: &DurableCompactionOutboxEventV1) -> bool {
        self.valid_identity()
            && self.event_id == event.event_id.to_string()
            && self.publication_digest == event.publication_digest.to_string()
            && self.event_kind == event.event_kind
            && self.payload == event.payload
            && self.attempt_count == i64::from(event.attempt_count)
            && self.claim_token.as_deref() == Some(event.claim_token.as_str())
    }
}

struct StoredLease {
    worker_id: String,
    claim_token_digest: String,
    lease_epoch: i64,
    deadline: i64,
    claimed_at: i64,
    completed_at: Option<i64>,
    state: String,
}

impl StoredLease {
    fn from_row(row: SqliteRow) -> Result<Self, DurableCompactionError> {
        Ok(Self {
            worker_id: row.try_get("worker_id")?,
            claim_token_digest: row.try_get("claim_token_digest")?,
            lease_epoch: row.try_get("lease_epoch")?,
            deadline: row.try_get("claim_deadline_unix_seconds")?,
            claimed_at: row.try_get("claimed_at_unix_seconds")?,
            completed_at: row.try_get("completed_at_unix_seconds")?,
            state: row.try_get("state")?,
        })
    }

    fn valid_shape(&self) -> bool {
        validate_text_identity("outbox worker", &self.worker_id).is_ok()
            && parse_digest(&self.claim_token_digest, "claim token").is_ok()
            && self.lease_epoch > 0
            && self.claimed_at >= 0
            && self.deadline > self.claimed_at
            && self.deadline - self.claimed_at <= MAX_OUTBOX_CLAIM_SECONDS as i64
    }

    fn matches_active_row(&self, event: &StoredEvent) -> bool {
        self.valid_shape()
            && self.state == "claimed"
            && self.completed_at.is_none()
            && event.protocol == 3
            && event.state == "claimed"
            && event.attempt_count > 0
            && event.claim_token.as_ref().is_some_and(|token| {
                validate_text_identity("outbox claim token", token).is_ok()
                    && Digest32::of_bytes(token.as_bytes()).to_string() == self.claim_token_digest
            })
    }

    fn matches_claim(&self, claim: &DurableCompactionOutboxClaimV2) -> bool {
        self.worker_id == claim.worker_id
            && u64::try_from(self.lease_epoch).ok() == Some(claim.lease_epoch)
            && u64::try_from(self.deadline).ok() == Some(claim.claim_deadline_unix_seconds)
            && u64::try_from(self.claimed_at).ok() == Some(claim.claimed_at_unix_seconds)
    }
}

async fn read_event(
    transaction: &mut SqliteConnection,
    owner_id: &str,
    event_id: &str,
) -> Result<StoredEvent, DurableCompactionError> {
    let row = sqlx::query(
        "SELECT event_id, publication_digest, event_kind, payload, payload_digest,
                state, attempt_count, claim_token, claim_protocol_version
         FROM compaction_outbox WHERE owner_id = ? AND event_id = ?",
    )
    .bind(owner_id)
    .bind(event_id)
    .fetch_optional(&mut *transaction)
    .await?
    .ok_or_else(|| conflict("outbox event no longer exists"))?;
    StoredEvent::from_row(row)
}

async fn read_lease(
    transaction: &mut SqliteConnection,
    owner_id: &str,
    event_id: &str,
) -> Result<Option<StoredLease>, DurableCompactionError> {
    sqlx::query(
        "SELECT worker_id, claim_token_digest, lease_epoch, claim_deadline_unix_seconds,
                claimed_at_unix_seconds, completed_at_unix_seconds, state
         FROM compaction_outbox_claim_leases_v3 WHERE owner_id = ? AND event_id = ?",
    )
    .bind(owner_id)
    .bind(event_id)
    .fetch_optional(&mut *transaction)
    .await?
    .map(StoredLease::from_row)
    .transpose()
}

fn validate_deadline(now: u64, deadline: u64) -> Result<(), DurableCompactionError> {
    to_i64(deadline, "outbox claim deadline")?;
    if deadline <= now {
        return Err(conflict("outbox worker claim deadline has expired"));
    }
    if deadline - now > MAX_OUTBOX_CLAIM_SECONDS {
        return Err(invalid(
            "outbox claim exceeds the original 3600-second maximum",
        ));
    }
    Ok(())
}

async fn verify_fresh_fence(
    transaction: &mut SqliteConnection,
    owner_id: &str,
    fence: PublicationFenceV2,
    clock: &mut ClaimOperationClockV3<'_>,
) -> Result<u64, DurableCompactionError> {
    let now = clock.sample_seconds()?;
    verify_publication_fence(
        transaction,
        owner_id,
        &PublicationFenceV2 {
            now_unix_seconds: now,
            ..fence
        },
    )
    .await?;
    Ok(now)
}

async fn require_no_recorded_quarantine(
    transaction: &mut SqliteConnection,
    owner_id: &str,
) -> Result<(), DurableCompactionError> {
    let present: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM compaction_outbox_claim_quarantine_v3 WHERE owner_id = ?)",
    )
    .bind(owner_id)
    .fetch_one(&mut *transaction)
    .await?;
    if present {
        return Err(corrupt(
            "recorded outbox quarantine blocks worker claims and completions",
        ));
    }
    Ok(())
}

async fn quarantine(
    transaction: &mut SqliteConnection,
    owner_id: &str,
    event_id: &str,
    reason: &str,
    now: u64,
) -> Result<u64, DurableCompactionError> {
    let reason_digest = Digest32::of_bytes(reason.as_bytes()).to_string();
    let inserted = sqlx::query(
        "INSERT INTO compaction_outbox_claim_quarantine_v3
         (owner_id, event_id, reason, reason_digest, observed_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?) ON CONFLICT(owner_id, event_id) DO NOTHING",
    )
    .bind(owner_id)
    .bind(event_id)
    .bind(reason)
    .bind(&reason_digest)
    .bind(to_i64(now, "claim quarantine time")?)
    .execute(&mut *transaction)
    .await?;
    sqlx::query(
        "UPDATE compaction_outbox_claim_leases_v3 SET state = 'quarantined'
         WHERE owner_id = ? AND event_id = ? AND state != 'completed'",
    )
    .bind(owner_id)
    .bind(event_id)
    .execute(&mut *transaction)
    .await?;
    // No rewrite of an already delivered historical row or its timestamp.
    sqlx::query(
        "UPDATE compaction_outbox SET state = 'terminal-failure', terminal_error_digest = ?
         WHERE owner_id = ? AND event_id = ? AND state IN ('pending', 'claimed')",
    )
    .bind(&reason_digest)
    .bind(owner_id)
    .bind(event_id)
    .execute(&mut *transaction)
    .await?;
    Ok(inserted.rows_affected())
}

impl DurableCompactionStoreV1 {
    pub(in crate::durable_v2) async fn claim_outbox_for_worker(
        &self,
        request: CompactionOutboxClaimRequestV3<'_>,
        fence: PublicationFenceV2,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<Option<DurableCompactionOutboxClaimV2>, DurableCompactionError> {
        validate_text_identity("outbox worker", request.worker_id)?;
        validate_text_identity("outbox claim token", request.claim_token)?;
        validate_deadline(clock.sample_seconds()?, request.claim_deadline_unix_seconds)?;
        let mut transaction = self.pool.begin_with("BEGIN IMMEDIATE").await?;
        let now = verify_fresh_fence(&mut transaction, &self.owner_id, fence, clock).await?;
        validate_deadline(now, request.claim_deadline_unix_seconds)?;
        require_no_recorded_quarantine(&mut transaction, &self.owner_id).await?;
        let event_id: Option<String> = sqlx::query_scalar(
            "SELECT event_id FROM compaction_outbox
             WHERE owner_id = ? AND state = 'pending' AND next_attempt_at_unix_seconds <= ?
             ORDER BY created_at_unix_seconds, event_id LIMIT 1",
        )
        .bind(&self.owner_id)
        .bind(to_i64(now, "outbox claim time")?)
        .fetch_optional(&mut *transaction)
        .await?;
        let Some(event_id) = event_id else {
            let now = verify_fresh_fence(&mut transaction, &self.owner_id, fence, clock).await?;
            validate_deadline(now, request.claim_deadline_unix_seconds)?;
            transaction.commit().await?;
            return Ok(None);
        };
        let row = read_event(&mut transaction, &self.owner_id, &event_id).await?;
        let lease = read_lease(&mut transaction, &self.owner_id, &event_id).await?;
        let invalid_pair = if !row.valid_identity() {
            Some("invalid-event")
        } else if row.protocol == 1 && lease.is_some() {
            Some("unexpected-legacy-lease")
        } else if row.protocol == 3
            && !lease.as_ref().is_some_and(|lease| {
                lease.valid_shape() && lease.state == "abandoned" && lease.completed_at.is_none()
            })
        {
            Some("invalid-pending-lease")
        } else {
            None
        };
        if let Some(reason) = invalid_pair {
            quarantine(&mut transaction, &self.owner_id, &event_id, reason, now).await?;
            verify_fresh_fence(&mut transaction, &self.owner_id, fence, clock).await?;
            transaction.commit().await?;
            return Err(corrupt("outbox claim was durably quarantined before reuse"));
        }
        if row.attempt_count >= 1_000 {
            return Err(DurableCompactionError::Capacity(
                "outbox attempt ceiling reached".to_owned(),
            ));
        }
        let token_digest = Digest32::of_bytes(request.claim_token.as_bytes()).to_string();
        let lease_write = sqlx::query(
            "INSERT INTO compaction_outbox_claim_leases_v3
             (owner_id, event_id, worker_id, claim_token_digest, lease_epoch,
              claim_deadline_unix_seconds, claimed_at_unix_seconds, completed_at_unix_seconds, state)
             VALUES (?, ?, ?, ?, ?, ?, ?, NULL, 'claimed')
             ON CONFLICT(owner_id, event_id) DO UPDATE SET
                worker_id = excluded.worker_id, claim_token_digest = excluded.claim_token_digest,
                lease_epoch = excluded.lease_epoch,
                claim_deadline_unix_seconds = excluded.claim_deadline_unix_seconds,
                claimed_at_unix_seconds = excluded.claimed_at_unix_seconds,
                completed_at_unix_seconds = NULL, state = 'claimed'
             WHERE compaction_outbox_claim_leases_v3.state = 'abandoned'
               AND compaction_outbox_claim_leases_v3.completed_at_unix_seconds IS NULL",
        ).bind(&self.owner_id).bind(&event_id).bind(request.worker_id).bind(&token_digest)
            .bind(to_i64(fence.lease_epoch, "owner lease epoch")?)
            .bind(to_i64(request.claim_deadline_unix_seconds, "outbox deadline")?)
            .bind(to_i64(now, "outbox claim time")?)
            .execute(&mut *transaction).await?;
        if lease_write.rows_affected() != 1 {
            return Err(conflict("outbox worker lease lost its CAS"));
        }
        let updated = sqlx::query(
            "UPDATE compaction_outbox SET state = 'claimed', claim_token = ?,
                    attempt_count = attempt_count + 1, claim_protocol_version = 3
             WHERE owner_id = ? AND event_id = ? AND state = 'pending' AND attempt_count = ?",
        )
        .bind(request.claim_token)
        .bind(&self.owner_id)
        .bind(&event_id)
        .bind(row.attempt_count)
        .execute(&mut *transaction)
        .await?;
        if updated.rows_affected() != 1 {
            return Err(conflict("outbox claim lost its CAS"));
        }
        let claim = DurableCompactionOutboxClaimV2 {
            owner_id: self.owner_id.clone(),
            worker_id: request.worker_id.to_owned(),
            claim_deadline_unix_seconds: request.claim_deadline_unix_seconds,
            claimed_at_unix_seconds: now,
            lease_epoch: fence.lease_epoch,
            event: DurableCompactionOutboxEventV1 {
                event_id: parse_digest(&event_id, "outbox event")?,
                publication_digest: parse_digest(&row.publication_digest, "outbox publication")?,
                event_kind: row.event_kind,
                payload: row.payload,
                attempt_count: u32::try_from(row.attempt_count + 1)
                    .map_err(|_| corrupt("outbox attempt overflow"))?,
                claim_token: request.claim_token.to_owned(),
            },
        };
        let final_now = verify_fresh_fence(&mut transaction, &self.owner_id, fence, clock).await?;
        validate_deadline(final_now, request.claim_deadline_unix_seconds)?;
        transaction.commit().await?;
        Ok(Some(claim))
    }

    pub(in crate::durable_v2) async fn claim_compatibility_outbox(
        &self,
        now: u64,
        token: &str,
        fence: PublicationFenceV2,
    ) -> Result<Option<DurableCompactionOutboxEventV1>, DurableCompactionError> {
        let deadline = now
            .checked_add(LEGACY_OUTBOX_CLAIM_SECONDS)
            .ok_or_else(|| invalid("compatibility claim deadline overflow"))?;
        let mut clock = ClaimOperationClockV3::supplied_seconds(now);
        self.claim_outbox_for_worker(
            CompactionOutboxClaimRequestV3 {
                worker_id: LEGACY_OUTBOX_WORKER_ID,
                claim_token: token,
                claim_deadline_unix_seconds: deadline,
            },
            fence,
            &mut clock,
        )
        .await
        .map(|claim| claim.map(|claim| claim.event))
    }

    pub(in crate::durable_v2) async fn complete_worker_claim(
        &self,
        claim: &DurableCompactionOutboxClaimV2,
        fence: PublicationFenceV2,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<(), DurableCompactionError> {
        if claim.owner_id != self.owner_id {
            return Err(conflict("outbox claim belongs to another owner"));
        }
        self.complete_checked_event(&claim.event, Some(claim), fence, clock)
            .await
    }

    pub(in crate::durable_v2) async fn complete_compatibility_outbox(
        &self,
        event: &DurableCompactionOutboxEventV1,
        now: u64,
        fence: PublicationFenceV2,
    ) -> Result<(), DurableCompactionError> {
        let mut clock = ClaimOperationClockV3::supplied_seconds(now);
        self.complete_checked_event(event, /*claim*/ None, fence, &mut clock)
            .await
    }

    async fn complete_checked_event(
        &self,
        event: &DurableCompactionOutboxEventV1,
        claim: Option<&DurableCompactionOutboxClaimV2>,
        fence: PublicationFenceV2,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<(), DurableCompactionError> {
        validate_text_identity("outbox claim token", &event.claim_token)?;
        clock.sample_seconds()?;
        let mut transaction = self.pool.begin_with("BEGIN IMMEDIATE").await?;
        let now = verify_fresh_fence(&mut transaction, &self.owner_id, fence, clock).await?;
        require_no_recorded_quarantine(&mut transaction, &self.owner_id).await?;
        let row = read_event(
            &mut transaction,
            &self.owner_id,
            &event.event_id.to_string(),
        )
        .await?;
        if row.state != "claimed" || !row.matches_event(event) {
            return Err(conflict(
                "outbox completion differs from its full claimed event",
            ));
        }
        let lease = read_lease(&mut transaction, &self.owner_id, &row.event_id).await?;
        let deadline = if row.protocol == 1 && lease.is_none() && claim.is_none() {
            None
        } else {
            let lease = lease.ok_or_else(|| corrupt("adopted claim has no worker lease"))?;
            if !lease.matches_active_row(&row)
                || lease.lease_epoch != to_i64(fence.lease_epoch, "owner epoch")?
                || now
                    < u64::try_from(lease.claimed_at).map_err(|_| corrupt("negative claim time"))?
                || claim.is_some_and(|claim| !lease.matches_claim(claim))
                || (claim.is_none() && lease.worker_id != LEGACY_OUTBOX_WORKER_ID)
            {
                return Err(conflict("outbox completion lost its exact worker lease"));
            }
            let deadline = u64::try_from(lease.deadline)
                .map_err(|_| corrupt("negative outbox claim deadline"))?;
            validate_deadline(now, deadline)?;
            let updated = sqlx::query(
                "UPDATE compaction_outbox_claim_leases_v3
                 SET state = 'completed', completed_at_unix_seconds = ?
                 WHERE owner_id = ? AND event_id = ? AND state = 'claimed'
                   AND worker_id = ? AND claim_token_digest = ? AND lease_epoch = ?
                   AND claim_deadline_unix_seconds = ? AND claimed_at_unix_seconds = ?
                   AND completed_at_unix_seconds IS NULL",
            )
            .bind(to_i64(now, "outbox delivery time")?)
            .bind(&self.owner_id)
            .bind(&row.event_id)
            .bind(&lease.worker_id)
            .bind(&lease.claim_token_digest)
            .bind(lease.lease_epoch)
            .bind(lease.deadline)
            .bind(lease.claimed_at)
            .execute(&mut *transaction)
            .await?;
            if updated.rows_affected() != 1 {
                return Err(conflict("outbox completion lost its worker lease CAS"));
            }
            Some(deadline)
        };
        let updated = sqlx::query(
            "UPDATE compaction_outbox
             SET state = 'delivered', delivered_at_unix_seconds = ?, claim_token = NULL
             WHERE owner_id = ? AND event_id = ? AND state = 'claimed'
               AND claim_token = ? AND attempt_count = ? AND claim_protocol_version = ?
               AND publication_digest = ? AND event_kind = ? AND payload = ? AND payload_digest = ?",
        ).bind(to_i64(now, "outbox delivery time")?)
            .bind(&self.owner_id).bind(&row.event_id).bind(&event.claim_token)
            .bind(i64::from(event.attempt_count)).bind(row.protocol)
            .bind(event.publication_digest.to_string()).bind(&event.event_kind).bind(&event.payload)
            .bind(Digest32::of_bytes(&event.payload).to_string())
            .execute(&mut *transaction).await?;
        if updated.rows_affected() != 1 {
            return Err(conflict("outbox completion lost its full event CAS"));
        }
        let final_now = verify_fresh_fence(&mut transaction, &self.owner_id, fence, clock).await?;
        if let Some(deadline) = deadline {
            validate_deadline(final_now, deadline)?;
        }
        transaction.commit().await?;
        Ok(())
    }

    pub(in crate::durable_v2) async fn reconcile_worker_claims(
        &self,
        limit: u32,
        fence: PublicationFenceV2,
        clock: &mut ClaimOperationClockV3<'_>,
    ) -> Result<CompactionClaimReconciliationSummaryV1, DurableCompactionError> {
        if !(1..=MAX_RECOVERY_BATCH).contains(&limit) {
            return Err(invalid("claim reconciliation requires 1..=1000 rows"));
        }
        clock.sample_seconds()?;
        let mut transaction = self.pool.begin_with("BEGIN IMMEDIATE").await?;
        verify_fresh_fence(&mut transaction, &self.owner_id, fence, clock).await?;
        let cursor: Option<String> = sqlx::query_scalar(
            "SELECT last_event_id FROM compaction_outbox_claim_scan_v3 WHERE owner_id = ?",
        )
        .bind(&self.owner_id)
        .fetch_optional(&mut *transaction)
        .await?;
        let cursor = cursor.unwrap_or_default();
        let mut ids = scan_ids(
            &mut transaction,
            &self.owner_id,
            &cursor,
            limit,
            /*wrap*/ false,
        )
        .await?;
        let remaining =
            usize::try_from(limit).map_err(|_| invalid("batch limit overflow"))? - ids.len();
        if remaining > 0 && !cursor.is_empty() {
            let tail = scan_ids(
                &mut transaction,
                &self.owner_id,
                &cursor,
                u32::try_from(remaining).map_err(|_| invalid("batch limit overflow"))?,
                /*wrap*/ true,
            )
            .await?;
            ids.extend(tail);
        }
        let mut summary = CompactionClaimReconciliationSummaryV1::default();
        for event_id in &ids {
            let now = verify_fresh_fence(&mut transaction, &self.owner_id, fence, clock).await?;
            let row = read_event(&mut transaction, &self.owner_id, event_id).await?;
            let lease = read_lease(&mut transaction, &self.owner_id, event_id).await?;
            summary.inspected += 1;
            let reason = if !row.valid_identity() {
                Some("invalid-event")
            } else if row.protocol == 1 && lease.is_some() {
                Some("unexpected-legacy-lease")
            } else if row.protocol == 3 && lease.is_none() {
                Some("missing-lease")
            } else if row.protocol == 3
                && !lease
                    .as_ref()
                    .is_some_and(|lease| lease.matches_active_row(&row))
            {
                Some("mismatched-lease")
            } else {
                None
            };
            if let Some(reason) = reason {
                summary.quarantined_orphans +=
                    quarantine(&mut transaction, &self.owner_id, event_id, reason, now).await?;
                continue;
            }
            if row.protocol == 1 {
                if row.state != "claimed" || row.claim_token.is_none() {
                    return Err(corrupt("legacy claim has an invalid active state"));
                }
                let updated = requeue(&mut transaction, &self.owner_id, &row, now).await?;
                summary.requeued += updated;
                summary.legacy_requeued += updated;
                continue;
            }
            let lease = lease.ok_or_else(|| corrupt("managed claim lease disappeared"))?;
            if lease.deadline > to_i64(now, "claim reconciliation time")?
                && lease.lease_epoch == to_i64(fence.lease_epoch, "owner epoch")?
            {
                continue;
            }
            let updated = sqlx::query(
                "UPDATE compaction_outbox_claim_leases_v3 SET state = 'abandoned'
                 WHERE owner_id = ? AND event_id = ? AND state = 'claimed'
                   AND worker_id = ? AND claim_token_digest = ? AND lease_epoch = ?
                   AND claim_deadline_unix_seconds = ? AND claimed_at_unix_seconds = ?
                   AND completed_at_unix_seconds IS NULL",
            )
            .bind(&self.owner_id)
            .bind(event_id)
            .bind(&lease.worker_id)
            .bind(&lease.claim_token_digest)
            .bind(lease.lease_epoch)
            .bind(lease.deadline)
            .bind(lease.claimed_at)
            .execute(&mut *transaction)
            .await?;
            if updated.rows_affected() != 1 {
                return Err(conflict("claim reconciliation lost its worker lease CAS"));
            }
            summary.requeued += requeue(&mut transaction, &self.owner_id, &row, now).await?;
        }
        if let Some(last) = ids.last() {
            sqlx::query(
                "INSERT INTO compaction_outbox_claim_scan_v3(owner_id, last_event_id) VALUES (?, ?)
                 ON CONFLICT(owner_id) DO UPDATE SET last_event_id = excluded.last_event_id",
            )
            .bind(&self.owner_id)
            .bind(last)
            .execute(&mut *transaction)
            .await?;
        }
        summary.quarantine_present = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM compaction_outbox_claim_quarantine_v3 WHERE owner_id = ?)",
        )
        .bind(&self.owner_id)
        .fetch_one(&mut *transaction)
        .await?;
        summary.quarantine_pending = sqlx::query_scalar(
            "SELECT EXISTS(
                SELECT 1 FROM compaction_outbox AS event
                LEFT JOIN compaction_outbox_claim_leases_v3 AS lease
                  ON lease.owner_id = event.owner_id AND lease.event_id = event.event_id
                WHERE event.owner_id = ?
                  AND NOT EXISTS (
                      SELECT 1 FROM compaction_outbox_claim_quarantine_v3 AS quarantine
                      WHERE quarantine.owner_id = event.owner_id AND quarantine.event_id = event.event_id
                  )
                  AND (
                    (event.state = 'claimed' AND event.claim_protocol_version = 3
                     AND (lease.event_id IS NULL OR lease.state != 'claimed'))
                    OR (event.claim_protocol_version = 1 AND lease.event_id IS NOT NULL)
                    OR (lease.state = 'claimed' AND event.state != 'claimed')
                    OR (event.state = 'pending' AND event.claim_protocol_version = 3
                        AND (lease.event_id IS NULL OR lease.state != 'abandoned'))
                )
             )",
        ).bind(&self.owner_id).fetch_one(&mut *transaction).await?;
        verify_fresh_fence(&mut transaction, &self.owner_id, fence, clock).await?;
        transaction.commit().await?;
        Ok(summary)
    }

    pub(in crate::durable_v2) async fn reconcile_compatibility_claims(
        &self,
        now: u64,
        fence: PublicationFenceV2,
    ) -> Result<u64, DurableCompactionError> {
        let mut clock = ClaimOperationClockV3::supplied_seconds(now);
        let summary = self
            .reconcile_worker_claims(DEFAULT_RECOVERY_BATCH, fence, &mut clock)
            .await?;
        if summary.quarantine_present || summary.quarantine_pending {
            return Err(corrupt(
                "durable outbox quarantine blocks automatic recovery",
            ));
        }
        Ok(summary.requeued)
    }
}

async fn scan_ids(
    transaction: &mut SqliteConnection,
    owner_id: &str,
    cursor: &str,
    limit: u32,
    wrap: bool,
) -> Result<Vec<String>, DurableCompactionError> {
    let query = if wrap {
        "SELECT event_id FROM compaction_outbox AS event
         WHERE owner_id = ? AND event_id <= ?
           AND NOT EXISTS (
                SELECT 1 FROM compaction_outbox_claim_quarantine_v3 AS quarantine
                WHERE quarantine.owner_id = event.owner_id AND quarantine.event_id = event.event_id
           )
           AND (state = 'claimed' OR EXISTS (
                SELECT 1 FROM compaction_outbox_claim_leases_v3 AS lease
                WHERE lease.owner_id = event.owner_id AND lease.event_id = event.event_id
                  AND lease.state = 'claimed'
           ) OR (
                state = 'pending' AND claim_protocol_version = 3
                AND NOT EXISTS (
                    SELECT 1 FROM compaction_outbox_claim_leases_v3 AS lease
                    WHERE lease.owner_id = event.owner_id AND lease.event_id = event.event_id
                      AND lease.state = 'abandoned'
                )
           ) OR (
                claim_protocol_version = 1
                AND EXISTS (
                    SELECT 1 FROM compaction_outbox_claim_leases_v3 AS lease
                    WHERE lease.owner_id = event.owner_id AND lease.event_id = event.event_id
                )
           ))
         ORDER BY event_id LIMIT ?"
    } else {
        "SELECT event_id FROM compaction_outbox AS event
         WHERE owner_id = ? AND event_id > ?
           AND NOT EXISTS (
                SELECT 1 FROM compaction_outbox_claim_quarantine_v3 AS quarantine
                WHERE quarantine.owner_id = event.owner_id AND quarantine.event_id = event.event_id
           )
           AND (state = 'claimed' OR EXISTS (
                SELECT 1 FROM compaction_outbox_claim_leases_v3 AS lease
                WHERE lease.owner_id = event.owner_id AND lease.event_id = event.event_id
                  AND lease.state = 'claimed'
           ) OR (
                state = 'pending' AND claim_protocol_version = 3
                AND NOT EXISTS (
                    SELECT 1 FROM compaction_outbox_claim_leases_v3 AS lease
                    WHERE lease.owner_id = event.owner_id AND lease.event_id = event.event_id
                      AND lease.state = 'abandoned'
                )
           ) OR (
                claim_protocol_version = 1
                AND EXISTS (
                    SELECT 1 FROM compaction_outbox_claim_leases_v3 AS lease
                    WHERE lease.owner_id = event.owner_id AND lease.event_id = event.event_id
                )
           ))
         ORDER BY event_id LIMIT ?"
    };
    Ok(sqlx::query_scalar(query)
        .bind(owner_id)
        .bind(cursor)
        .bind(i64::from(limit))
        .fetch_all(&mut *transaction)
        .await?)
}

async fn requeue(
    transaction: &mut SqliteConnection,
    owner_id: &str,
    row: &StoredEvent,
    now: u64,
) -> Result<u64, DurableCompactionError> {
    let updated = sqlx::query(
        "UPDATE compaction_outbox SET state = 'pending', claim_token = NULL,
                next_attempt_at_unix_seconds = ?
         WHERE owner_id = ? AND event_id = ? AND state = 'claimed'
           AND claim_token = ? AND attempt_count = ? AND claim_protocol_version = ?",
    )
    .bind(to_i64(now, "outbox retry time")?)
    .bind(owner_id)
    .bind(&row.event_id)
    .bind(&row.claim_token)
    .bind(row.attempt_count)
    .bind(row.protocol)
    .execute(&mut *transaction)
    .await?;
    if updated.rows_affected() != 1 {
        return Err(conflict("claim reconciliation lost its outbox CAS"));
    }
    Ok(updated.rows_affected())
}

#[cfg(test)]
#[path = "claim_recovery_tests.rs"]
mod tests;
