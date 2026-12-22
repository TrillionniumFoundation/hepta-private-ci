//! Detached g3 -> g4 numerics from the actual registered readout owner.
//! All inherited and successor sources remain current-owner obligations.
//! Completed numerics are neither a publication nor an installed model.
use std::time::Instant;

use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::FixedAnchorReadoutG4FitV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::fit_fixed_anchor_readout_g4_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use tokio::sync::OwnedSemaphorePermit;

use super::RegisteredRidgeReadoutErrorV1 as Error;
use super::RegisteredRidgeReadoutOwnerV1;
use super::RegisteredRidgeReadoutVersionV1;
use super::RidgeReadoutErrorV1;
use super::RidgeReadoutFitBudgetV1;
use super::RidgeReadoutFitCostV1;
use super::RidgeReadoutFitErrorV1;
use super::RidgeReadoutRegistrationIdentityV1;
use super::detached::acquire_numeric_permit;
use super::fit::RESERVED_NUMERIC_WORKING_BYTES;
use super::fit::micros;
use crate::FixedAnchorRidgeStateV1;
use crate::FixedAnchorRidgeTargetV3;
use crate::NumericObservationRidgeProfileV1;
use crate::PreparedRidgeG4InputV1;
use crate::RidgeG4InputSummaryV1;
use crate::SharedRidgeCellErrorV1;

#[derive(PartialEq)]
struct Prefix {
    binding: Digest32,
    epoch: u64,
    sequence: u64,
    checkpoint: Digest32,
}
#[derive(PartialEq)]
struct Observation {
    target: FixedAnchorRidgeTargetV3,
    input: RidgeG4InputSummaryV1,
    profile: NumericObservationRidgeProfileV1,
    genesis_manifest: ValidatedArtifactManifestV2,
    original_parent_manifest: ValidatedArtifactManifestV2,
    deployed_manifest: ValidatedArtifactManifestV2,
    anchor: CellHeadV1,
    deployed: CellHeadV1,
    snapshot_bytes: u64,
}
struct Capture {
    registration: RidgeReadoutRegistrationIdentityV1,
    version: RegisteredRidgeReadoutVersionV1,
    prefix: Prefix,
    observation: Observation,
    prepared: PreparedRidgeG4InputV1,
    proposal_id: StableId,
    budget: RidgeReadoutFitBudgetV1,
    started: Instant,
}

/// One-shot work. Dropping an unstarted value releases its reservation.
/// No owner borrow or loaded model capability enters the blocking closure.
pub struct DetachedRidgeReadoutG4FitV1 {
    capture: Capture,
    statistics: HeadStatisticsV1,
    permit: OwnedSemaphorePermit,
}
/// Numerical completion only. The CPU permit is already released; completing
/// this value still requires actual current owners, original epoch and sources.
pub struct ComputedRidgeReadoutG4FitV1 {
    capture: Capture,
    fit: FixedAnchorReadoutG4FitV1,
    numeric_elapsed_micros: u64,
}
/// Only a real registered owner completes this private three-scope candidate.
/// It does not publish or adopt g4, including when the numerical action changed.
pub struct RidgeReadoutG4FittedCandidateV1 {
    capture: Capture,
    fit: FixedAnchorReadoutG4FitV1,
    cost: RidgeReadoutFitCostV1,
}
impl RidgeReadoutG4FittedCandidateV1 {
    pub fn numerical(&self) -> &FixedAnchorReadoutG4FitV1 {
        &self.fit
    }
    pub fn cost(&self) -> &RidgeReadoutFitCostV1 {
        &self.cost
    }
    pub fn proposal_id(&self) -> &StableId {
        &self.capture.proposal_id
    }
    pub fn source_summary(&self) -> &RidgeG4InputSummaryV1 {
        self.capture.prepared.summary()
    }
    pub fn has_action_change(&self) -> bool {
        self.fit.has_action_change()
    }
    /// Recover every unique original member and moment, without retaining g4
    /// admission. Later preparation must reread all actual source owners.
    pub fn into_fixed_anchor_state(
        self,
    ) -> Result<FixedAnchorRidgeStateV1, SharedRidgeCellErrorV1> {
        self.capture.prepared.into_fixed_anchor_state()
    }
}

impl DetachedRidgeReadoutG4FitV1 {
    /// Uses the existing namespace quota shared with both C6 fit APIs.
    /// Queue/caller delay consumes the original timer. Dropping this Future
    /// does not preempt CPU: the real closure owns its permit until exit.
    pub async fn compute(self) -> Result<ComputedRidgeReadoutG4FitV1, RidgeReadoutFitErrorV1> {
        let Self {
            capture,
            statistics,
            permit,
        } = self;
        let started = capture.started;
        let limit = capture.budget.maximum_elapsed_micros;
        if micros(started)? > limit {
            return Err(RidgeReadoutFitErrorV1::Deadline);
        }
        let anchor = capture.observation.anchor.clone();
        let deployed = capture.observation.deployed.clone();
        let lambda = capture.observation.profile.regularization_q24();
        let dispatch = tracing::dispatcher::get_default(Clone::clone);
        let (fit, numeric_elapsed_micros) = tokio::task::spawn_blocking(move || {
            tracing::dispatcher::with_default(&dispatch, || {
                let _stage = tracing::info_span!("hepta.ridge.g4.detached.compute").entered();
                let _permit = permit;
                if micros(started)? > limit {
                    return Err(RidgeReadoutFitErrorV1::Deadline);
                }
                let numerical_started = Instant::now();
                let fit = fit_fixed_anchor_readout_g4_v1(&statistics, &anchor, &deployed, lambda)?;
                let elapsed = micros(numerical_started)?;
                if micros(started)? > limit {
                    return Err(RidgeReadoutFitErrorV1::Deadline);
                }
                Ok::<_, RidgeReadoutFitErrorV1>((fit, elapsed))
            })
        })
        .await??;
        Ok(ComputedRidgeReadoutG4FitV1 {
            capture,
            fit,
            numeric_elapsed_micros,
        })
    }
}

// Inner source checks temporarily take and successfully restore g3. This guard
// also closes a restored consumer on a later outer Err or Future cancellation.
struct Guard<'owner, 'ledger> {
    owner: &'owner mut RegisteredRidgeReadoutOwnerV1<'ledger>,
    armed: bool,
}
impl Drop for Guard<'_, '_> {
    fn drop(&mut self) {
        if self.armed {
            self.owner.g3 = None;
        }
    }
}

impl RegisteredRidgeReadoutOwnerV1<'_> {
    fn require_g4_fit_owner(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<(), Error> {
        self.require_version(expected)?;
        self.require_native_scope(owner, now)?;
        if self.slot.journal.state.pending.is_some() {
            return Err(RidgeReadoutErrorV1::Pending.into());
        }
        if self.slot.parent.is_some()
            || self.g3.is_none()
            || self.slot.journal.state.adoption.is_none()
        {
            return Err(Error::Binding("g4 fit requires actual adopted g3"));
        }
        Ok(())
    }

    fn g4_fit_prefix(&self) -> Result<Prefix, Error> {
        self.slot.journal.reserve(0)?;
        let anchor = self
            .slot
            .journal
            .anchor
            .ok_or(RidgeReadoutErrorV1::Binding("g4 fit journal"))?;
        Ok(Prefix {
            binding: self.slot.journal.binding_digest,
            epoch: self.slot.journal.state.epoch,
            sequence: anchor.sequence,
            checkpoint: anchor.checkpoint_digest,
        })
    }

    #[tracing::instrument(name = "hepta.ridge.g4.detached.current", skip_all)]
    async fn g4_fit_observation(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        prepared: &PreparedRidgeG4InputV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<Observation, Error> {
        self.require_g4_fit_owner(expected, owner, now)?;
        let (descendant, mut model) = self.g3.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        let head = descendant
            .revalidate_loaded_readout_candidate_v3(&mut model, self.ledger, owner, now)
            .await?;
        let target = self.exact_g4_target(expected, &model, &head)?;
        let parent = model.parent.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?;
        let loaded = model.loaded.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?;
        let snapshot = prepared.snapshot()?;
        let (digest, bytes) = snapshot
            .statistics
            .snapshot_binding()
            .map_err(SharedRidgeCellErrorV1::from)?;
        if prepared.summary().target_digest != target.digest()
            || snapshot.parent_artifact_id != *parent.artifact_id()
            || snapshot.parent_manifest_digest != parent.manifest.manifest_digest
            || snapshot.parent_head_digest != parent.head_digest()
            || snapshot.anchor != parent.source.profile.prior_head()?
            || snapshot.statistics.contract() != &parent.source.profile.contract()?
            || snapshot.member_index_digest != prepared.summary().original_member_index_digest
            || snapshot.members.len() != prepared.summary().member_count
            || digest != prepared.summary().numerical_snapshot_digest
        {
            return Err(Error::Binding("g4 fit original numerical source domain"));
        }
        let observed = Observation {
            target,
            input: prepared.summary().clone(),
            profile: parent.source.profile.clone(),
            genesis_manifest: parent.genesis_manifest.clone(),
            original_parent_manifest: parent.manifest.clone(),
            deployed_manifest: loaded.manifest().clone(),
            anchor: snapshot.anchor.clone(),
            deployed: head,
            snapshot_bytes: bytes,
        };
        self.require_native_scope(owner, now)?;
        self.g3 = Some((descendant, model));
        Ok(observed)
    }

    /// Capture a real g3 and the complete authorized fixed-g1 input, then release
    /// the owner borrow. The timer covers this prepare, queue, solve, result hold
    /// and completion; pre-existing C7B preparation is revalidated here.
    #[allow(
        clippy::too_many_arguments,
        reason = "actual owner, three-scope input, CAS and budget"
    )]
    pub async fn prepare_detached_readout_g4_fit_v1(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        proposal_id: StableId,
        mut prepared: PreparedRidgeG4InputV1,
        owner: &LearningArtifactOwnerService,
        budget: RidgeReadoutFitBudgetV1,
        now: u64,
    ) -> Result<DetachedRidgeReadoutG4FitV1, Error> {
        if budget.maximum_elapsed_micros == 0
            || budget.maximum_numeric_working_bytes < RESERVED_NUMERIC_WORKING_BYTES
        {
            return Err(RidgeReadoutFitErrorV1::Budget.into());
        }
        let started = Instant::now();
        self.require_g4_fit_owner(expected, owner, now)?;
        // The exact same map as C6, including an older g2 worker still running
        // after actual adoption. This is a process-local resource limit.
        let permit = acquire_numeric_permit(self.identity.namespace_digest)?;
        let prefix = self.g4_fit_prefix()?;
        let mut guard = Guard {
            owner: self,
            armed: true,
        };
        guard
            .owner
            .revalidate_ridge_g4_sources_v1(expected, &mut prepared, owner, now)
            .await?;
        let observation = guard
            .owner
            .g4_fit_observation(expected, &prepared, owner, now)
            .await?;
        let statistics = prepared.snapshot()?.statistics.clone();
        guard
            .owner
            .revalidate_ridge_g4_sources_v1(expected, &mut prepared, owner, now)
            .await?;
        let after = guard
            .owner
            .g4_fit_observation(expected, &prepared, owner, now)
            .await?;
        if after != observation || guard.owner.g4_fit_prefix()? != prefix {
            return Err(Error::Binding("g4 fit prepare current capture changed"));
        }
        if micros(started)? > budget.maximum_elapsed_micros {
            return Err(RidgeReadoutFitErrorV1::Deadline.into());
        }
        let capture = Capture {
            registration: guard.owner.identity.clone(),
            version: expected.clone(),
            prefix,
            observation,
            prepared,
            proposal_id,
            budget,
            started,
        };
        guard.armed = false;
        Ok(DetachedRidgeReadoutG4FitV1 {
            capture,
            statistics,
            permit,
        })
    }

    /// An old inference prefix is allowed; changed model/epoch/native owner,
    /// pending calls or changed inherited/successor sources are not. The guard
    /// covers errors and cancellation after inner checks restore the consumer.
    pub async fn complete_detached_readout_g4_fit_v1(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        computed: ComputedRidgeReadoutG4FitV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RidgeReadoutG4FittedCandidateV1, Error> {
        let ComputedRidgeReadoutG4FitV1 {
            mut capture,
            fit,
            numeric_elapsed_micros,
        } = computed;
        self.require_g4_fit_owner(expected, owner, now)?;
        let current = self.g4_fit_prefix()?;
        if self.identity != capture.registration
            || *expected != capture.version
            || current.binding != capture.prefix.binding
            || current.epoch != capture.prefix.epoch
            || !self.slot.journal.state.receipts.iter().any(|receipt| {
                receipt.sequence == capture.prefix.sequence
                    && receipt.checkpoint_digest == capture.prefix.checkpoint
                    && receipt.epoch == capture.prefix.epoch
            })
        {
            return Err(Error::Binding("g4 fit registered model/prefix capture"));
        }
        if micros(capture.started)? > capture.budget.maximum_elapsed_micros {
            return Err(RidgeReadoutFitErrorV1::Deadline.into());
        }
        let mut guard = Guard {
            owner: self,
            armed: true,
        };
        guard
            .owner
            .revalidate_ridge_g4_sources_v1(expected, &mut capture.prepared, owner, now)
            .await?;
        let observed = guard
            .owner
            .g4_fit_observation(expected, &capture.prepared, owner, now)
            .await?;
        if observed != capture.observation
            || fit.deployed_head_digest() != observed.deployed.head_digest()
            || fit.anchor_head_digest() != observed.anchor.head_digest()
            || fit.numeric_snapshot_digest() != observed.input.numerical_snapshot_digest
            || fit.numeric_snapshot_bytes() != observed.snapshot_bytes
            || fit.regularization_q24() != observed.profile.regularization_q24()
            || fit.head().generation().get() != 4
        {
            return Err(Error::Binding("g4 fit completed numerical identity"));
        }
        guard
            .owner
            .revalidate_ridge_g4_sources_v1(expected, &mut capture.prepared, owner, now)
            .await?;
        let after = guard
            .owner
            .g4_fit_observation(expected, &capture.prepared, owner, now)
            .await?;
        if after != capture.observation || guard.owner.g4_fit_prefix()? != current {
            return Err(Error::Binding("g4 fit complete current capture changed"));
        }
        let validated_operation_elapsed_micros = micros(capture.started)?;
        if validated_operation_elapsed_micros > capture.budget.maximum_elapsed_micros {
            return Err(RidgeReadoutFitErrorV1::Deadline.into());
        }
        guard.armed = false;
        Ok(RidgeReadoutG4FittedCandidateV1 {
            capture,
            fit,
            cost: RidgeReadoutFitCostV1 {
                numeric_elapsed_micros,
                validated_operation_elapsed_micros,
                reserved_numeric_working_bytes: RESERVED_NUMERIC_WORKING_BYTES,
            },
        })
    }
}

#[path = "shared_ridge_readout_g4_publication.rs"]
mod publication_v4;
pub use publication_v4::RidgeReadoutPublicationErrorV4;
pub use publication_v4::SharedRidgeReadoutCandidateV4;
pub use publication_v4::SharedRidgeReadoutBuildOutcomeV4;

#[path = "shared_ridge_readout_g4_trial_binding.rs"]
mod trial_binding;
pub use trial_binding::RidgeReadoutG4TrialBindingV1;
