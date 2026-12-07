//! Actual original gen2 strict completion/ACK under the independent baseline grant.
//! No new ParentUse seed, ordinary shadow or evaluation-data right is exported.
use super::*;
use crate::CellHeadPairedEvaluationEntryV1;

pub struct CompletedCellHeadBaselineEvaluationV1 {
    candidate: CompletedCellHeadPublicationV1,
    descriptor: SourceDescriptor,
}
pub struct PublishedCellHeadBaselineEvaluationV1 {
    published: PublishedCellHeadArtifactV1,
    descriptor: SourceDescriptor,
}

impl CompletedCellHeadBaselineEvaluationV1 {
    pub fn read_completed<W: AnchorWitnessStore>(
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        original_work: &CellUpdateRequestV1,
        pins: CellHeadPublicationPinsV1,
        source: &CellHeadPairedEvaluationEntryV1<'_, '_>,
        owner: &LearningArtifactOwnerService,
        original_genesis: &LearningArtifactPublishRequestV1,
        clock: &dyn AuthorityClock,
    ) -> Result<Self, Error> {
        source.check_current().map_err(Error::Evaluation)?;
        journal.with_completed_readback(original_work, |usage, completion| {
            let candidate = CompletedCellHeadPublicationV1::from_completion(
                pins,
                original_work,
                usage,
                completion,
            )?;
            source
                .require_baseline_completed(
                    candidate.binding.spec.artifact_digest,
                    candidate.binding.binding_digest,
                    candidate.use_digest,
                )
                .map_err(Error::Evaluation)?;
            let descriptor = source.origin().descriptor.clone();
            if candidate.artifact.head().generation().get() != 2
                || candidate.pins.predecessor_closure.len() != 1
                || candidate.source_authority_root.is_some()
                || candidate.binding.spec.artifact_digest.into_array() != descriptor.parent_artifact
                || candidate.binding.binding_digest.into_array() != descriptor.parent_binding
            {
                return Err(Error::Binding(
                    "Evaluation original single-source gen2 comparator",
                ));
            }
            let genesis = &candidate.pins.predecessor_closure[0];
            if usage
                .inputs()
                .parent
                .to_bytes()
                .map_err(|_| Error::Binding("Evaluation original baseline parent bytes"))?
                != original_genesis.payload
                || usage.inputs().binding.binding_digest != genesis.manifest.compatibility_digest
                || usage.inputs().binding.spec.artifact_digest != genesis.manifest.bytes_digest
                || genesis.manifest.producer_id != usage.owners().training_owner_id
                || genesis.manifest_digest.into_array() != descriptor.baseline.manifest_digest
            {
                return Err(Error::Binding(
                    "Evaluation exact original gen2 strict usage/genesis",
                ));
            }
            if source_authority_seed::verify_baseline(
                owner,
                original_genesis,
                genesis,
                clock,
                source.current_head(),
            )? != descriptor.baseline
            {
                return Err(Error::Binding(
                    "Evaluation original gen1 ACK/storage/trust changed",
                ));
            }
            source.check_current().map_err(Error::Evaluation)?;
            Ok(Self {
                candidate,
                descriptor,
            })
        })?
    }

    pub fn read_current_publication(
        self,
        source: &CellHeadPairedEvaluationEntryV1<'_, '_>,
        owner: &LearningArtifactOwnerService,
        original: &LearningArtifactPublishRequestV1,
        clock: &dyn AuthorityClock,
    ) -> Result<PublishedCellHeadBaselineEvaluationV1, Error> {
        if self.descriptor != source.origin().descriptor
            || original
                .admission
                .validated_manifest
                .manifest_digest
                .into_array()
                != self.descriptor.first_manifest
        {
            return Err(Error::Binding("Evaluation exact inherited gen2 manifest"));
        }
        source
            .require_baseline_completed(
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
        // matches_completion alone omits publication_digest. Compare the full
        // actual ACK/storage/trust/ancestry identity after the original read.
        source
            .require_baseline_publication(&parent_use::identity(&published)?)
            .map_err(Error::Evaluation)?;
        if published.manifest.manifest_digest.into_array() != self.descriptor.first_manifest {
            return Err(Error::Binding(
                "Evaluation actual inherited publication differs",
            ));
        }
        Ok(PublishedCellHeadBaselineEvaluationV1 {
            published,
            descriptor: self.descriptor,
        })
    }
}

impl PublishedCellHeadBaselineEvaluationV1 {
    pub fn load_shadow(
        self,
        source: &CellHeadPairedEvaluationEntryV1<'_, '_>,
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        clock: &dyn AuthorityClock,
    ) -> Result<CellHeadBaselineEvaluationShadowV1, Error> {
        source
            .require_baseline_publication(&parent_use::identity(&self.published)?)
            .map_err(Error::Evaluation)?;
        if self.descriptor != source.origin().descriptor {
            return Err(Error::Binding(
                "Evaluation complete comparator load descriptor",
            ));
        }
        let shadow = self.published.load_shadow_checked(
            owner,
            snapshot,
            payload,
            clock,
            Some(source.current_head()),
            || source.check_current().map_err(Error::Evaluation),
        )?;
        Ok(CellHeadBaselineEvaluationShadowV1 {
            shadow,
            descriptor: self.descriptor,
            attempted_evaluations: 0,
        })
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadBaselineEvaluationAdmissionV1 {
    pub selected: CellHeadShadowAdmissionV1,
    pub source_authority_root: Digest32,
    /// Candidate A, candidate B, then the independently issued comparator A.
    pub current_source_lease_digests: [Digest32; 3],
    pub evaluation_attempt_digest: Digest32,
    pub phase: CellHeadEvaluationPhaseV1,
    pub phase_work_digest: Digest32,
}
#[derive(Debug)]
pub struct CellHeadBaselineEvaluationAttemptV1<T> {
    pub admission: CellHeadBaselineEvaluationAdmissionV1,
    pub outcome: T,
    pub source_postcheck: Result<(), HostCurrentCutMemoryErrorV1>,
    pub artifact_postcheck: Result<(), Error>,
    pub elapsed_nanos: u128,
    pub authority: AuthorityPosture,
    pub candidate_adopted: bool,
}

pub struct CellHeadBaselineEvaluationShadowV1 {
    shadow: CellHeadPublishedShadowV1,
    descriptor: SourceDescriptor,
    attempted_evaluations: u64,
}
impl CellHeadBaselineEvaluationShadowV1 {
    pub fn binding(&self) -> &CellActionHeadBindingV1 {
        self.shadow.binding()
    }

    pub fn with_evaluation<T>(
        &mut self,
        source: &CellHeadPairedEvaluationEntryV1<'_, '_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &CellHeadEvaluationReadRequestV1,
        persist_admission: impl FnOnce(&CellHeadBaselineEvaluationAdmissionV1) -> Result<(), Error>,
        consume: impl FnOnce(CurrentCellHeadEvaluationV1<'_>) -> T,
    ) -> Result<CellHeadBaselineEvaluationAttemptV1<T>, Error> {
        let started = Instant::now();
        let mut cache = self
            .shadow
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        let candidate = &self.shadow.published.candidate;
        let root = self.descriptor.root()?;
        if self.descriptor != source.origin().descriptor
            || candidate.source_authority_root.is_some()
            || request.artifact_digest != candidate.binding.spec.artifact_digest
            || request.binding_digest != candidate.binding.binding_digest
            || request.evaluation_attempt_digest != source.request().evaluation_attempt_digest
            || request.phase != source.request().phase
            || request.phase_work_digest != source.request().phase_work_digest
        {
            return Err(Error::Binding(
                "Evaluation selected comparator bytes/work/origins",
            ));
        }
        source
            .require_baseline_publication(&parent_use::identity(&self.shadow.published)?)
            .map_err(Error::Evaluation)?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.shadow
            .published
            .require_current(owner, &current, now)?;
        if current.receipt().head_digest != source.current_head() {
            return Err(Error::Binding("Evaluation comparator selected CURRENT"));
        }
        let leases = source.lease_digests();
        let admission = CellHeadBaselineEvaluationAdmissionV1 {
            selected: CellHeadShadowAdmissionV1 {
                artifact_digest: request.artifact_digest,
                binding_digest: request.binding_digest,
                request_digest: Digest32::of_parts(&[
                    b"hepta.cell-head.baseline-evaluation-read.v1",
                    root.as_array(),
                    request.artifact_digest.as_array(),
                    request.binding_digest.as_array(),
                    request.evaluation_attempt_digest.as_array(),
                    baseline_operation(source.request().phase).as_bytes(),
                    request.phase_work_digest.as_array(),
                    leases[0].as_array(),
                    leases[1].as_array(),
                    leases[2].as_array(),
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
                "Evaluation comparator CURRENT changed in admission",
            ));
        }
        let next = self
            .attempted_evaluations
            .checked_add(1)
            .ok_or(Error::Binding(
                "Evaluation comparator callback counter exhausted",
            ))?;
        let outcome = cache.with_current(current, |bytes| {
            source.check_current().map_err(Error::Evaluation)?;
            if bytes != candidate.payload {
                return Err(Error::Binding("Evaluation comparator payload differs"));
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
                return Err(Error::Binding(
                    "Evaluation comparator final CURRENT changed",
                ));
            }
            cache.with_current(current, |_| ())?;
            Ok(())
        })();
        if source_postcheck.is_ok() && artifact_postcheck.is_ok() {
            self.shadow.cache = Some(cache);
        }
        Ok(CellHeadBaselineEvaluationAttemptV1 {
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

fn baseline_operation(phase: CellHeadEvaluationPhaseV1) -> &'static str {
    match phase {
        CellHeadEvaluationPhaseV1::PreparePanel => "cell.head.baseline-evaluation.prepare.v1",
        CellHeadEvaluationPhaseV1::ExecutePanel => "cell.head.baseline-evaluation.execute.v1",
    }
}
