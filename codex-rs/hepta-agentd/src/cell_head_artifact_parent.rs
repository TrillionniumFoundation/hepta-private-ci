//! Scoped parent reads for the next numerical CellHead update.
//! Source grants, publication ancestry and Artifact CURRENT are checked per use.
//! This read does not issue a ModelUpdate lease, select a policy or adopt a model.

use super::CellHeadPublicationSourceV1;
use super::CellHeadPublishedShadowV1;
use super::CellHeadShadowAdmissionV1;
use super::Error;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::time::Instant;

/// Descriptive pins and the host's frozen successor work identity, not authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadParentReadRequestV1 {
    pub artifact_digest: Digest32,
    pub binding_digest: Digest32,
    pub successor_work_digest: Digest32,
}

/// A checked borrowed parent for one bounded synchronous numerical callback.
/// Any resulting candidate still needs its own ModelUpdate/publication route.
pub struct CurrentCellHeadParentV1<'a> {
    pub(super) artifact: &'a CellHeadArtifactV1,
    pub(super) binding: &'a CellActionHeadBindingV1,
}

impl CurrentCellHeadParentV1<'_> {
    pub fn artifact(&self) -> &CellHeadArtifactV1 {
        self.artifact
    }

    pub fn binding(&self) -> &CellActionHeadBindingV1 {
        self.binding
    }
}

/// Preserve an entered callback even if a later check refuses continued use.
/// The embedding must also retain the outer Memory consumer's postcheck.
#[derive(Debug)]
pub struct CellHeadParentReadAttemptV1<T> {
    pub admission: CellHeadShadowAdmissionV1,
    pub outcome: T,
    pub source_postcheck: Result<(), CellHeadTrainingErrorV1>,
    pub artifact_postcheck: Result<(), Error>,
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
    pub candidate_adopted: bool,
}

impl CellHeadPublishedShadowV1 {
    /// Descriptive callback count, separate from shadow inference executions.
    pub fn attempted_parent_reads(&self) -> u64 {
        self.attempted_parent_reads
    }

    /// Consume the published generation as a numerical parent without resetting
    /// to genesis. The host must fsync admission before the callback and preserve
    /// the entire attempt. A failed check permanently closes this loaded instance.
    ///
    /// The callback must be bounded and synchronous. It must not acquire another
    /// Memory owner or await while the original Memory consumer is locked.
    /// New source Replay and successor ModelUpdate authority remain mandatory.
    pub fn with_current_parent<W: AnchorWitnessStore, T>(
        &mut self,
        source: &mut CellHeadPublicationSourceV1<'_, '_, W>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &CellHeadParentReadRequestV1,
        persist_admission: impl FnOnce(&CellHeadShadowAdmissionV1) -> Result<(), Error>,
        consume: impl FnOnce(CurrentCellHeadParentV1<'_>) -> T,
    ) -> Result<CellHeadParentReadAttemptV1<T>, Error> {
        let started = Instant::now();
        let mut cache = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        let candidate = &self.published.candidate;
        if request.artifact_digest != candidate.binding.spec.artifact_digest
            || request.binding_digest != candidate.binding.binding_digest
            || request.successor_work_digest == Digest32::ZERO
        {
            return Err(Error::Binding("published parent or successor work pins"));
        }
        candidate.require_source(source)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        let admission = CellHeadShadowAdmissionV1 {
            artifact_digest: request.artifact_digest,
            binding_digest: request.binding_digest,
            request_digest: Digest32::of_parts(&[
                b"hepta.cell-head.current-parent-read.v1",
                request.artifact_digest.as_array(),
                request.binding_digest.as_array(),
                request.successor_work_digest.as_array(),
            ]),
            source_use_digest: candidate.use_digest,
            registry_head_digest: current.receipt().head_digest,
            registry_witness_digest: current.witness_digest(),
            artifact_owner_trust_digest: current.trust_digest(),
        };
        cache.with_current(current, now, |_| ())?;
        persist_admission(&admission)?;
        source.replay.check_current()?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.published.require_current(owner, &current, now)?;
        if current.receipt().head_digest != admission.registry_head_digest
            || current.witness_digest() != admission.registry_witness_digest
        {
            return Err(Error::Binding(
                "Artifact CURRENT changed during parent admission",
            ));
        }
        let next = self
            .attempted_parent_reads
            .checked_add(1)
            .ok_or(Error::Binding("parent read counter exhausted"))?;
        let outcome = cache.with_current(current, now, |bytes| {
            source.replay.check_current()?;
            if bytes != candidate.payload {
                return Err(Error::Binding("loaded parent payload differs"));
            }
            self.attempted_parent_reads = next;
            Ok::<_, Error>(consume(CurrentCellHeadParentV1 {
                artifact: &candidate.artifact,
                binding: &candidate.binding,
            }))
        })??;
        let source_postcheck = source.replay.check_current();
        let artifact_postcheck = (|| {
            let now = clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            self.published.require_current(owner, &current, now)?;
            cache.with_current(current, now, |_| ())?;
            Ok(())
        })();
        if source_postcheck.is_ok() && artifact_postcheck.is_ok() {
            self.cache = Some(cache);
        }
        Ok(CellHeadParentReadAttemptV1 {
            admission,
            outcome,
            source_postcheck,
            artifact_postcheck,
            elapsed_nanos: started.elapsed().as_nanos(),
            authority: AuthorityPosture::DENY_ALL,
            candidate_adopted: false,
        })
    }
}
