//! Dedicated derived-model Evaluation; no ParentUse or ordinary shadow escapes.
//! New input/label-body purposes and independent sampling are separate obligations.
use super::*;
use crate::CellHeadEvaluationEntryV1;
use crate::CellHeadEvaluationPhaseV1;
use crate::HostCurrentCutMemoryErrorV1;
use codex_hepta_types::AuthorityPosture;
use std::time::Instant;

#[path = "cell_head_baseline_evaluation.rs"]
mod baseline;
pub use baseline::CellHeadBaselineEvaluationAdmissionV1;
pub use baseline::CellHeadBaselineEvaluationAttemptV1;
pub use baseline::CellHeadBaselineEvaluationShadowV1;
pub use baseline::CompletedCellHeadBaselineEvaluationV1;
pub use baseline::PublishedCellHeadBaselineEvaluationV1;

/// Recovered original completion description under the distinct live purpose.
pub struct CompletedCellHeadEvaluationV1 {
    candidate: CompletedCellHeadPublicationV1,
    descriptor: SourceDescriptor,
}

/// Actual original ACK; there is no conversion to a ParentUse published handle.
pub struct PublishedCellHeadEvaluationV1 {
    published: PublishedCellHeadArtifactV1,
    descriptor: SourceDescriptor,
}

impl CompletedCellHeadEvaluationV1 {
    /// Reconstruct descriptions from the real original completed journal.
    /// All source purposes already come from the current Evaluation entry.
    pub fn read_completed<W: AnchorWitnessStore>(
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        request: &CellUpdateRequestV1,
        pins: CellHeadPublicationPinsV1,
        source: &CellHeadEvaluationEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        original_baseline: &LearningArtifactPublishRequestV1,
        clock: &dyn AuthorityClock,
    ) -> Result<Self, Error> {
        source.check_current().map_err(Error::Evaluation)?;
        journal.with_completed_readback(request, |usage, completion| {
            let mut candidate =
                CompletedCellHeadPublicationV1::from_completion(pins, request, usage, completion)?;
            source
                .require_completed(
                    candidate.binding.spec.artifact_digest,
                    candidate.binding.binding_digest,
                    candidate.use_digest,
                )
                .map_err(Error::Evaluation)?;
            let descriptor = source.origin().descriptor.clone();
            descriptor.require_candidate(&candidate)?;
            if usage.inputs().binding.spec.artifact_digest.into_array()
                != descriptor.parent_artifact
                || usage.inputs().binding.binding_digest.into_array() != descriptor.parent_binding
            {
                return Err(Error::Binding("Evaluation recovered original parent"));
            }
            let baseline = candidate
                .pins
                .predecessor_closure
                .iter()
                .find(|v| v.manifest_digest.into_array() == descriptor.baseline.manifest_digest)
                .ok_or(Error::Binding("Evaluation recovered fixed baseline"))?;
            if source_authority_seed::verify_baseline(
                owner,
                original_baseline,
                baseline,
                clock,
                source.current_head(),
            )? != descriptor.baseline
            {
                return Err(Error::Binding("Evaluation original baseline ACK changed"));
            }
            candidate.source_authority_root = Some(descriptor.root()?);
            source.check_current().map_err(Error::Evaluation)?;
            Ok(Self {
                candidate,
                descriptor,
            })
        })?
    }

    /// Read the actual original durable child ACK. No re-publish or new grant.
    pub fn read_current_publication(
        self,
        source: &CellHeadEvaluationEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        original: &LearningArtifactPublishRequestV1,
        clock: &dyn AuthorityClock,
    ) -> Result<PublishedCellHeadEvaluationV1, Error> {
        if self.descriptor != source.origin().descriptor {
            return Err(Error::Binding("Evaluation recovery complete descriptor"));
        }
        source
            .require_completed(
                self.candidate.binding.spec.artifact_digest,
                self.candidate.binding.binding_digest,
                self.candidate.use_digest,
            )
            .map_err(Error::Evaluation)?;
        let published = self.candidate.read_acknowledged_checked(
            owner,
            original,
            source.current_head(),
            clock,
            || source.check_current().map_err(Error::Evaluation),
        )?;
        source
            .require_publication(&parent_use::identity(&published)?)
            .map_err(Error::Evaluation)?;
        Ok(PublishedCellHeadEvaluationV1 {
            published,
            descriptor: self.descriptor,
        })
    }
}

impl PublishedCellHeadEvaluationV1 {
    pub fn load_shadow(
        self,
        source: &CellHeadEvaluationEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        clock: &dyn AuthorityClock,
    ) -> Result<CellHeadEvaluationShadowV1, Error> {
        source
            .require_publication(&parent_use::identity(&self.published)?)
            .map_err(Error::Evaluation)?;
        if self.descriptor != source.origin().descriptor {
            return Err(Error::Binding("Evaluation complete load descriptor"));
        }
        let shadow = self.published.load_shadow_checked(
            owner,
            snapshot,
            payload,
            clock,
            Some(source.current_head()),
            || source.check_current().map_err(Error::Evaluation),
        )?;
        Ok(CellHeadEvaluationShadowV1 {
            shadow,
            descriptor: self.descriptor,
            attempted_evaluations: 0,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadEvaluationAdmissionV1 {
    pub selected: CellHeadShadowAdmissionV1,
    pub source_authority_root: Digest32,
    pub current_source_lease_digests: [Digest32; 2],
    pub evaluation_attempt_digest: Digest32,
    pub phase: CellHeadEvaluationPhaseV1,
    pub phase_work_digest: Digest32,
}
#[derive(Debug)]
pub struct CellHeadEvaluationAttemptV1<T> {
    pub admission: CellHeadEvaluationAdmissionV1,
    pub outcome: T,
    pub source_postcheck: Result<(), HostCurrentCutMemoryErrorV1>,
    pub artifact_postcheck: Result<(), Error>,
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
    pub candidate_adopted: bool,
}

/// Exact descriptive evaluation pins, never a live source grant.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadEvaluationReadRequestV1 {
    pub artifact_digest: Digest32,
    pub binding_digest: Digest32,
    pub evaluation_attempt_digest: Digest32,
    pub phase: CellHeadEvaluationPhaseV1,
    pub phase_work_digest: Digest32,
}

/// Borrowed numerical data for this bounded synchronous Evaluation callback.
/// This type cannot enter a ParentUse API or create ModelUpdate authority.
pub struct CurrentCellHeadEvaluationV1<'a> {
    artifact: &'a CellHeadArtifactV1,
    binding: &'a CellActionHeadBindingV1,
}
impl CurrentCellHeadEvaluationV1<'_> {
    pub fn artifact(&self) -> &CellHeadArtifactV1 {
        self.artifact
    }
    pub fn binding(&self) -> &CellActionHeadBindingV1 {
        self.binding
    }
}

/// The ordinary shadow stays private. No ParentUse method escapes.
pub struct CellHeadEvaluationShadowV1 {
    shadow: CellHeadPublishedShadowV1,
    descriptor: SourceDescriptor,
    attempted_evaluations: u64,
}
impl CellHeadEvaluationShadowV1 {
    pub fn binding(&self) -> &CellActionHeadBindingV1 {
        self.shadow.binding()
    }

    /// Persist the host admission before numerical access. This is not a grade
    /// or a one-use panel receipt; those remain the real panel owner's job.
    /// Retain all outer source postchecks even when this callback succeeded.
    pub fn with_evaluation<T>(
        &mut self,
        source: &CellHeadEvaluationEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &CellHeadEvaluationReadRequestV1,
        persist_admission: impl FnOnce(&CellHeadEvaluationAdmissionV1) -> Result<(), Error>,
        consume: impl FnOnce(CurrentCellHeadEvaluationV1<'_>) -> T,
    ) -> Result<CellHeadEvaluationAttemptV1<T>, Error> {
        let started = Instant::now();
        let mut cache = self
            .shadow
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        let candidate = &self.shadow.published.candidate;
        let root = self.descriptor.root()?;
        if self.descriptor != source.origin().descriptor
            || candidate.source_authority_root != Some(root)
            || request.artifact_digest != candidate.binding.spec.artifact_digest
            || request.binding_digest != candidate.binding.binding_digest
            || request.evaluation_attempt_digest != source.request().evaluation_attempt_digest
            || request.phase != source.request().phase
            || request.phase_work_digest != source.request().phase_work_digest
        {
            return Err(Error::Binding(
                "Evaluation selected bytes/work/complete sources",
            ));
        }
        source
            .require_publication(&parent_use::identity(&self.shadow.published)?)
            .map_err(Error::Evaluation)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.shadow
            .published
            .require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head() {
            return Err(Error::Binding("Evaluation exact selected CURRENT"));
        }
        let leases = source.lease_digests();
        let admission = CellHeadEvaluationAdmissionV1 {
            selected: CellHeadShadowAdmissionV1 {
                artifact_digest: request.artifact_digest,
                binding_digest: request.binding_digest,
                request_digest: Digest32::of_parts(&[
                    b"hepta.cell-head.derived-evaluation-read.v1",
                    root.as_array(),
                    request.artifact_digest.as_array(),
                    request.binding_digest.as_array(),
                    request.evaluation_attempt_digest.as_array(),
                    request.phase.operation().as_bytes(),
                    request.phase_work_digest.as_array(),
                    leases[0].as_array(),
                    leases[1].as_array(),
                ]),
                source_use_digest: candidate.use_digest,
                registry_head_digest: current.receipt().head_digest,
                registry_witness_digest: current.witness_digest(),
                artifact_owner_trust_digest: current.trust_digest(),
            },
            source_authority_root: root,
            current_source_lease_digests: leases,
            evaluation_attempt_digest: request.evaluation_attempt_digest,
            phase: request.phase,
            phase_work_digest: request.phase_work_digest,
        };
        cache.with_current(current, |_| ())?;
        persist_admission(&admission)?;
        source.check_current().map_err(Error::Evaluation)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.shadow
            .published
            .require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head()
            || current.witness_digest() != admission.selected.registry_witness_digest
        {
            return Err(Error::Binding(
                "Evaluation CURRENT changed during admission",
            ));
        }
        let next = self
            .attempted_evaluations
            .checked_add(1)
            .ok_or(Error::Binding("Evaluation callback counter exhausted"))?;
        let outcome = cache.with_current(current, |bytes| {
            source.check_current().map_err(Error::Evaluation)?;
            if bytes != candidate.payload {
                return Err(Error::Binding("Evaluation selected payload differs"));
            }
            self.attempted_evaluations = next;
            Ok::<_, Error>(consume(CurrentCellHeadEvaluationV1 {
                artifact: &candidate.artifact,
                binding: &candidate.binding,
            }))
        })??;
        let source_postcheck = source.check_current();
        let artifact_postcheck = (|| {
            let now = clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            self.shadow
                .published
                .require_current(owner, &current, now)?;
            if current.receipt().head_digest != source.current_head() {
                return Err(Error::Binding("Evaluation final CURRENT pin changed"));
            }
            cache.with_current(current, |_| ())?;
            Ok(())
        })();
        if source_postcheck.is_ok() && artifact_postcheck.is_ok() {
            self.shadow.cache = Some(cache);
        }
        Ok(CellHeadEvaluationAttemptV1 {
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
