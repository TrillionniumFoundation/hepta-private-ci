//! A live Memory Replay consumer for an already-authorized private learner.
//!
//! The host must separately authorize all earlier encoding/preprocessing and
//! select the actual current stores. Memory citations do not establish every
//! upstream author's rights. This adapter neither decodes a private batch nor
//! grants ModelUpdate, publication, runtime adoption or FinalUse.

use crate::CellHeadSourceSetModelUpdateLeaseV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_memory::SharedReplayConsumerEntryV1;
use codex_hepta_memory::SharedReplayConsumerOutcomeV1;
use codex_hepta_memory::SharedReplayOwnerV1;
use codex_hepta_memory::SharedReplaySourceEvidenceV1;
use codex_hepta_memory::with_shared_replay_sources_v1;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadSourceGrantBindingV1;
use codex_hepta_neuron::CellHeadSourceGrantRowV1;
use codex_hepta_neuron::CellHeadSourceRowsViewV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingAuthorizationOwnerV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingUseV1;
use codex_hepta_neuron::CellHeadTrainingAuthorizationReadbackV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1 as E;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::DecodedCellHeadSourceRowsV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

#[path = "cell_head_memory_source_binding.rs"]
mod binding;
pub use binding::CellHeadMemoryReplayTargetV1;
#[cfg(unix)]
pub(crate) use binding::bind as bind_current_memory;

#[path = "cell_head_reserved_memory_source.rs"]
mod reserved;
pub use reserved::CellHeadReservedMemoryGroupV1;
pub use reserved::CellHeadReservedMemoryRequestV1;
pub use reserved::with_cell_head_reserved_memory_replay_v1;

#[path = "cell_head_reserved_memory_owner.rs"]
mod reserved_owner;
pub use reserved_owner::CellHeadReservedMemoryOwnerErrorV1;
pub use reserved_owner::CellHeadReservedMemoryOwnerGroupV1;
pub use reserved_owner::CellHeadReservedMemoryOwnerRequestV1;
pub use reserved_owner::with_policy_owned_cell_head_reserved_memory_replay_v1;

/// Descriptive grouping of complete documents from one actual owner. Every
/// supplied live-entry grant must occur exactly once across these groups.
/// No part, policy name or declared context alone authorizes the whole payload.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadMemoryPayloadGroupV1 {
    pub owner_id: AgentId,
    pub policy_ids: Vec<Sha256Digest>,
}

/// Available only during the original SQLite consumer. Descriptive grant
/// bindings may be retained for preview; this borrowed entry cannot escape.
pub struct CellHeadMemoryReplayEntryV1<'a> {
    memory: &'a SharedReplayConsumerEntryV1,
    target: &'a CellHeadMemoryReplayTargetV1,
    actual_rows: &'a CellHeadSourceRowsViewV1,
    grants: Vec<CellHeadSourceGrantBindingV1>,
    authorizations: Vec<(u64, Digest32)>,
    additional_current: Option<&'a dyn Fn() -> Result<(), E>>,
}

impl<'sources> CellHeadMemoryReplayEntryV1<'sources> {
    /// Only the actual host owner may attach its independent current-cut check.
    /// This never accepts a caller-supplied public verifier or grants new use.
    #[cfg(unix)]
    pub(crate) fn with_additional_current<T>(
        &self,
        check: &dyn Fn() -> Result<(), E>,
        consume: impl FnOnce(&CellHeadMemoryReplayEntryV1<'_>) -> Result<T, E>,
    ) -> Result<T, E> {
        if self.additional_current.is_some() {
            return Err(E::SourceUseDenied);
        }
        let entry = CellHeadMemoryReplayEntryV1 {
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

    #[cfg(unix)]
    pub(crate) fn parent_use_origin(&self) -> Result<codex_hepta_memory::SharedReplayOriginV1, E> {
        self.check_current()?;
        if self.additional_current.is_none() {
            return Err(E::SourceUseDenied);
        }
        let origin = self
            .memory
            .snapshot_origin()
            .map_err(|_| E::SourceUseDenied)?;
        self.check_current()?;
        Ok(origin)
    }

    pub fn source_grants(&self) -> &[CellHeadSourceGrantBindingV1] {
        &self.grants
    }

    pub fn check_current(&self) -> Result<(), E> {
        self.memory
            .check_current()
            .map_err(|_| E::SourceUseDenied)?;
        if let Some(check) = self.additional_current {
            check()?;
            // Extra owner verification is synchronous work under this lock.
            // It must not extend Memory's own live window or elapsed budget.
            self.memory
                .check_current()
                .map_err(|_| E::SourceUseDenied)?;
        }
        Ok(())
    }

    /// Revalidate the full historical strict material against this original
    /// live Memory consumer. A journal readback alone grants no current use.
    /// No ModelUpdate, publication, selection or effect authority is issued.
    pub fn require_training_use(
        &self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
    ) -> Result<(), E> {
        self.check_current()?;
        if self.additional_current.is_none()
            || usage.owners().sources != self.grants
            || usage.inputs().source_grants != self.grants
            || !self.target.matches(usage)?
            || usage.source_rows_view()? != *self.actual_rows
        {
            return Err(E::SourceUseDenied);
        }
        self.check_current()
    }

    /// Exact preparation readback from the original strict journal. This is
    /// current source validation, not a ModelUpdate or a training permit.
    pub(crate) fn require_training_preview(
        &self,
        preview: &codex_hepta_neuron::CellHeadSourceSetTrainingPreviewV1,
    ) -> Result<(), E> {
        self.check_current()?;
        let inputs = preview.inputs();
        if self.additional_current.is_none()
            || preview.owners().sources != self.grants
            || inputs.source_grants != self.grants
            || CellHeadMemoryReplayTargetV1::new(
                &inputs.parent,
                &inputs.binding,
                &inputs.request.scope,
            )? != *self.target
            || inputs.request.from_generation != inputs.parent.head().generation()
            || inputs.request.candidate_generation
                != inputs
                    .parent
                    .head()
                    .generation()
                    .next()
                    .map_err(|_| E::InvalidInput)?
            || preview.source_rows_view()? != *self.actual_rows
        {
            return Err(E::SourceUseDenied);
        }
        self.check_current()
    }

    /// ModelUpdate remains the real, independently issued strict operation.
    /// The returned adapter borrows this entry and cannot survive lock release.
    pub fn authorization<'a>(
        &'a self,
        model: &'a CellHeadSourceSetModelUpdateLeaseV1,
    ) -> CellHeadMemorySourceAuthorizationV1<'a, 'sources> {
        CellHeadMemorySourceAuthorizationV1 {
            source: self,
            model,
            checked_use: None,
        }
    }
}

/// Source observations come from locked real Memory owners. The underlying
/// ModelUpdate consumer still encloses the original Neuron fit and persistence.
pub struct CellHeadMemorySourceAuthorizationV1<'a, 'sources> {
    source: &'a CellHeadMemoryReplayEntryV1<'sources>,
    model: &'a CellHeadSourceSetModelUpdateLeaseV1,
    checked_use: Option<Digest32>,
}

impl CellHeadMemorySourceAuthorizationV1<'_, '_> {
    fn check_use(&mut self, usage: &CellHeadSourceSetTrainingUseV1<'_>) -> Result<(), E> {
        self.source.check_current()?;
        if usage.owners().sources != self.source.grants
            || usage.inputs().source_grants != self.source.grants
            || !self.source.target.matches(usage)?
        {
            return Err(E::SourceUseDenied);
        }
        if self.checked_use != Some(usage.digest()) {
            // This invokes the original complete strict cold validator. The
            // cache is confined to this same private live entry and exact use.
            if usage.source_rows_view()? != *self.source.actual_rows {
                return Err(E::SourceUseDenied);
            }
            self.source.check_current()?;
            self.checked_use = Some(usage.digest());
        }
        Ok(())
    }
}

impl CellHeadSourceSetTrainingAuthorizationOwnerV1 for CellHeadMemorySourceAuthorizationV1<'_, '_> {
    fn read_source_use(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        grant: &CellHeadSourceGrantBindingV1,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        self.check_use(usage)?;
        let index = self
            .source
            .grants
            .iter()
            .position(|actual| actual == grant)
            .ok_or(E::SourceUseDenied)?;
        let (revision, authorization_digest) = self.source.authorizations[index];
        Ok(CellHeadTrainingAuthorizationReadbackV1 {
            owner_id: grant.owner_id.clone(),
            authorization_id: grant.authorization_id.clone(),
            revision,
            current_frontier: grant.frozen_frontier,
            authorization_digest,
            use_digest: usage.digest(),
        })
    }

    fn read_model_update(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        self.check_use(usage)?;
        let observed = self.model.read_model_update(usage)?;
        self.source.check_current()?;
        Ok(observed)
    }

    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        consume: impl FnOnce(CellHeadTrainingAuthorizationReadbackV1) -> Result<T, E>,
    ) -> Result<T, E> {
        self.check_use(usage)?;
        let source = self.source;
        self.model.with_model_update(usage, |observed| {
            // Recheck after the actual model ConsumerEntry, before the original
            // synchronous Neuron validate/fit/persist operation is entered.
            source.check_current()?;
            consume(observed)
        })
    }
}

/// Hold the original Memory writers excluded through one synchronous consumer.
/// The same actual budget is passed to Memory and committed into every source
/// frontier; no public constructor accepts an unverified claimed entry budget.
///
/// First enter to construct a private journal preview, then release the locks
/// before asking the external administrator for ModelUpdate. Reenter with the
/// same original sources and use journal.admit(...).run() entirely inside this
/// callback. Changed revisions, grants, rows or budgets invalidate that preview.
/// Never await an issuer, reenter Memory writers or spawn borrowed work here.
///
/// A completed result is historical data. Source postcheck failure preserves it
/// and does not permit an unjournaled retry; later adoption needs current use.
pub async fn with_cell_head_memory_replay_v1<T>(
    consumer: &FederationConsumerAccess,
    target: &CellHeadMemoryReplayTargetV1,
    actual_rows: &CellHeadSourceRowsViewV1,
    groups: &[CellHeadMemoryPayloadGroupV1],
    owners: &[SharedReplayOwnerV1<'_>],
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(&CellHeadMemoryReplayEntryV1<'_>) -> Result<T, E>,
) -> Result<SharedReplayConsumerOutcomeV1<Result<T, E>>, CognitiveStoreError> {
    let purpose = target
        .purpose(consumer)
        .map_err(|error| CognitiveStoreError::Invalid(format!("strict Replay target: {error}")))?;
    with_shared_replay_sources_v1(consumer, &purpose, owners, budget, |memory| {
        let entry = binding::bind(memory, target, actual_rows, groups, budget)?;
        entry.check_current()?;
        consume(&entry)
    })
    .await
}
