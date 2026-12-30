use std::fs::File;
use std::future::Future;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

#[cfg(unix)]
use std::fs::OpenOptions;
#[cfg(unix)]
use std::io::Read;
#[cfg(unix)]
use std::io::Write;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use tokio::sync::Semaphore;

use crate::AuthBusAuthorityError;
use crate::AuthBusAuthorityStore;
use crate::AuthPolicy;
use crate::AuthorityCheckpoint;
use crate::AuthorityOperationalSnapshot;
use crate::IssuerPurpose;
use crate::IssuerRecord;
use crate::IssuerRegistration;
use crate::IssuerRetirement;
use crate::IssuerSpec;
use crate::PolicyDecision;
use crate::PolicySpec;
use crate::QuotaReservation;
use crate::QuotaSnapshot;
use crate::QuotaSpec;
use crate::ReservationRequest;
use crate::Settlement;
use crate::SettlementIssuerRegistration;
use crate::SignedSettlementEvidence;
use crate::SignedTrustedTimeAttestation;
use crate::TrustedTimeSample;

const CHECKPOINT_SCHEMA_VERSION: u32 = 1;
#[cfg(unix)]
const MAX_CHECKPOINT_BYTES: u64 = 4096;
const RECOVERY_BATCH: u32 = 256;

/// One live mutation owner for one database and independently retained witness.
/// Share this host; separate hosts or direct store writes need external exclusion.
pub struct AuthBusAuthorityHost {
    store: AuthBusAuthorityStore,
    checkpoint: AuthorityCheckpointFile,
    // Private single-permit operation gate; never closed or replenished.
    mutation: Semaphore,
}

impl AuthBusAuthorityHost {
    pub async fn open(
        database_path: &Path,
        checkpoint_path: PathBuf,
        owner_id: &str,
    ) -> Result<Self, AuthBusAuthorityError> {
        Self::open_with_barrier(
            database_path,
            checkpoint_path,
            owner_id,
            Arc::new(FileCheckpointBarrier),
        )
        .await
    }

    async fn open_with_barrier(
        database_path: &Path,
        checkpoint_path: PathBuf,
        owner_id: &str,
        barrier: Arc<dyn CheckpointBarrier>,
    ) -> Result<Self, AuthBusAuthorityError> {
        let store = AuthBusAuthorityStore::open(database_path).await?;
        let (checkpoint, external) =
            AuthorityCheckpointFile::open(checkpoint_path, database_path, owner_id, barrier)?;
        match store.authority_checkpoint().await? {
            None => store.initialize_authority_checkpoint(external).await?,
            Some(_) => {
                if let Some(next) = store.reconcile_authority_checkpoint(external).await? {
                    checkpoint.replace(external, next)?;
                    store
                        .advance_authority_checkpoint(external.generation, next)
                        .await?;
                }
            }
        }
        while !store.reconcile_after_restart(RECOVERY_BATCH).await? {}
        let host = Self {
            store,
            checkpoint,
            mutation: Semaphore::new(/*permits*/ 1),
        };
        host.sync_checkpoint().await?;
        Ok(host)
    }

    pub async fn sync_checkpoint(&self) -> Result<(), AuthBusAuthorityError> {
        let _owner = self
            .mutation
            .acquire()
            .await
            .map_err(|_| AuthBusAuthorityError::MutationOwnerClosed)?;
        self.sync_checkpoint_locked().await
    }

    // The caller holds the sole operation permit.
    async fn sync_checkpoint_locked(&self) -> Result<(), AuthBusAuthorityError> {
        let external = self.checkpoint.read()?;
        if let Some(next) = self.store.reconcile_authority_checkpoint(external).await? {
            self.checkpoint.replace(external, next)?;
            self.store
                .advance_authority_checkpoint(external.generation, next)
                .await?;
        }
        Ok(())
    }

    /// Inspect the local checkpoint and reservation backlog without reconciling
    /// storage. The cutoff is for diagnostics, not a trusted-time observation.
    pub async fn operational_snapshot(
        &self,
        expiry_cutoff_ms: u64,
    ) -> Result<AuthorityOperationalSnapshot, AuthBusAuthorityError> {
        self.store.operational_snapshot(expiry_cutoff_ms).await
    }

    async fn mutate<T>(
        &self,
        work: impl Future<Output = Result<T, AuthBusAuthorityError>>,
    ) -> Result<T, AuthBusAuthorityError> {
        let _owner = self
            .mutation
            .acquire()
            .await
            .map_err(|_| AuthBusAuthorityError::MutationOwnerClosed)?;
        // A dropped future may have committed SQLite or published a witness.
        // Complete that frontier before polling another mutation.
        self.sync_checkpoint_locked().await?;
        let result = work.await;
        let checkpoint = self.sync_checkpoint_locked().await;
        match (result, checkpoint) {
            (Ok(value), Ok(())) => Ok(value),
            (Err(primary), Ok(())) => Err(primary),
            (Ok(_), Err(checkpoint)) => Err(checkpoint),
            (Err(primary), Err(checkpoint)) => Err(AuthBusAuthorityError::MutationAndCheckpoint {
                primary: Box::new(primary),
                checkpoint: Box::new(checkpoint),
            }),
        }
    }

    pub async fn enroll_issuer(
        &self,
        purpose: IssuerPurpose,
        spec: IssuerSpec,
    ) -> Result<IssuerRecord, AuthBusAuthorityError> {
        let work = self.store.enroll_issuer(purpose, spec);
        self.mutate(work).await
    }

    pub async fn rotate_issuer(
        &self,
        purpose: IssuerPurpose,
        spec: IssuerSpec,
        expected_epoch: Generation,
        expected_revision: u64,
    ) -> Result<IssuerRecord, AuthBusAuthorityError> {
        let work = self
            .store
            .rotate_issuer(purpose, spec, expected_epoch, expected_revision);
        self.mutate(work).await
    }

    pub async fn revoke_issuer(
        &self,
        purpose: IssuerPurpose,
        issuer_id: &StableId,
        key_epoch: Generation,
        expected_revision: u64,
    ) -> Result<IssuerRecord, AuthBusAuthorityError> {
        let work = self
            .store
            .revoke_issuer(purpose, issuer_id, key_epoch, expected_revision);
        self.mutate(work).await
    }

    pub async fn retire_issuer_epoch(
        &self,
        purpose: IssuerPurpose,
        issuer_id: &StableId,
        key_epoch: Generation,
        expected_revision: u64,
    ) -> Result<IssuerRetirement, AuthBusAuthorityError> {
        let work = self
            .store
            .retire_issuer_epoch(purpose, issuer_id, key_epoch, expected_revision);
        self.mutate(work).await
    }

    pub async fn observe_trusted_time_attestation(
        &self,
        attestation: &SignedTrustedTimeAttestation,
    ) -> Result<TrustedTimeSample, AuthBusAuthorityError> {
        let work = self.store.observe_trusted_time_attestation(attestation);
        self.mutate(work).await
    }

    pub async fn message_issuer(
        &self,
        issuer_id: &StableId,
        key_epoch: Generation,
    ) -> Result<IssuerRegistration, AuthBusAuthorityError> {
        self.store.message_issuer(issuer_id, key_epoch).await
    }

    pub async fn settlement_issuer(
        &self,
        issuer_id: &StableId,
        key_epoch: Generation,
    ) -> Result<SettlementIssuerRegistration, AuthBusAuthorityError> {
        self.store.settlement_issuer(issuer_id, key_epoch).await
    }

    pub async fn create_policy(
        &self,
        spec: PolicySpec,
        time: TrustedTimeSample,
    ) -> Result<AuthPolicy, AuthBusAuthorityError> {
        let work = self.store.create_policy(spec, time);
        self.mutate(work).await
    }

    pub async fn replace_policy(
        &self,
        spec: PolicySpec,
        expected_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<AuthPolicy, AuthBusAuthorityError> {
        let work = self.store.replace_policy(spec, expected_revision, time);
        self.mutate(work).await
    }

    pub async fn revoke_policy(
        &self,
        policy_id: &StableId,
        expected_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<AuthPolicy, AuthBusAuthorityError> {
        let work = self.store.revoke_policy(policy_id, expected_revision, time);
        self.mutate(work).await
    }

    pub async fn retire_policy(
        &self,
        policy_id: &StableId,
        expected_revision: u64,
        retired_at_ms: u64,
    ) -> Result<(), AuthBusAuthorityError> {
        let work = self
            .store
            .retire_policy(policy_id, expected_revision, retired_at_ms);
        self.mutate(work).await
    }

    pub async fn authorize(
        &self,
        principal: &StableId,
        action: &StableId,
        scope_digest: Digest32,
        policy_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<PolicyDecision, AuthBusAuthorityError> {
        let work = self
            .store
            .authorize(principal, action, scope_digest, policy_revision, time);
        self.mutate(work).await
    }

    pub async fn create_quota(
        &self,
        spec: QuotaSpec,
        time: TrustedTimeSample,
    ) -> Result<QuotaSnapshot, AuthBusAuthorityError> {
        let work = self.store.create_quota(spec, time);
        self.mutate(work).await
    }

    pub async fn replace_quota(
        &self,
        spec: QuotaSpec,
        expected_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<QuotaSnapshot, AuthBusAuthorityError> {
        let work = self.store.replace_quota(spec, expected_revision, time);
        self.mutate(work).await
    }

    pub async fn reserve(
        &self,
        decision: &PolicyDecision,
        request: ReservationRequest,
        time: TrustedTimeSample,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        let work = self.store.reserve(decision, request, time);
        self.mutate(work).await
    }

    pub async fn mark_dispatch_attempted(
        &self,
        reservation_id: &StableId,
        expected_revision: u64,
        dispatch_digest: Digest32,
        time: TrustedTimeSample,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        let work = self.store.mark_dispatch_attempted(
            reservation_id,
            expected_revision,
            dispatch_digest,
            time,
        );
        self.mutate(work).await
    }

    pub async fn mark_indeterminate(
        &self,
        reservation_id: &StableId,
        expected_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        let work = self
            .store
            .mark_indeterminate(reservation_id, expected_revision, time);
        self.mutate(work).await
    }

    pub async fn cancel_reservation(
        &self,
        reservation_id: &StableId,
        expected_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        let work = self
            .store
            .cancel_reservation(reservation_id, expected_revision, time);
        self.mutate(work).await
    }

    pub async fn reconcile_expired_reservation(
        &self,
        reservation_id: &StableId,
        expected_revision: u64,
        time: TrustedTimeSample,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        let work =
            self.store
                .reconcile_expired_reservation(reservation_id, expected_revision, time);
        self.mutate(work).await
    }

    pub async fn settle(
        &self,
        issuer: &SettlementIssuerRegistration,
        evidence: &SignedSettlementEvidence,
        time: TrustedTimeSample,
    ) -> Result<Settlement, AuthBusAuthorityError> {
        let work = self.store.settle(issuer, evidence, time);
        self.mutate(work).await
    }

    pub async fn compact_terminal_reservations(
        &self,
        older_than_ms: u64,
        limit: u32,
    ) -> Result<u32, AuthBusAuthorityError> {
        let work = self
            .store
            .compact_terminal_reservations(older_than_ms, limit);
        self.mutate(work).await
    }

    pub async fn quota_snapshot(
        &self,
        quota_key: &StableId,
    ) -> Result<QuotaSnapshot, AuthBusAuthorityError> {
        self.store.quota_snapshot(quota_key).await
    }

    pub async fn reservation(
        &self,
        reservation_id: &StableId,
    ) -> Result<QuotaReservation, AuthBusAuthorityError> {
        self.store.reservation(reservation_id).await
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct CheckpointDocument {
    schema_version: u32,
    owner_id: String,
    generation: u64,
    digest: String,
}

/// Synchronize the supplied checkpoint or parent descriptor, or report failure.
/// Implementations must not acknowledge a barrier on a different file.
trait CheckpointBarrier: Send + Sync {
    fn sync_file(&self, file: &File) -> std::io::Result<()> {
        file.sync_all()
    }

    fn sync_parent(&self, directory: &File) -> std::io::Result<()> {
        directory.sync_all()
    }
}

struct FileCheckpointBarrier;

impl CheckpointBarrier for FileCheckpointBarrier {}

struct AuthorityCheckpointFile {
    path: PathBuf,
    owner_id: String,
    barrier: Arc<dyn CheckpointBarrier>,
}

impl AuthorityCheckpointFile {
    fn open(
        path: PathBuf,
        database_path: &Path,
        owner_id: &str,
        barrier: Arc<dyn CheckpointBarrier>,
    ) -> Result<(Self, AuthorityCheckpoint), AuthBusAuthorityError> {
        if owner_id.is_empty() || owner_id.len() > 256 {
            return Err(AuthBusAuthorityError::UnsafeCheckpoint);
        }
        validate_path(&path, database_path)?;
        let file = Self {
            path,
            owner_id: owner_id.to_owned(),
            barrier,
        };
        let checkpoint = file.read()?;
        Ok((file, checkpoint))
    }

    fn read(&self) -> Result<AuthorityCheckpoint, AuthBusAuthorityError> {
        let (bytes, file) = read_private_file(&self.path)?;
        let document: CheckpointDocument =
            serde_json::from_slice(&bytes).map_err(|_| AuthBusAuthorityError::UnsafeCheckpoint)?;
        if document.schema_version != CHECKPOINT_SCHEMA_VERSION
            || document.owner_id != self.owner_id
            || document.generation == 0
        {
            return Err(AuthBusAuthorityError::UnsafeCheckpoint);
        }
        let digest = document
            .digest
            .parse::<Digest32>()
            .map_err(|_| AuthBusAuthorityError::UnsafeCheckpoint)?;
        if digest.is_zero() {
            return Err(AuthBusAuthorityError::UnsafeCheckpoint);
        }
        // A visible replacement is not evidence that its earlier fsync succeeded.
        // Validate first, then repair durability on this same retained descriptor.
        let parent = self
            .path
            .parent()
            .ok_or(AuthBusAuthorityError::UnsafeCheckpoint)?;
        let directory = File::open(parent)
            .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
        self.barrier
            .sync_file(&file)
            .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
        self.barrier
            .sync_parent(&directory)
            .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
        Ok(AuthorityCheckpoint {
            generation: document.generation,
            digest,
        })
    }

    fn replace(
        &self,
        expected: AuthorityCheckpoint,
        next: AuthorityCheckpoint,
    ) -> Result<(), AuthBusAuthorityError> {
        let current = self.read()?;
        if current == next {
            return Ok(());
        }
        if current != expected
            || next.generation
                != expected
                    .generation
                    .checked_add(1)
                    .ok_or(AuthBusAuthorityError::CapacityExceeded)?
            || next.digest.is_zero()
        {
            return Err(AuthBusAuthorityError::RollbackDetected);
        }
        write_private_atomic(&self.path, &self.owner_id, next, self.barrier.as_ref())?;
        if self.read()? != next {
            return Err(AuthBusAuthorityError::UnsafeCheckpoint);
        }
        Ok(())
    }
}

#[cfg(unix)]
fn validate_path(path: &Path, database_path: &Path) -> Result<(), AuthBusAuthorityError> {
    use std::os::unix::fs::MetadataExt;

    if !path.is_absolute() || !database_path.is_absolute() {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    let parent = path
        .parent()
        .ok_or(AuthBusAuthorityError::UnsafeCheckpoint)?;
    let db_parent = database_path
        .parent()
        .ok_or(AuthBusAuthorityError::UnsafeCheckpoint)?;
    let parent = parent
        .canonicalize()
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    let db_parent = db_parent
        .canonicalize()
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    if parent == db_parent {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    let directory = std::fs::metadata(&parent)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    if !directory.is_dir() || directory.mode() & 0o077 != 0 {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    let file = std::fs::symlink_metadata(path)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    if !file.is_file()
        || file.nlink() != 1
        || file.uid() != directory.uid()
        || file.mode() & 0o077 != 0
        || file.len() > MAX_CHECKPOINT_BYTES
        || path
            .canonicalize()
            .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?
            != path
    {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    Ok(())
}

#[cfg(not(unix))]
fn validate_path(_path: &Path, _database_path: &Path) -> Result<(), AuthBusAuthorityError> {
    Err(AuthBusAuthorityError::UnsafeCheckpoint)
}

#[cfg(unix)]
fn read_private_file(path: &Path) -> Result<(Vec<u8>, File), AuthBusAuthorityError> {
    use std::os::unix::fs::MetadataExt;

    let before = std::fs::symlink_metadata(path)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    let mut file =
        File::open(path).map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    let opened = file
        .metadata()
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    let identity = |m: &std::fs::Metadata| {
        (
            m.dev(),
            m.ino(),
            m.len(),
            m.mtime(),
            m.mtime_nsec(),
            m.ctime(),
            m.ctime_nsec(),
        )
    };
    if identity(&opened) != identity(&before) {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    let mut bytes = Vec::new();
    std::io::Read::by_ref(&mut file)
        .take(MAX_CHECKPOINT_BYTES + 1)
        .read_to_end(&mut bytes)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    let after = std::fs::symlink_metadata(path)
        .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
    if bytes.len() as u64 > MAX_CHECKPOINT_BYTES
        || identity(&after) != identity(&before)
        || identity(
            &file
                .metadata()
                .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?,
        ) != identity(&before)
    {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    Ok((bytes, file))
}

#[cfg(not(unix))]
fn read_private_file(_path: &Path) -> Result<(Vec<u8>, File), AuthBusAuthorityError> {
    Err(AuthBusAuthorityError::UnsafeCheckpoint)
}

#[cfg(unix)]
fn write_private_atomic(
    path: &Path,
    owner_id: &str,
    next: AuthorityCheckpoint,
    barrier: &dyn CheckpointBarrier,
) -> Result<(), AuthBusAuthorityError> {
    use std::os::unix::fs::OpenOptionsExt;

    let parent = path
        .parent()
        .ok_or(AuthBusAuthorityError::UnsafeCheckpoint)?;
    let name = path
        .file_name()
        .and_then(|value| value.to_str())
        .ok_or(AuthBusAuthorityError::UnsafeCheckpoint)?;
    let temporary = parent.join(format!(
        ".{name}.{}.{}.tmp",
        std::process::id(),
        next.generation
    ));
    let payload = serde_json::to_vec(&CheckpointDocument {
        schema_version: CHECKPOINT_SCHEMA_VERSION,
        owner_id: owner_id.to_owned(),
        generation: next.generation,
        digest: next.digest.to_string(),
    })
    .map_err(|_| AuthBusAuthorityError::UnsafeCheckpoint)?;
    if payload.len() as u64 > MAX_CHECKPOINT_BYTES {
        return Err(AuthBusAuthorityError::UnsafeCheckpoint);
    }
    let result = (|| -> Result<(), AuthBusAuthorityError> {
        let mut file = OpenOptions::new()
            .create_new(true)
            .write(true)
            .mode(0o600)
            .open(&temporary)
            .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
        file.write_all(&payload)
            .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
        barrier
            .sync_file(&file)
            .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
        std::fs::rename(&temporary, path)
            .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
        File::open(parent)
            .and_then(|directory| barrier.sync_parent(&directory))
            .map_err(|error| AuthBusAuthorityError::Storage(error.to_string()))?;
        Ok(())
    })();
    if result.is_err() {
        let _ = std::fs::remove_file(&temporary);
    }
    result
}

#[cfg(not(unix))]
fn write_private_atomic(
    _path: &Path,
    _owner_id: &str,
    _next: AuthorityCheckpoint,
    _barrier: &dyn CheckpointBarrier,
) -> Result<(), AuthBusAuthorityError> {
    Err(AuthBusAuthorityError::UnsafeCheckpoint)
}

#[cfg(all(test, unix))]
#[path = "host_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "host_checkpoint_tests.rs"]
mod checkpoint_tests;
