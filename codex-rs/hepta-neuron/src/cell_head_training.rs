//! Durable admission and original-result readback for one action-only head fit.
//!
//! The host routes an attempt ID to its unique original file and independently
//! scoped witness. Duplicating files is not an ownership transfer. File locks
//! exclude cooperating processes on that original file; live Rust borrows only
//! constrain this handle. No cross-host lease or production grant is invented.

use std::fs::File;

use codex_hepta_types::Digest32;

use crate::AnchorWitnessStore;
use crate::CellHeadUpdateLearnerV1;
use crate::CellUpdatePortV1;
use crate::CellUpdateRequestV1;
use crate::cell_head_update::request;

#[path = "cell_head_training_types.rs"]
mod types;
pub use types::*;
#[path = "cell_head_training_codec.rs"]
mod codec;
#[path = "cell_head_training_completion.rs"]
mod completion;
#[path = "cell_head_training_dual_completion.rs"]
mod dual_completion;
#[path = "cell_head_training_dual_material.rs"]
mod dual_material;
pub use dual_completion::CellHeadTrainingDualEvidenceV1;
#[path = "cell_training_data.rs"]
mod data;
#[path = "cell_head_training_frame_store.rs"]
mod frame_store;
pub use data::CellTrainingDataJournalV1;
pub use data::CellTrainingDataProfileV1;
#[path = "cell_head_training_material.rs"]
mod material;
#[path = "cell_head_source_set_training_completion.rs"]
mod source_set_completion;
#[path = "cell_head_source_set_training.rs"]
mod source_set_training;
#[path = "cell_head_training_storage.rs"]
mod storage;
pub use source_set_training::*;

#[path = "cell_head_dual_training.rs"]
mod dual_training;
pub use dual_training::CELL_HEAD_STRICT_DUAL_SOURCE_TRAINING_PROFILE_V1;
pub use dual_training::CellHeadDualCompletedEntryV1;
pub use dual_training::CellHeadDualTrainingAdmissionV1;
pub use dual_training::CellHeadDualTrainingAuthorizationOwnerV1;
pub use dual_training::CellHeadDualTrainingBudgetV1;
pub use dual_training::CellHeadDualTrainingCurrentGuardV1;
pub use dual_training::CellHeadDualTrainingCurrentObservationsV1;
pub use dual_training::CellHeadDualTrainingInputsV1;
pub use dual_training::CellHeadDualTrainingJournalV1;
pub use dual_training::CellHeadDualTrainingOwnerBindingV1;
pub use dual_training::CellHeadDualTrainingPermitV1;
pub use dual_training::CellHeadDualTrainingPreviewV1;
pub use dual_training::CellHeadDualTrainingRecordedOutcomeV1;
pub use dual_training::CellHeadDualTrainingRecordedUseOutcomeV1;
pub use dual_training::CellHeadDualTrainingRunOutcomeV1;
pub use dual_training::CellHeadDualTrainingStatusV1;
pub use dual_training::CellHeadDualTrainingUseV1;

use CellHeadTrainingErrorV1 as E;

pub struct CellHeadTrainingJournalV1<W: AnchorWitnessStore> {
    store: storage::Store<W>,
}

/// A single live original permit, never Clone/Serialize or recovered from disk.
/// Dropping it leaves an honest unknown admission. A different explicit attempt
/// may be admitted under current permissions and a new budget; that does not
/// create new utility credit for previously used rows or revive withdrawn use.
pub struct CellHeadTrainingPermitV1<
    'a,
    'data,
    W: AnchorWitnessStore,
    A: CellHeadTrainingAuthorizationOwnerV1,
> {
    journal: &'a mut CellHeadTrainingJournalV1<W>,
    learner: &'a mut CellHeadUpdateLearnerV1<'data>,
    authorization: &'a mut A,
}

impl<W: AnchorWitnessStore> CellHeadTrainingJournalV1<W> {
    /// Supplied regular file and witness must be the host's original durable
    /// objects, with directory durability already established by their owner.
    pub fn open(file: File, witness: W, owners: CellHeadTrainingOwnerBindingV1) -> Result<Self, E> {
        Ok(Self {
            store: storage::Store::open(file, witness, owners)?,
        })
    }

    /// Reconcile original bytes after an uncertain write, without fitting or
    /// issuing a permit. Complete lost-ack results remain exact historical data.
    pub fn recover(&mut self) -> Result<(), E> {
        self.store.recover()
    }

    /// Exact-request historical readback. Neither a retained grant observation
    /// nor a completed artifact authorizes current source use or model adoption.
    pub fn readback(
        &mut self,
        request: &CellUpdateRequestV1,
    ) -> Result<CellHeadTrainingStatusV1, E> {
        self.store.require_healthy()?;
        let fingerprint = Digest32::of_bytes(&request::encode(request)?);
        if request.proposal_id != self.store.owners.attempt_id {
            return Err(E::ContextMismatch);
        }
        let admission = match &self.store.status {
            CellHeadTrainingStatusV1::Empty => None,
            CellHeadTrainingStatusV1::AdmittedUnknown(a)
            | CellHeadTrainingStatusV1::Completed { admission: a, .. } => Some(a),
        };
        if let Some(a) = admission
            && Digest32::of_bytes(&request::encode(&a.inputs.request)?) != fingerprint
        {
            return Err(E::ContextMismatch);
        }
        Ok(self.store.status.clone())
    }

    /// Same exact-key and current witness health checks as ordinary readback.
    /// None covers legacy or an original unknown/failed-before-certificate cut;
    /// this historical evidence never reauthorizes source/model/artifact use.
    pub fn readback_dual_evidence(
        &mut self,
        request: &CellUpdateRequestV1,
    ) -> Result<Option<CellHeadTrainingDualEvidenceV1>, E> {
        self.readback(request)?;
        Ok(self.store.dual_evidence.clone())
    }

    /// Inspect the complete actual learner intent without reading authority,
    /// writing admission, fitting or creating a permit. The external issuer may
    /// use this exact digest when deciding whether to issue a lease; a matching
    /// preview does not establish that any permission exists or remains current.
    pub fn preview(
        &mut self,
        learner: &CellHeadUpdateLearnerV1<'_>,
        request: &CellUpdateRequestV1,
    ) -> Result<CellHeadTrainingPreviewV1, E> {
        self.store.require_healthy()?;
        if self.store.status != CellHeadTrainingStatusV1::Empty {
            return Err(E::AttemptAlreadyAdmitted);
        }
        if learner.attempt_receipt().is_some() {
            return Err(E::AttemptAlreadyAdmitted);
        }
        learner.check_request(request)?;
        let (parent, observations, binding, supervision) = learner.training_admission_material()?;
        let inputs = CellHeadTrainingInputsV1 {
            request: request.clone(),
            parent: parent.clone(),
            binding: binding.clone(),
            supervision: supervision.clone(),
            dataset_observations: observations.to_vec(),
        };
        codec::validate_inputs(&self.store.owners, &inputs)?;
        let use_digest = codec::use_digest_for_profile(&self.store.owners, &inputs)?;
        Ok(CellHeadTrainingPreviewV1 {
            owners: self.store.owners.clone(),
            inputs,
            use_digest,
        })
    }

    /// Retain the complete canonical actual learner inputs before numerical
    /// entry. This first profile accepts ordinary per-row action-only learners;
    /// a moments-backed learner needs its own complete durable input admission.
    /// Authorization, validation, allocation and disk costs are outside the
    /// fitter's numerical receipt and must be metered by the enclosing host.
    pub fn admit<'a, 'data, A: CellHeadTrainingAuthorizationOwnerV1>(
        &'a mut self,
        learner: &'a mut CellHeadUpdateLearnerV1<'data>,
        request: &CellUpdateRequestV1,
        authorization: &'a mut A,
    ) -> Result<CellHeadTrainingPermitV1<'a, 'data, W, A>, E> {
        // Rebuild from the actual learner. No caller-supplied preview or digest
        // bypasses these original checks or either current authorization read.
        let preview = self.preview(learner, request)?;
        let inputs = preview.inputs;
        let use_digest = preview.use_digest;
        let usage = CellHeadTrainingUseV1 {
            owners: &self.store.owners,
            inputs: &inputs,
            digest: use_digest,
        };
        let source_use = authorization.read_source_use(&usage)?;
        codec::validate_auth(
            &self.store.owners,
            &inputs,
            use_digest,
            &source_use,
            codec::AuthorizationRole::SourceUse,
        )?;
        let model_update = authorization.read_model_update(&usage)?;
        codec::validate_auth(
            &self.store.owners,
            &inputs,
            use_digest,
            &model_update,
            codec::AuthorizationRole::ModelUpdate,
        )?;
        let admission = CellHeadTrainingAdmissionV1 {
            inputs,
            use_digest,
            source_use,
            model_update,
        };
        let bytes = codec::encode_admission(&admission)?;
        self.store.persist(&bytes)?;
        self.store.status = CellHeadTrainingStatusV1::AdmittedUnknown(Box::new(admission));
        Ok(CellHeadTrainingPermitV1 {
            journal: self,
            learner,
            authorization,
        })
    }
}

impl<W: AnchorWitnessStore, A: CellHeadTrainingAuthorizationOwnerV1>
    CellHeadTrainingPermitV1<'_, '_, W, A>
{
    /// Consume this live permit. Both original authorization owners are read
    /// again immediately before fitting. A changed/unavailable grant consumes
    /// the permit without fitting; cold state remains unknown, never successful.
    /// Hard process CPU/time limits remain the enclosing host's responsibility.
    pub fn run(self) -> Result<CellHeadTrainingCompletionV1, E> {
        self.journal.store.require_healthy()?;
        let admission = match &self.journal.store.status {
            CellHeadTrainingStatusV1::AdmittedUnknown(a) => a.clone(),
            _ => return Err(E::AttemptAlreadyAdmitted),
        };
        let usage = CellHeadTrainingUseV1 {
            owners: &self.journal.store.owners,
            inputs: &admission.inputs,
            digest: admission.use_digest,
        };
        let source = self.authorization.read_source_use(&usage)?;
        let update = self.authorization.read_model_update(&usage)?;
        if source != admission.source_use || update != admission.model_update {
            return Err(E::AuthorizationChanged);
        }
        let result = self.learner.propose(&admission.inputs.request);
        let attempt = self
            .learner
            .attempt_receipt()
            .ok_or(E::InvalidInput)?
            .clone();
        if result != attempt.result {
            return Err(E::ContextMismatch);
        }
        let completion = CellHeadTrainingCompletionV1 {
            attempt,
            artifact: self.learner.candidate_artifact().cloned(),
        };
        completion::validate(&completion, &admission)?;
        let evidence = self
            .learner
            .dual_fit_observation()
            .map(CellHeadTrainingDualEvidenceV1::from_live);
        let bytes = dual_completion::encode(&completion, &admission, evidence.as_ref())?;
        // The dual branch recomputes S/T and the original exact integer bound
        // once before commit. Its bounded cost was frozen in the admitted plan.
        let (checked, checked_evidence) = dual_completion::decode(&bytes, &admission)?;
        if checked != completion || checked_evidence != evidence {
            return Err(E::ContextMismatch);
        }
        self.journal.store.persist(&bytes)?;
        self.journal.store.dual_evidence = evidence;
        self.journal.store.status = CellHeadTrainingStatusV1::Completed {
            admission,
            completion: Box::new(completion.clone()),
        };
        Ok(completion)
    }
}

#[cfg(test)]
#[path = "cell_head_training_tests.rs"]
mod tests;

#[path = "cell_head_training_budgeted.rs"]
pub mod budgeted;
