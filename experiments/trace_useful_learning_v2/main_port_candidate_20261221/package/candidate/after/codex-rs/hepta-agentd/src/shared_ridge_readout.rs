//! One durable g2 readout service. This is not canonical CNS/whole-Cell adoption.
//! Ledger/artifact checks use caller-supplied current now; Memory reads its own
//! host wall clock. These are sequential observations, not a cross-store atomic
//! time. Saved times and historical acknowledgements never renew permission.
use crate::AgentdSharedReplayHostV1;
use crate::CurrentPublishedRidgeParent;
use crate::SharedRidgeCellErrorV1;
use crate::shared_ridge_descendant_target::parent_binding;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::sync::Arc;
use tracing::Instrument;

#[path = "shared_ridge_readout_cold.rs"]
mod cold;
#[path = "shared_ridge_readout_detached.rs"]
mod detached;
#[path = "shared_ridge_readout_g4_detached.rs"]
mod g4_detached;
pub use g4_detached::ComputedRidgeReadoutG4FitV1;
pub use g4_detached::DetachedRidgeReadoutG4FitV1;
pub use g4_detached::RidgeReadoutG4FittedCandidateV1;
pub use g4_detached::RidgeReadoutG4TrialBindingV1;
#[path = "shared_ridge_readout_files.rs"]
mod files;
#[path = "shared_ridge_readout_fit.rs"]
mod fit;
#[path = "shared_ridge_readout_g4_target.rs"]
mod g4_target;
pub use g4_target::FixedAnchorRidgeTargetV3;
#[path = "shared_ridge_readout_journal.rs"]
mod journal;
#[path = "shared_ridge_readout_publication.rs"]
mod publication;
#[path = "shared_ridge_readout_state.rs"]
mod state;
#[path = "shared_ridge_readout_g4_adoption_records.rs"]
mod g4_adoption_records;
#[path = "shared_ridge_readout_g4_adoption.rs"]
mod g4_adoption;
#[path = "shared_ridge_readout_g4_execution.rs"]
mod g4_execution;
#[path = "shared_ridge_readout_g4_recovery.rs"]
mod g4_recovery;
#[path = "shared_ridge_readout_types.rs"]
mod types;
pub use cold::LoadedSharedRidgeReadoutCandidateV3;
pub use detached::ComputedRidgeReadoutFitV1;
pub use detached::DetachedRidgeReadoutFitV1;
pub use fit::RidgeReadoutFitBindingV1;
pub use fit::RidgeReadoutFitBudgetV1;
pub use fit::RidgeReadoutFitCostV1;
pub use fit::RidgeReadoutFitErrorV1;
pub use fit::RidgeReadoutFittedCandidateV1;
use journal::Journal;
pub use publication::RidgeReadoutPublicationErrorV3;
pub use publication::SharedRidgeReadoutBuildOutcomeV3;
pub use publication::SharedRidgeReadoutCandidateV3;
use state::Event;
use state::Query;
pub use types::*;
type Error = RidgeReadoutErrorV1;

/// The owner holds the actual owner-loaded g2 model and executes its native
/// head, not a manifest-only token. Private fitting and publication modules
/// preserve current source checks; publication alone never installs g3.
/// A registered native owner is required to adopt and continue serving g3.
pub struct RidgeReadoutSlotV1 {
    host: AgentdSharedReplayHostV1,
    parent: Option<CurrentPublishedRidgeParent>,
    journal: Journal,
}
impl AgentdSharedReplayHostV1 {
    /// Bootstrap or cold-open a same-Cell g2 readout slot from an actual current
    /// owner-loaded payload. Reopening aborts residual pending work durably and
    /// advances the epoch. A completed lost-ACK record keeps its original result.
    #[allow(
        clippy::too_many_arguments,
        reason = "independent real owners and native files"
    )]
    pub async fn open_ridge_readout_slot_v1(
        &self,
        slot_id: StableId,
        mut parent: CurrentPublishedRidgeParent,
        files: RidgeReadoutFilesV1,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RidgeReadoutSlotV1, Error> {
        let mut loaded = parent.loaded.take().ok_or(Error::Closed)?;
        if !Arc::ptr_eq(self.ridge_memory_owner(), &parent.memory_owner) {
            return Err(Error::Binding("actual Memory composition"));
        }
        self.check_ridge_parent_current(&parent, &mut loaded, ledger, owner, now)
            .await?;
        let memory = self.ridge_memory_owner();
        let binding = RidgeReadoutBindingV1 {
            slot_id: slot_id.clone(),
            cell_id: parent.head.cell_id().clone(),
            artifact_id: parent.artifact_id().clone(),
            manifest_digest: parent.manifest.manifest_digest,
            payload_digest: parent.manifest.manifest.bytes_digest,
            head_digest: parent.head_digest(),
            exact_parent_digest: parent_binding(&parent)?,
            memory_owner_domain: Digest32::of_parts(&[
                b"hepta.ridge-readout.native-memory-namespace.v1",
                memory.owner_agent_id().as_str().as_bytes(),
                memory.path().as_os_str().as_encoded_bytes(),
            ]),
            original_objective_digest: parent
                .source
                .profile
                .contract()?
                .digest()
                .map_err(SharedRidgeCellErrorV1::from)?,
            running_g2_source_frontier: parent.source.row_sources.digest(),
            feature_width: parent.head.input_width(),
            action_width: parent.head.action_width(),
        };
        let mut journal = Journal::open(files, &slot_id, Some(&binding))?;
        if journal.state.registration.is_some() {
            return Err(Error::RegisteredOwnerRequired);
        }
        if journal.state.epoch == 0 {
            journal.reserve(2)?;
            journal.append(Event::Bootstrap, 1)?;
        } else {
            journal.reserve(if journal.state.pending.is_some() {
                2
            } else {
                1
            })?;
            if let Some(pending) = journal.state.pending.clone() {
                journal.append(
                    Event::Aborted(pending.query.operation_id),
                    journal.state.epoch,
                )?;
            }
            let next = journal.state.epoch.checked_add(1).ok_or(Error::Capacity)?;
            journal.append(Event::EpochAdvance, next)?;
        }
        if let Err(source) = self
            .check_ridge_parent_current(&parent, &mut loaded, ledger, owner, now)
            .await
        {
            return Err(Error::CommittedUnavailable {
                receipt: Box::new(
                    journal
                        .state
                        .receipts
                        .last()
                        .cloned()
                        .ok_or(Error::Binding("open receipt"))?,
                ),
                source: Box::new(source),
            });
        }
        parent.loaded = Some(loaded);
        let host = self
            .ridge_host_with_scope(parent.source.profile.parameter_scope()?)
            .map_err(SharedRidgeCellErrorV1::from)?;
        Ok(RidgeReadoutSlotV1 {
            host,
            parent: Some(parent),
            journal,
        })
    }
}
impl RidgeReadoutHistoryV1 {
    /// Historical recovery can acknowledge one complete lost-ACK frame or retire
    /// an incomplete unacknowledged tail. It never loads/uses a model, changes an
    /// epoch, or turns stored receipts into current grants.
    pub fn recover(files: RidgeReadoutFilesV1, slot_id: &StableId) -> Result<Self, Error> {
        Ok(Journal::open(files, slot_id, None)?.history())
    }
}
impl RidgeReadoutSlotV1 {
    pub fn history(&self) -> RidgeReadoutHistoryV1 {
        self.journal.history()
    }
    /// Observation only. Every use below still reads all actual current owners.
    pub fn version(&self) -> Result<RidgeReadoutVersionV1, Error> {
        if self.parent.is_none() {
            return Err(Error::Closed);
        }
        self.journal.reserve(0)?;
        Ok(RidgeReadoutVersionV1 {
            binding: self.journal.binding_digest,
            epoch: self.journal.state.epoch,
            anchor: self
                .journal
                .anchor
                .ok_or(Error::Binding("uncommitted slot"))?,
        })
    }
    fn require_version(&self, expected: &RidgeReadoutVersionV1) -> Result<(), Error> {
        if &self.version()? != expected {
            return Err(Error::Conflict);
        }
        Ok(())
    }
    /// Commit pending before native arithmetic. Three records are reserved:
    /// begin, completion-or-abort, and a subsequent recovery epoch.
    #[allow(
        clippy::too_many_arguments,
        reason = "CAS, request and actual current owners"
    )]
    pub async fn begin(
        &mut self,
        expected: &RidgeReadoutVersionV1,
        operation_id: StableId,
        request_id: StableId,
        features: &[i64],
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<PendingRidgeReadoutV1, Error> {
        if self.journal.state.pending.is_some() {
            return Err(Error::Pending);
        }
        self.require_version(expected)?;
        let mut parent = self.parent.take().ok_or(Error::Closed)?;
        let mut loaded = parent.loaded.take().ok_or(Error::Closed)?;
        self.host
            .check_ridge_parent_current(&parent, &mut loaded, ledger, owner, now)
            .await?;
        parent
            .source
            .profile
            .features_for_head(&parent.head, request_id.clone(), features)?;
        let query = Query {
            operation_id: operation_id.clone(),
            request_id,
            features: features.to_vec(),
        };
        let request_digest = query.digest()?;
        self.journal.reserve(3)?;
        self.journal
            .append(Event::Begin(query), self.journal.state.epoch)?;
        parent.loaded = Some(loaded);
        self.parent = Some(parent);
        Ok(PendingRidgeReadoutV1 {
            version: self.version()?,
            operation_id,
            request_digest,
        })
    }
    /// Complete one durable pending call using the actual held owner's head.
    /// Any error or cancelled future leaves this consumer closed and preserves
    /// the durable pending record; recovery cannot silently retry that ticket.
    pub async fn complete(
        &mut self,
        ticket: &PendingRidgeReadoutV1,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RidgeReadoutResultV1, Error> {
        let mut parent = self.parent.take().ok_or(Error::Closed)?;
        let mut loaded = parent.loaded.take().ok_or(Error::Closed)?;
        let pending = self
            .journal
            .state
            .pending
            .clone()
            .ok_or(Error::Binding("no pending operation"))?;
        if ticket.version.binding != self.journal.binding_digest
            || ticket.version.epoch != self.journal.state.epoch
            || ticket.version.anchor != pending.anchor
            || ticket.operation_id != pending.query.operation_id
            || ticket.request_digest != pending.query.digest()?
        {
            return Err(Error::Conflict);
        }
        self.host
            .check_ridge_parent_current(&parent, &mut loaded, ledger, owner, now)
            .await?;
        let output = loaded
            .with_head(owner, now, |head| {
                let features = parent.source.profile.features_for_head(
                    head,
                    pending.query.request_id.clone(),
                    &pending.query.features,
                )?;
                Ok::<_, SharedRidgeCellErrorV1>(head.evaluate(&features)?)
            })
            .map_err(SharedRidgeCellErrorV1::from)??;
        self.host
            .check_ridge_parent_current(&parent, &mut loaded, ledger, owner, now)
            .instrument(tracing::debug_span!(
                "hepta.ridge.readout.post_forward_sources"
            ))
            .await?;
        let receipt = self.journal.append(
            Event::Complete(pending.query.operation_id, output.clone().into()),
            self.journal.state.epoch,
        )?;
        parent.loaded = Some(loaded);
        self.parent = Some(parent);
        Ok(RidgeReadoutResultV1 { output, receipt })
    }
    /// Exact prior committed output, after new owner reads. No native forward
    /// is repeated and a changed request cannot borrow another operation ID.
    pub async fn readback(
        &mut self,
        operation_id: &StableId,
        request_id: &StableId,
        features: &[i64],
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RidgeReadoutResultV1, Error> {
        let mut parent = self.parent.take().ok_or(Error::Closed)?;
        let mut loaded = parent.loaded.take().ok_or(Error::Closed)?;
        let operation = self
            .journal
            .state
            .operations
            .get(operation_id)
            .ok_or(Error::Binding("unknown operation"))?;
        if &operation.query.request_id != request_id || operation.query.features != features {
            return Err(Error::Conflict);
        }
        if operation.aborted {
            return Err(Error::Binding("operation was durably aborted"));
        }
        let (output, receipt) = operation
            .completion
            .clone()
            .ok_or(Error::Binding("operation has no completed result"))?;
        // Preserve exact commit identity when current owner reads deny output.
        // Metadata and recorded output cannot renew a source grant.
        for _ in 0..2 {
            if let Err(source) = self
                .host
                .check_ridge_parent_current(&parent, &mut loaded, ledger, owner, now)
                .await
            {
                return Err(Error::CommittedUnavailable {
                    receipt: Box::new(receipt),
                    source: Box::new(source),
                });
            }
        }
        parent.loaded = Some(loaded);
        self.parent = Some(parent);
        Ok(RidgeReadoutResultV1 {
            output: output.native(),
            receipt,
        })
    }
    /// Same-model writer fence, not parameter adoption. Pending calls must first
    /// finish or the owner must close and perform explicit aborted recovery.
    pub async fn advance_epoch(
        &mut self,
        expected: &RidgeReadoutVersionV1,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RidgeReadoutVersionV1, Error> {
        if self.journal.state.pending.is_some() {
            return Err(Error::Pending);
        }
        self.require_version(expected)?;
        let mut parent = self.parent.take().ok_or(Error::Closed)?;
        let mut loaded = parent.loaded.take().ok_or(Error::Closed)?;
        self.host
            .check_ridge_parent_current(&parent, &mut loaded, ledger, owner, now)
            .await?;
        let next = self
            .journal
            .state
            .epoch
            .checked_add(1)
            .ok_or(Error::Capacity)?;
        self.journal.append(Event::EpochAdvance, next)?;
        parent.loaded = Some(loaded);
        self.parent = Some(parent);
        self.version()
    }
}

#[path = "shared_ridge_readout_adoption.rs"]
mod adoption;
#[path = "shared_ridge_readout_registered_execution.rs"]
mod registered_execution;
#[path = "shared_ridge_readout_registered_recovery.rs"]
mod registered_recovery;
#[path = "shared_ridge_readout_registered_training.rs"]
mod registered_training;
#[path = "shared_ridge_readout_registration.rs"]
mod registration;
#[path = "shared_ridge_readout_registration_records.rs"]
mod registration_records;
#[path = "shared_ridge_readout_registration_types.rs"]
mod registration_types;
pub use registration_types::RegisteredRidgeReadoutErrorV1;
pub use registration_types::RegisteredRidgeReadoutOwnerV1;
pub use registration_types::RegisteredRidgeReadoutVersionV1;
pub use registration_types::RidgeReadoutRegistrationIdentityV1;

#[path = "shared_ridge_readout_g4_sources.rs"]
mod g4_sources;

pub(crate) use g4_target::describe_g4_target;
pub use g4_detached::RidgeReadoutPublicationErrorV4;
pub use g4_detached::SharedRidgeReadoutCandidateV4;
pub use g4_detached::SharedRidgeReadoutBuildOutcomeV4;
