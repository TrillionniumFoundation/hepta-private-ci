//! Strict dual source access inside actual Memory writers and Current custody.
//! The private raw Replay adapter cannot create the required Current attachment.
use crate::CellHeadDualModelUpdateLeaseV1;
use crate::CellHeadMemoryPayloadGroupV1;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_memory::SharedReplayConsumerEntryV1;
use codex_hepta_memory::SharedReplayConsumerOutcomeV1;
use codex_hepta_memory::SharedReplayOwnerV1;
use codex_hepta_memory::SharedReplaySourceEvidenceV1;
use codex_hepta_memory::with_shared_replay_sources_v1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadDualFeatureBindingV1;
use codex_hepta_neuron::CellHeadDualSourceRowsViewV1;
use codex_hepta_neuron::CellHeadDualTrainingAuthorizationOwnerV1;
use codex_hepta_neuron::CellHeadDualTrainingCurrentGuardV1;
use codex_hepta_neuron::CellHeadDualTrainingCurrentObservationsV1;
use codex_hepta_neuron::CellHeadDualTrainingPreviewV1;
use codex_hepta_neuron::CellHeadDualTrainingUseV1;
use codex_hepta_neuron::CellHeadSourceGrantBindingV1;
use codex_hepta_neuron::CellHeadSourceGrantRowV1;
use codex_hepta_neuron::CellHeadTrainingAuthorizationReadbackV1 as Observation;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::DecodedCellHeadDualSourceRowsV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
#[path = "cell_head_dual_memory_source_binding.rs"]
mod binding;
pub use binding::CellHeadDualMemoryReplayTargetV1;

/// Only available while original SQLite writers and the actual Current gate
/// remain borrowed. Descriptive grant copies cannot recreate this entry.
pub struct CellHeadDualMemoryReplayEntryV1<'a> {
    memory: &'a SharedReplayConsumerEntryV1,
    target: &'a CellHeadDualMemoryReplayTargetV1,
    actual_rows: &'a CellHeadDualSourceRowsViewV1,
    grants: Vec<CellHeadSourceGrantBindingV1>,
    authorizations: Vec<(u64, Digest32)>,
    additional_current: Option<&'a dyn Fn() -> Result<(), E>>,
}
impl<'sources> CellHeadDualMemoryReplayEntryV1<'sources> {
    pub fn source_grants(&self) -> &[CellHeadSourceGrantBindingV1] {
        &self.grants
    }
    fn check_owner_current(&self) -> Result<(), E> {
        self.additional_current.ok_or(E::SourceUseDenied)?()
    }
    pub fn check_current(&self) -> Result<(), E> {
        self.memory
            .check_current()
            .map_err(|_| E::SourceUseDenied)?;
        self.check_owner_current()?;
        self.memory.check_current().map_err(|_| E::SourceUseDenied)
    }
    pub(crate) fn with_additional_current<T>(
        &self,
        check: &dyn Fn() -> Result<(), E>,
        consume: impl FnOnce(&CellHeadDualMemoryReplayEntryV1<'_>) -> Result<T, E>,
    ) -> Result<T, E> {
        if self.additional_current.is_some() {
            return Err(E::SourceUseDenied);
        }
        let entry = CellHeadDualMemoryReplayEntryV1 {
            memory: self.memory,
            target: self.target,
            actual_rows: self.actual_rows,
            grants: self.grants.clone(),
            authorizations: self.authorizations.clone(),
            additional_current: Some(check),
        };
        entry.check_current()?;
        consume(&entry)
    }
    /// Actual complete preview and original grants, not a summary digest.
    pub fn require_training_preview(
        &self,
        preview: &CellHeadDualTrainingPreviewV1,
    ) -> Result<(), E> {
        self.check_current()?;
        let inputs = preview.inputs();
        if preview.owners().sources != self.grants
            || inputs.source_grants != self.grants
            || CellHeadDualMemoryReplayTargetV1::new(
                &inputs.parent,
                &inputs.binding,
                inputs.request.scope(),
            )? != *self.target
            || preview.source_rows_view()? != *self.actual_rows
        {
            return Err(E::SourceUseDenied);
        }
        self.check_current()
    }
    pub(crate) fn require_training_use(
        &self,
        usage: &CellHeadDualTrainingUseV1<'_>,
    ) -> Result<(), E> {
        self.check_current()?;
        if usage.owners().sources != self.grants
            || usage.inputs().source_grants != self.grants
            || !self.target.matches(usage)?
            || usage.source_rows_view()? != *self.actual_rows
        {
            return Err(E::SourceUseDenied);
        }
        self.check_current()
    }
    pub(crate) fn publication_origin(&self) -> Result<codex_hepta_memory::SharedReplayOriginV1, E> {
        self.check_current()?;
        let origin = self
            .memory
            .snapshot_origin()
            .map_err(|_| E::SourceUseDenied)?;
        self.check_current()?;
        Ok(origin)
    }
    pub fn authorization<'a>(
        &'a self,
        model: &'a CellHeadDualModelUpdateLeaseV1,
    ) -> CellHeadDualMemorySourceAuthorizationV1<'a, 'sources> {
        CellHeadDualMemorySourceAuthorizationV1 {
            source: self,
            model,
            checked_use: None,
        }
    }
    fn observe_source(
        &self,
        grant: &CellHeadSourceGrantBindingV1,
        use_digest: Digest32,
    ) -> Result<Observation, E> {
        self.check_owner_current()?;
        let index = self
            .grants
            .iter()
            .position(|g| g == grant)
            .ok_or(E::SourceUseDenied)?;
        let source = self
            .memory
            .sources()
            .iter()
            .find(|s| {
                s.usage().owner_id().as_str() == grant.owner_id.as_str()
                    && s.usage().policy_id().as_str() == grant.authorization_id.as_str()
            })
            .ok_or(E::SourceUseDenied)?;
        let usage = source.usage();
        self.memory
            .check_source_current(usage.owner_id(), usage.policy_id())
            .map_err(|_| E::SourceUseDenied)?;
        self.check_owner_current()?;
        self.memory
            .check_source_current(usage.owner_id(), usage.policy_id())
            .map_err(|_| E::SourceUseDenied)?;
        let (revision, authorization_digest) = self.authorizations[index];
        Ok(Observation {
            owner_id: grant.owner_id.clone(),
            authorization_id: grant.authorization_id.clone(),
            revision,
            current_frontier: grant.frozen_frontier,
            authorization_digest,
            use_digest,
        })
    }
}

/// Original source scope and original ModelUpdate are independently checked at
/// every journal boundary. Only the complete immutable use is cached locally.
pub struct CellHeadDualMemorySourceAuthorizationV1<'a, 'sources> {
    source: &'a CellHeadDualMemoryReplayEntryV1<'sources>,
    model: &'a CellHeadDualModelUpdateLeaseV1,
    checked_use: Option<Digest32>,
}
impl CellHeadDualMemorySourceAuthorizationV1<'_, '_> {
    fn check_use(&mut self, usage: &CellHeadDualTrainingUseV1<'_>) -> Result<(), E> {
        self.source.check_owner_current()?;
        if usage.owners().sources != self.source.grants
            || usage.inputs().source_grants != self.source.grants
            || !self.source.target.matches(usage)?
        {
            return Err(E::SourceUseDenied);
        }
        if self.checked_use != Some(usage.digest()) {
            self.source.check_current()?;
            if usage.source_rows_view()? != *self.source.actual_rows {
                return Err(E::SourceUseDenied);
            }
            self.source.check_current()?;
            self.checked_use = Some(usage.digest());
        }
        Ok(())
    }
}
impl CellHeadDualTrainingCurrentGuardV1 for CellHeadDualMemorySourceAuthorizationV1<'_, '_> {
    fn observe_all(
        &mut self,
        usage: &CellHeadDualTrainingUseV1<'_>,
    ) -> CellHeadDualTrainingCurrentObservationsV1 {
        let structure = self.check_use(usage);
        let sources = usage
            .owners()
            .sources
            .iter()
            .map(|grant| {
                // Execute this grant's check even when a different one already failed.
                let current = self.source.observe_source(grant, usage.digest());
                structure.clone().and(current)
            })
            .collect();
        // Execute the original model check regardless of any source refusal.
        let model = self.model.read_model_update(usage);
        let current = self.source.check_current();
        let model_update = structure
            .and(model)
            .and_then(|model| current.map(|()| model));
        CellHeadDualTrainingCurrentObservationsV1 {
            sources,
            model_update,
        }
    }
}
impl CellHeadDualTrainingAuthorizationOwnerV1 for CellHeadDualMemorySourceAuthorizationV1<'_, '_> {
    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadDualTrainingUseV1<'_>,
        consume: impl FnOnce(Observation, &mut dyn CellHeadDualTrainingCurrentGuardV1) -> T,
    ) -> Result<T, E> {
        self.check_use(usage)?;
        self.source.check_current()?;
        let model = self.model;
        model.with_model_update(usage, |observed| consume(observed, self))
    }
}

/// Private transport entry; only the real Current owner can attach its check.
pub(crate) async fn with_cell_head_dual_memory_replay_v1<T>(
    consumer: &FederationConsumerAccess,
    target: &CellHeadDualMemoryReplayTargetV1,
    actual_rows: &CellHeadDualSourceRowsViewV1,
    groups: &[CellHeadMemoryPayloadGroupV1],
    owners: &[SharedReplayOwnerV1<'_>],
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(&CellHeadDualMemoryReplayEntryV1<'_>) -> Result<T, E>,
) -> Result<SharedReplayConsumerOutcomeV1<Result<T, E>>, CognitiveStoreError> {
    let purpose = target
        .purpose(consumer)
        .map_err(|e| CognitiveStoreError::Invalid(format!("dual Replay target: {e}")))?;
    with_shared_replay_sources_v1(consumer, &purpose, owners, budget, |memory| {
        let entry = binding::bind(memory, target, actual_rows, groups, budget)?;
        consume(&entry)
    })
    .await
}
