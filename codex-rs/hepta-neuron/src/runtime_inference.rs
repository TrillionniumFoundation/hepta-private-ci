//! One live reservation per neuron owner; no durable ledger, dispatch authority,
//! or cold recovery of an absent feature result is introduced here.

use std::sync::Arc;
use std::time::Instant;

use super::NeuronRuntime;
use super::PreparedNeuronTickV1;
use crate::CellInferenceReadbackPortV1;
use crate::InferenceControlModelPort;
use crate::JournalAnchor;
use crate::cell_inference::ReceiptPort;
use crate::cell_inference::feature_request;
use crate::runtime_types::*;
use codex_hepta_infer_core::NeuronFeatureRequestV1;

struct Attempt {
    nonce: u64,
    config: NeuronRuntimeConfigV1,
    input: NeuronTickInputV1,
    request: NeuronModelRequestV1,
    anchor: Option<JournalAnchor>,
    deadline: Instant,
}
#[derive(Clone, Copy, Eq, PartialEq)]
enum Phase {
    Reserved,
    Dispatched(Instant),
    Prepared,
}

#[derive(Default)]
pub(super) struct LiveInference {
    last_nonce: u64,
    slot: Option<(Arc<Attempt>, Phase)>,
}

impl LiveInference {
    pub(super) fn require_idle(&self) -> Result<(), NeuronRuntimeError> {
        if self.slot.is_some() {
            return Err(NeuronRuntimeError::InferenceInFlight);
        }
        Ok(())
    }
    fn phase(&self, attempt: &Arc<Attempt>) -> Result<Phase, NeuronRuntimeError> {
        match &self.slot {
            Some((active, phase)) if Arc::ptr_eq(active, attempt) => Ok(*phase),
            _ => Err(NeuronRuntimeError::InferenceAttemptMismatch),
        }
    }
    pub(super) fn check_commit(&self, nonce: Option<u64>) -> Result<(), NeuronRuntimeError> {
        match (&self.slot, nonce) {
            (None, None) => Ok(()),
            (Some((attempt, Phase::Prepared)), Some(nonce)) if attempt.nonce == nonce => {
                check_deadline(attempt.deadline)
            }
            (Some(_), None) => Err(NeuronRuntimeError::InferenceInFlight),
            _ => Err(NeuronRuntimeError::InferenceAttemptMismatch),
        }
    }
    pub(super) fn journal_advanced(&mut self) {
        self.slot = None;
    }
}

/// Before dispatch only the matching live owner can cancel the reservation.
/// Drop has no effect on its slot.
pub struct PendingNeuronInferenceV1(Arc<Attempt>);

/// Marks a single admission into the dispatched state, not proof of backend
/// contact. The host must retain the task, permit and original result across
/// caller cancellation. Loss of the handle fails closed; no fresh dispatch.
pub struct DispatchedNeuronInferenceV1(Arc<Attempt>);

impl DispatchedNeuronInferenceV1 {
    pub fn feature_request(&self) -> NeuronFeatureRequestV1 {
        feature_request(&self.0.request)
    }
}

fn check_deadline(deadline: Instant) -> Result<(), NeuronRuntimeError> {
    if Instant::now() >= deadline {
        return Err(NeuronRuntimeError::InferenceDeadlineExpired);
    }
    Ok(())
}

impl<W: AnchorWitnessStore> NeuronRuntime<W> {
    /// The caller supplies its original monotonic cutoff. Admission verifies
    /// the complete live journal/witness preflight, not just a request digest.
    pub fn begin_inference(
        &mut self,
        input: NeuronTickInputV1,
        deadline: Instant,
    ) -> Result<PendingNeuronInferenceV1, NeuronRuntimeError> {
        self.inference.require_idle()?;
        check_deadline(deadline)?;
        let (request, anchor) = self.preflight(&input)?;
        check_deadline(deadline)?;
        let nonce = self
            .inference
            .last_nonce
            .checked_add(1)
            .ok_or(NeuronRuntimeError::Arithmetic)?;
        let attempt = Arc::new(Attempt {
            nonce,
            config: self.config.clone(),
            input,
            request,
            anchor,
            deadline,
        });
        self.inference.last_nonce = nonce;
        self.inference.slot = Some((Arc::clone(&attempt), Phase::Reserved));
        Ok(PendingNeuronInferenceV1(attempt))
    }
    pub fn cancel_before_dispatch(
        &mut self,
        pending: &PendingNeuronInferenceV1,
    ) -> Result<(), NeuronRuntimeError> {
        if self.inference.phase(&pending.0)? != Phase::Reserved {
            return Err(NeuronRuntimeError::InferenceInFlight);
        }
        self.inference.slot = None;
        Ok(())
    }
    pub fn mark_inference_dispatched(
        &mut self,
        pending: &PendingNeuronInferenceV1,
    ) -> Result<DispatchedNeuronInferenceV1, NeuronRuntimeError> {
        if self.inference.phase(&pending.0)? != Phase::Reserved {
            return Err(NeuronRuntimeError::InferenceInFlight);
        }
        self.recheck_attempt(&pending.0)?;
        self.inference.slot = Some((Arc::clone(&pending.0), Phase::Dispatched(Instant::now())));
        Ok(DispatchedNeuronInferenceV1(Arc::clone(&pending.0)))
    }
    fn recheck_attempt(&self, attempt: &Attempt) -> Result<(), NeuronRuntimeError> {
        check_deadline(attempt.deadline)?;
        let (request, anchor) = self.preflight(&attempt.input)?;
        if attempt.config != self.config || request != attempt.request || anchor != attempt.anchor {
            return Err(NeuronRuntimeError::PreparedInputMismatch);
        }
        check_deadline(attempt.deadline)
    }
    /// Re-read the original request only. Missing, invalid or late evidence
    /// retains the occupied slot. Preview uses dispatch-to-return wall time
    /// (including wait), not a kernel CPU estimate. The original commit still
    /// checks the current journal and witness; no new effect authority is minted.
    pub fn finish_inference(
        &mut self,
        dispatched: &DispatchedNeuronInferenceV1,
        readback: &mut impl CellInferenceReadbackPortV1,
    ) -> Result<PreparedNeuronTickV1, NeuronRuntimeError> {
        let attempt = &dispatched.0;
        let Phase::Dispatched(started) = self.inference.phase(attempt)? else {
            return Err(NeuronRuntimeError::InferenceAttemptMismatch);
        };
        self.recheck_attempt(attempt)?;
        let receipt = readback
            .read_feature(&dispatched.feature_request())?
            .ok_or(NeuronRuntimeError::InferenceReadbackPending)?;
        self.recheck_attempt(attempt)?;
        let model =
            InferenceControlModelPort::new(&mut ReceiptPort(receipt)).execute(&attempt.request)?;
        let mut prepared = self.prepare_output_for_request(
            attempt.input.clone(),
            &attempt.request,
            attempt.anchor,
            model,
            started,
        )?;
        check_deadline(attempt.deadline)?;
        prepared.inference_nonce = Some(attempt.nonce);
        self.inference.slot = Some((Arc::clone(attempt), Phase::Prepared));
        Ok(prepared)
    }
}
