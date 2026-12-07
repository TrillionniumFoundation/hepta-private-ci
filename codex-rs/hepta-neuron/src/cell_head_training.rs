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
#[path = "cell_head_training_budget.rs"]
mod budget;
#[path = "cell_head_training_codec.rs"]
mod codec;
#[path = "cell_head_training_completion.rs"]
mod completion;
#[path = "cell_head_training_frame_store.rs"]
mod frame_store;
#[path = "cell_head_training_material.rs"]
mod material;
#[path = "cell_head_training_storage.rs"]
mod storage;

#[path = "cell_head_source_set_training.rs"]
mod source_set_training;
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

    /// Describe the complete actual inputs for explicit authority review.
    /// This performs the same input validation as admission, without observing
    /// permissions, writing an admission or issuing a permit. The host must
    /// already hold source/processing authority for constructing and observing
    /// these inputs; later admission checks never authorize earlier reads.
    pub fn preview(
        &mut self,
        learner: &CellHeadUpdateLearnerV1<'_>,
        request: &CellUpdateRequestV1,
        context: CellHeadTrainingContextV1<'_>,
    ) -> Result<CellHeadTrainingPreviewV1, E> {
        self.store.require_healthy()?;
        if self.store.status != CellHeadTrainingStatusV1::Empty {
            return Err(E::AttemptAlreadyAdmitted);
        }
        if learner.attempt_receipt().is_some() {
            return Err(E::AttemptAlreadyAdmitted);
        }
        learner.check_request(request)?;
        self.store.owners.budget.validate()?;
        let (parent, observations) = learner
            .training_admission_material(
                context.binding,
                context.supervision,
                self.store.owners.budget.maximum_observation_bytes as usize,
            )
            .map_err(|e| match e {
                crate::CellExecutionError::CapacityExceeded => E::CapacityExceeded,
                _ => E::Learner(e),
            })?;
        let inputs = CellHeadTrainingInputsV1 {
            owner_budget: self.store.owners.budget,
            request: request.clone(),
            parent: parent.clone(),
            binding: context.binding.clone(),
            supervision: context.supervision.clone(),
            dataset_observations: observations,
        };
        codec::validate_inputs(&self.store.owners, &inputs)?;
        let use_digest = codec::use_digest(&self.store.owners, &inputs)?;
        Ok(CellHeadTrainingPreviewV1 {
            owners: self.store.owners.clone(),
            inputs,
            digest: use_digest,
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
        context: CellHeadTrainingContextV1<'_>,
        authorization: &'a mut A,
    ) -> Result<CellHeadTrainingPermitV1<'a, 'data, W, A>, E> {
        let preview = self.preview(learner, request, context)?;
        let inputs = preview.inputs;
        let use_digest = preview.digest;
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
    /// Consume this live permit. Source use is read again, then the actual fit
    /// and completion persistence run inside the original model owner's freshly
    /// verified consumer-entry closure. A changed/unavailable grant consumes the
    /// permit without fitting; cold state remains unknown, never successful.
    /// Hard process CPU/time limits remain the enclosing host's responsibility.
    pub fn run(self) -> Result<CellHeadTrainingCompletionV1, E> {
        self.journal.store.require_healthy()?;
        let admission = match &self.journal.store.status {
            CellHeadTrainingStatusV1::AdmittedUnknown(a) => a.clone(),
            _ => return Err(E::AttemptAlreadyAdmitted),
        };
        let owners = self.journal.store.owners.clone();
        let usage = CellHeadTrainingUseV1 {
            owners: &owners,
            inputs: &admission.inputs,
            digest: admission.use_digest,
        };
        let source = self.authorization.read_source_use(&usage)?;
        if source != admission.source_use {
            return Err(E::AuthorizationChanged);
        }
        self.authorization.with_model_update(&usage, |update| {
            if update != admission.model_update {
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
            let bytes = completion::encode(
                &completion,
                admission.inputs.owner_budget.maximum_frame_payload_bytes,
            )?;
            if completion::decode(&bytes, &admission)? != completion {
                return Err(E::ContextMismatch);
            }
            self.journal.store.persist(&bytes)?;
            self.journal.store.status = CellHeadTrainingStatusV1::Completed {
                admission: admission.clone(),
                completion: Box::new(completion.clone()),
            };
            Ok(completion)
        })
    }
}

#[cfg(test)]
#[path = "cell_head_training_tests.rs"]
mod tests;
