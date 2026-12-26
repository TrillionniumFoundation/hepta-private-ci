//! Exact three-owner work preparation and one original strict gen4 fit.
use super::*;
use crate::CellHeadSourceAuthorityParentReplayEntryV1;
use crate::CellHeadSourceAuthorityPreparationReplayEntryV1;
use crate::CellHeadSourceAuthorityUseRequestV1;
use crate::CellHeadSourceSetModelUpdateLeaseV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_neuron::CellHeadSourceSetTrainingPreviewV1;
use codex_hepta_neuron::CellHeadTrainingCompletionV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_neuron::CellHeadUpdateLearnerV1;

/// Private data from the exact current tagged parent and actual fresh strict fit.
/// No Clone/Deserialize/authority constructor; later publication rechecks owners.
#[derive(Debug)]
pub struct CellHeadSourceAuthoritySuccessorSeedV1 {
    parent: SourceDescriptor,
    parent_publication: CellHeadParentUsePublicationIdentityV1,
    parent_manifest: [u8; 32],
    fresh: SourceDomain,
    completed_work: [u8; 32],
}
#[derive(Debug)]
pub struct CellHeadSourceAuthorityPreparedSuccessorV1 {
    origin: CellHeadSourceAuthorityOriginV1,
    parent_request: CellHeadSourceAuthorityUseRequestV1,
    preview: CellHeadSourceSetTrainingPreviewV1,
    preparation_intent: Digest32,
    preparation_lease_digests: [Digest32; 2],
}
impl CellHeadSourceAuthorityPreparedSuccessorV1 {
    pub fn preview(&self) -> &CellHeadSourceSetTrainingPreviewV1 {
        &self.preview
    }
    pub fn parent_use_request(&self) -> &CellHeadSourceAuthorityUseRequestV1 {
        &self.parent_request
    }
    pub fn preparation_intent(&self) -> Digest32 {
        self.preparation_intent
    }
    pub fn preparation_lease_digests(&self) -> [Digest32; 2] {
        self.preparation_lease_digests
    }
    pub fn parent_use_bindings(
        &self,
    ) -> Result<[AuthorityLeaseBinding; 2], HostCurrentCutMemoryErrorV1> {
        if self.parent_request.successor_work_digest != self.preview.digest() {
            return Err(HostCurrentCutMemoryErrorV1::Invalid(
                "aggregate prepared work differs",
            ));
        }
        crate::cell_head_source_authority_use_bindings_v1(
            &CellHeadSourceAuthorityPreviewV1 {
                origin: self.origin.clone(),
            },
            &self.parent_request,
        )
    }
}
impl CellHeadSourceAuthorityShadowV1 {
    pub fn prepare_successor(
        &mut self,
        pair: &CellHeadSourceAuthorityPreparationReplayEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &crate::CellHeadParentPreparationReadRequestV1,
        persist_admission: impl FnOnce(
            &CellHeadSourceAuthorityPreparationAdmissionV1,
        ) -> Result<(), Error>,
        make_preview: impl FnOnce(
            CurrentCellHeadParentV1<'_>,
        )
            -> Result<CellHeadSourceSetTrainingPreviewV1, CellHeadTrainingErrorV1>,
    ) -> Result<
        CellHeadSourceAuthorityPreparationAttemptV1<
            Result<CellHeadSourceAuthorityPreparedSuccessorV1, CellHeadTrainingErrorV1>,
        >,
        Error,
    > {
        pair.check_current()?;
        let selected_parent = self.shadow.published.candidate.artifact.clone();
        let selected_binding = self.shadow.published.candidate.binding.clone();
        self.with_parent_preparation(
            pair.preparation(),
            owner,
            clock,
            request,
            persist_admission,
            |current| {
                pair.check_current()
                    .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
                let preview = make_preview(current)?;
                pair.fresh().require_training_preview(&preview)?;
                if preview.inputs().parent != selected_parent
                    || preview.inputs().binding != selected_binding
                {
                    return Err(CellHeadTrainingErrorV1::ContextMismatch);
                }
                let origin = pair.preparation().origin().clone();
                let parent_request = pair
                    .preparation()
                    .successor_request(preview.digest())
                    .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
                pair.check_current()
                    .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
                Ok(CellHeadSourceAuthorityPreparedSuccessorV1 {
                    origin,
                    parent_request,
                    preview,
                    preparation_intent: pair.preparation().intent(),
                    preparation_lease_digests: pair.preparation().lease_digests(),
                })
            },
        )
    }

    pub fn run_prepared_successor<W: AnchorWitnessStore>(
        &mut self,
        prepared: CellHeadSourceAuthorityPreparedSuccessorV1,
        pair: &CellHeadSourceAuthorityParentReplayEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        learner: &mut CellHeadUpdateLearnerV1<'_>,
        model: &CellHeadSourceSetModelUpdateLeaseV1,
        persist_admission: impl FnOnce(&CellHeadSourceAuthorityAdmissionV1) -> Result<(), Error>,
    ) -> Result<
        CellHeadSourceAuthorityParentAttemptV1<
            Result<
                (
                    CellHeadTrainingCompletionV1,
                    CellHeadSourceAuthoritySuccessorSeedV1,
                ),
                CellHeadTrainingErrorV1,
            >,
        >,
        Error,
    > {
        pair.check_current()?;
        if pair.parent().origin() != &prepared.origin
            || pair.parent().current_head() != prepared.parent_request.required_current_head
            || pair.parent().work() != prepared.preview.digest()
            || prepared.parent_request.successor_work_digest != prepared.preview.digest()
        {
            return Err(Error::Binding(
                "aggregate prepared origin/current/work differs",
            ));
        }
        let parent_manifest = self.shadow.published.manifest.manifest_digest.into_array();
        let parent_publication = parent_use::identity(&self.shadow.published)?;
        let parent_descriptor = self.descriptor.clone();
        let request = CellHeadParentReadRequestV1 {
            artifact_digest: prepared.preview.inputs().binding.spec.artifact_digest,
            binding_digest: prepared.preview.inputs().binding.binding_digest,
            successor_work_digest: prepared.preview.digest(),
        };
        self.with_parent(
            pair.parent(),
            owner,
            clock,
            &request,
            persist_admission,
            |current| {
                pair.check_current()
                    .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
                if current.artifact() != &prepared.preview.inputs().parent
                    || current.binding() != &prepared.preview.inputs().binding
                {
                    return Err(CellHeadTrainingErrorV1::ContextMismatch);
                }
                pair.fresh().require_training_preview(&prepared.preview)?;
                let actual = journal.preview(
                    learner,
                    &prepared.preview.inputs().request,
                    current.binding(),
                )?;
                if actual != prepared.preview {
                    return Err(CellHeadTrainingErrorV1::ContextMismatch);
                }
                let seed = CellHeadSourceAuthoritySuccessorSeedV1 {
                    parent: parent_descriptor,
                    parent_publication,
                    parent_manifest,
                    fresh: SourceDomain {
                        owner: pair
                            .fresh_source_owner()
                            .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?,
                        sources: pair.fresh().parent_use_origin()?,
                    },
                    completed_work: prepared.preview.digest().into_array(),
                };
                pair.check_current()
                    .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
                let mut authorization = pair.fresh().authorization(model);
                let completion = journal
                    .admit(
                        learner,
                        &prepared.preview.inputs().request,
                        current.binding(),
                        &mut authorization,
                    )?
                    .run()?;
                Ok((completion, seed))
            },
        )
    }
}

#[path = "cell_head_source_authority_three.rs"]
mod three;
pub use three::CellHeadThreeSourceAuthorityAdmissionV1;
pub use three::CellHeadThreeSourceAuthorityOriginV1;
pub use three::CellHeadThreeSourceAuthorityParentAttemptV1;
pub use three::CellHeadThreeSourceAuthorityPreviewV1;
pub use three::CellHeadThreeSourceAuthorityShadowV1;
pub use three::CompletedCellHeadThreeSourceAuthorityV1;
pub use three::PublishedCellHeadThreeSourceAuthorityV1;
