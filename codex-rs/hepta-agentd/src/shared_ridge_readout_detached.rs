//! Detached, bounded g2 -> g3 numerics for an actual registered readout owner.
//! Preparation/completion borrow the owner; compute owns only a frozen numerical
//! input. Cancellation cannot mint a candidate and does not stop blocking CPU work.
use std::collections::BTreeMap;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::OnceLock;
use std::sync::Weak;
use std::time::Instant;

use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::FixedAnchorReadoutFitV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::fit_fixed_anchor_readout_successor_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use tokio::sync::OwnedSemaphorePermit;
use tokio::sync::Semaphore;

use super::RegisteredRidgeReadoutErrorV1 as Error;
use super::RegisteredRidgeReadoutOwnerV1;
use super::RegisteredRidgeReadoutVersionV1;
use super::RidgeReadoutErrorV1;
use super::RidgeReadoutFitBindingV1;
use super::RidgeReadoutFitBudgetV1;
use super::RidgeReadoutFitCostV1;
use super::RidgeReadoutFitErrorV1;
use super::RidgeReadoutFittedCandidateV1;
use super::RidgeReadoutRegistrationIdentityV1;
use super::RidgeReadoutSlotV1;
use super::fit::RESERVED_NUMERIC_WORKING_BYTES;
use super::fit::micros;
use crate::CurrentPublishedRidgeParent;
use crate::DescendantRidgeReplayHostV2;
use crate::NumericObservationRidgeProfileV1;
use crate::PreparedDescendantRidgeInputV2;
use crate::SharedRidgeCellErrorV1;
use crate::shared_ridge_descendant_target::parent_binding;

// Resource accounting only: this table cannot construct a registered owner.
// The weak entry survives same-process reopen while a real worker owns its permit.
pub(super) fn acquire_numeric_permit(
    namespace: Digest32,
) -> Result<OwnedSemaphorePermit, RidgeReadoutFitErrorV1> {
    static QUOTAS: OnceLock<Mutex<BTreeMap<Digest32, Weak<Semaphore>>>> = OnceLock::new();
    let semaphore = {
        let mut quotas = QUOTAS
            .get_or_init(Mutex::default)
            .lock()
            .map_err(|_| RidgeReadoutFitErrorV1::QuotaUnavailable)?;
        quotas.retain(|_, quota| quota.strong_count() > 0);
        if let Some(existing) = quotas.get(&namespace).and_then(Weak::upgrade) {
            existing
        } else {
            let created = Arc::new(Semaphore::new(/*permits*/ 1));
            quotas.insert(namespace, Arc::downgrade(&created));
            created
        }
    };
    semaphore
        .try_acquire_owned()
        .map_err(|_| RidgeReadoutFitErrorV1::Busy)
}

struct Capture {
    registration: RidgeReadoutRegistrationIdentityV1,
    registered_version: RegisteredRidgeReadoutVersionV1,
    binding: RidgeReadoutFitBindingV1,
    prepared: PreparedDescendantRidgeInputV2,
    profile: NumericObservationRidgeProfileV1,
    parent_manifest: ValidatedArtifactManifestV2,
    genesis_manifest: ValidatedArtifactManifestV2,
    started: Instant,
}

/// Opaque, one-shot work captured by the actual owner. It is not a fitted
/// candidate or permission. Dropping unstarted work releases its reservation.
pub struct DetachedRidgeReadoutFitV1 {
    capture: Capture,
    statistics: HeadStatisticsV1,
    anchor: CellHeadV1,
    deployed: CellHeadV1,
    regularization_q24: u64,
    permit: OwnedSemaphorePermit,
}

/// A completed numerical result, still unusable for publication. Only the
/// original current owner can complete it after fresh source and CAS checks.
/// Completed results no longer occupy the CPU-job permit; CAS still binds them.
pub struct ComputedRidgeReadoutFitV1 {
    capture: Capture,
    fit: FixedAnchorReadoutFitV1,
    numeric_elapsed_micros: u64,
}

impl DetachedRidgeReadoutFitV1 {
    /// Consume the work on Tokio's blocking pool. Queue time and caller delay
    /// consume the original elapsed budget. There is no CPU preemption.
    /// Dropping this Future detaches the worker: its owned permit stays inside
    /// the real closure until it exits, including error or unwinding.
    pub async fn compute(self) -> Result<ComputedRidgeReadoutFitV1, RidgeReadoutFitErrorV1> {
        let Self {
            capture,
            statistics,
            anchor,
            deployed,
            regularization_q24,
            permit,
        } = self;
        let started = capture.started;
        let maximum_elapsed_micros = capture.binding.budget.maximum_elapsed_micros;
        if micros(started)? > maximum_elapsed_micros {
            return Err(RidgeReadoutFitErrorV1::Deadline);
        }
        let dispatch = tracing::dispatcher::get_default(Clone::clone);
        let (fit, numeric_elapsed_micros) = tokio::task::spawn_blocking(move || {
            tracing::dispatcher::with_default(&dispatch, || {
                let _stage = tracing::info_span!("hepta.ridge.detached.compute").entered();
                // Actual worker ownership; this drops only after the solver
                // exits, before the completed computation span exits.
                let _permit = permit;
                if micros(started)? > maximum_elapsed_micros {
                    return Err(RidgeReadoutFitErrorV1::Deadline);
                }
                let numerical_started = Instant::now();
                let fit = fit_fixed_anchor_readout_successor_v1(
                    &statistics,
                    &anchor,
                    &deployed,
                    regularization_q24,
                )?;
                let elapsed = micros(numerical_started)?;
                if micros(started)? > maximum_elapsed_micros {
                    return Err(RidgeReadoutFitErrorV1::Deadline);
                }
                Ok::<_, RidgeReadoutFitErrorV1>((fit, elapsed))
            })
        })
        .await??;
        Ok(ComputedRidgeReadoutFitV1 {
            capture,
            fit,
            numeric_elapsed_micros,
        })
    }
}

fn require_input(
    slot: &RidgeReadoutSlotV1,
    parent: &CurrentPublishedRidgeParent,
    descendant: &DescendantRidgeReplayHostV2,
    prepared: &PreparedDescendantRidgeInputV2,
) -> Result<(), Error> {
    if !Arc::ptr_eq(slot.host.ridge_memory_owner(), &parent.memory_owner)
        || !Arc::ptr_eq(
            descendant.original.ridge_memory_owner(),
            &parent.memory_owner,
        )
        || parent_binding(parent)? != slot.journal.binding.exact_parent_digest
        || parent.head_digest() != slot.journal.binding.head_digest
        || parent.source.row_sources.digest() != slot.journal.binding.running_g2_source_frontier
    {
        return Err(Error::Binding("detached fit actual parent/composition"));
    }
    descendant.target.require_parent(parent)?;
    let snapshot = prepared.snapshot()?;
    if prepared.summary().target_digest != descendant.target().digest()
        || snapshot.parent_artifact_id != *parent.artifact_id()
        || snapshot.parent_manifest_digest != parent.manifest.manifest_digest
        || snapshot.parent_head_digest != parent.head_digest()
        || snapshot.anchor != parent.source.profile.prior_head()?
        || snapshot.statistics.contract() != &parent.source.profile.contract()?
        || prepared.summary().running_g2_source_frontier
            != slot.journal.binding.running_g2_source_frontier
        || prepared.summary().numerical_snapshot_digest
            != snapshot
                .statistics
                .snapshot_binding()
                .map_err(SharedRidgeCellErrorV1::from)?
                .0
    {
        return Err(Error::Binding("detached fit numerical input"));
    }
    Ok(())
}

impl RegisteredRidgeReadoutOwnerV1<'_> {
    /// Capture a real g2 model and the full currently authorized dual closure.
    /// No owner borrow escapes. The monotonic timer starts before owner checks
    /// and is never reset by caller-supplied current time.
    /// After parent.take(), error/cancellation closes this consumer; early
    /// invalid budget, stale CAS or Busy leaves the healthy owner unchanged.
    #[allow(
        clippy::too_many_arguments,
        reason = "actual owners, source input, model CAS and budget"
    )]
    pub async fn prepare_detached_descendant_readout_fit_v1(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        proposal_id: StableId,
        descendant: &DescendantRidgeReplayHostV2,
        mut prepared: PreparedDescendantRidgeInputV2,
        owner: &LearningArtifactOwnerService,
        budget: RidgeReadoutFitBudgetV1,
        now: u64,
    ) -> Result<DetachedRidgeReadoutFitV1, Error> {
        if budget.maximum_elapsed_micros == 0
            || budget.maximum_numeric_working_bytes < RESERVED_NUMERIC_WORKING_BYTES
        {
            return Err(RidgeReadoutFitErrorV1::Budget.into());
        }
        let started = Instant::now();
        self.require_training_g2(expected, owner, now)?;
        let permit = acquire_numeric_permit(self.identity.namespace_digest)?;
        let current = self.slot.version()?;
        let mut parent = self.slot.parent.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        require_input(&self.slot, &parent, descendant, &prepared)?;
        descendant
            .revalidate_descendant_ridge_sources_v2(
                &mut prepared,
                &mut parent,
                self.ledger,
                owner,
                now,
            )
            .await?;
        require_input(&self.slot, &parent, descendant, &prepared)?;
        let snapshot = prepared.snapshot()?;
        let statistics = snapshot.statistics.clone();
        let anchor = snapshot.anchor.clone();
        let deployed = parent.head.clone();
        let regularization_q24 = parent.source.profile.regularization_q24();
        self.require_native_scope(owner, now)?;
        self.slot.journal.reserve(0)?;
        if micros(started)? > budget.maximum_elapsed_micros {
            return Err(RidgeReadoutFitErrorV1::Deadline.into());
        }
        let capture = Capture {
            registration: self.identity.clone(),
            registered_version: expected.clone(),
            binding: RidgeReadoutFitBindingV1 {
                proposal_id,
                deployed: self.slot.journal.binding.clone(),
                expected_version: current,
                input: prepared.summary().clone(),
                budget,
            },
            prepared,
            profile: parent.source.profile.clone(),
            parent_manifest: parent.manifest.clone(),
            genesis_manifest: parent.genesis_manifest.clone(),
            started,
        };
        self.slot.parent = Some(parent);
        Ok(DetachedRidgeReadoutFitV1 {
            capture,
            statistics,
            anchor,
            deployed,
            regularization_q24,
            permit,
        })
    }

    /// Reacquire the actual owner, accepting an authenticated old inference
    /// prefix but never a changed model/epoch, foreign owner or pending call.
    /// Both source closures are reread before and after numerical identity
    /// checks. This creates a fitted candidate only; C4/C5 still own publish/adopt.
    /// An error or cancellation after parent.take() closes the consumer.
    pub async fn complete_detached_descendant_readout_fit_v1(
        &mut self,
        expected: &RegisteredRidgeReadoutVersionV1,
        computed: ComputedRidgeReadoutFitV1,
        descendant: &DescendantRidgeReplayHostV2,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<RidgeReadoutFittedCandidateV1, Error> {
        let ComputedRidgeReadoutFitV1 {
            mut capture,
            fit,
            numeric_elapsed_micros,
        } = computed;
        self.require_training_g2(expected, owner, now)?;
        if self.identity != capture.registration || *expected != capture.registered_version {
            return Err(Error::Binding(
                "detached fit registered owner/model capture",
            ));
        }
        let current = self.slot.version()?;
        self.slot
            .require_publication_capture(&current, &capture.binding)?;
        if micros(capture.started)? > capture.binding.budget.maximum_elapsed_micros {
            return Err(RidgeReadoutFitErrorV1::Deadline.into());
        }
        let mut parent = self.slot.parent.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        require_input(&self.slot, &parent, descendant, &capture.prepared)?;
        descendant
            .revalidate_descendant_ridge_sources_v2(
                &mut capture.prepared,
                &mut parent,
                self.ledger,
                owner,
                now,
            )
            .await?;
        let snapshot = capture.prepared.snapshot()?;
        if parent.source.profile != capture.profile
            || parent.manifest != capture.parent_manifest
            || parent.genesis_manifest != capture.genesis_manifest
            || capture.prepared.summary() != &capture.binding.input
            || fit.deployed_head_digest() != parent.head_digest()
            || fit.anchor_head_digest() != snapshot.anchor.head_digest()
            || fit.numeric_snapshot_digest() != capture.binding.input.numerical_snapshot_digest
            || fit.numeric_snapshot_bytes()
                != snapshot
                    .statistics
                    .snapshot_binding()
                    .map_err(SharedRidgeCellErrorV1::from)?
                    .1
            || fit.regularization_q24() != parent.source.profile.regularization_q24()
        {
            return Err(Error::Binding("detached fit completed numerical identity"));
        }
        descendant
            .revalidate_descendant_ridge_sources_v2(
                &mut capture.prepared,
                &mut parent,
                self.ledger,
                owner,
                now,
            )
            .await?;
        require_input(&self.slot, &parent, descendant, &capture.prepared)?;
        self.require_native_scope(owner, now)?;
        self.slot
            .require_publication_capture(&current, &capture.binding)?;
        let validated_operation_elapsed_micros = micros(capture.started)?;
        if validated_operation_elapsed_micros > capture.binding.budget.maximum_elapsed_micros {
            return Err(RidgeReadoutFitErrorV1::Deadline.into());
        }
        let result = RidgeReadoutFittedCandidateV1 {
            binding: capture.binding,
            fit,
            prepared: capture.prepared,
            profile: capture.profile,
            parent_manifest: capture.parent_manifest,
            genesis_manifest: capture.genesis_manifest,
            cost: RidgeReadoutFitCostV1 {
                numeric_elapsed_micros,
                validated_operation_elapsed_micros,
                reserved_numeric_working_bytes: RESERVED_NUMERIC_WORKING_BYTES,
            },
        };
        self.slot.parent = Some(parent);
        Ok(result)
    }
}
