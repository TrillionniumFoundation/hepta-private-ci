//! Real selection and actual held-model adoption under a separate head CAS.
//! Selection remains DENY_ALL; only the native registered runtime commits.
use std::sync::Arc;

use super::RidgeReadoutBindingV1;
use super::RidgeReadoutErrorV1;
use super::RidgeReadoutReceiptV1;
use super::cold::LoadedSharedRidgeReadoutCandidateV3;
use super::publication::RidgeReadoutPublicationErrorV3;
use super::registration::expected_binding;
use super::registration::record_for;
use super::registration_records::G3AdoptionRecordV1;
use super::registration_types::RegisteredRidgeReadoutErrorV1 as Error;
use super::registration_types::RegisteredRidgeReadoutOwnerV1;
use super::registration_types::RegisteredRidgeReadoutVersionV1;
use super::state::Event;
use crate::RestoredSharedRidgeReadoutV3;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_types::StableId;

pub(super) fn require_selected_model(
    model: &LoadedSharedRidgeReadoutCandidateV3,
    head: &CellHeadV1,
    selection: &SignedArtifactSelectionV1,
    original: &RidgeReadoutBindingV1,
) -> Result<(), Error> {
    let loaded = model.loaded.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?;
    let validated = loaded.manifest();
    let manifest = &validated.manifest;
    let compatibility = model
        .pin
        .compatibility_digest()
        .map_err(RidgeReadoutPublicationErrorV3::from)?;
    if model.pin.head_digest != head.head_digest()
        || head.generation().get() != 3
        || head.cell_id() != &original.cell_id
        || head.input_width() != original.feature_width
        || head.action_width() != original.action_width
        || model.pin.predecessor_head.head_digest() != original.head_digest
        || model.pin.predecessor_manifest.manifest.artifact_id != original.artifact_id
        || model.pin.predecessor_manifest.manifest_digest != original.manifest_digest
        || selection.artifact_id != manifest.artifact_id
        || selection.artifact_kind != manifest.kind
        || selection.artifact_generation != manifest.generation
        || selection.predecessor_id.as_ref() != Some(&original.artifact_id)
        || selection.content_digest != manifest.bytes_digest
        || selection.content_digest != head.head_digest()
        || selection.objective_digest != manifest.objective_class_digest
        || selection.support_digest != validated.manifest_digest
        || selection.compatibility_digest != manifest.compatibility_digest
        || selection.compatibility_digest != compatibility
        || selection.encoded_size_bytes != manifest.encoded_size_bytes
    {
        return Err(Error::Binding("registered selection actual loaded g3"));
    }
    Ok(())
}

impl RegisteredRidgeReadoutOwnerV1<'_> {
    /// Historical completion lookup, not current permission or another adoption.
    pub fn adoption_receipt(&self, operation_id: &StableId) -> Option<RidgeReadoutReceiptV1> {
        self.slot
            .journal
            .state
            .adoption
            .as_ref()
            .filter(|(record, _)| &record.operation_id == operation_id)
            .map(|(_, receipt)| receipt.clone())
    }

    /// The g3 bytes have already been loaded through actual owners. This call
    /// never fits, signs, publishes or changes the immutable g2 journal header.
    /// Capture must be a real no-pending prefix in the same current epoch;
    /// inference may advance the tail between capture and this separate CAS.
    #[allow(
        clippy::too_many_arguments,
        reason = "native owner, independent selection and real loaded g3"
    )]
    pub async fn adopt_g3_v1(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        operation_id: StableId,
        restored: RestoredSharedRidgeReadoutV3,
        selection: SignedArtifactSelectionV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RidgeReadoutReceiptV1, Error> {
        self.require_version(expected)?;
        if self.slot.journal.state.pending.is_some() {
            return Err(RidgeReadoutErrorV1::Pending.into());
        }
        if self.g3.is_some() || self.slot.journal.state.adoption.is_some() {
            return Err(Error::RetiredG2);
        }
        // Cancellation or error after this point closes the old consumer.
        let mut old_parent = self.slot.parent.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        let mut old_loaded = old_parent
            .loaded
            .take()
            .ok_or(RidgeReadoutErrorV1::Closed)?;
        let (descendant, mut model) = restored.into_parts();
        if !Arc::ptr_eq(
            self.slot.host.ridge_memory_owner(),
            descendant.original.ridge_memory_owner(),
        ) {
            return Err(Error::Binding("registered adoption native Memory owner"));
        }
        self.require_native_scope(owner, now)?;
        self.slot
            .host
            .check_ridge_parent_current(&old_parent, &mut old_loaded, self.ledger, owner, now)
            .await?;
        let head = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, self.ledger, owner, now)
            .await?;
        let parent = model.parent.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?;
        if expected_binding(
            &self.slot.host,
            self.slot.journal.binding.slot_id.clone(),
            parent,
        )? != self.slot.journal.binding
        {
            return Err(Error::Binding("registered adoption actual predecessor"));
        }
        require_selected_model(&model, &head, &selection, &self.slot.journal.binding)?;
        let provenance = &model.pin.provenance;
        let capture = JournalAnchor {
            sequence: provenance.captured_sequence,
            checkpoint_digest: provenance.captured_checkpoint_digest,
        };
        self.slot
            .journal
            .state
            .require_capture(provenance.captured_epoch, capture)?;

        let current = owner.current_registry_view(now)?;
        let verified = self.selector.verify(&selection, &current, now)?;
        let record = G3AdoptionRecordV1 {
            operation_id,
            namespace_digest: self.identity.namespace_digest,
            expected_active_digest: expected.active_binding_digest,
            captured_epoch: provenance.captured_epoch,
            captured_anchor: capture,
            selection,
        };
        if verified.artifact_id() != &record.selection.artifact_id
            || verified.selection_digest() != record.selection_digest()
        {
            return Err(Error::Binding("registered verified selection identity"));
        }
        self.slot
            .host
            .check_ridge_parent_current(&old_parent, &mut old_loaded, self.ledger, owner, now)
            .await?;
        let after = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, self.ledger, owner, now)
            .await?;
        if after != head {
            return Err(Error::Binding("registered candidate changed"));
        }
        require_selected_model(
            &model,
            &after,
            &record.selection,
            &self.slot.journal.binding,
        )?;
        self.require_native_scope(owner, now)?;
        owner.revalidate_current_registry_view(&current, now)?;
        if self.slot.journal.state.pending.is_some()
            || self.slot.journal.state.registration.as_ref() != Some(&record_for(&self.identity))
            || self.slot.journal.state.epoch != expected.epoch
            || self
                .slot
                .journal
                .state
                .active_digest(&self.slot.journal.binding)?
                != expected.active_binding_digest
        {
            return Err(RidgeReadoutErrorV1::Conflict.into());
        }
        self.slot
            .journal
            .state
            .require_capture(record.captured_epoch, record.captured_anchor)?;
        // Reserve adoption plus a later recovery fence, before the commit.
        self.slot.journal.reserve(2)?;
        let epoch = self
            .slot
            .journal
            .state
            .epoch
            .checked_add(1)
            .ok_or(RidgeReadoutErrorV1::Capacity)?;
        let receipt = self.slot.journal.append(Event::AdoptG3(record), epoch)?;
        // The durable journal/witness is already g3. Postcheck failure cannot
        // restore the retired g2, even when the caller did not receive this ACK.
        let final_head = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, self.ledger, owner, now)
            .await
            .map_err(|source| Error::CommittedUnavailable {
                receipt: Box::new(receipt.clone()),
                source: Box::new(Error::Candidate(source)),
            })?;
        let committed_record = &self
            .slot
            .journal
            .state
            .adoption
            .as_ref()
            .ok_or(Error::Binding("missing committed adoption"))?
            .0;
        if final_head != head {
            return Err(Error::CommittedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(Error::Binding("committed candidate changed")),
            });
        }
        require_selected_model(
            &model,
            &final_head,
            &committed_record.selection,
            &self.slot.journal.binding,
        )
        .map_err(|source| Error::CommittedUnavailable {
            receipt: Box::new(receipt.clone()),
            source: Box::new(source),
        })?;
        if let Err(source) = self.require_native_scope(owner, now) {
            return Err(Error::CommittedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(source),
            });
        }
        self.g3 = Some((descendant, model));
        Ok(receipt)
    }
}
