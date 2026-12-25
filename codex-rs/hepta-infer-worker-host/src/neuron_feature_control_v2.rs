//! One feature request through existing FinalUse admission, the existing worker
//! WAL, and inference.control's complete receipt journal. No authority is issued.

use std::fmt;

use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error as ControlError;
use codex_hepta_infer_core::durable_control::RequestState;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;

use super::NeuronBatchHeadResultV1;
use super::NeuronBatchHeadV1;
use super::NeuronFeaturePlanV2;
use super::NeuronFrozenFeatureV1;
use super::NeuronHostResourceSampleV1;
use super::NeuronMicrobatchBackendV1;
use super::NeuronMicrobatchErrorV1;
use super::NeuronMicrobatchWorkerV1;
use super::execution_digest;
use super::system_unix_ms;

/// Host-owned selected backend. Implementations must execute the exact request,
/// report their actual runtime identity and observed numeric output, and perform
/// no implicit retry. Only the existing FinalUse worker invokes this trait here.
pub trait NeuronFeatureBackendV2 {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
        selected_runtime: &NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureObservedV2, NeuronMicrobatchErrorV1>;
}

#[derive(Clone, Debug)]
pub struct NeuronFeatureObservedV2 {
    pub runtime: NeuronModelRuntimeTupleV1,
    pub observation: NeuronFeatureObservationV1,
}

/// Existing owner plus a non-authorizing frozen plan and independently signed
/// grant. This profile requires request.semantic_digest == plan.digest().
pub struct NeuronFeatureDispatchV2<'a> {
    pub control: &'a mut DurableInferenceControl,
    pub plan: &'a NeuronFeaturePlanV2,
    pub signed: &'a SignedFinalUseGrant,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum NeuronFeatureControlErrorV2 {
    BindingMismatch,
    ReconcileOnly,
    MissingObservation,
    Control(ControlError),
    Worker(NeuronMicrobatchErrorV1),
}

impl fmt::Display for NeuronFeatureControlErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for NeuronFeatureControlErrorV2 {}

impl NeuronMicrobatchWorkerV1 {
    /// Check the full durable owner binding, enter the existing signed worker,
    /// and persist intent inside its revocation fence before actual computation.
    /// Store the numerical fact before the terminal worker metric, then publish
    /// only after both are durable. Recovery must qualify both journal records.
    /// Neither success nor failure settles the ordinary token reservation.
    pub fn run_authorized_feature_v2<B: NeuronFeatureBackendV2>(
        &mut self,
        dispatch: NeuronFeatureDispatchV2<'_>,
        backend: &mut B,
        resources: NeuronHostResourceSampleV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronFeatureControlErrorV2> {
        let NeuronFeatureDispatchV2 {
            control,
            plan,
            signed,
        } = dispatch;
        validate_owner_binding(control, plan)?;
        if control
            .neuron_feature_request_record(&plan.request)
            .map_err(NeuronFeatureControlErrorV2::Control)?
            .is_some()
        {
            return Err(NeuronFeatureControlErrorV2::ReconcileOnly);
        }
        if control
            .get(plan.request.request_id.as_str())
            .is_none_or(|record| record.state != RequestState::Assigned)
        {
            return Err(NeuronFeatureControlErrorV2::BindingMismatch);
        }
        let now = system_unix_ms().map_err(NeuronFeatureControlErrorV2::Worker)?;
        let (result, receipt, control_error) = {
            let mut bridge = FeatureBridge {
                control,
                plan,
                backend,
                expires_at_unix_ms: signed.grant.expires_at_unix_ms,
                receipt: None,
                control_error: None,
            };
            let result = self.run_authorized(now, &plan.plan, signed, &mut bridge, resources);
            (result, bridge.receipt, bridge.control_error)
        };
        if let Some(error) = control_error {
            return Err(NeuronFeatureControlErrorV2::Control(error));
        }
        result.map_err(NeuronFeatureControlErrorV2::Worker)?;
        receipt.ok_or(NeuronFeatureControlErrorV2::MissingObservation)
    }
}

/// Read historical facts only: no current selection, grant claim, backend call,
/// append, or budget release. None includes unresolved work and is not a retry
/// license. If either WAL/result commit was uncertain, use explicit reconciliation.
pub fn recover_neuron_feature_v2(
    control: &DurableInferenceControl,
    worker: &NeuronMicrobatchWorkerV1,
    plan: &NeuronFeaturePlanV2,
) -> Result<Option<NeuronFeatureReceiptV1>, NeuronFeatureControlErrorV2> {
    validate_owner_binding(control, plan)?;
    if worker.poisoned {
        return Err(NeuronFeatureControlErrorV2::Worker(
            NeuronMicrobatchErrorV1::Poisoned,
        ));
    }
    if worker.worker_id != plan.plan.worker_id
        || worker.generation != plan.request.generation
        || worker.scope_digest != plan.plan.snapshot.identity().scope_digest
    {
        return Err(NeuronFeatureControlErrorV2::BindingMismatch);
    }
    let Some(record) = control
        .neuron_feature_request_record(&plan.request)
        .map_err(NeuronFeatureControlErrorV2::Control)?
    else {
        return Ok(None);
    };
    if record.runtime != plan.runtime {
        return Err(NeuronFeatureControlErrorV2::BindingMismatch);
    }
    let Some(receipt) = &record.receipt else {
        return Ok(None);
    };
    let Some(completed) = worker
        .metrics
        .recorded_execution(plan.digest())
        .map_err(|error| {
            NeuronFeatureControlErrorV2::Worker(NeuronMicrobatchErrorV1::Metrics(error))
        })?
    else {
        return Ok(None);
    };
    let output = NeuronBatchHeadResultV1 {
        request_id: plan.request.request_id.clone(),
        head_digest: receipt.head_digest,
        drive_q24: receipt.drive_q24.clone(),
        prediction_q24: receipt.prediction_q24.clone(),
        elapsed_micros: receipt.latency_micros,
    };
    if !completed.after_dispatch_intent
        || completed.execution_digest != execution_digest(plan.digest(), &[output])
    {
        return Err(NeuronFeatureControlErrorV2::BindingMismatch);
    }
    Ok(Some(receipt.clone()))
}

fn validate_owner_binding(
    control: &DurableInferenceControl,
    plan: &NeuronFeaturePlanV2,
) -> Result<(), NeuronFeatureControlErrorV2> {
    let mismatch = NeuronFeatureControlErrorV2::BindingMismatch;
    let owner = control
        .get(plan.request.request_id.as_str())
        .ok_or(mismatch.clone())?;
    let reservation = owner.reservation.as_ref().ok_or(mismatch.clone())?;
    let assignment = owner.assignment.as_ref().ok_or(mismatch.clone())?;
    let identity = plan.plan.snapshot.identity();
    let request_digest =
        neuron_feature_request_digest_v1(&plan.request).map_err(|_| mismatch.clone())?;
    if owner.request.semantic_digest != plan.digest().to_string()
        || owner.request.payload_digest != request_digest.to_string()
        || owner.request.model_digest != plan.runtime.model_manifest_digest.to_string()
        || owner.request.principal_id != identity.subject_id.as_str()
        || owner.request.deadline_ms < plan.plan.deadline_unix_ms
        || reservation.valid_until_ms < plan.plan.deadline_unix_ms
        || reservation.authority_epoch != identity.authority_epoch
        || reservation.reservation_id != plan.plan.heads[0].reservation_id.as_str()
        || assignment.worker_id != plan.plan.worker_id.as_str()
        || assignment.worker_generation != identity.generation.get()
    {
        return Err(mismatch);
    }
    Ok(())
}

struct FeatureBridge<'a, B> {
    control: &'a mut DurableInferenceControl,
    plan: &'a NeuronFeaturePlanV2,
    backend: &'a mut B,
    expires_at_unix_ms: u64,
    receipt: Option<NeuronFeatureReceiptV1>,
    control_error: Option<ControlError>,
}

impl<B: NeuronFeatureBackendV2> NeuronMicrobatchBackendV1 for FeatureBridge<'_, B> {
    fn execute_batch(
        &mut self,
        _snapshot: &NeuronFrozenFeatureV1,
        _heads: &[NeuronBatchHeadV1],
    ) -> Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1> {
        let now = system_unix_ms()?;
        if let Err(error) = self.control.begin_neuron_feature_request(
            now,
            self.plan.request.clone(),
            self.plan.runtime.clone(),
        ) {
            self.control_error = Some(error);
            return Err(NeuronMicrobatchErrorV1::BackendRejected);
        }
        // Intent fsync can take time. Recheck immediately before the actual
        // computation, while the original worker still holds the effect fence.
        let now = system_unix_ms()?;
        if now >= self.expires_at_unix_ms || now >= self.plan.plan.deadline_unix_ms {
            return Err(NeuronMicrobatchErrorV1::DeadlineExpired);
        }
        let observed = self
            .backend
            .execute_feature(&self.plan.request, &self.plan.runtime)?;
        if observed.runtime != self.plan.runtime {
            return Err(NeuronMicrobatchErrorV1::BackendOutputMismatch);
        }
        if observed.observation.status != NeuronFeatureTerminalStatusV1::Succeeded {
            return Err(NeuronMicrobatchErrorV1::BackendRejected);
        }
        let receipt = build_neuron_feature_receipt_v1(
            &self.plan.request,
            observed.runtime.clone(),
            observed.observation.clone(),
        )
        .map_err(|_| NeuronMicrobatchErrorV1::BackendOutputMismatch)?;
        if let Err(error) = self.control.record_neuron_feature_observation(
            &self.plan.request,
            observed.runtime,
            observed.observation,
        ) {
            self.control_error = Some(error);
            return Err(NeuronMicrobatchErrorV1::BackendRejected);
        }
        let output = NeuronBatchHeadResultV1 {
            request_id: self.plan.request.request_id.clone(),
            head_digest: receipt.head_digest,
            drive_q24: receipt.drive_q24.clone(),
            prediction_q24: receipt.prediction_q24.clone(),
            elapsed_micros: receipt.latency_micros,
        };
        self.receipt = Some(receipt);
        Ok(vec![output])
    }
}

#[cfg(test)]
#[path = "neuron_feature_control_v2_tests.rs"]
mod tests;
