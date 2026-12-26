//! One original strict SourceSet attempt, every declared grant, no cold refit.

use super::CellHeadTrainingAuthorizationReadbackV1;
use super::CellHeadTrainingCompletionV1;
use super::CellHeadTrainingErrorV1 as E;
use crate::AnchorWitnessStore;
use crate::CellActionHeadBindingV1;
use crate::CellHeadUpdateLearnerV1;
use crate::CellUpdatePortV1;
use crate::CellUpdateRequestV1;
use crate::cell_head_update::request;
use codex_hepta_types::Digest32;
use std::fs::File;

#[path = "cell_head_source_set_training_types.rs"]
mod types;
pub use types::*;
#[path = "cell_head_source_set_training_codec.rs"]
mod codec;
#[path = "cell_head_source_set_training_route.rs"]
mod route;
pub use route::CellHeadSourceSetTrainingColdRouteV1;
#[path = "cell_head_source_set_training_grants.rs"]
mod grants;
#[path = "cell_head_source_set_training_material.rs"]
mod material;

fn encode<T: serde::Serialize>(value: &T, maximum: u64) -> Result<Vec<u8>, E> {
    if maximum == 0 || maximum > 64 * 1_048_576 {
        return Err(E::CapacityExceeded);
    }
    crate::cell_head_update::observations::encode_json(value, maximum as usize).map_err(|error| {
        match error {
            crate::CellExecutionError::CapacityExceeded => E::CapacityExceeded,
            _ => E::InvalidInput,
        }
    })
}

struct StrictProfile;
const COMPLETION: &str = "hepta.cell-head-training.strict-source-set.completion.v1";
impl super::frame_store::Profile for StrictProfile {
    type Owners = CellHeadSourceSetTrainingOwnerBindingV1;
    type Status = CellHeadSourceSetTrainingStatusV1;
    const MAGIC: &'static [u8; 8] = b"HPTCSS01";
    const FRAME_DOMAIN: &'static [u8] = b"hepta.cell-head-training.strict-source-set.frame.v1";
    fn owners_bytes(owners: &Self::Owners) -> Result<Vec<u8>, E> {
        codec::owners_bytes(owners)
    }
    fn maximum_payload(owners: &Self::Owners) -> u64 {
        owners.budget.maximum_frame_payload_bytes
    }
    fn empty() -> Self::Status {
        CellHeadSourceSetTrainingStatusV1::Empty
    }
    fn append(
        status: Self::Status,
        payload: &[u8],
        owners: &Self::Owners,
    ) -> Result<Self::Status, E> {
        match status {
            CellHeadSourceSetTrainingStatusV1::Empty => {
                Ok(CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(
                    Box::new(codec::decode_admission(payload, owners)?),
                ))
            }
            CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(admission) => {
                let facts = material::validate(&admission.inputs)?;
                let completion = super::source_set_completion::decode_for(
                    COMPLETION,
                    payload,
                    &admission.inputs.request,
                    &admission.inputs.parent,
                    facts.retention_rows,
                    owners.budget.maximum_frame_payload_bytes,
                )?;
                Ok(CellHeadSourceSetTrainingStatusV1::Completed {
                    admission,
                    completion: Box::new(completion),
                })
            }
            CellHeadSourceSetTrainingStatusV1::Completed { .. } => Err(E::JournalCorrupt),
        }
    }
}

pub struct CellHeadSourceSetTrainingJournalV1<W: AnchorWitnessStore> {
    store: super::frame_store::Store<StrictProfile, W>,
}

/// Exactly one live borrowed attempt, never Clone or reconstructed by decoding.
pub struct CellHeadSourceSetTrainingPermitV1<
    'a,
    'data,
    W: AnchorWitnessStore,
    A: CellHeadSourceSetTrainingAuthorizationOwnerV1,
> {
    journal: &'a mut CellHeadSourceSetTrainingJournalV1<W>,
    learner: &'a mut CellHeadUpdateLearnerV1<'data>,
    authorization: &'a mut A,
}

impl<W: AnchorWitnessStore> CellHeadSourceSetTrainingJournalV1<W> {
    /// The host routes to the original file/witness and authenticates its owners.
    /// Canonical sorting does not merge grants or confer authority on contexts.
    pub fn open(
        file: File,
        witness: W,
        owners: CellHeadSourceSetTrainingOwnerBindingV1,
    ) -> Result<Self, E> {
        Ok(Self {
            store: super::frame_store::Store::open(file, witness, owners.canonicalize()?)?,
        })
    }
    pub fn recover(&mut self) -> Result<(), E> {
        super::frame_store::Store::recover(&mut self.store)
    }
    pub fn readback(
        &mut self,
        request: &CellUpdateRequestV1,
    ) -> Result<CellHeadSourceSetTrainingStatusV1, E> {
        self.store.require_healthy()?;
        if request.proposal_id != self.store.owners.attempt_id {
            return Err(E::ContextMismatch);
        }
        let admission = match &self.store.status {
            CellHeadSourceSetTrainingStatusV1::Empty => None,
            CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(a)
            | CellHeadSourceSetTrainingStatusV1::Completed { admission: a, .. } => Some(a),
        };
        if let Some(a) = admission
            && request::encode(request)? != request::encode(&a.inputs.request)?
        {
            return Err(E::ContextMismatch);
        }
        Ok(self.store.status.clone())
    }

    /// Inspect one completed original attempt through its healthy journal and
    /// independently supplied witness. The borrowed use describes historical
    /// inputs only: callers must separately enter their current source owner.
    /// This never returns a training permit or accepts a decoded completion.
    pub fn with_completed_readback<T>(
        &mut self,
        request: &CellUpdateRequestV1,
        consume: impl FnOnce(&CellHeadSourceSetTrainingUseV1<'_>, &CellHeadTrainingCompletionV1) -> T,
    ) -> Result<T, E> {
        match self.readback(request)? {
            CellHeadSourceSetTrainingStatusV1::Completed {
                admission,
                completion,
            } => {
                let usage = CellHeadSourceSetTrainingUseV1 {
                    owners: &self.store.owners,
                    inputs: &admission.inputs,
                    digest: admission.use_digest,
                };
                Ok(consume(&usage, &completion))
            }
            CellHeadSourceSetTrainingStatusV1::Empty
            | CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(_) => Err(E::InvalidInput),
        }
    }

    /// Export actual private sources and their original strict row assignment.
    /// Host source/processing authority must already cover these reads, integer
    /// accumulation, serialization and preview; later grants do not authorize
    /// earlier preprocessing. This describes data and grants no permission.
    pub fn preview(
        &mut self,
        learner: &CellHeadUpdateLearnerV1<'_>,
        request: &CellUpdateRequestV1,
        binding: &CellActionHeadBindingV1,
    ) -> Result<CellHeadSourceSetTrainingPreviewV1, E> {
        self.store.require_healthy()?;
        if self.store.status != CellHeadSourceSetTrainingStatusV1::Empty
            || learner.attempt_receipt().is_some()
        {
            return Err(E::AttemptAlreadyAdmitted);
        }
        learner.check_request(request)?;
        let (parent, observations) = learner
            .source_set_training_material(
                binding,
                self.store.owners.budget.maximum_material_bytes as usize,
            )
            .map_err(|e| match e {
                crate::CellExecutionError::CapacityExceeded => E::CapacityExceeded,
                _ => E::Learner(e),
            })?;
        let inputs = CellHeadSourceSetTrainingInputsV1 {
            owner_budget: self.store.owners.budget,
            request: request.clone(),
            parent: parent.clone(),
            binding: binding.clone(),
            source_grants: self.store.owners.sources.clone(),
            material_observations: observations,
        };
        codec::validate_inputs(&self.store.owners, &inputs)?;
        let digest = codec::use_digest(&self.store.owners, &inputs)?;
        Ok(CellHeadSourceSetTrainingPreviewV1 {
            owners: self.store.owners.clone(),
            inputs,
            digest,
        })
    }

    pub fn admit<'a, 'data, A: CellHeadSourceSetTrainingAuthorizationOwnerV1>(
        &'a mut self,
        learner: &'a mut CellHeadUpdateLearnerV1<'data>,
        request: &CellUpdateRequestV1,
        binding: &CellActionHeadBindingV1,
        authorization: &'a mut A,
    ) -> Result<CellHeadSourceSetTrainingPermitV1<'a, 'data, W, A>, E> {
        let preview = self.preview(learner, request, binding)?;
        let usage = CellHeadSourceSetTrainingUseV1 {
            owners: &self.store.owners,
            inputs: &preview.inputs,
            digest: preview.digest,
        };
        let mut source_uses = Vec::with_capacity(self.store.owners.sources.len());
        for grant in &self.store.owners.sources {
            let observed = authorization.read_source_use(&usage, grant)?;
            grants::source_observation(grant, usage.digest, &observed)?;
            source_uses.push(observed);
        }
        let model_update = authorization.read_model_update(&usage)?;
        grants::model_observation(&self.store.owners, usage.digest, &model_update)?;
        let admission = CellHeadSourceSetTrainingAdmissionV1 {
            inputs: preview.inputs,
            use_digest: preview.digest,
            source_uses,
            model_update,
        };
        let bytes = codec::encode_admission(&admission)?;
        self.store.persist(&bytes)?;
        self.store.status = CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(Box::new(admission));
        Ok(CellHeadSourceSetTrainingPermitV1 {
            journal: self,
            learner,
            authorization,
        })
    }
}

impl<W: AnchorWitnessStore, A: CellHeadSourceSetTrainingAuthorizationOwnerV1>
    CellHeadSourceSetTrainingPermitV1<'_, '_, W, A>
{
    /// Recheck every original source and execute/persist inside the exact model
    /// owner's consumer closure. Cross-owner reads are not an atomic transaction.
    pub fn run(self) -> Result<CellHeadTrainingCompletionV1, E> {
        self.journal.store.require_healthy()?;
        let admission = match &self.journal.store.status {
            CellHeadSourceSetTrainingStatusV1::AdmittedUnknown(a) => a.clone(),
            _ => return Err(E::AttemptAlreadyAdmitted),
        };
        let owners = self.journal.store.owners.clone();
        let usage = CellHeadSourceSetTrainingUseV1 {
            owners: &owners,
            inputs: &admission.inputs,
            digest: admission.use_digest,
        };
        for (grant, original) in owners.sources.iter().zip(&admission.source_uses) {
            if self.authorization.read_source_use(&usage, grant)? != *original {
                return Err(E::AuthorizationChanged);
            }
        }
        self.authorization.with_model_update(&usage, |update| {
            if update != admission.model_update {
                return Err(E::AuthorizationChanged);
            }
            let facts = material::validate(&admission.inputs)?;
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
            super::source_set_completion::validate_bound(
                &completion,
                &admission.inputs.request,
                &admission.inputs.parent,
                facts.retention_rows,
            )?;
            let bytes = super::source_set_completion::encode_for(
                COMPLETION,
                &completion,
                owners.budget.maximum_frame_payload_bytes,
            )?;
            if super::source_set_completion::decode_for(
                COMPLETION,
                &bytes,
                &admission.inputs.request,
                &admission.inputs.parent,
                facts.retention_rows,
                owners.budget.maximum_frame_payload_bytes,
            )? != completion
            {
                return Err(E::ContextMismatch);
            }
            self.journal.store.persist(&bytes)?;
            self.journal.store.status = CellHeadSourceSetTrainingStatusV1::Completed {
                admission: admission.clone(),
                completion: Box::new(completion.clone()),
            };
            Ok(completion)
        })
    }
}

#[cfg(test)]
#[path = "cell_head_source_set_training_tests.rs"]
mod tests;
