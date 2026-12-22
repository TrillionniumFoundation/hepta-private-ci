//! Host-native registration of one fixed readout file-pair namespace.
//! No public constructor turns a decoded record into an active owner.
use std::sync::Arc;

use super::RidgeReadoutBindingV1;
use super::RidgeReadoutErrorV1;
use super::RidgeReadoutFilesV1;
use super::RidgeReadoutHistoryV1;
use super::RidgeReadoutSlotV1;
use super::journal::Journal;
use super::registration_records::RegistrationRecordV1;
use super::registration_types::RegisteredRidgeReadoutErrorV1 as Error;
use super::registration_types::RegisteredRidgeReadoutOwnerV1;
use super::registration_types::RegisteredRidgeReadoutVersionV1;
use super::registration_types::RidgeReadoutRegistrationIdentityV1;
use super::state::Event;
use crate::AgentdSharedReplayHostV1;
use crate::CurrentPublishedRidgeParent;
use crate::SharedRidgeCellErrorV1;
use crate::shared_ridge_descendant_target::parent_binding;
use crate::shared_ridge_parent::RidgeLedgerIdentityV2;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub(super) fn expected_binding(
    host: &AgentdSharedReplayHostV1,
    slot_id: StableId,
    parent: &CurrentPublishedRidgeParent,
) -> Result<RidgeReadoutBindingV1, Error> {
    let memory = host.ridge_memory_owner();
    if !Arc::ptr_eq(memory, &parent.memory_owner) {
        return Err(Error::Binding("native registration Memory composition"));
    }
    Ok(RidgeReadoutBindingV1 {
        slot_id,
        cell_id: parent.head.cell_id().clone(),
        artifact_id: parent.artifact_id().clone(),
        manifest_digest: parent.manifest.manifest_digest,
        payload_digest: parent.manifest.manifest.bytes_digest,
        head_digest: parent.head_digest(),
        exact_parent_digest: parent_binding(parent)?,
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
    })
}

pub(super) fn native_identity(
    journal: &Journal,
    ledger: &LedgerWriter,
    selector: &ArtifactSelectionVerifierV1,
    owner: &LearningArtifactOwnerService,
    now: u64,
) -> Result<RidgeReadoutRegistrationIdentityV1, Error> {
    let current = owner.current_registry_view(now)?;
    owner.revalidate_current_registry_view(&current, now)?;
    let file_pair_digest = journal.actual_file_pair_digest();
    let ledger_identity_digest = RidgeLedgerIdentityV2::current(ledger).digest();
    let selector_trust_digest = selector.trust_digest();
    let artifact_trust_digest = current.trust_digest();
    let artifact_storage_binding = current.receipt().binding;
    let namespace_digest = Digest32::of_parts(&[
        b"hepta.readout.native-fixed-pair-registration.v1",
        file_pair_digest.as_array(),
        journal.binding_digest.as_array(),
        ledger_identity_digest.as_array(),
        selector_trust_digest.as_array(),
        artifact_trust_digest.as_array(),
        artifact_storage_binding.as_array(),
    ]);
    Ok(RidgeReadoutRegistrationIdentityV1 {
        namespace_digest,
        file_pair_digest,
        original_binding: journal.binding.clone(),
        ledger_identity_digest,
        selector_trust_digest,
        artifact_trust_digest,
        artifact_storage_binding,
    })
}

pub(super) fn record_for(identity: &RidgeReadoutRegistrationIdentityV1) -> RegistrationRecordV1 {
    RegistrationRecordV1 {
        namespace_digest: identity.namespace_digest,
        ledger_identity_digest: identity.ledger_identity_digest,
        selector_trust_digest: identity.selector_trust_digest,
        artifact_trust_digest: identity.artifact_trust_digest,
        artifact_storage_binding: identity.artifact_storage_binding,
    }
}

pub(super) fn advance_after_reopen(journal: &mut Journal) -> Result<(), Error> {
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
    let epoch = journal
        .state
        .epoch
        .checked_add(1)
        .ok_or(RidgeReadoutErrorV1::Capacity)?;
    journal.append(Event::EpochAdvance, epoch)?;
    Ok(())
}

impl AgentdSharedReplayHostV1 {
    /// Native host entry point, not an agent-supplied namespace/permission flag.
    /// The independent selector verifier is trusted startup configuration.
    /// The returned identity is suitable for the host's original bootstrap;
    /// history alone cannot reconstruct this process's owner capability.
    pub async fn register_ridge_readout_owner_v1<'ledger>(
        &self,
        mut slot: RidgeReadoutSlotV1,
        ledger: &'ledger LedgerWriter,
        selector: ArtifactSelectionVerifierV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RegisteredRidgeReadoutOwnerV1<'ledger>, Error> {
        if slot.journal.state.registration.is_some() {
            return Err(Error::AlreadyRegistered);
        }
        if slot.journal.state.pending.is_some() {
            return Err(RidgeReadoutErrorV1::Pending.into());
        }
        let mut parent = slot.parent.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        let mut loaded = parent.loaded.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        if !Arc::ptr_eq(self.ridge_memory_owner(), slot.host.ridge_memory_owner())
            || expected_binding(self, slot.journal.binding.slot_id.clone(), &parent)?
                != slot.journal.binding
        {
            return Err(Error::Binding("native registration actual slot"));
        }
        self.check_ridge_parent_current(&parent, &mut loaded, ledger, owner, now)
            .await?;
        let identity = native_identity(&slot.journal, ledger, &selector, owner, now)?;
        slot.journal.reserve(2)?;
        let receipt = slot.journal.append(
            Event::Registered(record_for(&identity)),
            slot.journal.state.epoch,
        )?;
        if let Err(source) = self
            .check_ridge_parent_current(&parent, &mut loaded, ledger, owner, now)
            .await
        {
            return Err(Error::CommittedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(Error::Source(source)),
            });
        }
        let after =
            native_identity(&slot.journal, ledger, &selector, owner, now).map_err(|source| {
                Error::CommittedUnavailable {
                    receipt: Box::new(receipt.clone()),
                    source: Box::new(source),
                }
            })?;
        if after != identity {
            return Err(Error::CommittedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(Error::Binding("native registration owner changed")),
            });
        }
        parent.loaded = Some(loaded);
        slot.parent = Some(parent);
        Ok(RegisteredRidgeReadoutOwnerV1 {
            slot,
            ledger,
            selector,
            identity,
            g3: None,
            g4: None,
        })
    }

    /// Cold opening uses fresh process-local owners and the original host
    /// bootstrap identity. It never derives authority from Registered alone.
    /// An adopted g3 cannot be reopened as a g2 service.
    #[allow(
        clippy::too_many_arguments,
        reason = "fixed native files and original trusted bootstrap"
    )]
    pub async fn reopen_registered_ridge_readout_g2_v1<'ledger>(
        &self,
        expected: &RidgeReadoutRegistrationIdentityV1,
        mut parent: CurrentPublishedRidgeParent,
        files: RidgeReadoutFilesV1,
        ledger: &'ledger LedgerWriter,
        selector: ArtifactSelectionVerifierV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RegisteredRidgeReadoutOwnerV1<'ledger>, Error> {
        let mut loaded = parent.loaded.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        let binding = expected_binding(self, expected.original_binding.slot_id.clone(), &parent)?;
        if binding != expected.original_binding {
            return Err(Error::Binding("registered g2 bootstrap"));
        }
        self.check_ridge_parent_current(&parent, &mut loaded, ledger, owner, now)
            .await?;
        let mut journal = Journal::open(files, &binding.slot_id, Some(&binding))?;
        let identity = native_identity(&journal, ledger, &selector, owner, now)?;
        if &identity != expected
            || journal.state.registration.as_ref() != Some(&record_for(expected))
        {
            return Err(Error::Binding("registered native identity"));
        }
        if journal.state.adoption.is_some() {
            return Err(Error::RetiredG2);
        }
        advance_after_reopen(&mut journal)?;
        if let Err(source) = self
            .check_ridge_parent_current(&parent, &mut loaded, ledger, owner, now)
            .await
        {
            let receipt = journal
                .state
                .receipts
                .last()
                .cloned()
                .ok_or(RidgeReadoutErrorV1::Binding("registered reopen receipt"))?;
            return Err(Error::CommittedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(Error::Source(source)),
            });
        }
        let receipt = journal
            .state
            .receipts
            .last()
            .cloned()
            .ok_or(RidgeReadoutErrorV1::Binding("registered reopen receipt"))?;
        let after = native_identity(&journal, ledger, &selector, owner, now).map_err(|source| {
            Error::CommittedUnavailable {
                receipt: Box::new(receipt.clone()),
                source: Box::new(source),
            }
        })?;
        if after != identity {
            return Err(Error::CommittedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(Error::Binding("registered reopen owner changed")),
            });
        }
        parent.loaded = Some(loaded);
        let host = self
            .ridge_host_with_scope(parent.source.profile.parameter_scope()?)
            .map_err(SharedRidgeCellErrorV1::from)?;
        let slot = RidgeReadoutSlotV1 {
            host,
            parent: Some(parent),
            journal,
        };
        Ok(RegisteredRidgeReadoutOwnerV1 {
            slot,
            ledger,
            selector,
            identity,
            g3: None,
            g4: None,
        })
    }
}

impl RegisteredRidgeReadoutOwnerV1<'_> {
    /// Historical identity; copying it does not copy a native owner or grant.
    pub fn registration_identity(&self) -> &RidgeReadoutRegistrationIdentityV1 {
        &self.identity
    }
    pub fn history(&self) -> RidgeReadoutHistoryV1 {
        self.slot.history()
    }

    pub fn version(&self) -> Result<RegisteredRidgeReadoutVersionV1, Error> {
        self.slot.journal.reserve(0)?;
        if self.slot.journal.state.registration.as_ref() != Some(&record_for(&self.identity)) {
            return Err(Error::RegistrationRequired);
        }
        let head_digest = if self.slot.journal.state.adoption_g4.is_some() {
            let (_, model) = self.g4.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?;
            if self.g3.is_some() || self.slot.parent.is_some() {
                return Err(Error::Binding("registered g4 has another active consumer"));
            }
            model.original_parent()?;
            model.manifest()?;
            model.pin().head_digest
        } else if self.g4.is_some() {
            return Err(Error::Binding("registered g4 has no committed adoption"));
        } else if let Some((_, model)) = &self.g3 {
            if self.slot.parent.is_some() || model.parent.is_none() || model.loaded.is_none() {
                return Err(RidgeReadoutErrorV1::Closed.into());
            }
            model.pin.head_digest
        } else {
            let parent = self
                .slot
                .parent
                .as_ref()
                .ok_or(RidgeReadoutErrorV1::Closed)?;
            if parent.loaded.is_none() {
                return Err(RidgeReadoutErrorV1::Closed.into());
            }
            parent.head_digest()
        };
        if head_digest
            != self
                .slot
                .journal
                .state
                .active_head_digest(&self.slot.journal.binding)
        {
            return Err(Error::Binding("registered actual active head"));
        }
        Ok(RegisteredRidgeReadoutVersionV1 {
            namespace_digest: self.identity.namespace_digest,
            active_binding_digest: self
                .slot
                .journal
                .state
                .active_digest(&self.slot.journal.binding)?,
            head_digest,
            epoch: self.slot.journal.state.epoch,
        })
    }

    pub(super) fn require_version(
        &self,
        expected: &RegisteredRidgeReadoutVersionV1,
    ) -> Result<(), Error> {
        if &self.version()? != expected {
            return Err(RidgeReadoutErrorV1::Conflict.into());
        }
        Ok(())
    }

    pub(super) fn close_consumers(&mut self) {
        self.slot.parent = None;
        self.g3 = None;
        self.g4 = None;
    }

    pub(super) fn require_native_scope(
        &mut self,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<(), Error> {
        match native_identity(&self.slot.journal, self.ledger, &self.selector, owner, now) {
            Ok(identity) if identity == self.identity => Ok(()),
            result => {
                self.close_consumers();
                Err(result
                    .err()
                    .unwrap_or(Error::Binding("registered current native owner")))
            }
        }
    }
}
