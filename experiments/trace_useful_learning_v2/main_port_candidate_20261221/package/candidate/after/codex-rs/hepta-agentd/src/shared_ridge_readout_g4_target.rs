//! Exact g3-to-g4 request descriptions from a real registered readout owner.
//! A copy of this description grants no source read, fitting or adoption.
use std::sync::Arc;

use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::RegisteredRidgeReadoutErrorV1 as Error;
use super::RegisteredRidgeReadoutOwnerV1;
use super::RegisteredRidgeReadoutVersionV1;
use super::RidgeReadoutErrorV1;
use super::adoption::require_selected_model;
use super::cold::LoadedSharedRidgeReadoutCandidateV3;
use super::registration::expected_binding;
use crate::shared_ridge_descendant_target::parent_binding;

/// Historical request description, not an installed capability or Replay grant.
/// The original g1 objective and g2 member domain remain unchanged. The exact
/// current g3 and native namespace bind one successor, generation four.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FixedAnchorRidgeTargetV3 {
    digest: Digest32,
    parameter_scope: String,
    namespace_digest: Digest32,
    parent_artifact_id: StableId,
    parent_manifest_digest: Digest32,
    parent_head_digest: Digest32,
}

impl FixedAnchorRidgeTargetV3 {
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn parameter_scope(&self) -> &str {
        &self.parameter_scope
    }
    pub fn successor_generation(&self) -> u64 {
        4
    }
    pub fn namespace_digest(&self) -> Digest32 {
        self.namespace_digest
    }
    pub fn parent_artifact_id(&self) -> &StableId {
        &self.parent_artifact_id
    }
    pub fn parent_manifest_digest(&self) -> Digest32 {
        self.parent_manifest_digest
    }
    pub fn parent_head_digest(&self) -> Digest32 {
        self.parent_head_digest
    }
}

impl RegisteredRidgeReadoutOwnerV1<'_> {
    /// Describe a future exact target using the actual currently served g3.
    /// No new source grant, relation, numerical state, fit or journal event is
    /// created. Epoch/tail stay out of the scope; each later runtime operation
    /// must independently check its own current model/epoch/prefix capture.
    ///
    /// Taking the held model before the first await closes the consumer on
    /// error or cancellation. Before polling, this async call has no effect.
    pub async fn ridge_g4_target_v1(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<FixedAnchorRidgeTargetV3, Error> {
        self.require_version(expected)?;
        self.require_native_scope(owner, now)?;
        if self.slot.journal.state.pending.is_some() {
            return Err(RidgeReadoutErrorV1::Pending.into());
        }
        if self.slot.journal.state.adoption.is_none() || self.g3.is_none() {
            return Err(Error::Binding("g4 target requires actual adopted g3"));
        }
        let (descendant, mut model) = self.g3.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        if !Arc::ptr_eq(
            self.slot.host.ridge_memory_owner(),
            descendant.original.ridge_memory_owner(),
        ) {
            return Err(Error::Binding("g4 target native Memory composition"));
        }
        let head = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, self.ledger, owner, now)
            .await?;
        let target = self.exact_g4_target(expected, &model, &head)?;
        let after = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, self.ledger, owner, now)
            .await?;
        self.require_native_scope(owner, now)?;
        if after != head || self.exact_g4_target(expected, &model, &after)? != target {
            return Err(Error::Binding("g4 target current owner changed"));
        }
        self.g3 = Some((descendant, model));
        Ok(target)
    }

    pub(super) fn exact_g4_target(
        &self,
        expected: &RegisteredRidgeReadoutVersionV1,
        model: &LoadedSharedRidgeReadoutCandidateV3,
        head: &CellHeadV1,
    ) -> Result<FixedAnchorRidgeTargetV3, Error> {
        let (adopted, _) = self
            .slot
            .journal
            .state
            .adoption
            .as_ref()
            .ok_or(Error::Binding("g4 target committed g3 absent"))?;
        let parent = model.parent.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?;
        require_selected_model(model, head, &adopted.selection, &self.slot.journal.binding)?;
        if self.slot.parent.is_some()
            || self.slot.journal.state.pending.is_some()
            || expected.namespace_digest != self.identity.namespace_digest
            || adopted.namespace_digest != self.identity.namespace_digest
            || self.slot.journal.state.epoch != expected.epoch
            || head.head_digest() != expected.head_digest
            || self
                .slot
                .journal
                .state
                .active_digest(&self.slot.journal.binding)?
                != expected.active_binding_digest
            || expected_binding(
                &self.slot.host,
                self.slot.journal.binding.slot_id.clone(),
                parent,
            )? != self.slot.journal.binding
        {
            return Err(Error::Binding("g4 target actual registered model"));
        }
        describe_g4_target(self.identity.namespace_digest, expected.active_binding_digest, model, head)
    }
}

/// Pure exact request description. Historical namespace claims create no
/// runtime capability; cold callers must separately reconstruct every grant.
pub(crate) fn describe_g4_target(
    namespace_digest: Digest32,
    active_binding_digest: Digest32,
    model: &LoadedSharedRidgeReadoutCandidateV3,
    head: &CellHeadV1,
) -> Result<FixedAnchorRidgeTargetV3, Error> {
    let parent = model.parent.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?;
    let loaded = model.loaded.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?;
    let manifest = loaded.manifest();
    if namespace_digest.is_zero() || active_binding_digest.is_zero()
        || head.generation().get() != 3 || head.head_digest() != manifest.manifest.bytes_digest
    { return Err(Error::Binding("g4 target published descriptor")); }
        let summary = model.prepared.summary();
        let original = parent_binding(parent)?;
        // Original binding includes g1/λ/schema/action mask and the exact
        // g2-rooted Ledger/consumer domain. The g3 manifest binds its ancestry.
        let digest = Digest32::of_parts(&[
            b"hepta.shared-ridge.fixed-anchor.exact-g3-to-g4-target.v3",
            namespace_digest.as_array(),
            active_binding_digest.as_array(),
            original.as_array(),
            manifest.manifest_digest.as_array(),
            manifest.manifest.bytes_digest.as_array(),
            head.head_digest().as_array(),
            summary.target_digest.as_array(),
            summary.original_member_index_digest.as_array(),
            summary.numerical_snapshot_digest.as_array(),
            summary.training_closure_frontier.as_array(),
            summary.running_g2_source_frontier.as_array(),
            &4_u64.to_be_bytes(),
        ]);
        Ok(FixedAnchorRidgeTargetV3 {
            digest,
            parameter_scope: format!("hepta.ridge.fixed-anchor.g3g4.v3:{digest}"),
            namespace_digest,
            parent_artifact_id: manifest.manifest.artifact_id.clone(),
            parent_manifest_digest: manifest.manifest_digest,
            parent_head_digest: head.head_digest(),
        })
}
