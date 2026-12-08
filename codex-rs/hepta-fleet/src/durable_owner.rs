//! Product durability wrapper for the supervisor-owned fleet allocation state.
//!
//! The core publishes checksummed state generations. This wrapper adds exact,
//! create-only operation and allocation identity indexes so full receipts and
//! grant history may be compacted without losing exactly-once semantics or
//! permitting an allocation identity to be reused.

#[path = "durable_owner_core.rs"]
mod core;

#[path = "durable_owner_transaction.rs"]
mod transaction;

#[path = "durable_owner_effect.rs"]
mod effect;

#[cfg(all(test, unix))]
#[path = "durable_owner_legacy_effect_tests.rs"]
mod legacy_effect_tests;

#[path = "durable_owner_fs.rs"]
mod storage;
use storage::PrivateDirectory;

#[path = "durable_owner_incarnation.rs"]
mod incarnation;
pub use incarnation::FleetHostIncarnationV1;

pub use core::DURABLE_FLEET_STATE_SCHEMA_VERSION;
pub use core::DurableFleetError;
pub use core::DurableFleetIssueReceiptV1;
pub use core::DurableFleetMutationReceiptV1;
pub use core::DurableFleetStateV1;
pub use core::FleetHostRecordV1;
pub use core::FleetOperationKindV1;
pub use core::FleetOperationReceiptV1;
pub use core::FleetOperationalMetricsV1;
pub use core::FleetResultCountersV1;
pub use core::MAX_DURABLE_OPERATION_RECEIPTS;

use crate::AllocationGrant;
use crate::FleetAuthorityPort;
use crate::FleetCapacityObserverV1;
use crate::FleetClock;
use crate::FleetRevocationSnapshotV1;
use crate::GrantUseWitnessV1;
use crate::LeaseDisposition;
use crate::LeaseReceipt;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;
use std::fmt;
use std::io::ErrorKind;
#[cfg(test)]
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

const INDEX_SCHEMA_VERSION: u32 = 2;
const OPERATION_INDEX_DIRECTORY: &str = "fleet-operation-index-v1";
const ALLOCATION_INDEX_DIRECTORY: &str = "fleet-allocation-index-v1";
const CORE_STATE_DIRECTORY: &str = "fleet-allocation-v1";
const MAX_INDEX_ENTRY_BYTES: u64 = 1 << 20;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct OperationIndexEntryV1 {
    schema_version: u32,
    operation_id: String,
    operation_kind: FleetOperationKindV1,
    operation_digest: String,
    committed_generation: u64,
    committed_at_ms: u64,
    committed_state_sha256: String,
    lease_receipt: Option<LeaseReceipt>,
    authority_witness: Option<VerifiedUseTokenWitnessV1>,
    issued_grant_digest: Option<String>,
    content_sha256: String,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct AllocationIdentityV1 {
    schema_version: u32,
    allocation_id: String,
    grant_digest: String,
    issue_operation_id: String,
    committed_generation: u64,
    content_sha256: String,
}

pub struct DurableFleetOwner {
    supervisor_state_root: PathBuf,
    operation_index: PrivateDirectory,
    allocation_index: PrivateDirectory,
    clock: Arc<dyn FleetClock>,
    inner: core::DurableFleetOwner,
}

impl fmt::Debug for DurableFleetOwner {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("DurableFleetOwner")
            .field("supervisor_state_root", &self.supervisor_state_root)
            .field("generation", &self.inner.state().generation)
            .finish()
    }
}

impl DurableFleetOwner {
    /// Initialize a new store. Any existing core or index directory is an error.
    /// Incomplete initialization is deliberately not treated as permission to reset.
    pub fn create_supervisor_state_root(
        supervisor_state_root: impl Into<PathBuf>,
        clock: Arc<dyn FleetClock>,
    ) -> Result<Self, DurableFleetError> {
        let supervisor = PrivateDirectory::open(&supervisor_state_root.into())?;
        let supervisor_state_root = supervisor.path().to_path_buf();
        for name in [
            CORE_STATE_DIRECTORY,
            OPERATION_INDEX_DIRECTORY,
            ALLOCATION_INDEX_DIRECTORY,
        ] {
            if supervisor.exists(name)? {
                return Err(std::io::Error::new(
                    ErrorKind::AlreadyExists,
                    "fleet store already exists",
                )
                .into());
            }
        }
        let (inner, guard) =
            core::DurableFleetOwner::create_supervisor_state_root(&supervisor, Arc::clone(&clock))?;
        let operation_index = supervisor.create_child(OPERATION_INDEX_DIRECTORY)?;
        let allocation_index = supervisor.create_child(ALLOCATION_INDEX_DIRECTORY)?;
        let mut owner = Self {
            supervisor_state_root,
            operation_index,
            allocation_index,
            clock,
            inner,
        };
        owner.recover_latest(&guard)?;
        Ok(owner)
    }

    /// Reopen an initialized store, completing a committed generation's indexes
    /// before any later operation can advance or compact the generation chain.
    pub fn open_supervisor_state_root(
        supervisor_state_root: impl Into<PathBuf>,
        clock: Arc<dyn FleetClock>,
    ) -> Result<Self, DurableFleetError> {
        let supervisor = PrivateDirectory::open(&supervisor_state_root.into())?;
        let supervisor_state_root = supervisor.path().to_path_buf();
        let operation_index = supervisor.child(OPERATION_INDEX_DIRECTORY)?;
        let allocation_index = supervisor.child(ALLOCATION_INDEX_DIRECTORY)?;
        let (inner, guard) =
            core::DurableFleetOwner::open_supervisor_state_root(&supervisor, Arc::clone(&clock))?;
        let mut owner = Self {
            supervisor_state_root,
            operation_index,
            allocation_index,
            clock,
            inner,
        };
        owner.recover_latest(&guard)?;
        Ok(owner)
    }

    pub fn state(&self) -> &DurableFleetStateV1 {
        self.inner.state()
    }

    pub fn refresh_capacity<O: FleetCapacityObserverV1>(
        &mut self,
        operation_id: &str,
        observer: &O,
    ) -> Result<DurableFleetMutationReceiptV1, DurableFleetError> {
        {
            let _guard = self.lock_and_recover()?;
            if let Some(entry) = self.lookup_operation(
                operation_id,
                FleetOperationKindV1::CapacityObservation,
                None,
            )? {
                return mutation_from_index(entry);
            }
        }
        // The observer is an external trait callback: never call it under the
        // owner lock. Recheck the permanent ID after reacquiring the lock.
        let now_ms = self.clock.now_unix_ms()?;
        let observation = observer.observe(now_ms)?;
        let guard = self.lock_and_recover()?;
        if let Some(entry) = self.lookup_operation(
            operation_id,
            FleetOperationKindV1::CapacityObservation,
            None,
        )? {
            return mutation_from_index(entry);
        }
        self.inner
            .refresh_capacity(&guard, operation_id, now_ms, observation)?;
        mutation_from_index(self.finish_operation(&guard, operation_id)?)
    }

    pub fn issue_with_authority(
        &mut self,
        operation_id: &str,
        authority: &FleetAuthorityPort,
        lease_id: &str,
        expected_lease_revision: u64,
        grant: AllocationGrant,
    ) -> Result<DurableFleetIssueReceiptV1, DurableFleetError> {
        let digest = operation_digest(
            b"issue",
            &(operation_id, lease_id, expected_lease_revision, &grant),
        )?;
        {
            let _guard = self.lock_and_recover()?;
            if let Some(entry) =
                self.lookup_operation(operation_id, FleetOperationKindV1::Issue, Some(&digest))?
            {
                self.ensure_allocation_identity(&entry)?;
                return issue_from_index(entry);
            }
            self.reject_reused_allocation_identity(&grant, operation_id)?;
        }
        // Global order is authority -> owner. The optimistic history lookup
        // above owns no authority lock and releases its owner lock first.
        authority.dispatch_durable_issue(
            lease_id,
            expected_lease_revision,
            &grant,
            |authorization| {
                // Never wait for another writer while retaining the authority fence.
                let guard = self.try_lock_and_recover()?;
                if let Some(entry) =
                    self.lookup_operation(operation_id, FleetOperationKindV1::Issue, Some(&digest))?
                {
                    self.ensure_allocation_identity(&entry)?;
                    return issue_from_index(entry);
                }
                self.reject_reused_allocation_identity(&grant, operation_id)?;
                self.inner
                    .issue_authorized(&guard, operation_id, authorization)?;
                issue_from_index(self.finish_operation(&guard, operation_id)?)
            },
        )
    }

    pub fn renew_or_revoke(
        &mut self,
        operation_id: &str,
        allocation_id: &str,
        expected_lease_generation: u64,
        authority_epoch: u64,
        semantic_digest: &str,
        disposition: LeaseDisposition,
    ) -> Result<DurableFleetMutationReceiptV1, DurableFleetError> {
        let guard = self.lock_and_recover()?;
        let disposition_digest = match disposition {
            LeaseDisposition::Renew { expires_at_ms } => format!("renew:{expires_at_ms}"),
            LeaseDisposition::Revoke => "revoke".to_string(),
        };
        let digest = operation_digest(
            b"renew-or-revoke",
            &(
                operation_id,
                allocation_id,
                expected_lease_generation,
                authority_epoch,
                semantic_digest,
                &disposition_digest,
            ),
        )?;
        let kind = if matches!(disposition, LeaseDisposition::Revoke) {
            FleetOperationKindV1::Revoke
        } else {
            FleetOperationKindV1::Renew
        };
        if let Some(entry) = self.lookup_operation(operation_id, kind, Some(&digest))? {
            return mutation_from_index(entry);
        }
        self.inner.renew_or_revoke(
            &guard,
            operation_id,
            allocation_id,
            expected_lease_generation,
            authority_epoch,
            semantic_digest,
            disposition,
        )?;
        mutation_from_index(self.finish_operation(&guard, operation_id)?)
    }

    pub fn reconcile_expired(
        &mut self,
        operation_id: &str,
    ) -> Result<DurableFleetMutationReceiptV1, DurableFleetError> {
        let guard = self.lock_and_recover()?;
        if let Some(entry) = self.lookup_operation(
            operation_id,
            FleetOperationKindV1::ExpiryReconciliation,
            None,
        )? {
            return mutation_from_index(entry);
        }
        self.inner.reconcile_expired(&guard, operation_id)?;
        mutation_from_index(self.finish_operation(&guard, operation_id)?)
    }

    pub fn persist_revocation_snapshot(
        &mut self,
        operation_id: &str,
        snapshot: FleetRevocationSnapshotV1,
        trust: &crate::FleetRevocationTrustV1,
    ) -> Result<DurableFleetMutationReceiptV1, DurableFleetError> {
        let guard = self.lock_and_recover()?;
        let digest = operation_digest(b"revocation-snapshot", &(operation_id, &snapshot))?;
        if let Some(entry) = self.lookup_operation(
            operation_id,
            FleetOperationKindV1::RevocationSnapshot,
            Some(&digest),
        )? {
            return mutation_from_index(entry);
        }
        let authenticated = trust.authenticate_transition(
            self.inner.state().fleet_revocation_frontier.as_ref(),
            &snapshot,
        )?;
        self.inner
            .persist_revocation_snapshot(&guard, operation_id, &authenticated)?;
        mutation_from_index(self.finish_operation(&guard, operation_id)?)
    }

    pub fn verify_final_use(
        &mut self,
        allocation_id: &str,
        expected_lease_generation: u64,
        expected_host_id: &str,
        expected_host_generation: u64,
        semantic_digest: &str,
    ) -> Result<GrantUseWitnessV1, DurableFleetError> {
        let guard = self.lock_and_recover()?;
        self.inner.verify_final_use(
            &guard,
            allocation_id,
            expected_lease_generation,
            expected_host_id,
            expected_host_generation,
            semantic_digest,
        )
    }

    pub fn metrics(&mut self) -> Result<FleetOperationalMetricsV1, DurableFleetError> {
        let guard = self.lock_and_recover()?;
        self.inner.metrics(&guard)
    }

    pub fn note_registry_conflict(&mut self) {
        self.inner.note_registry_conflict();
    }
    pub fn note_indeterminate_commit(&mut self) {
        self.inner.note_indeterminate_commit();
    }

    fn reject_reused_allocation_identity(
        &self,
        grant: &AllocationGrant,
        operation_id: &str,
    ) -> Result<(), DurableFleetError> {
        let Some(existing) = self.read_allocation_index(&grant.allocation_id)? else {
            return Ok(());
        };
        let digest = grant_identity_digest(grant)?;
        if existing.issue_operation_id == operation_id && existing.grant_digest == digest {
            return Err(DurableFleetError::CorruptState);
        }
        Err(DurableFleetError::OperationConflict(
            grant.allocation_id.clone(),
        ))
    }

    fn ensure_allocation_identity(
        &self,
        operation: &OperationIndexEntryV1,
    ) -> Result<(), DurableFleetError> {
        let lease = operation
            .lease_receipt
            .as_ref()
            .ok_or(DurableFleetError::CorruptState)?;
        let grant_digest = operation
            .issued_grant_digest
            .as_ref()
            .ok_or(DurableFleetError::CorruptState)?;
        let committed_generation = operation.committed_generation;
        let mut entry = AllocationIdentityV1 {
            schema_version: INDEX_SCHEMA_VERSION,
            allocation_id: lease.allocation_id.clone(),
            grant_digest: grant_digest.clone(),
            issue_operation_id: operation.operation_id.clone(),
            committed_generation,
            content_sha256: String::new(),
        };
        entry.content_sha256 = allocation_entry_digest(&entry)?;
        if let Some(existing) = self.read_allocation_index(&entry.allocation_id)? {
            if existing == entry {
                return sync_index_entry(&self.allocation_index, &entry.allocation_id);
            }
            return Err(DurableFleetError::OperationConflict(
                entry.allocation_id.clone(),
            ));
        }
        publish_index_entry(
            &self.allocation_index,
            &entry.allocation_id,
            &entry,
            committed_generation,
        )?;
        let published = self
            .read_allocation_index(&entry.allocation_id)?
            .ok_or(DurableFleetError::CorruptState)?;
        if published != entry {
            return Err(DurableFleetError::OperationConflict(entry.allocation_id));
        }
        sync_index_entry(&self.allocation_index, &entry.allocation_id)
    }

    fn persist_operation_index(
        &self,
        entry: &OperationIndexEntryV1,
    ) -> Result<(), DurableFleetError> {
        if let Some(existing) = self.read_operation_index(&entry.operation_id)? {
            if existing == *entry {
                return sync_index_entry(&self.operation_index, &entry.operation_id);
            }
            return Err(DurableFleetError::OperationConflict(
                entry.operation_id.clone(),
            ));
        }
        publish_index_entry(
            &self.operation_index,
            &entry.operation_id,
            entry,
            entry.committed_generation,
        )?;
        let published = self
            .read_operation_index(&entry.operation_id)?
            .ok_or(DurableFleetError::CorruptState)?;
        if published != *entry {
            return Err(DurableFleetError::OperationConflict(
                entry.operation_id.clone(),
            ));
        }
        sync_index_entry(&self.operation_index, &entry.operation_id)
    }

    fn read_operation_index(
        &self,
        operation_id: &str,
    ) -> Result<Option<OperationIndexEntryV1>, DurableFleetError> {
        let Some(entry): Option<OperationIndexEntryV1> =
            read_index_entry(&self.operation_index, operation_id)?
        else {
            return Ok(None);
        };
        if entry.schema_version != INDEX_SCHEMA_VERSION
            || entry.operation_id != operation_id
            || entry.committed_generation == 0
            || entry.committed_generation > self.inner.state().generation
            || !valid_digest(&entry.operation_digest)
            || !valid_digest(&entry.committed_state_sha256)
            || entry.content_sha256 != operation_entry_digest(&entry)?
        {
            return Err(DurableFleetError::CorruptState);
        }
        match (entry.operation_kind, &entry.issued_grant_digest) {
            (FleetOperationKindV1::Issue, Some(digest))
                if valid_digest(digest)
                    && entry.lease_receipt.is_some()
                    && entry.authority_witness.is_some() => {}
            (FleetOperationKindV1::Issue, _) => return Err(DurableFleetError::CorruptState),
            (_, None) => {}
            (_, Some(_)) => return Err(DurableFleetError::CorruptState),
        }
        Ok(Some(entry))
    }

    fn read_allocation_index(
        &self,
        allocation_id: &str,
    ) -> Result<Option<AllocationIdentityV1>, DurableFleetError> {
        validate_identity(allocation_id)?;
        let Some(entry): Option<AllocationIdentityV1> =
            read_index_entry(&self.allocation_index, allocation_id)?
        else {
            return Ok(None);
        };
        if entry.schema_version != INDEX_SCHEMA_VERSION
            || entry.allocation_id != allocation_id
            || entry.committed_generation == 0
            || entry.committed_generation > self.inner.state().generation
            || !valid_digest(&entry.grant_digest)
            || entry.content_sha256 != allocation_entry_digest(&entry)?
        {
            return Err(DurableFleetError::CorruptState);
        }
        Ok(Some(entry))
    }
}

fn operation_index_entry(
    operation: FleetOperationReceiptV1,
    committed_state_sha256: String,
) -> Result<OperationIndexEntryV1, DurableFleetError> {
    let mut entry = OperationIndexEntryV1 {
        schema_version: INDEX_SCHEMA_VERSION,
        operation_id: operation.operation_id,
        operation_kind: operation.operation_kind,
        operation_digest: operation.operation_digest,
        committed_generation: operation.committed_generation,
        committed_at_ms: operation.committed_at_ms,
        committed_state_sha256,
        lease_receipt: operation.lease_receipt,
        authority_witness: operation.authority_witness,
        issued_grant_digest: operation.issued_grant_digest,
        content_sha256: String::new(),
    };
    entry.content_sha256 = operation_entry_digest(&entry)?;
    Ok(entry)
}

fn mutation_from_index(
    entry: OperationIndexEntryV1,
) -> Result<DurableFleetMutationReceiptV1, DurableFleetError> {
    let operation = FleetOperationReceiptV1 {
        operation_id: entry.operation_id,
        operation_kind: entry.operation_kind,
        operation_digest: entry.operation_digest,
        committed_generation: entry.committed_generation,
        committed_at_ms: entry.committed_at_ms,
        lease_receipt: entry.lease_receipt,
        authority_witness: entry.authority_witness,
        issued_grant_digest: entry.issued_grant_digest,
    };
    Ok(DurableFleetMutationReceiptV1 {
        generation: operation.committed_generation,
        state_sha256: entry.committed_state_sha256,
        operation,
    })
}

fn issue_from_index(
    entry: OperationIndexEntryV1,
) -> Result<DurableFleetIssueReceiptV1, DurableFleetError> {
    if entry.operation_kind != FleetOperationKindV1::Issue {
        return Err(DurableFleetError::CorruptState);
    }
    Ok(DurableFleetIssueReceiptV1 {
        generation: entry.committed_generation,
        state_sha256: entry.committed_state_sha256,
        lease: entry.lease_receipt.ok_or(DurableFleetError::CorruptState)?,
        authority_witness: entry
            .authority_witness
            .ok_or(DurableFleetError::CorruptState)?,
    })
}

fn operation_digest<T: Serialize>(domain: &[u8], value: &T) -> Result<String, DurableFleetError> {
    let encoded = serde_json::to_vec(value)?;
    let mut digest = Sha256::new();
    digest.update(b"hepta.runtime.fleet.operation.v1\0");
    digest.update(domain);
    digest.update([0]);
    digest.update(encoded);
    Ok(format!("{:x}", digest.finalize()))
}

fn grant_identity_digest(grant: &AllocationGrant) -> Result<String, DurableFleetError> {
    let mut canonical = grant.clone();
    canonical.revoked = false;
    operation_digest(b"allocation-identity", &canonical)
}

fn operation_entry_digest(entry: &OperationIndexEntryV1) -> Result<String, DurableFleetError> {
    let mut candidate = entry.clone();
    candidate.content_sha256.clear();
    content_digest(b"operation-index", &candidate)
}

fn allocation_entry_digest(entry: &AllocationIdentityV1) -> Result<String, DurableFleetError> {
    let mut candidate = entry.clone();
    candidate.content_sha256.clear();
    content_digest(b"allocation-index", &candidate)
}

fn content_digest<T: Serialize>(domain: &[u8], value: &T) -> Result<String, DurableFleetError> {
    let encoded = serde_json::to_vec(value)?;
    let mut digest = Sha256::new();
    digest.update(b"hepta.runtime.fleet.");
    digest.update(domain);
    digest.update(b".v1\0");
    digest.update(encoded);
    Ok(format!("{:x}", digest.finalize()))
}

fn index_names(identity: &str) -> (String, String) {
    let digest = format!("{:x}", Sha256::digest(identity.as_bytes()));
    (digest[..2].to_owned(), format!("{digest}.json"))
}

#[cfg(test)]
fn index_path(root: &Path, identity: &str) -> PathBuf {
    let (shard, name) = index_names(identity);
    root.join(shard).join(name)
}

fn read_index_entry<T: for<'de> Deserialize<'de>>(
    root: &PrivateDirectory,
    identity: &str,
) -> Result<Option<T>, DurableFleetError> {
    let (shard, name) = index_names(identity);
    let result = root
        .child(&shard)
        .and_then(|directory| directory.read(&name, MAX_INDEX_ENTRY_BYTES));
    match result {
        Ok(bytes) => Ok(Some(serde_json::from_slice(&bytes)?)),
        Err(error) if error.kind() == ErrorKind::NotFound => {
            // A missing shard/key is normal. A missing/replaced index root is not.
            root.check()?;
            Ok(None)
        }
        Err(error) => Err(error.into()),
    }
}

fn publish_index_entry<T: Serialize>(
    root: &PrivateDirectory,
    identity: &str,
    entry: &T,
    generation: u64,
) -> Result<(), DurableFleetError> {
    validate_identity(identity)?;
    let (shard, name) = index_names(identity);
    let directory = root.existing_or_create_child(&shard)?;
    let mut encoded = serde_json::to_vec(entry)?;
    encoded.push(b'\n');
    if encoded.len() as u64 > MAX_INDEX_ENTRY_BYTES {
        return Err(DurableFleetError::CorruptState);
    }
    match directory.publish_new(&name, &encoded, || Ok(())) {
        Ok(()) => {
            root.sync()?;
            Ok(())
        }
        Err(error) if !error.published && error.source.kind() == ErrorKind::AlreadyExists => Ok(()),
        Err(error) if error.published => Err(DurableFleetError::IndeterminateCommit {
            operation_id: identity.to_owned(),
            generation,
            detail: error.source.to_string(),
        }),
        Err(error) => Err(error.source.into()),
    }
}

fn sync_index_entry(root: &PrivateDirectory, identity: &str) -> Result<(), DurableFleetError> {
    let (shard, name) = index_names(identity);
    let directory = root.child(&shard)?;
    directory
        .open_published(&name, MAX_INDEX_ENTRY_BYTES)?
        .sync()?;
    directory.sync()?;
    root.sync()?;
    Ok(())
}

fn validate_identity(value: &str) -> Result<(), DurableFleetError> {
    if value.is_empty()
        || value.len() > 128
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"._:-".contains(&byte))
    {
        return Err(DurableFleetError::InvalidOperationId);
    }
    Ok(())
}

fn valid_digest(value: &str) -> bool {
    value.len() == 64
        && !value.bytes().all(|byte| byte == b'0')
        && value
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
}

#[cfg(test)]
#[path = "durable_owner_index_tests.rs"]
mod index_tests;

#[cfg(test)]
#[path = "durable_owner_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "durable_owner_recovery_tests.rs"]
mod recovery_tests;

#[cfg(all(test, unix))]
#[path = "durable_owner_process_tests.rs"]
mod process_tests;

#[cfg(test)]
#[path = "durable_owner_incarnation_tests.rs"]
mod incarnation_tests;

#[cfg(all(test, unix))]
#[path = "durable_owner_storage_tests.rs"]
mod storage_tests;

#[cfg(all(test, unix))]
#[path = "durable_owner_effect_tests.rs"]
mod effect_tests;
