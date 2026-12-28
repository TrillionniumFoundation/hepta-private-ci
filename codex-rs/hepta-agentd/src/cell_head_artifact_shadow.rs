//! Per-use current-owner protection for a published dense shadow readout.
//! This is not a live-policy selector or an effect dispatch adapter.

use super::CellHeadPublicationSourceV1;
use super::Error;
use super::PublishedCellHeadArtifactV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellActionHeadAttemptV1;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_neuron::CellActionHeadPortV1;
use codex_hepta_neuron::CellActionHeadRequestV1;
use codex_hepta_neuron::CellActivationIdentityEncoderV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_neuron::FrozenCellActionHeadV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::time::Instant;

/// Data that the hosting attempt journal must durably admit before execution.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadShadowAdmissionV1 {
    pub artifact_digest: Digest32,
    pub binding_digest: Digest32,
    pub request_digest: Digest32,
    pub source_use_digest: Digest32,
    pub registry_head_digest: Digest32,
    pub registry_witness_digest: Digest32,
    pub artifact_owner_trust_digest: Digest32,
}

/// Preserve the numerical result even if a later current check refuses reuse.
/// The outer Memory consumer's separate source_postcheck remains mandatory.
#[derive(Debug)]
pub struct CellHeadShadowAttemptV1 {
    pub admission: CellHeadShadowAdmissionV1,
    pub numerical: CellActionHeadAttemptV1,
    pub source_postcheck: Result<(), CellHeadTrainingErrorV1>,
    pub artifact_postcheck: Result<(), Error>,
    /// Begins before current-source validation; excludes the outer Memory entry.
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
    pub candidate_adopted: bool,
}

pub struct CellHeadPublishedShadowV1 {
    pub(super) published: PublishedCellHeadArtifactV1,
    pub(super) model: FrozenCellActionHeadV1<CellActivationIdentityEncoderV1>,
    pub(super) cache: Option<RevalidatingCandidate>,
    pub(super) attempted_executions: u64,
    pub(super) attempted_parent_reads: u64,
}

impl CellHeadPublishedShadowV1 {
    pub fn binding(&self) -> &CellActionHeadBindingV1 {
        self.model.binding()
    }

    /// Descriptive counter of actual numerical callback entries, not authority.
    pub fn attempted_executions(&self) -> u64 {
        self.attempted_executions
    }

    /// The embedding must fsync admission in its original attempt journal, retain
    /// the entire returned result and outer Memory postcheck, and reconcile an
    /// interrupted call by that original identity. This adapter does not invent
    /// a durable retry registry or authorize caller effects.
    ///
    /// Any source/current/admission failure closes this instance. Reloading
    /// requires current original Memory and the real Artifact owner again.
    pub fn execute<W: AnchorWitnessStore>(
        &mut self,
        source: &mut CellHeadPublicationSourceV1<'_, '_, W>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &CellActionHeadRequestV1,
        persist_admission: impl FnOnce(&CellHeadShadowAdmissionV1) -> Result<(), Error>,
    ) -> Result<CellHeadShadowAttemptV1, Error> {
        let started = Instant::now();
        let mut candidate = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        self.published.candidate.require_source(source)?;
        let request_digest = request.digest_for(self.model.binding())?;
        let now = clock.now_unix_ms()? / 1000;
        let current: VerifiedCurrentRegistryViewV1 = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        let admission = CellHeadShadowAdmissionV1 {
            artifact_digest: self.published.candidate.binding.spec.artifact_digest,
            binding_digest: self.model.binding().binding_digest,
            request_digest,
            source_use_digest: self.published.candidate.use_digest,
            registry_head_digest: current.receipt().head_digest,
            registry_witness_digest: current.witness_digest(),
            artifact_owner_trust_digest: current.trust_digest(),
        };
        // Refuse an ineligible current payload before persisting an intent.
        candidate.with_current(current, now, |_| ())?;
        persist_admission(&admission)?;
        // Actual admission I/O cannot extend either original authority window.
        source.replay.check_current()?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != admission.registry_head_digest
            || current.witness_digest() != admission.registry_witness_digest
        {
            return Err(Error::Binding("Artifact CURRENT changed during admission"));
        }
        let next = self
            .attempted_executions
            .checked_add(1)
            .ok_or(Error::Binding("shadow execution counter exhausted"))?;
        let numerical = candidate.with_current(current, now, |_| {
            // Artifact I/O/verification cannot extend the live Memory window.
            source.replay.check_current()?;
            self.attempted_executions = next;
            Ok::<_, CellHeadTrainingErrorV1>(self.model.execute(request))
        })??;
        let source_postcheck = source.replay.check_current();
        let artifact_postcheck = (|| {
            let now = clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            self.published.require_current(owner, &current, now)?;
            candidate.with_current(current, now, |_| ())?;
            Ok(())
        })();
        if source_postcheck.is_ok() && artifact_postcheck.is_ok() {
            self.cache = Some(candidate);
        }
        Ok(CellHeadShadowAttemptV1 {
            admission,
            numerical,
            source_postcheck,
            artifact_postcheck,
            elapsed_nanos: started.elapsed().as_nanos(),
            authority: AuthorityPosture::DENY_ALL,
            candidate_adopted: false,
        })
    }
}
