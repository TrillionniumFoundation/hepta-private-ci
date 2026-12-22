//! Original nine-file candidate evidence plus original native journal/witness.
//! Recovery never creates an intermediate live g3 owner or signs a new Selection.
use std::sync::Arc;
use super::RidgeReadoutErrorV1;
use super::RidgeReadoutFilesV1;
use super::RidgeReadoutSlotV1;
use super::g4_adoption::require_selected_g4;
use super::journal::Journal;
use super::registration::advance_after_reopen;
use super::registration::expected_binding;
use super::registration::native_identity;
use super::registration::record_for;
use super::registration_types::RegisteredRidgeReadoutErrorV1 as Error;
use super::registration_types::RegisteredRidgeReadoutOwnerV1;
use super::registration_types::RidgeReadoutRegistrationIdentityV1;
use crate::AgentdSharedReplayHostV1;
use crate::RestoredSharedRidgeReadoutV4;
use crate::SharedRidgeCellErrorV1;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::LedgerWriter;

impl AgentdSharedReplayHostV1 {
    /// Restore only a witnessed g4 adoption from original native files and
    /// independently retained host configuration. The passed C74 cold result
    /// carries current source evidence, not a live g3/g4 runtime capability.
    #[allow(clippy::too_many_arguments, reason = "original native owners, files and cold candidate")]
    pub async fn reopen_registered_ridge_readout_g4_v1<'ledger>(
        &self, expected: &RidgeReadoutRegistrationIdentityV1,
        restored: RestoredSharedRidgeReadoutV4, files: RidgeReadoutFilesV1,
        ledger: &'ledger LedgerWriter, selector: ArtifactSelectionVerifierV1,
        owner: &LearningArtifactOwnerService, now: u64,
    ) -> Result<RegisteredRidgeReadoutOwnerV1<'ledger>, Error> {
        let RestoredSharedRidgeReadoutV4 { host: descendant, candidate: mut model } = restored;
        if !Arc::ptr_eq(self.ridge_memory_owner(), descendant.original.ridge_memory_owner()) {
            return Err(Error::Binding("registered g4 recovery actual Memory owner"));
        }
        let head = descendant.revalidate_loaded_readout_candidate_v4(&mut model, ledger, owner, now).await?;
        let parent = model.original_parent()?;
        let binding = expected_binding(self, expected.original_binding.slot_id.clone(), parent)?;
        if binding != expected.original_binding {
            return Err(Error::Binding("registered g4 original bootstrap"));
        }
        let host = self.ridge_host_with_scope(parent.source.profile.parameter_scope()?)
            .map_err(SharedRidgeCellErrorV1::from)?;
        let mut journal = Journal::open(files, &binding.slot_id, Some(&binding))?;
        let identity = native_identity(&journal, ledger, &selector, owner, now)?;
        if &identity != expected || journal.state.registration.as_ref() != Some(&record_for(expected)) {
            return Err(Error::Binding("registered g4 recovery fixed file/owner identity"));
        }
        let (predecessor, _) = journal.state.adoption.clone().ok_or(Error::RegistrationRequired)?;
        let (record, _) = journal.state.adoption_g4.clone()
            .ok_or(Error::Binding("registered recovery committed g4 absent"))?;
        require_selected_g4(&model, &head, &record.selection, &binding, &predecessor)?;
        let provenance = &model.pin().provenance;
        if record.namespace_digest != identity.namespace_digest
            || journal.state.active_head_digest(&binding) != head.head_digest()
            || record.expected_active_digest != predecessor.active_digest()
            || record.captured_epoch != provenance.captured_epoch
            || record.captured_anchor.sequence != provenance.captured_sequence
            || record.captured_anchor.checkpoint_digest != provenance.captured_checkpoint_digest
        { return Err(Error::Binding("registered recovery committed g4/capture")); }
        // Only real pending calls are aborted. A complete lost-ACK AdoptG4 was
        // already confirmed by Journal::open, not adopted a second time here.
        advance_after_reopen(&mut journal)?;
        let receipt = journal.state.receipts.last().cloned()
            .ok_or(RidgeReadoutErrorV1::Binding("registered g4 recovery receipt"))?;
        let after = descendant.revalidate_loaded_readout_candidate_v4(&mut model, ledger, owner, now).await
            .map_err(|source| Error::CommittedUnavailable {
                receipt: Box::new(receipt.clone()), source: Box::new(source.into()),
            })?;
        if after != head {
            return Err(Error::CommittedUnavailable { receipt: Box::new(receipt),
                source: Box::new(Error::Binding("registered recovery changed g4")) });
        }
        require_selected_g4(&model, &after, &record.selection, &binding, &predecessor)
            .map_err(|source| Error::CommittedUnavailable { receipt: Box::new(receipt.clone()), source: Box::new(source) })?;
        let after_identity = native_identity(&journal, ledger, &selector, owner, now)
            .map_err(|source| Error::CommittedUnavailable { receipt: Box::new(receipt.clone()), source: Box::new(source) })?;
        if after_identity != identity {
            return Err(Error::CommittedUnavailable { receipt: Box::new(receipt),
                source: Box::new(Error::Binding("registered g4 recovery owner changed")) });
        }
        Ok(RegisteredRidgeReadoutOwnerV1 {
            slot: RidgeReadoutSlotV1 { host, parent: None, journal },
            ledger, selector, identity, g3: None, g4: Some((descendant, model)),
        })
    }
}
