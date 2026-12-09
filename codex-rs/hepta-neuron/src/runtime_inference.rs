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
    incarnation: std::sync::Weak<()>,
    accepts_dispatch: std::sync::atomic::AtomicBool,
    owner_scope_digest: codex_hepta_types::Digest32,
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
    checkpoint_fence: Option<Arc<dyn crate::NeuronCheckpointReadbackFenceV1>>,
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
    pub(super) fn check_before_journal(
        &self,
        nonce: Option<u64>,
    ) -> Result<(), NeuronRuntimeError> {
        self.check_commit(nonce)?;
        if let Some(fence) = &self.checkpoint_fence {
            fence.check_current()?;
            self.check_commit(nonce)?;
        }
        Ok(())
    }
    pub(super) fn journal_advanced(&mut self) {
        self.checkpoint_fence = None;
        self.slot = None;
    }
}

/// Before dispatch only the matching live owner can cancel the reservation.
/// Drop has no effect on its slot.
pub struct PendingNeuronInferenceV1(Arc<Attempt>);

/// Marks a single admission into the dispatched state, not proof of backend
/// contact. The host must retain the task, permit and original result across
/// caller cancellation. Loss of the handle fails closed; no fresh dispatch.
pub struct DispatchedNeuronInferenceV1(Arc<Attempt>, bool);

/// One value per admitted live owner attempt. A clone of its request or plan
/// cannot construct another permit. Its loss never reopens the owner slot.
pub struct NeuronInferenceDispatchPermitV1(Arc<Attempt>);

impl NeuronInferenceDispatchPermitV1 {
    pub fn check_dispatchable(&self) -> Result<(), NeuronRuntimeError> {
        check_dispatchable(&self.0)
    }

    /// Subject scope already matched to the original journal during preflight.
    pub fn owner_scope_digest(&self) -> codex_hepta_types::Digest32 {
        self.0.owner_scope_digest
    }

    pub fn original_input(&self) -> &NeuronTickInputV1 {
        &self.0.input
    }

    pub fn feature_request(&self) -> NeuronFeatureRequestV1 {
        feature_request(&self.0.request)
    }

    pub fn check_deadline(&self) -> Result<(), NeuronRuntimeError> {
        check_deadline(self.0.deadline)
    }

    pub fn belongs_to(&self, dispatched: &DispatchedNeuronInferenceV1) -> bool {
        Arc::ptr_eq(&self.0, &dispatched.0)
    }
}

impl DispatchedNeuronInferenceV1 {
    /// Take the single forward-dispatch capability before any external contact.
    /// The owner still retains its original slot, even if the permit is dropped.
    pub fn take_dispatch_permit(
        &mut self,
    ) -> Result<NeuronInferenceDispatchPermitV1, NeuronRuntimeError> {
        check_deadline(self.0.deadline)?;
        check_dispatchable(&self.0)?;
        if std::mem::replace(&mut self.1, true) {
            return Err(NeuronRuntimeError::InferenceInFlight);
        }
        Ok(NeuronInferenceDispatchPermitV1(Arc::clone(&self.0)))
    }

    pub fn feature_request(&self) -> NeuronFeatureRequestV1 {
        feature_request(&self.0.request)
    }
}

fn check_dispatchable(attempt: &Attempt) -> Result<(), NeuronRuntimeError> {
    if attempt.incarnation.upgrade().is_none()
        || !attempt
            .accepts_dispatch
            .load(std::sync::atomic::Ordering::Acquire)
    {
        return Err(NeuronRuntimeError::InferenceAttemptMismatch);
    }
    check_deadline(attempt.deadline)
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
        self.begin_checked(input, deadline, |_| Ok(()))
    }
    /// Pass the original preflight result to the configured readback before
    /// reserving its one slot. The ordinary owner computes the input hash once.
    pub fn begin_inference_with_readback(
        &mut self,
        input: NeuronTickInputV1,
        deadline: Instant,
        port: &impl CellInferenceReadbackPortV1,
    ) -> Result<PendingNeuronInferenceV1, NeuronRuntimeError> {
        self.begin_checked(input, deadline, |request| port.check_before_begin(request))
    }
    fn begin_checked(
        &mut self,
        input: NeuronTickInputV1,
        deadline: Instant,
        check: impl FnOnce(&NeuronModelRequestV1) -> Result<(), NeuronModelError>,
    ) -> Result<PendingNeuronInferenceV1, NeuronRuntimeError> {
        self.inference.require_idle()?;
        check_deadline(deadline)?;
        let (request, anchor) = self.preflight(&input)?;
        check(&request)?;
        check_deadline(deadline)?;
        let nonce = self
            .inference
            .last_nonce
            .checked_add(1)
            .ok_or(NeuronRuntimeError::Arithmetic)?;
        let attempt = Arc::new(Attempt {
            incarnation: Arc::downgrade(&self.owner_incarnation),
            accepts_dispatch: std::sync::atomic::AtomicBool::new(false),
            owner_scope_digest: subject_scope_digest(&input.subject_id)?,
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
        pending
            .0
            .accepts_dispatch
            .store(true, std::sync::atomic::Ordering::Release);
        self.inference.slot = Some((Arc::clone(&pending.0), Phase::Dispatched(Instant::now())));
        Ok(DispatchedNeuronInferenceV1(Arc::clone(&pending.0), false))
    }
    /// Retire completed withdrawn work without applying its output. The same
    /// mathematical checkpoint and witness remain the basis for a new task.
    pub fn retire_withdrawn_inference<P: CellInferenceReadbackPortV1>(
        &mut self,
        dispatched: &DispatchedNeuronInferenceV1,
        original: &P,
        replacement: &P,
    ) -> Result<crate::RecordedNeuronWithdrawalV1, NeuronRuntimeError> {
        let attempt = &dispatched.0;
        if !matches!(
            self.inference.phase(attempt)?,
            Phase::Dispatched(_) | Phase::Prepared
        ) {
            return Err(NeuronRuntimeError::InferenceAttemptMismatch);
        }
        let (request, anchor) = self.preflight(&attempt.input)?;
        if attempt.config != self.config || attempt.request != request || attempt.anchor != anchor {
            return Err(NeuronRuntimeError::PreparedInputMismatch);
        }
        let record = original.recorded_withdrawal_for_replacement(dispatched, replacement)?;
        let expected = crate::NeuronWithdrawnTerminalV1::request_key(
            attempt.owner_scope_digest,
            self.config.generation,
            &attempt.input.tick_id,
            request.input_digest,
        );
        if record.event().request_key != expected {
            return Err(NeuronRuntimeError::InferenceAttemptMismatch);
        }
        attempt
            .accepts_dispatch
            .store(false, std::sync::atomic::Ordering::Release);
        self.inference.checkpoint_fence = None;
        self.inference.slot = None;
        Ok(record)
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
            .read_dispatched_feature(dispatched)?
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
        let fence = readback.checkpoint_fence(dispatched)?;
        check_deadline(attempt.deadline)?;
        attempt
            .accepts_dispatch
            .store(false, std::sync::atomic::Ordering::Release);
        self.inference.checkpoint_fence = fence;
        prepared.inference_nonce = Some(attempt.nonce);
        self.inference.slot = Some((Arc::clone(attempt), Phase::Prepared));
        Ok(prepared)
    }
}
