//! Bounded dual updates in the original two-frame durable attempt owner.
//! The second frame records facts, including failed authority postchecks.
//! Only a live original-owner callback can receive a completion entry.
use super::CellHeadTrainingErrorV1 as E;
use crate::AnchorWitnessStore;
use crate::CellHeadDualUpdateLearnerV1;
use crate::CellHeadDualUpdateRequestV1;
use crate::cell_head_dual_update::request;
use codex_hepta_types::Digest32;
use std::fs::File;

#[path = "cell_head_dual_training_types.rs"]
mod types;
pub use types::CELL_HEAD_STRICT_DUAL_SOURCE_TRAINING_PROFILE_V1;
pub use types::CellHeadDualCompletedEntryV1;
pub use types::CellHeadDualTrainingAdmissionV1;
pub use types::CellHeadDualTrainingAuthorizationOwnerV1;
pub use types::CellHeadDualTrainingBudgetV1;
pub use types::CellHeadDualTrainingCurrentGuardV1;
pub use types::CellHeadDualTrainingCurrentObservationsV1;
pub use types::CellHeadDualTrainingInputsV1;
pub use types::CellHeadDualTrainingOwnerBindingV1;
pub use types::CellHeadDualTrainingPreviewV1;
pub use types::CellHeadDualTrainingRecordedOutcomeV1;
pub use types::CellHeadDualTrainingRecordedUseOutcomeV1;
pub use types::CellHeadDualTrainingRunOutcomeV1;
pub use types::CellHeadDualTrainingStatusV1;
pub use types::CellHeadDualTrainingUseV1;
#[path = "cell_head_dual_training_checks_wire.rs"]
mod checks_wire;
#[path = "cell_head_dual_training_codec.rs"]
mod codec;
#[path = "cell_head_dual_training_grants.rs"]
mod grants;
#[path = "cell_head_dual_training_material.rs"]
mod material;
#[path = "cell_head_dual_training_outcome.rs"]
mod outcome;
#[path = "cell_head_dual_training_outcome_validate.rs"]
mod outcome_validate;
#[path = "cell_head_dual_training_recorded_use.rs"]
mod recorded_use;
#[path = "cell_head_dual_training_run.rs"]
mod run;
#[path = "cell_head_dual_training_source_rows.rs"]
mod source_rows;
#[path = "cell_head_dual_training_store.rs"]
mod storage;

pub struct CellHeadDualTrainingJournalV1<W: AnchorWitnessStore> {
    store: storage::Store<W>,
}
/// A single live borrow of the original attempt, learner, and original owners.
/// Dropping it records an unknown attempt; disk recovery never recreates it.
pub struct CellHeadDualTrainingPermitV1<
    'a,
    'data,
    W: AnchorWitnessStore,
    A: CellHeadDualTrainingAuthorizationOwnerV1,
> {
    journal: &'a mut CellHeadDualTrainingJournalV1<W>,
    learner: &'a mut CellHeadDualUpdateLearnerV1<'data>,
    authorization: &'a mut A,
}

impl<W: AnchorWitnessStore> CellHeadDualTrainingJournalV1<W> {
    /// The host selects its original file and independently scoped witness.
    /// Parent-directory durability and unique attempt routing remain host work.
    pub fn open(
        file: File,
        witness: W,
        owners: CellHeadDualTrainingOwnerBindingV1,
    ) -> Result<Self, E> {
        Ok(Self {
            store: storage::Store::open(file, witness, owners.canonicalize()?)?,
        })
    }
    /// Recover historical bytes and witness only; never refit an unknown attempt.
    pub fn recover(&mut self) -> Result<(), E> {
        self.store.recover()
    }
    /// Exact historical facts. No result of this function is a current grant.
    pub fn readback(
        &mut self,
        request: &CellHeadDualUpdateRequestV1,
    ) -> Result<CellHeadDualTrainingStatusV1, E> {
        self.store.require_healthy()?;
        let fingerprint = Digest32::of_bytes(&request::encode(request)?);
        if request.proposal_id() != &self.store.owners.attempt_id {
            return Err(E::ContextMismatch);
        }
        let admission = match &self.store.status {
            CellHeadDualTrainingStatusV1::Empty => None,
            CellHeadDualTrainingStatusV1::AdmittedUnknown(a)
            | CellHeadDualTrainingStatusV1::OutcomeRecorded { admission: a, .. } => Some(a),
        };
        if let Some(admission) = admission
            && admission.inputs.request.digest()? != fingerprint
        {
            return Err(E::ContextMismatch);
        }
        Ok(self.store.status.clone())
    }
    /// Describe actual complete inputs for explicit original-owner review. The
    /// host must hold processing/source rights before building these inputs.
    pub fn preview(
        &mut self,
        learner: &CellHeadDualUpdateLearnerV1<'_>,
        request: &CellHeadDualUpdateRequestV1,
    ) -> Result<CellHeadDualTrainingPreviewV1, E> {
        self.store.require_healthy()?;
        if self.store.status != CellHeadDualTrainingStatusV1::Empty
            || learner.attempt_receipt().is_some()
        {
            return Err(E::AttemptAlreadyAdmitted);
        }
        learner.check_request(request)?;
        let (parent, binding, observations) = learner.admission_parts();
        if observations.len() as u64 > self.store.owners.budget.maximum_material_bytes {
            return Err(E::CapacityExceeded);
        }
        let mut observations = observations.to_vec();
        observations.shrink_to_fit();
        let inputs = CellHeadDualTrainingInputsV1 {
            owner_budget: self.store.owners.budget,
            request: request.clone(),
            parent: parent.clone(),
            binding: binding.clone(),
            source_grants: self.store.owners.sources.clone(),
            material_observations: observations,
        };
        material::validate_inputs(&self.store.owners, &inputs)?;
        let digest = codec::use_digest(&self.store.owners, &inputs)?;
        Ok(CellHeadDualTrainingPreviewV1 {
            owners: self.store.owners.clone(),
            inputs,
            digest,
        })
    }
    /// Persist complete original inputs before numerical entry. The supplied
    /// adapter observes every original source and ModelUpdate independently.
    pub fn admit<'a, 'data, A: CellHeadDualTrainingAuthorizationOwnerV1>(
        &'a mut self,
        learner: &'a mut CellHeadDualUpdateLearnerV1<'data>,
        request: &CellHeadDualUpdateRequestV1,
        authorization: &'a mut A,
    ) -> Result<CellHeadDualTrainingPermitV1<'a, 'data, W, A>, E> {
        let preview = self.preview(learner, request)?;
        let usage = CellHeadDualTrainingUseV1 {
            owners: &preview.owners,
            inputs: &preview.inputs,
            digest: preview.digest,
        };
        let current = authorization.observe_all(&usage);
        grants::current_shape(&preview.owners, preview.digest, &current)?;
        let admission = CellHeadDualTrainingAdmissionV1 {
            inputs: preview.inputs,
            use_digest: preview.digest,
            source_uses: current.sources.into_iter().collect::<Result<_, _>>()?,
            model_update: current.model_update?,
        };
        let bytes = codec::encode_admission(&admission)?;
        if codec::decode_admission(&bytes, &self.store.owners)? != admission {
            return Err(E::ContextMismatch);
        }
        self.store.persist(&bytes)?;
        self.store.status = CellHeadDualTrainingStatusV1::AdmittedUnknown(Box::new(admission));
        Ok(CellHeadDualTrainingPermitV1 {
            journal: self,
            learner,
            authorization,
        })
    }
}

#[cfg(test)]
#[path = "cell_head_dual_training_tests.rs"]
mod tests;
