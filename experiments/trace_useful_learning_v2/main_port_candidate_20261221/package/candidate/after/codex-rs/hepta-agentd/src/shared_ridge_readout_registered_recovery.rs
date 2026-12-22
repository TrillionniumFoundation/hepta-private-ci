//! Registered recovery uses actual native files and independently retained host
//! configuration. Historical selection/ACK bytes do not create a new capability.
use std::sync::Arc;

use super::RidgeReadoutErrorV1;
use super::RidgeReadoutFilesV1;
use super::RidgeReadoutSlotV1;
use super::adoption::require_selected_model;
use super::journal::Journal;
use super::registration::advance_after_reopen;
use super::registration::expected_binding;
use super::registration::native_identity;
use super::registration::record_for;
use super::registration_types::RegisteredRidgeReadoutErrorV1 as Error;
use super::registration_types::RegisteredRidgeReadoutOwnerV1;
use super::registration_types::RidgeReadoutRegistrationIdentityV1;
use crate::AgentdSharedReplayHostV1;
use crate::RestoredSharedRidgeReadoutV3;
use crate::SharedRidgeCellErrorV1;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::LedgerWriter;

impl AgentdSharedReplayHostV1 {
    /// Reopen a committed g3 from the original fixed file pair and real C4 cold
    /// loader result. A fresh process uses fresh native Memory/Ledger objects;
    /// the expected identity comes from its trusted host bootstrap, not a log.
    /// Original publication signatures and the witnessed adoption are retained.
    /// No fit, publication, selection signing or native forward occurs here.
    #[allow(
        clippy::too_many_arguments,
        reason = "real cold candidate and fixed native owner files"
    )]
    pub async fn reopen_registered_ridge_readout_g3_v1<'ledger>(
        &self,
        expected: &RidgeReadoutRegistrationIdentityV1,
        restored: RestoredSharedRidgeReadoutV3,
        files: RidgeReadoutFilesV1,
        ledger: &'ledger LedgerWriter,
        selector: ArtifactSelectionVerifierV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RegisteredRidgeReadoutOwnerV1<'ledger>, Error> {
        let (descendant, mut model) = restored.into_parts();
        if !Arc::ptr_eq(
            self.ridge_memory_owner(),
            descendant.original.ridge_memory_owner(),
        ) {
            return Err(Error::Binding("registered recovery actual Memory owner"));
        }
        let head = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, ledger, owner, now)
            .await?;
        let parent = model.parent.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?;
        let binding = expected_binding(self, expected.original_binding.slot_id.clone(), parent)?;
        if binding != expected.original_binding {
            return Err(Error::Binding("registered g3 original bootstrap"));
        }
        let host = self
            .ridge_host_with_scope(parent.source.profile.parameter_scope()?)
            .map_err(SharedRidgeCellErrorV1::from)?;
        let mut journal = Journal::open(files, &binding.slot_id, Some(&binding))?;
        let identity = native_identity(&journal, ledger, &selector, owner, now)?;
        if &identity != expected
            || journal.state.registration.as_ref() != Some(&record_for(expected))
        {
            return Err(Error::Binding(
                "registered recovery fixed file/owner identity",
            ));
        }
        if journal.state.adoption_g4.is_some() {
            return Err(Error::RetiredG3);
        }
        let (record, _) = journal
            .state
            .adoption
            .clone()
            .ok_or(Error::RegistrationRequired)?;
        require_selected_model(&model, &head, &record.selection, &binding)?;
        if record.namespace_digest != identity.namespace_digest
            || journal.state.active_head_digest(&binding) != head.head_digest()
            || record.captured_epoch != model.pin.provenance.captured_epoch
            || record.captured_anchor.sequence != model.pin.provenance.captured_sequence
            || record.captured_anchor.checkpoint_digest
                != model.pin.provenance.captured_checkpoint_digest
        {
            return Err(Error::Binding("registered recovery committed g3/capture"));
        }
        // Replay checked capture against the pre-adoption epoch. It is history,
        // not a request to fit/adopt again in the later recovery epoch.
        // A previously verified selection need not be reissued for an unrelated
        // CURRENT advance. Fresh owner/source checks still govern every use.
        advance_after_reopen(&mut journal)?;
        let receipt =
            journal
                .state
                .receipts
                .last()
                .cloned()
                .ok_or(RidgeReadoutErrorV1::Binding(
                    "registered g3 recovery receipt",
                ))?;
        let after = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, ledger, owner, now)
            .await
            .map_err(|source| Error::CommittedUnavailable {
                receipt: Box::new(receipt.clone()),
                source: Box::new(Error::Candidate(source)),
            })?;
        if after != head {
            return Err(Error::CommittedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(Error::Binding("registered recovery changed g3")),
            });
        }
        require_selected_model(&model, &after, &record.selection, &binding).map_err(|source| {
            Error::CommittedUnavailable {
                receipt: Box::new(receipt.clone()),
                source: Box::new(source),
            }
        })?;
        let after_identity =
            native_identity(&journal, ledger, &selector, owner, now).map_err(|source| {
                Error::CommittedUnavailable {
                    receipt: Box::new(receipt.clone()),
                    source: Box::new(source),
                }
            })?;
        if after_identity != identity {
            return Err(Error::CommittedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(Error::Binding("registered recovery owner changed")),
            });
        }
        let slot = RidgeReadoutSlotV1 {
            host,
            parent: None,
            journal,
        };
        Ok(RegisteredRidgeReadoutOwnerV1 {
            slot,
            ledger,
            selector,
            identity,
            g3: Some((descendant, model)),
            g4: None,
        })
    }
}
