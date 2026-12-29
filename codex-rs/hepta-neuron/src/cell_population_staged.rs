//! Deferred inference retains the original Cell owner, clock and recovery rules.
//! Preparation binds data; admission is a witnessed pending fact, not authority.

use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CellPopulationRunV1;
use crate::AnchorWitnessStore;
use crate::CellDecisionReceiptV1;
use crate::CellEncodedInputV1;
use crate::CellExecutionError;
use crate::CellInferenceAdmissionV1;
use crate::CellInputEncoderV1;
use crate::CellKernelV1;
use crate::CellStateOwnerV1;
use crate::CellStepEntryV1;
use crate::CellStepInputV1;
use crate::NeuronRuntimeConfigV1;
use crate::PreparedCellStepV1;
use crate::cell_inference::admission_for_step;
use crate::cell_inference::feature_request;
use crate::enter_cell_step;

#[derive(Debug)]
pub enum CellDeferredPreparationV1<K: CellKernelV1 = crate::SparseConfig> {
    Ready(Box<CellPreparedDispatchV1<K>>),
    Replayed(Box<CellDecisionReceiptV1>),
}

/// One unadmitted complete step and its cohort. This token is not cloneable and
/// has no public constructor. Selection and source admission remain external.
#[derive(Debug)]
pub struct CellPreparedDispatchV1<K: CellKernelV1 = crate::SparseConfig> {
    prepared: PreparedCellStepV1<K>,
    versions: Vec<(StableId, Digest32)>,
}

impl<K: CellKernelV1> CellPreparedDispatchV1<K> {
    pub fn feature_request(&self) -> NeuronFeatureRequestV1 {
        feature_request(&self.prepared.model_request)
    }

    pub fn input(&self) -> &CellStepInputV1 {
        &self.prepared.input
    }

    pub fn runtime(&self) -> &NeuronRuntimeConfigV1 {
        &self.prepared.definition.runtime
    }

    pub fn allowed_action_ids(&self) -> Vec<StableId> {
        super::committed::allowed_action_ids(&self.prepared.definition, &self.prepared.input)
    }

    pub fn encoded_input(&self) -> &CellEncodedInputV1 {
        &self.prepared.encoded
    }
}

/// The original admitted step. Losing this token does not permit dispatch
/// reconstruction; reopen must use the existing read-only recover_step path.
#[derive(Debug)]
pub struct CellPendingDispatchV1<K: CellKernelV1 = crate::SparseConfig> {
    step: CellPreparedDispatchV1<K>,
    admitted_at_micros: u64,
}

impl<K: CellKernelV1> CellPendingDispatchV1<K> {
    pub fn feature_request(&self) -> NeuronFeatureRequestV1 {
        self.step.feature_request()
    }

    pub fn input(&self) -> &CellStepInputV1 {
        self.step.input()
    }
}

/// Original-clock sample bound to one pending request; not caller-supplied cost.
#[derive(Debug)]
pub struct CellDispatchTimingV1 {
    request_digest: Digest32,
    admitted_at_micros: u64,
    dispatch_at_micros: u64,
    queue_age_micros: u64,
}

impl<W: AnchorWitnessStore, K: CellKernelV1> CellPopulationRunV1<W, K> {
    /// Prepare against the existing complete table, without admission or model
    /// dispatch. Exact completed retries return their stored receipt immediately.
    pub fn prepare_deferred_step(
        &self,
        encoder: &impl CellInputEncoderV1<K>,
        input: CellStepInputV1,
        now_micros: u64,
    ) -> Result<CellDeferredPreparationV1<K>, CellExecutionError> {
        let index = self.partition_index(&input.scope)?;
        match enter_cell_step(
            &self.specs[index].definition,
            &self.journal,
            encoder,
            input,
            now_micros,
        )? {
            CellStepEntryV1::Replayed(receipt) => Ok(CellDeferredPreparationV1::Replayed(receipt)),
            CellStepEntryV1::Ready(prepared) => Ok(CellDeferredPreparationV1::Ready(Box::new(
                CellPreparedDispatchV1 {
                    prepared: *prepared,
                    versions: self.versions.clone(),
                },
            ))),
        }
    }

    /// Preserve queue=None until an actual dispatch-boundary sample exists.
    /// Original witness, capacity, duplicate and pending checks remain active.
    pub fn admit_deferred_step(
        &mut self,
        step: CellPreparedDispatchV1<K>,
        now_micros: u64,
    ) -> Result<CellPendingDispatchV1<K>, CellExecutionError> {
        self.validate_deferred_preparation(&step)?;
        let mut admission = admission_for_step(&step.prepared, now_micros)?;
        admission.host_queue_age_micros = None;
        self.journal.admit_inference(admission)?;
        Ok(CellPendingDispatchV1 {
            step,
            admitted_at_micros: now_micros,
        })
    }

    /// Call after acquisition AND the worker/control intent writes, immediately
    /// before numerical dispatch. No write or await occurs here. Live Circuit,
    /// source and FinalUse checks remain separate real host/worker obligations.
    pub fn sample_deferred_dispatch(
        &self,
        pending: &CellPendingDispatchV1<K>,
        now_micros: u64,
    ) -> Result<CellDispatchTimingV1, CellExecutionError> {
        let admission = self.validate_deferred_pending(pending)?;
        if admission.host_queue_age_micros.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        let queue_age_micros = now_micros
            .checked_sub(pending.admitted_at_micros)
            .filter(|age| *age <= pending.step.prepared.definition.max_queue_age_micros)
            .ok_or(CellExecutionError::DeadlineExceeded)?;
        if now_micros >= pending.input().deadline_micros {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        Ok(CellDispatchTimingV1 {
            request_digest: neuron_feature_request_digest_v1(&pending.feature_request())
                .map_err(|_| CellExecutionError::InvalidInput)?,
            admitted_at_micros: pending.admitted_at_micros,
            dispatch_at_micros: now_micros,
            queue_age_micros,
        })
    }

    /// After synchronous dispatch returns, including errors, persist its actual
    /// original sample. Unknown writes stay uncertain; recovery never invents
    /// zero cost or substitutes elapsed recovery time for a missing sample.
    pub fn record_deferred_dispatch(
        &mut self,
        pending: &CellPendingDispatchV1<K>,
        timing: CellDispatchTimingV1,
    ) -> Result<(), CellExecutionError> {
        self.validate_deferred_pending(pending)?;
        let request_digest = neuron_feature_request_digest_v1(&pending.feature_request())
            .map_err(|_| CellExecutionError::InvalidInput)?;
        if timing.request_digest != request_digest
            || timing.admitted_at_micros != pending.admitted_at_micros
            || timing
                .dispatch_at_micros
                .checked_sub(timing.admitted_at_micros)
                != Some(timing.queue_age_micros)
        {
            return Err(CellExecutionError::OperationConflict);
        }
        self.journal.record_host_queue_age(
            &pending.input().scope,
            &pending.input().operation_id,
            request_digest,
            timing.queue_age_micros,
        )
    }

    fn validate_deferred_preparation(
        &self,
        step: &CellPreparedDispatchV1<K>,
    ) -> Result<(), CellExecutionError> {
        let index = self.partition_index(&step.prepared.input.scope)?;
        if self.versions != step.versions
            || self.specs[index].definition != step.prepared.definition
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        if self.journal.snapshot(&step.prepared.input.scope)? != step.prepared.snapshot {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(())
    }

    fn validate_deferred_pending(
        &self,
        pending: &CellPendingDispatchV1<K>,
    ) -> Result<CellInferenceAdmissionV1<K>, CellExecutionError> {
        self.validate_deferred_preparation(&pending.step)?;
        let admission = self
            .journal
            .pending_inference(&pending.input().scope)?
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        let mut expected = admission_for_step(&pending.step.prepared, pending.admitted_at_micros)?;
        expected.host_queue_age_micros = admission.host_queue_age_micros;
        if expected != admission {
            return Err(CellExecutionError::OperationConflict);
        }
        Ok(admission)
    }
}
