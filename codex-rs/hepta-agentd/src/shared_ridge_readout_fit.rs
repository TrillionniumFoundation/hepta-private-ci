//! Fixed-anchor numerical candidates from an actual live readout slot.
//!
//! Numerical candidates retain their input; runtime adoption is a separate operation.
//! This readout service does not claim a complete installed CellDefinition.
//! Ledger/artifact use explicit now; Memory keeps its own current clock.

use std::sync::Arc;
use std::time::Instant;

use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_neuron::FixedAnchorReadoutErrorV1;
use codex_hepta_neuron::FixedAnchorReadoutFitV1;
use codex_hepta_neuron::fit_fixed_anchor_readout_successor_v1;
use codex_hepta_types::StableId;

use crate::DescendantRidgeInputSummaryV2;
use crate::DescendantRidgeReplayHostV2;
use crate::FixedAnchorRidgeStateV1;
use crate::NumericObservationRidgeProfileV1;
use crate::PreparedDescendantRidgeInputV2;
use crate::SharedRidgeCellErrorV1;
use crate::shared_ridge_descendant_target::parent_binding;

use super::RidgeReadoutBindingV1;
use super::RidgeReadoutErrorV1;
use super::RidgeReadoutSlotV1;
use super::RidgeReadoutVersionV1;

/// Backing-storage reservation, excluding existing inputs, allocator and RSS.
/// OS quotas remain a host responsibility; this is not a measured peak.
pub(super) const RESERVED_NUMERIC_WORKING_BYTES: u64 = 2 << 20;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RidgeReadoutFitBudgetV1 {
    /// Owner checks and solve after CAS; late completion is rejected.
    /// This does not preempt the synchronous numerical solver.
    pub maximum_elapsed_micros: u64,
    pub maximum_numeric_working_bytes: u64,
}

#[derive(Debug, thiserror::Error)]
pub enum RidgeReadoutFitErrorV1 {
    #[error("ridge readout state: {0}")]
    Readout(#[from] RidgeReadoutErrorV1),
    #[error("ridge readout source: {0}")]
    Source(#[from] SharedRidgeCellErrorV1),
    #[error("fixed-anchor numerical fit: {0}")]
    Numerical(#[from] FixedAnchorReadoutErrorV1),
    #[error("registered readout numerical worker already reserved")]
    Busy,
    #[error("registered readout numerical quota unavailable")]
    QuotaUnavailable,
    #[error("detached numerical worker: {0}")]
    Worker(#[from] tokio::task::JoinError),
    #[error("ridge readout fit budget")]
    Budget,
    #[error("ridge readout fit completed after deadline")]
    Deadline,
}

/// One actual slot and revalidated training closure. These observations do not
/// become an installed-model capability merely by copying or serializing them.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RidgeReadoutFitBindingV1 {
    pub proposal_id: StableId,
    pub deployed: RidgeReadoutBindingV1,
    pub expected_version: RidgeReadoutVersionV1,
    pub input: DescendantRidgeInputSummaryV2,
    pub budget: RidgeReadoutFitBudgetV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RidgeReadoutFitCostV1 {
    /// Nested within validated_operation_elapsed_micros; do not add both.
    pub numeric_elapsed_micros: u64,
    pub validated_operation_elapsed_micros: u64,
    pub reserved_numeric_working_bytes: u64,
}

/// Only the actual slot constructs this object. It retains the private dual
/// source collection for subsequent checks; it grants no use or adoption.
pub struct RidgeReadoutFittedCandidateV1 {
    pub(crate) binding: RidgeReadoutFitBindingV1,
    pub(crate) fit: FixedAnchorReadoutFitV1,
    pub(crate) prepared: PreparedDescendantRidgeInputV2,
    pub(crate) profile: NumericObservationRidgeProfileV1,
    pub(crate) parent_manifest: ValidatedArtifactManifestV2,
    pub(crate) genesis_manifest: ValidatedArtifactManifestV2,
    pub(super) cost: RidgeReadoutFitCostV1,
}

impl RidgeReadoutFittedCandidateV1 {
    /// Recover the original-scope cumulative input without changing the slot.
    /// This consumes the candidate and retains all unique rows and moments.
    /// It does not retain new-scope permission: later extension, preparation
    /// and fitting still require fresh reads through the actual owners.
    pub fn into_fixed_anchor_state(
        self,
    ) -> Result<FixedAnchorRidgeStateV1, SharedRidgeCellErrorV1> {
        self.prepared.into_fixed_anchor_state()
    }

    pub fn binding(&self) -> &RidgeReadoutFitBindingV1 {
        &self.binding
    }
    pub fn numerical(&self) -> &FixedAnchorReadoutFitV1 {
        &self.fit
    }
    pub fn cost(&self) -> &RidgeReadoutFitCostV1 {
        &self.cost
    }

    /// No action change does not advance the deployed generation.
    /// Newly authorized members and moments remain retained in candidate.prepared;
    /// this method neither discards them nor commits them to the runtime slot.
    pub fn has_action_change(&self) -> bool {
        self.fit.has_action_change()
    }
}

pub(super) fn micros(started: Instant) -> Result<u64, RidgeReadoutFitErrorV1> {
    u64::try_from(started.elapsed().as_nanos().div_ceil(1_000))
        .map_err(|_| RidgeReadoutFitErrorV1::Deadline)
}

impl RidgeReadoutSlotV1 {
    /// Requires the actual g2 service, exact CAS and no pending inference.
    /// Original g1 moments/regularizer stay fixed. After parent.take(), any
    /// error or cancelled future closes this consumer; no candidate escapes.
    /// This does not mutate readout history or claim durable fit-once.
    #[allow(
        clippy::too_many_arguments,
        reason = "live slot and independent current owners"
    )]
    pub async fn fit_descendant_readout_v1(
        &mut self,
        expected: &RidgeReadoutVersionV1,
        proposal_id: StableId,
        descendant: &DescendantRidgeReplayHostV2,
        mut prepared: PreparedDescendantRidgeInputV2,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        budget: RidgeReadoutFitBudgetV1,
        now: u64,
    ) -> Result<RidgeReadoutFittedCandidateV1, RidgeReadoutFitErrorV1> {
        if self.journal.state.pending.is_some() {
            return Err(RidgeReadoutErrorV1::Pending.into());
        }
        self.require_version(expected)?;
        if budget.maximum_elapsed_micros == 0
            || budget.maximum_numeric_working_bytes < RESERVED_NUMERIC_WORKING_BYTES
        {
            return Err(RidgeReadoutFitErrorV1::Budget);
        }
        let started = Instant::now();
        let mut parent = self.parent.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        if !Arc::ptr_eq(self.host.ridge_memory_owner(), &parent.memory_owner)
            || !Arc::ptr_eq(
                descendant.original.ridge_memory_owner(),
                &parent.memory_owner,
            )
            || parent_binding(&parent)? != self.journal.binding.exact_parent_digest
            || parent.head_digest() != self.journal.binding.head_digest
            || parent.source.row_sources.digest() != self.journal.binding.running_g2_source_frontier
        {
            return Err(RidgeReadoutErrorV1::Binding("live readout fit parent/composition").into());
        }
        descendant.target.require_parent(&parent)?;
        if prepared.summary().target_digest != descendant.target().digest() {
            return Err(RidgeReadoutErrorV1::Binding("live readout fit target").into());
        }
        descendant
            .revalidate_descendant_ridge_sources_v2(&mut prepared, &mut parent, ledger, owner, now)
            .await?;
        let binding = RidgeReadoutFitBindingV1 {
            proposal_id,
            deployed: self.journal.binding.clone(),
            expected_version: expected.clone(),
            input: prepared.summary().clone(),
            budget,
        };
        let snapshot = prepared.snapshot()?;
        if snapshot.parent_artifact_id != *parent.artifact_id()
            || snapshot.parent_manifest_digest != parent.manifest.manifest_digest
            || snapshot.parent_head_digest != parent.head_digest()
            || snapshot.anchor != parent.source.profile.prior_head()?
            || snapshot.statistics.contract() != &parent.source.profile.contract()?
            || binding.input.running_g2_source_frontier
                != binding.deployed.running_g2_source_frontier
            || binding.input.numerical_snapshot_digest
                != snapshot
                    .statistics
                    .snapshot_binding()
                    .map_err(SharedRidgeCellErrorV1::from)?
                    .0
        {
            return Err(RidgeReadoutErrorV1::Binding("live readout fit numerical binding").into());
        }
        if micros(started)? > binding.budget.maximum_elapsed_micros {
            return Err(RidgeReadoutFitErrorV1::Deadline);
        }
        let numerical_started = Instant::now();
        let fit = fit_fixed_anchor_readout_successor_v1(
            &snapshot.statistics,
            &snapshot.anchor,
            &parent.head,
            parent.source.profile.regularization_q24(),
        )?;
        let numeric_elapsed_micros = micros(numerical_started)?;
        descendant
            .revalidate_descendant_ridge_sources_v2(&mut prepared, &mut parent, ledger, owner, now)
            .await?;
        // No mutable slot borrow escaped. Still bind the final observation so
        // later refactors cannot silently omit the actual writer fence.
        if self.journal.binding != binding.deployed
            || self.journal.binding_digest != expected.binding
            || self.journal.state.epoch != expected.epoch
            || self.journal.anchor != Some(expected.anchor)
            || self.journal.state.pending.is_some()
            || prepared.summary() != &binding.input
            || parent_binding(&parent)? != binding.deployed.exact_parent_digest
            || fit.deployed_head_digest() != parent.head_digest()
            || fit.anchor_head_digest() != prepared.snapshot()?.anchor.head_digest()
            || fit.numeric_snapshot_digest() != binding.input.numerical_snapshot_digest
            || fit.numeric_snapshot_bytes()
                != prepared
                    .snapshot()?
                    .statistics
                    .snapshot_binding()
                    .map_err(SharedRidgeCellErrorV1::from)?
                    .1
            || fit.regularization_q24() != parent.source.profile.regularization_q24()
        {
            return Err(RidgeReadoutErrorV1::Conflict.into());
        }
        self.journal.reserve(0)?;
        let validated_operation_elapsed_micros = micros(started)?;
        if validated_operation_elapsed_micros > binding.budget.maximum_elapsed_micros {
            return Err(RidgeReadoutFitErrorV1::Deadline);
        }
        let result = RidgeReadoutFittedCandidateV1 {
            binding,
            fit,
            prepared,
            profile: parent.source.profile.clone(),
            parent_manifest: parent.manifest.clone(),
            genesis_manifest: parent.genesis_manifest.clone(),
            cost: RidgeReadoutFitCostV1 {
                numeric_elapsed_micros,
                validated_operation_elapsed_micros,
                reserved_numeric_working_bytes: RESERVED_NUMERIC_WORKING_BYTES,
            },
        };
        self.parent = Some(parent);
        Ok(result)
    }
}
