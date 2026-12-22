//! Real g3-to-g4 adoption. Publication/Selection alone never installs a model.
use std::sync::Arc;
use super::RidgeReadoutBindingV1;
use super::RidgeReadoutErrorV1;
use super::RidgeReadoutReceiptV1;
use super::adoption::require_selected_model;
use super::g4_adoption_records::G4AdoptionRecordV1;
use super::registration::expected_binding;
use super::registration::record_for;
use super::registration_records::G3AdoptionRecordV1;
use super::registration_types::RegisteredRidgeReadoutErrorV1 as Error;
use super::registration_types::RegisteredRidgeReadoutOwnerV1;
use super::registration_types::RegisteredRidgeReadoutVersionV1;
use super::state::Event;
use crate::LoadedSharedRidgeReadoutCandidateV4;
use crate::RestoredSharedRidgeReadoutV4;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_types::StableId;

pub(super) fn require_selected_g4(
    model: &LoadedSharedRidgeReadoutCandidateV4, head: &CellHeadV1,
    selection: &SignedArtifactSelectionV1, original: &RidgeReadoutBindingV1,
    predecessor: &G3AdoptionRecordV1,
) -> Result<(), Error> {
    let pin = model.pin();
    let validated = model.manifest()?;
    let manifest = &validated.manifest;
    let compatibility = pin.compatibility_digest()
        .map_err(crate::RidgeReadoutPublicationErrorV4::from)?;
    if pin.head_digest != head.head_digest() || head.generation().get() != 4
        || head.cell_id() != &original.cell_id || head.input_width() != original.feature_width
        || head.action_width() != original.action_width
        || pin.predecessor_pin.predecessor_head.head_digest() != original.head_digest
        || pin.predecessor_pin.predecessor_manifest.manifest.artifact_id != original.artifact_id
        || pin.predecessor_pin.predecessor_manifest.manifest_digest != original.manifest_digest
        || pin.predecessor_manifest.manifest.artifact_id != predecessor.selection.artifact_id
        || pin.predecessor_manifest.manifest_digest != predecessor.selection.support_digest
        || pin.predecessor_head.head_digest() != predecessor.selection.content_digest
        || predecessor.captured_epoch != pin.predecessor_pin.provenance.captured_epoch
        || predecessor.captured_anchor.sequence != pin.predecessor_pin.provenance.captured_sequence
        || predecessor.captured_anchor.checkpoint_digest != pin.predecessor_pin.provenance.captured_checkpoint_digest
        || pin.provenance.native_namespace_digest != predecessor.namespace_digest
        || pin.provenance.predecessor_active_binding_digest != predecessor.active_digest()
        || selection.artifact_id != manifest.artifact_id || selection.artifact_kind != manifest.kind
        || selection.artifact_generation != manifest.generation
        || selection.predecessor_id.as_ref() != Some(&predecessor.selection.artifact_id)
        || selection.content_digest != manifest.bytes_digest || selection.content_digest != head.head_digest()
        || selection.objective_digest != manifest.objective_class_digest
        || selection.support_digest != validated.manifest_digest
        || selection.compatibility_digest != manifest.compatibility_digest
        || selection.compatibility_digest != compatibility
        || selection.encoded_size_bytes != manifest.encoded_size_bytes
    { return Err(Error::Binding("registered selection actual loaded g4")); }
    Ok(())
}

struct CloseOnDrop<'a, 'ledger> {
    owner: &'a mut RegisteredRidgeReadoutOwnerV1<'ledger>,
    armed: bool,
}
impl Drop for CloseOnDrop<'_, '_> {
    fn drop(&mut self) {
        if self.armed { self.owner.close_consumers(); }
    }
}

impl RegisteredRidgeReadoutOwnerV1<'_> {
    /// Historical acknowledged receipt only. A missing in-memory receipt after
    /// append I/O failure does not prove absence of a complete recoverable frame.
    pub fn g4_adoption_receipt(&self, operation_id: &StableId) -> Option<RidgeReadoutReceiptV1> {
        self.slot.journal.state.adoption_g4.as_ref()
            .filter(|(record, _)| &record.operation_id == operation_id)
            .map(|(_, receipt)| receipt.clone())
    }

    /// Adopt original owner-loaded g4 under a fresh complete journal CAS. The
    /// historical fit prefix may precede completed inference in the same epoch.
    /// No solver, signer, publication or immutable g2 header mutation occurs.
    #[allow(clippy::too_many_arguments, reason = "native CAS, actual g4 and independent Selection")]
    pub async fn adopt_g4_v1(
        &mut self, expected: &RegisteredRidgeReadoutVersionV1, operation_id: StableId,
        restored: RestoredSharedRidgeReadoutV4, selection: SignedArtifactSelectionV1,
        owner: &LearningArtifactOwnerService, now: u64,
    ) -> Result<RidgeReadoutReceiptV1, Error> {
        let mut guard = CloseOnDrop { owner: self, armed: true };
        guard.owner.require_version(expected)?;
        guard.owner.require_native_scope(owner, now)?;
        if guard.owner.slot.journal.state.pending.is_some() {
            return Err(RidgeReadoutErrorV1::Pending.into());
        }
        if guard.owner.slot.journal.state.adoption_g4.is_some() || guard.owner.g4.is_some() {
            return Err(Error::RetiredG3);
        }
        let predecessor = guard.owner.slot.journal.state.adoption.as_ref()
            .ok_or(Error::Binding("g4 adoption requires committed g3"))?.0.clone();
        let current_anchor = guard.owner.slot.journal.anchor.ok_or(RidgeReadoutErrorV1::Closed)?;
        let (old_host, mut old_model) = guard.owner.g3.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        let RestoredSharedRidgeReadoutV4 { host, candidate: mut model } = restored;
        if !Arc::ptr_eq(guard.owner.slot.host.ridge_memory_owner(), host.original.ridge_memory_owner())
            || !Arc::ptr_eq(guard.owner.slot.host.ridge_memory_owner(), old_host.original.ridge_memory_owner())
        { return Err(Error::Binding("g4 adoption actual Memory owner")); }
        let old_head = old_host.revalidate_loaded_readout_candidate_v3(
            &mut old_model, guard.owner.ledger, owner, now,
        ).await?;
        require_selected_model(&old_model, &old_head, &predecessor.selection, &guard.owner.slot.journal.binding)?;
        let head = host.revalidate_loaded_readout_candidate_v4(&mut model, guard.owner.ledger, owner, now).await?;
        if expected_binding(&guard.owner.slot.host, guard.owner.slot.journal.binding.slot_id.clone(), model.original_parent()?)?
                != guard.owner.slot.journal.binding
            || model.pin().predecessor_pin != old_model.pin
            || model.pin().predecessor_head != old_head
            || model.pin().predecessor_manifest != *old_model.loaded.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?.manifest()
            || old_head.head_digest() != expected.head_digest
        { return Err(Error::Binding("g4 adoption actual current predecessor")); }
        require_selected_g4(&model, &head, &selection, &guard.owner.slot.journal.binding, &predecessor)?;
        let provenance = &model.pin().provenance;
        let capture = JournalAnchor { sequence: provenance.captured_sequence,
            checkpoint_digest: provenance.captured_checkpoint_digest };
        guard.owner.slot.journal.state.require_capture(provenance.captured_epoch, capture)?;
        let current = owner.current_registry_view(now)?;
        let verified = guard.owner.selector.verify(&selection, &current, now)?;
        let record = G4AdoptionRecordV1 {
            operation_id, namespace_digest: guard.owner.identity.namespace_digest,
            expected_active_digest: expected.active_binding_digest,
            captured_epoch: provenance.captured_epoch, captured_anchor: capture, selection,
        };
        if verified.artifact_id() != &record.selection.artifact_id
            || verified.selection_digest() != record.selection_digest()
        { return Err(Error::Binding("g4 adoption verified Selection identity")); }
        let old_after = old_host.revalidate_loaded_readout_candidate_v3(
            &mut old_model, guard.owner.ledger, owner, now,
        ).await?;
        let after = host.revalidate_loaded_readout_candidate_v4(&mut model, guard.owner.ledger, owner, now).await?;
        if old_after != old_head || after != head {
            return Err(Error::Binding("g4 adoption models changed before commit"));
        }
        require_selected_g4(&model, &after, &record.selection, &guard.owner.slot.journal.binding, &predecessor)?;
        guard.owner.require_native_scope(owner, now)?;
        owner.revalidate_current_registry_view(&current, now)?;
        if guard.owner.slot.journal.anchor != Some(current_anchor)
            || guard.owner.slot.journal.state.pending.is_some()
            || guard.owner.slot.journal.state.registration.as_ref() != Some(&record_for(&guard.owner.identity))
            || guard.owner.slot.journal.state.epoch != expected.epoch
            || guard.owner.slot.journal.state.active_digest(&guard.owner.slot.journal.binding)? != expected.active_binding_digest
            || guard.owner.slot.journal.state.adoption_g4.is_some()
        { return Err(RidgeReadoutErrorV1::Conflict.into()); }
        guard.owner.slot.journal.state.require_capture(record.captured_epoch, record.captured_anchor)?;
        // Adoption and a later recovery fence must both fit before writing.
        guard.owner.slot.journal.reserve(2)?;
        let epoch = guard.owner.slot.journal.state.epoch.checked_add(1).ok_or(RidgeReadoutErrorV1::Capacity)?;
        let receipt = guard.owner.slot.journal.append(Event::AdoptG4(record.clone()), epoch)?;
        // Committed or cancelled after this point can never restore old g3.
        let final_head = host.revalidate_loaded_readout_candidate_v4(&mut model, guard.owner.ledger, owner, now).await
            .map_err(|source| Error::CommittedUnavailable {
                receipt: Box::new(receipt.clone()), source: Box::new(source.into()),
            })?;
        if final_head != head {
            return Err(Error::CommittedUnavailable { receipt: Box::new(receipt),
                source: Box::new(Error::Binding("committed g4 changed")) });
        }
        require_selected_g4(&model, &final_head, &record.selection, &guard.owner.slot.journal.binding, &predecessor)
            .map_err(|source| Error::CommittedUnavailable { receipt: Box::new(receipt.clone()), source: Box::new(source) })?;
        guard.owner.require_native_scope(owner, now)
            .map_err(|source| Error::CommittedUnavailable { receipt: Box::new(receipt.clone()), source: Box::new(source) })?;
        guard.owner.g4 = Some((host, model));
        guard.armed = false;
        Ok(receipt)
    }
}
