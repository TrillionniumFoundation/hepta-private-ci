//! Actual strict-work preparation and one consumed successor under joint rights.
use super::*;
use crate::CellHeadDerivedParentAttemptV1;
use crate::CellHeadParentPreparationAdmissionV1;
use crate::CellHeadParentPreparationAttemptV1;
use crate::CellHeadParentPreparationReadRequestV1;
use crate::CellHeadParentReplayEntryV1;
use crate::CellHeadParentUseAdmissionV1;
use crate::CellHeadParentUseOriginV1;
use crate::CellHeadParentUseRequestV1;
use crate::CellHeadPreparationReplayEntryV1;
use crate::CellHeadSourceSetModelUpdateLeaseV1;
use crate::HostCurrentCutMemoryErrorV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_neuron::CellHeadSourceSetTrainingPreviewV1;
use codex_hepta_neuron::CellHeadTrainingCompletionV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_neuron::CellHeadUpdateLearnerV1;

/// Data from actual bounded Prepare + fresh Replay + Artifact + strict journal.
/// Not Clone or Deserialize and never an issuer/capability. A later actual
/// administrator separately grants exact ParentUse and ModelUpdate, and the
/// real joint owner borrow revalidates all current facts before this is consumed.
#[derive(Debug)]
pub struct CellHeadPreparedSuccessorV1 {
    origin: CellHeadParentUseOriginV1,
    parent_request: CellHeadParentUseRequestV1,
    preview: CellHeadSourceSetTrainingPreviewV1,
    preparation_intent: Digest32,
    preparation_lease_digest: Digest32,
}
impl CellHeadPreparedSuccessorV1 {
    pub fn preview(&self) -> &CellHeadSourceSetTrainingPreviewV1 {
        &self.preview
    }
    pub fn parent_use_request(&self) -> &CellHeadParentUseRequestV1 {
        &self.parent_request
    }
    pub fn preparation_intent(&self) -> Digest32 {
        self.preparation_intent
    }
    pub fn preparation_lease_digest(&self) -> Digest32 {
        self.preparation_lease_digest
    }

    /// Proposal for the independent original-source administrator, not a lease.
    /// The exact work comes from the private original strict preview.
    pub fn parent_use_binding(&self) -> Result<AuthorityLeaseBinding, HostCurrentCutMemoryErrorV1> {
        if self.parent_request.successor_work_digest != self.preview.digest() {
            return Err(HostCurrentCutMemoryErrorV1::Invalid(
                "prepared actual work differs",
            ));
        }
        crate::cognitive_current_cut_host::derived_parent_use_binding(
            &self.origin,
            &self.parent_request,
        )
    }
}

impl CellHeadPublishedShadowV1 {
    /// Generate the strict preview inside both real source borrows and the
    /// actual selected Artifact read. The closure must call the original journal
    /// preview; its private type cannot be decoded from caller JSON. Preprocessing
    /// still requires current Prepare, not a future ModelUpdate.
    pub fn prepare_successor(
        &mut self,
        pair: &CellHeadPreparationReplayEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        request: &CellHeadParentPreparationReadRequestV1,
        persist_admission: impl FnOnce(&CellHeadParentPreparationAdmissionV1) -> Result<(), Error>,
        make_preview: impl FnOnce(
            CurrentCellHeadParentV1<'_>,
        )
            -> Result<CellHeadSourceSetTrainingPreviewV1, CellHeadTrainingErrorV1>,
    ) -> Result<
        CellHeadParentPreparationAttemptV1<
            Result<CellHeadPreparedSuccessorV1, CellHeadTrainingErrorV1>,
        >,
        Error,
    > {
        pair.check_current()?;
        let selected_parent = self.published.candidate.artifact.clone();
        let selected_binding = self.published.candidate.binding.clone();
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
                let origin = pair
                    .preparation()
                    .successor_origin()
                    .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
                let parent_request = pair
                    .preparation()
                    .successor_request(preview.digest())
                    .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
                pair.check_current()
                    .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
                Ok(CellHeadPreparedSuccessorV1 {
                    origin,
                    parent_request,
                    preview,
                    preparation_intent: pair.preparation().intent(),
                    preparation_lease_digest: pair.preparation().lease_digest(),
                })
            },
        )
    }

    /// Consume this exact private prepared work once into the original strict
    /// journal. Current old ParentUse and fresh Replay come from the actual
    /// ordered pair, not independently supplied entries. Fresh nested source and
    /// ModelUpdate checks also check the original parent lease. The journal's
    /// existing admitted/unknown/completed fence remains authoritative.
    pub fn run_prepared_successor<W: AnchorWitnessStore>(
        &mut self,
        prepared: CellHeadPreparedSuccessorV1,
        pair: &CellHeadParentReplayEntryV1<'_>,
        owner: &LearningArtifactOwnerService,
        clock: &dyn AuthorityClock,
        journal: &mut CellHeadSourceSetTrainingJournalV1<W>,
        learner: &mut CellHeadUpdateLearnerV1<'_>,
        model: &CellHeadSourceSetModelUpdateLeaseV1,
        persist_admission: impl FnOnce(&CellHeadParentUseAdmissionV1) -> Result<(), Error>,
    ) -> Result<
        CellHeadDerivedParentAttemptV1<
            Result<CellHeadTrainingCompletionV1, CellHeadTrainingErrorV1>,
        >,
        Error,
    > {
        pair.check_current()?;
        if pair.parent().origin_digest()?
            != Digest32::of_bytes(
                &serde_json::to_vec(&prepared.origin)
                    .map_err(|_| Error::Binding("prepared origin encoding"))?,
            )
            || pair.parent().current_head() != prepared.parent_request.required_current_head
            || prepared.parent_request.successor_work_digest != prepared.preview.digest()
        {
            return Err(Error::Binding(
                "prepared original source/current/work differs",
            ));
        }
        let request = CellHeadParentReadRequestV1 {
            artifact_digest: prepared.preview.inputs().binding.spec.artifact_digest,
            binding_digest: prepared.preview.inputs().binding.binding_digest,
            successor_work_digest: prepared.preview.digest(),
        };
        self.with_derived_parent(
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
                pair.check_current()
                    .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
                let mut authorization = pair.fresh().authorization(model);
                journal
                    .admit(
                        learner,
                        &prepared.preview.inputs().request,
                        current.binding(),
                        &mut authorization,
                    )?
                    .run()
            },
        )
    }
}
