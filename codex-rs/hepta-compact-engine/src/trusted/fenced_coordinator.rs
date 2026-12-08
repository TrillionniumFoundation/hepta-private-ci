//! Durable process fencing, anti-replay admission and source-retention fencing
//! for the canonical compaction checkpoint coordinator.

use codex_hepta_types::Digest32;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::SqliteConnection;
use sqlx::SqlitePool;
use sqlx::Transaction;

use crate::trusted::owner_fence::OwnerWriteFenceV2;

use crate::trusted::CompactionTrustRoleV1;
use crate::trusted::VerifiedCompactionPublicationV1;
use crate::trusted::VerifiedCompactionTrustRegistryV1;
use crate::trusted::coordinator::CompactionCoordinatorErrorV2;
use crate::trusted::coordinator::CompactionPublicationReceiptV2;
use crate::trusted::coordinator::MemoryCheckpointCoordinatorV2 as CoreCoordinator;
use crate::trusted::coordinator::VerifiedCompactionSelectionV2;
use crate::trusted::durable::DurableCompactionError;
use crate::trusted::durable::DurableCompactionOutboxEventV1;

pub const MEMORY_CHECKPOINT_COORDINATOR_CALLER_V2: &str = "memory.checkpoint-coordinator.v2";

const FENCE_SCHEMA: &str = r#"
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS compaction_owner_fence_v2 (
    owner_id TEXT PRIMARY KEY NOT NULL,
    root_key_digest TEXT NOT NULL CHECK (length(root_key_digest) = 64),
    lease_token_digest TEXT NOT NULL CHECK (length(lease_token_digest) = 64),
    lease_epoch INTEGER NOT NULL CHECK (lease_epoch > 0),
    lease_expires_at_unix_seconds INTEGER NOT NULL CHECK (lease_expires_at_unix_seconds > 0),
    updated_at_unix_seconds INTEGER NOT NULL CHECK (updated_at_unix_seconds >= 0)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS compaction_manifest_log_v2 (
    owner_id TEXT NOT NULL,
    manifest_digest TEXT NOT NULL CHECK (length(manifest_digest) = 64),
    sequence INTEGER NOT NULL CHECK (sequence > 0),
    predecessor_manifest_digest TEXT CHECK (
        predecessor_manifest_digest IS NULL OR length(predecessor_manifest_digest) = 64
    ),
    root_key_digest TEXT NOT NULL CHECK (length(root_key_digest) = 64),
    manifest_bytes BLOB NOT NULL CHECK (length(manifest_bytes) BETWEEN 1 AND 1048576),
    activated_at_unix_seconds INTEGER NOT NULL CHECK (activated_at_unix_seconds >= 0),
    PRIMARY KEY (owner_id, manifest_digest),
    UNIQUE (owner_id, sequence)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS active_compaction_manifest_v2 (
    owner_id TEXT PRIMARY KEY NOT NULL,
    manifest_digest TEXT NOT NULL CHECK (length(manifest_digest) = 64),
    sequence INTEGER NOT NULL CHECK (sequence > 0),
    updated_at_unix_seconds INTEGER NOT NULL CHECK (updated_at_unix_seconds >= 0),
    FOREIGN KEY (owner_id, manifest_digest)
      REFERENCES compaction_manifest_log_v2(owner_id, manifest_digest) ON DELETE RESTRICT
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS compaction_nonce_reservations_v2 (
    owner_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (
        role IN ('retention-selector', 'semantic-generator', 'tokenizer', 'evaluator')
    ),
    key_id TEXT NOT NULL,
    trust_epoch INTEGER NOT NULL CHECK (trust_epoch > 0),
    nonce_digest TEXT NOT NULL CHECK (length(nonce_digest) = 64),
    request_digest TEXT NOT NULL CHECK (length(request_digest) = 64),
    idempotency_key TEXT NOT NULL,
    reserved_at_unix_seconds INTEGER NOT NULL CHECK (reserved_at_unix_seconds >= 0),
    PRIMARY KEY (owner_id, role, key_id, trust_epoch, nonce_digest)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS compaction_publication_admissions_v2 (
    owner_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_digest TEXT NOT NULL CHECK (length(request_digest) = 64),
    archive_digest TEXT NOT NULL CHECK (length(archive_digest) = 64),
    checkpoint_digest TEXT NOT NULL CHECK (length(checkpoint_digest) = 64),
    root_key_digest TEXT NOT NULL CHECK (length(root_key_digest) = 64),
    manifest_digest TEXT NOT NULL CHECK (length(manifest_digest) = 64),
    publication_digest TEXT CHECK (
        publication_digest IS NULL OR length(publication_digest) = 64
    ),
    state TEXT NOT NULL CHECK (state IN ('reserved', 'committed')),
    retain_source_until_unix_seconds INTEGER NOT NULL CHECK (
        retain_source_until_unix_seconds >= 0
    ),
    reserved_at_unix_seconds INTEGER NOT NULL CHECK (reserved_at_unix_seconds >= 0),
    committed_at_unix_seconds INTEGER,
    released_at_unix_seconds INTEGER,
    PRIMARY KEY (owner_id, idempotency_key),
    UNIQUE (owner_id, checkpoint_digest)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS compaction_admission_checkpoint_v2
  ON compaction_publication_admissions_v2(owner_id, checkpoint_digest, state);
CREATE TRIGGER IF NOT EXISTS compaction_manifest_log_v2_no_update
BEFORE UPDATE ON compaction_manifest_log_v2 BEGIN
  SELECT RAISE(ABORT, 'signed compaction manifests are immutable');
END;
CREATE TRIGGER IF NOT EXISTS compaction_manifest_log_v2_no_delete
BEFORE DELETE ON compaction_manifest_log_v2 BEGIN
  SELECT RAISE(ABORT, 'signed compaction manifests are append-only');
END;
CREATE TRIGGER IF NOT EXISTS compaction_nonce_reservations_v2_no_update
BEFORE UPDATE ON compaction_nonce_reservations_v2 BEGIN
  SELECT RAISE(ABORT, 'compaction nonce reservations are immutable');
END;
CREATE TRIGGER IF NOT EXISTS compaction_nonce_reservations_v2_no_delete
BEFORE DELETE ON compaction_nonce_reservations_v2 BEGIN
  SELECT RAISE(ABORT, 'compaction nonce reservations are append-only');
END;
CREATE TRIGGER IF NOT EXISTS compaction_admission_identity_v2
BEFORE UPDATE ON compaction_publication_admissions_v2
WHEN NEW.owner_id != OLD.owner_id
 OR NEW.idempotency_key != OLD.idempotency_key
 OR NEW.request_digest != OLD.request_digest
 OR NEW.archive_digest != OLD.archive_digest
 OR NEW.checkpoint_digest != OLD.checkpoint_digest
 OR NEW.root_key_digest != OLD.root_key_digest
 OR NEW.manifest_digest != OLD.manifest_digest
 OR NEW.retain_source_until_unix_seconds != OLD.retain_source_until_unix_seconds
 OR NEW.reserved_at_unix_seconds != OLD.reserved_at_unix_seconds
 OR (OLD.state = 'committed' AND NEW.state != 'committed')
BEGIN
  SELECT RAISE(ABORT, 'compaction admission identity is immutable');
END;
CREATE TRIGGER IF NOT EXISTS compaction_admission_v2_no_delete
BEFORE DELETE ON compaction_publication_admissions_v2 BEGIN
  SELECT RAISE(ABORT, 'compaction admissions are append-only');
END;
"#;

/// Product-facing durable checkpoint owner.
///
/// A live instance owns one expiring, monotonic lease. Every signed nonce is
/// durably reserved before the inner atomic publication transaction starts.
#[derive(Clone)]
pub struct MemoryCheckpointCoordinatorV2 {
    inner: CoreCoordinator,
    metadata: SqlitePool,
    pinned_root_key: [u8; 32],
    root_key_digest: Digest32,
    lease_token_digest: Digest32,
    lease_epoch: u64,
    minimum_lease_expiry_unix_seconds: u64,
}

async fn open_pool(database_url: &str) -> Result<SqlitePool, CompactionCoordinatorErrorV2> {
    codex_state::SqliteConfig::open_compaction_pool(database_url)
        .await
        .map_err(sql_error)
}

fn validate_lease(
    token: &str,
    epoch: u64,
    expires: u64,
    now: u64,
) -> Result<(), CompactionCoordinatorErrorV2> {
    if token.trim().is_empty() || token.len() > 256 || epoch == 0 || expires <= now {
        return Err(CompactionCoordinatorErrorV2::Invalid(
            "owner lease requires a non-empty token, non-zero epoch and future expiry",
        ));
    }
    Ok(())
}

fn role_label(role: CompactionTrustRoleV1) -> &'static str {
    match role {
        CompactionTrustRoleV1::RetentionSelector => "retention-selector",
        CompactionTrustRoleV1::SemanticGenerator => "semantic-generator",
        CompactionTrustRoleV1::Tokenizer => "tokenizer",
        CompactionTrustRoleV1::Evaluator => "evaluator",
    }
}

fn to_i64(value: u64, field: &'static str) -> Result<i64, CompactionCoordinatorErrorV2> {
    i64::try_from(value).map_err(|_| CompactionCoordinatorErrorV2::Invalid(field))
}

fn sql_error(error: sqlx::Error) -> CompactionCoordinatorErrorV2 {
    CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Sql(error))
}

fn fenced(message: &'static str) -> CompactionCoordinatorErrorV2 {
    CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Conflict(message.to_string()))
}

fn corrupt(message: &'static str) -> CompactionCoordinatorErrorV2 {
    CompactionCoordinatorErrorV2::Durable(DurableCompactionError::Corrupt(message.to_string()))
}

#[path = "fenced_coordinator/admission_storage.rs"]
mod admission_storage;
#[path = "fenced_coordinator/operations.rs"]
mod operations;
use admission_storage::acquire_fence_tx;
use admission_storage::persist_manifest_chain_tx;
use admission_storage::persist_one_manifest_tx;
#[path = "fenced_coordinator/publication_storage.rs"]
mod publication_storage;
use publication_storage::finalize_publication_tx;
use publication_storage::reconcile_admission_tx;
use publication_storage::release_source_retention_tx;
use publication_storage::reserve_publication_tx;
