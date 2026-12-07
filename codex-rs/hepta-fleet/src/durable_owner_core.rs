//! Supervisor-owned durable allocation state.
//!
//! Every committed generation is a self-contained, checksummed snapshot. The
//! existing supervisor state root and one exclusive file lock are the only
//! writer boundary; no second service or allocation writer is introduced.

#[path = "durable_owner_head.rs"]
mod head;

#[path = "durable_owner_incarnation_core.rs"]
mod incarnation;

#[path = "durable_owner_lock.rs"]
mod owner_lock;
pub(super) use owner_lock::OwnerLock;

#[path = "durable_owner_state.rs"]
mod state;
use state::append_operation;
use state::initial_state;
use state::next_generation;
use state::operation_digest;
use state::parse_state_generation;
use state::state_digest;
use state::state_name;
use state::usize_to_u64;
use state::valid_digest;
use state::validate_operation_id;
use state::validate_state;

#[path = "durable_owner_generations.rs"]
mod generations;
use generations::compact_generation_files;
use generations::generation_backlog;
use generations::load_latest_state;
use generations::publish_state;

#[path = "durable_owner_error.rs"]
mod error;
pub use error::DurableFleetError;

#[path = "durable_owner_metrics.rs"]
mod metrics;

use super::storage::BoundFile;
use super::storage::PrivateDirectory;
use crate::FleetClock;
use crate::FleetClockError;
use crate::FleetRevocationSnapshotV1;
use crate::GrantUseWitnessV1;
use crate::LeaseDisposition;
use crate::LeaseLedger;
use crate::LeaseLedgerSnapshot;
use crate::LeaseOutcome;
use crate::LeaseReceipt;
use crate::ResourceVectorV1;
use crate::TrustedCapacityObservationV1;
use crate::authority_port::AuthorizedFleetIssue;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::collections::VecDeque;
use std::fmt;
use std::io::ErrorKind;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

pub const DURABLE_FLEET_STATE_SCHEMA_VERSION: u32 = 2;
pub const MAX_DURABLE_OPERATION_RECEIPTS: usize = 16_384;
const DURABLE_FLEET_DIRECTORY: &str = "fleet-allocation-v1";
const DURABLE_FLEET_LOCK: &str = "owner.lock";
const STATE_FILE_PREFIX: &str = "generation-";
const STATE_FILE_SUFFIX: &str = ".json";
const RETAINED_STATE_GENERATIONS: usize = 8;
const MAX_STATE_BYTES: u64 = 128 * 1024 * 1024;

#[cfg(test)]
const FAILPOINT_NONE: u8 = 0;
#[cfg(test)]
const FAILPOINT_AFTER_STATE_LINK: u8 = 1;

#[cfg(test)]
thread_local! {
    static DURABLE_OWNER_FAILPOINT: std::cell::Cell<u8> = const {
        std::cell::Cell::new(FAILPOINT_NONE)
    };
}

#[cfg(test)]
pub(crate) fn fail_next_commit_after_state_link() {
    DURABLE_OWNER_FAILPOINT.with(|current| current.set(FAILPOINT_AFTER_STATE_LINK));
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FleetHostRecordV1 {
    pub host_id: String,
    pub failure_domain_id: String,
    pub generation: u64,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum FleetOperationKindV1 {
    HostIncarnation,
    CapacityObservation,
    Issue,
    Renew,
    Revoke,
    ExpiryReconciliation,
    RevocationSnapshot,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FleetOperationReceiptV1 {
    pub operation_id: String,
    pub operation_kind: FleetOperationKindV1,
    pub operation_digest: String,
    pub committed_generation: u64,
    pub committed_at_ms: u64,
    pub lease_receipt: Option<LeaseReceipt>,
    pub authority_witness: Option<VerifiedUseTokenWitnessV1>,
    pub issued_grant_digest: Option<String>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct DurableFleetStateV1 {
    pub schema_version: u32,
    pub generation: u64,
    pub time_floor_ms: u64,
    pub previous_state_sha256: String,
    pub fleet_hosts: BTreeMap<String, FleetHostRecordV1>,
    pub fleet_host_incarnations: BTreeMap<String, crate::FleetHostIncarnationV1>,
    pub fleet_capacity_observations: BTreeMap<String, TrustedCapacityObservationV1>,
    pub fleet_grants: LeaseLedgerSnapshot,
    pub fleet_resource_totals: BTreeMap<String, ResourceVectorV1>,
    pub fleet_revocation_frontier: Option<FleetRevocationSnapshotV1>,
    pub workspace_reservations_sha256: String,
    pub fleet_operation_receipts: VecDeque<FleetOperationReceiptV1>,
    pub compacted_operation_receipts: u64,
    pub compacted_operation_receipts_sha256: String,
    pub content_sha256: String,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableFleetMutationReceiptV1 {
    pub generation: u64,
    pub state_sha256: String,
    pub operation: FleetOperationReceiptV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DurableFleetIssueReceiptV1 {
    pub generation: u64,
    pub state_sha256: String,
    pub lease: LeaseReceipt,
    pub authority_witness: VerifiedUseTokenWitnessV1,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct FleetResultCountersV1 {
    pub success: u64,
    pub rejected: u64,
    pub indeterminate: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FleetOperationalMetricsV1 {
    pub fleet_active_grants: u64,
    pub fleet_expired_uncollected_grants: u64,
    pub fleet_revoked_uncompacted_grants: u64,
    pub fleet_reserved_resource: BTreeMap<String, ResourceVectorV1>,
    pub fleet_observed_capacity: BTreeMap<String, ResourceVectorV1>,
    pub fleet_stale_hosts: u64,
    pub fleet_grant_issue_total: FleetResultCountersV1,
    pub fleet_grant_renew_total: FleetResultCountersV1,
    pub fleet_grant_revoke_total: FleetResultCountersV1,
    pub fleet_revocation_lag_ms: Option<u64>,
    pub fleet_registry_conflict_total: u64,
    pub fleet_indeterminate_commit_total: u64,
    pub fleet_staging_debris: u64,
    pub fleet_compaction_backlog: u64,
}

#[derive(Clone, Copy, Debug, Default)]
struct RuntimeCounters {
    issue: FleetResultCountersV1,
    renew: FleetResultCountersV1,
    revoke: FleetResultCountersV1,
    registry_conflicts: u64,
    indeterminate_commits: u64,
}

// One actual clock sample is used throughout a local mutation. This value is
// never an authority issuer: issue uses the existing live dispatch witness.
#[derive(Debug)]
struct SampledClock(u64);

impl FleetClock for SampledClock {
    fn now_unix_ms(&self) -> Result<u64, FleetClockError> {
        Ok(self.0)
    }
}

pub struct DurableFleetOwner {
    root: PathBuf,
    directory: PrivateDirectory,
    supervisor_state_root: PathBuf,
    clock: Arc<dyn FleetClock>,
    state: DurableFleetStateV1,
    counters: RuntimeCounters,
}

impl fmt::Debug for DurableFleetOwner {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("DurableFleetOwner")
            .field("root", &self.root)
            .field("generation", &self.state.generation)
            .finish()
    }
}

impl DurableFleetOwner {
    pub(super) fn create_supervisor_state_root(
        supervisor: &PrivateDirectory,
        clock: Arc<dyn FleetClock>,
    ) -> Result<(Self, OwnerLock), DurableFleetError> {
        let supervisor_state_root = supervisor.path().to_path_buf();
        // Exclusive directory creation reserves the only bootstrap transition.
        // A partial or old store must never be reinterpreted as an empty store.
        let directory = supervisor.create_child(DURABLE_FLEET_DIRECTORY)?;
        let root = directory.path().to_path_buf();
        let guard = OwnerLock::create(&directory)?;
        let mut state = initial_state(workspace_reservation_file_digest(&supervisor_state_root)?);
        state.content_sha256 = state_digest(&state)?;
        publish_state(&directory, &state).map_err(|error| error.into_durable("initialize"))?;
        head::initialize(&directory, &state)?;
        validate_state(&state, Arc::clone(&clock))?;
        let owner = Self {
            root,
            directory,
            supervisor_state_root,
            clock,
            state,
            counters: RuntimeCounters::default(),
        };
        Ok((owner, guard))
    }

    pub(super) fn open_supervisor_state_root(
        supervisor: &PrivateDirectory,
        clock: Arc<dyn FleetClock>,
    ) -> Result<(Self, OwnerLock), DurableFleetError> {
        let supervisor_state_root = supervisor.path().to_path_buf();
        let directory = supervisor.child(DURABLE_FLEET_DIRECTORY)?;
        let root = directory.path().to_path_buf();
        let guard = OwnerLock::acquire(&directory)?;
        let state = load_latest_state(&directory)?.ok_or(DurableFleetError::MissingState)?;
        head::validate(&directory, &state)?;
        validate_state(&state, Arc::clone(&clock))?;
        let owner = Self {
            root,
            directory,
            supervisor_state_root,
            clock,
            state,
            counters: RuntimeCounters::default(),
        };
        Ok((owner, guard))
    }

    pub(super) fn lock_and_reload(&mut self) -> Result<OwnerLock, DurableFleetError> {
        let guard = OwnerLock::acquire(&self.directory)?;
        self.reload(&guard)?;
        Ok(guard)
    }

    pub(super) fn try_lock_and_reload(&mut self) -> Result<OwnerLock, DurableFleetError> {
        let guard = OwnerLock::try_acquire(&self.directory)?;
        self.reload(&guard)?;
        Ok(guard)
    }

    pub(super) fn sync_current_state(&self, guard: &OwnerLock) -> Result<(), DurableFleetError> {
        guard.check_root(&self.root)?;
        self.directory
            .open_published(&state_name(self.state.generation), MAX_STATE_BYTES)?
            .sync()?;
        self.directory.sync()?;
        Ok(())
    }

    pub(super) fn seal_indexed_generation(
        &self,
        guard: &OwnerLock,
        index_sha256: Option<&str>,
    ) -> Result<(), DurableFleetError> {
        guard.check_root(&self.root)?;
        head::seal(&self.directory, &self.state, index_sha256)
    }

    pub(super) fn compact_indexed_generations(&self, guard: &OwnerLock) {
        if guard.check_root(&self.root).is_ok() {
            // Compaction is maintenance, never a reason to erase a committed receipt.
            let _ = compact_generation_files(&self.directory);
        }
    }

    pub fn state(&self) -> &DurableFleetStateV1 {
        &self.state
    }

    pub(super) fn refresh_capacity(
        &mut self,
        guard: &OwnerLock,
        operation_id: &str,
        now_ms: u64,
        observation: TrustedCapacityObservationV1,
    ) -> Result<DurableFleetMutationReceiptV1, DurableFleetError> {
        observation.validate()?;
        if let Some(incarnation) = self.state.fleet_host_incarnations.get(&observation.host_id)
            && (incarnation.generation != observation.host_generation
                || incarnation.failure_domain_id != observation.failure_domain_id)
        {
            return Err(crate::LeaseLedgerError::StaleHost.into());
        }
        let digest = operation_digest(b"capacity-observation", &(operation_id, &observation))?;
        guard.check_root(&self.root)?;
        if let Some(receipt) = self.existing_operation(operation_id, &digest)? {
            return self.mutation_receipt(receipt);
        }
        let mut ledger = LeaseLedger::from_snapshot(
            self.sampled_clock(now_ms)?,
            self.state.fleet_grants.clone(),
        )?;
        let host = observation.host_observation()?;
        ledger.admit_host(host)?;
        let mut candidate = self.state.clone();
        candidate.fleet_hosts.insert(
            observation.host_id.clone(),
            FleetHostRecordV1 {
                host_id: observation.host_id.clone(),
                failure_domain_id: observation.failure_domain_id.clone(),
                generation: observation.host_generation,
            },
        );
        candidate
            .fleet_capacity_observations
            .insert(observation.host_id.clone(), observation);
        candidate.fleet_grants = ledger.snapshot();
        candidate.fleet_resource_totals = ledger.reserved_by_host().clone();
        let operation = FleetOperationReceiptV1 {
            operation_id: operation_id.to_string(),
            operation_kind: FleetOperationKindV1::CapacityObservation,
            operation_digest: digest,
            committed_generation: next_generation(candidate.generation)?,
            committed_at_ms: now_ms,
            lease_receipt: None,
            authority_witness: None,
            issued_grant_digest: None,
        };
        append_operation(&mut candidate, operation.clone())?;
        self.commit(candidate, operation)
    }

    pub(super) fn issue_authorized(
        &mut self,
        guard: &OwnerLock,
        operation_id: &str,
        authorization: &AuthorizedFleetIssue<'_>,
    ) -> Result<DurableFleetIssueReceiptV1, DurableFleetError> {
        guard.check_root(&self.root)?;
        let grant = authorization.grant();
        let digest = operation_digest(
            b"issue",
            &(
                operation_id,
                authorization.lease_id(),
                authorization.lease_revision(),
                grant,
            ),
        )?;
        let grant_digest = super::grant_identity_digest(grant)?;
        // The authority dispatch fence, not the caller's clock, controls issue time.
        let witness = authorization.witness();
        let mut ledger = LeaseLedger::from_snapshot(
            self.sampled_clock(witness.verified_at_unix_ms)?,
            self.state.fleet_grants.clone(),
        )?;
        let lease = match ledger.issue_at_verified_time(witness.verified_at_unix_ms, grant.clone())
        {
            Ok(lease) => lease,
            Err(error) => {
                self.counters.issue.rejected = self.counters.issue.rejected.saturating_add(1);
                return Err(error.into());
            }
        };
        let mut candidate = self.state.clone();
        candidate.fleet_grants = ledger.snapshot();
        candidate.fleet_resource_totals = ledger.reserved_by_host().clone();
        let operation = FleetOperationReceiptV1 {
            operation_id: operation_id.to_string(),
            operation_kind: FleetOperationKindV1::Issue,
            operation_digest: digest,
            committed_generation: next_generation(candidate.generation)?,
            committed_at_ms: witness.verified_at_unix_ms,
            lease_receipt: Some(lease.clone()),
            authority_witness: Some(witness.clone()),
            issued_grant_digest: Some(grant_digest),
        };
        append_operation(&mut candidate, operation.clone())?;
        match self.commit(candidate, operation) {
            Ok(receipt) => {
                self.counters.issue.success = self.counters.issue.success.saturating_add(1);
                Ok(DurableFleetIssueReceiptV1 {
                    generation: receipt.generation,
                    state_sha256: receipt.state_sha256,
                    lease,
                    authority_witness: witness.clone(),
                })
            }
            Err(error) => {
                if matches!(error, DurableFleetError::IndeterminateCommit { .. }) {
                    self.counters.issue.indeterminate =
                        self.counters.issue.indeterminate.saturating_add(1);
                    self.counters.indeterminate_commits =
                        self.counters.indeterminate_commits.saturating_add(1);
                }
                Err(error)
            }
        }
    }

    pub(super) fn renew_or_revoke(
        &mut self,
        guard: &OwnerLock,
        operation_id: &str,
        allocation_id: &str,
        expected_lease_generation: u64,
        authority_epoch: u64,
        semantic_digest: &str,
        disposition: LeaseDisposition,
    ) -> Result<DurableFleetMutationReceiptV1, DurableFleetError> {
        let disposition_digest = match disposition {
            LeaseDisposition::Renew { expires_at_ms } => {
                format!("renew:{expires_at_ms}")
            }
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
        guard.check_root(&self.root)?;
        if let Some(receipt) = self.existing_operation(operation_id, &digest)? {
            return self.mutation_receipt(receipt);
        }
        let now_ms = self.clock.now_unix_ms()?;
        let mut ledger = LeaseLedger::from_snapshot(
            self.sampled_clock(now_ms)?,
            self.state.fleet_grants.clone(),
        )?;
        let lease = ledger.renew_or_revoke(
            allocation_id,
            expected_lease_generation,
            authority_epoch,
            semantic_digest,
            disposition,
        );
        let lease = match lease {
            Ok(value) => value,
            Err(error) => {
                let counters = if disposition_digest == "revoke" {
                    &mut self.counters.revoke
                } else {
                    &mut self.counters.renew
                };
                counters.rejected = counters.rejected.saturating_add(1);
                return Err(error.into());
            }
        };
        let kind = if lease.outcome == LeaseOutcome::Revoked {
            FleetOperationKindV1::Revoke
        } else {
            FleetOperationKindV1::Renew
        };
        let mut candidate = self.state.clone();
        candidate.fleet_grants = ledger.snapshot();
        candidate.fleet_resource_totals = ledger.reserved_by_host().clone();
        let operation = FleetOperationReceiptV1 {
            operation_id: operation_id.to_string(),
            operation_kind: kind,
            operation_digest: digest,
            committed_generation: next_generation(candidate.generation)?,
            committed_at_ms: now_ms,
            lease_receipt: Some(lease),
            authority_witness: None,
            issued_grant_digest: None,
        };
        append_operation(&mut candidate, operation.clone())?;
        let result = self.commit(candidate, operation);
        let counters = if kind == FleetOperationKindV1::Revoke {
            &mut self.counters.revoke
        } else {
            &mut self.counters.renew
        };
        match &result {
            Ok(_) => counters.success = counters.success.saturating_add(1),
            Err(DurableFleetError::IndeterminateCommit { .. }) => {
                counters.indeterminate = counters.indeterminate.saturating_add(1);
                self.counters.indeterminate_commits =
                    self.counters.indeterminate_commits.saturating_add(1);
            }
            Err(_) => counters.rejected = counters.rejected.saturating_add(1),
        }
        result
    }

    pub(super) fn reconcile_expired(
        &mut self,
        guard: &OwnerLock,
        operation_id: &str,
    ) -> Result<DurableFleetMutationReceiptV1, DurableFleetError> {
        let now_ms = self.clock.now_unix_ms()?;
        let digest = operation_digest(b"expiry-reconciliation", &(operation_id, now_ms))?;
        guard.check_root(&self.root)?;
        if let Some(receipt) = self.existing_operation(operation_id, &digest)? {
            return self.mutation_receipt(receipt);
        }
        let mut ledger = LeaseLedger::from_snapshot(
            self.sampled_clock(now_ms)?,
            self.state.fleet_grants.clone(),
        )?;
        ledger.collect_expired()?;
        let mut candidate = self.state.clone();
        candidate.fleet_grants = ledger.snapshot();
        candidate.fleet_resource_totals = ledger.reserved_by_host().clone();
        let operation = FleetOperationReceiptV1 {
            operation_id: operation_id.to_string(),
            operation_kind: FleetOperationKindV1::ExpiryReconciliation,
            operation_digest: digest,
            committed_generation: next_generation(candidate.generation)?,
            committed_at_ms: now_ms,
            lease_receipt: None,
            authority_witness: None,
            issued_grant_digest: None,
        };
        append_operation(&mut candidate, operation.clone())?;
        self.commit(candidate, operation)
    }

    pub(super) fn persist_revocation_snapshot(
        &mut self,
        guard: &OwnerLock,
        operation_id: &str,
        authenticated: &crate::revocation_snapshot::AuthenticatedFleetSnapshot<'_>,
    ) -> Result<DurableFleetMutationReceiptV1, DurableFleetError> {
        let snapshot = authenticated.snapshot();
        let digest = operation_digest(b"revocation-snapshot", &(operation_id, snapshot))?;
        guard.check_root(&self.root)?;
        if let Some(receipt) = self.existing_operation(operation_id, &digest)? {
            return self.mutation_receipt(receipt);
        }
        let now_ms = authenticated.verified_at_ms();
        let mut candidate = self.state.clone();
        candidate.fleet_revocation_frontier = Some(snapshot.clone());
        let operation = FleetOperationReceiptV1 {
            operation_id: operation_id.to_string(),
            operation_kind: FleetOperationKindV1::RevocationSnapshot,
            operation_digest: digest,
            committed_generation: next_generation(candidate.generation)?,
            committed_at_ms: now_ms,
            lease_receipt: None,
            authority_witness: None,
            issued_grant_digest: None,
        };
        append_operation(&mut candidate, operation.clone())?;
        self.commit(candidate, operation)
    }

    pub(super) fn verify_final_use(
        &mut self,
        guard: &OwnerLock,
        allocation_id: &str,
        expected_lease_generation: u64,
        expected_host_id: &str,
        expected_host_generation: u64,
        semantic_digest: &str,
    ) -> Result<GrantUseWitnessV1, DurableFleetError> {
        let now_ms = self.clock.now_unix_ms()?;
        self.verify_final_use_at(
            guard,
            now_ms,
            allocation_id,
            expected_lease_generation,
            expected_host_id,
            expected_host_generation,
            semantic_digest,
        )
    }

    pub(super) fn verify_final_use_at(
        &self,
        guard: &OwnerLock,
        now_ms: u64,
        allocation_id: &str,
        expected_lease_generation: u64,
        expected_host_id: &str,
        expected_host_generation: u64,
        semantic_digest: &str,
    ) -> Result<GrantUseWitnessV1, DurableFleetError> {
        guard.check_root(&self.root)?;
        let ledger = LeaseLedger::from_snapshot(
            self.sampled_clock(now_ms)?,
            self.state.fleet_grants.clone(),
        )?;
        ledger
            .verify_use(
                allocation_id,
                expected_lease_generation,
                expected_host_id,
                expected_host_generation,
                semantic_digest,
            )
            .map_err(Into::into)
    }

    pub fn note_registry_conflict(&mut self) {
        self.counters.registry_conflicts = self.counters.registry_conflicts.saturating_add(1);
    }

    fn sampled_clock(&self, now_ms: u64) -> Result<Arc<dyn FleetClock>, DurableFleetError> {
        if now_ms < self.state.time_floor_ms {
            return Err(DurableFleetError::ClockRegressed);
        }
        Ok(Arc::new(SampledClock(now_ms)))
    }

    pub fn note_indeterminate_commit(&mut self) {
        self.counters.indeterminate_commits = self.counters.indeterminate_commits.saturating_add(1);
    }

    fn reload(&mut self, guard: &OwnerLock) -> Result<(), DurableFleetError> {
        guard.check_root(&self.root)?;
        let state = load_latest_state(&self.directory)?.ok_or(DurableFleetError::MissingState)?;
        head::validate(&self.directory, &state)?;
        validate_state(&state, Arc::clone(&self.clock))?;
        self.state = state;
        Ok(())
    }

    fn existing_operation(
        &self,
        operation_id: &str,
        operation_digest: &str,
    ) -> Result<Option<FleetOperationReceiptV1>, DurableFleetError> {
        validate_operation_id(operation_id)?;
        match self
            .state
            .fleet_operation_receipts
            .iter()
            .find(|receipt| receipt.operation_id == operation_id)
        {
            Some(receipt) if receipt.operation_digest == operation_digest => {
                Ok(Some(receipt.clone()))
            }
            Some(_) => Err(DurableFleetError::OperationConflict(
                operation_id.to_string(),
            )),
            None => Ok(None),
        }
    }

    fn mutation_receipt(
        &self,
        operation: FleetOperationReceiptV1,
    ) -> Result<DurableFleetMutationReceiptV1, DurableFleetError> {
        Ok(DurableFleetMutationReceiptV1 {
            generation: operation.committed_generation,
            state_sha256: self.state.content_sha256.clone(),
            operation,
        })
    }

    fn commit(
        &mut self,
        mut candidate: DurableFleetStateV1,
        operation: FleetOperationReceiptV1,
    ) -> Result<DurableFleetMutationReceiptV1, DurableFleetError> {
        if operation.committed_at_ms < self.state.time_floor_ms {
            return Err(DurableFleetError::ClockRegressed);
        }
        candidate.generation = next_generation(self.state.generation)?;
        candidate.time_floor_ms = operation.committed_at_ms;
        candidate.previous_state_sha256 = self.state.content_sha256.clone();
        candidate.workspace_reservations_sha256 =
            workspace_reservation_file_digest(&self.supervisor_state_root)?;
        candidate.content_sha256.clear();
        candidate.content_sha256 = state_digest(&candidate)?;
        validate_state(&candidate, Arc::clone(&self.clock))?;
        match publish_state(&self.directory, &candidate) {
            Ok(()) => {}
            Err(error) => {
                if error.published {
                    return Err(DurableFleetError::IndeterminateCommit {
                        operation_id: operation.operation_id,
                        generation: candidate.generation,
                        detail: error.source.to_string(),
                    });
                }
                return Err(error.source.into());
            }
        }
        self.state = candidate;
        Ok(DurableFleetMutationReceiptV1 {
            generation: self.state.generation,
            state_sha256: self.state.content_sha256.clone(),
            operation,
        })
    }
}

fn workspace_reservation_file_digest(
    supervisor_state_root: &Path,
) -> Result<String, DurableFleetError> {
    let path = supervisor_state_root.join("workspace-reservations-v1.json");
    match std::fs::read(path) {
        Ok(bytes) => Ok(format!("{:x}", Sha256::digest(bytes))),
        Err(error) if error.kind() == ErrorKind::NotFound => Ok(format!(
            "{:x}",
            Sha256::digest(b"hepta.runtime.fleet.no-workspace-reservations.v1")
        )),
        Err(error) => Err(error.into()),
    }
}

fn staging_debris(supervisor_state_root: &Path) -> Result<u64, DurableFleetError> {
    let Some(fleet_root) = supervisor_state_root.parent() else {
        return Err(DurableFleetError::InvalidPath);
    };
    let agents_root = fleet_root.join("agents");
    match std::fs::read_dir(agents_root) {
        Ok(entries) => usize_to_u64(
            entries
                .filter_map(Result::ok)
                .filter(|entry| {
                    entry
                        .file_name()
                        .to_str()
                        .is_some_and(|name| name.starts_with(".staging-"))
                })
                .count(),
        ),
        Err(error) if error.kind() == ErrorKind::NotFound => Ok(0),
        Err(error) => Err(error.into()),
    }
}

struct PublishStateError {
    published: bool,
    source: std::io::Error,
}

impl PublishStateError {
    fn before_encode(error: serde_json::Error) -> Self {
        Self {
            published: false,
            source: std::io::Error::new(ErrorKind::InvalidData, error),
        }
    }

    fn into_durable(self, operation_id: &str) -> DurableFleetError {
        if self.published {
            DurableFleetError::IndeterminateCommit {
                operation_id: operation_id.to_string(),
                generation: 0,
                detail: self.source.to_string(),
            }
        } else {
            self.source.into()
        }
    }
}

fn fail_after_state_link() -> std::io::Result<()> {
    #[cfg(all(test, unix))]
    super::process_tests::pause_at_cut("state_link")?;
    #[cfg(test)]
    {
        let triggered = DURABLE_OWNER_FAILPOINT.with(|current| {
            if current.get() == FAILPOINT_AFTER_STATE_LINK {
                current.set(FAILPOINT_NONE);
                true
            } else {
                false
            }
        });
        if triggered {
            return Err(std::io::Error::other(
                "injected failure after durable state link",
            ));
        }
    }
    Ok(())
}
