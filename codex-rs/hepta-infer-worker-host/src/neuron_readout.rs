//! One frozen diagonal reconstruction head behind the existing microbatch owner.
//!
//! The only execution entry requires the owner's independent FinalUse grant and
//! durable dispatch/terminal path. Loading exact bytes does not establish live
//! artifact selection, dataset eligibility, calibrated accuracy or deployment.

use crate::final_use_authorizer::NeuronFinalUseEvidenceV1;
use codex_hepta_contracts::FinalUseControlEnvelopeV1;
use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellReadoutHostObserverV1;
use codex_hepta_neuron::CellReadoutModelPortV1;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_neuron::NeuronModelPort;
use codex_hepta_neuron::NeuronModelRequestV1;
use codex_hepta_neuron::NeuronRuntimeConfigV1;

use super::Digest32;
use super::NeuronBatchHeadResultV1;
use super::NeuronBatchHeadV1;
use super::NeuronFrozenFeatureV1;
use super::NeuronHostResourceSampleV1;
use super::NeuronMicrobatchBackendV1;
use super::NeuronMicrobatchErrorV1;
use super::NeuronMicrobatchExecutionV1;
use super::NeuronMicrobatchPlanV1;
use super::NeuronMicrobatchWorkerV1;
use super::SignedFinalUseGrant;

/// A real reconstruction receipt and the original durable terminal acknowledgement.
/// Neither field grants adoption, a new dispatch or permission to mutate a Cell.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellReconstructionExecutionV1 {
    pub execution: NeuronMicrobatchExecutionV1,
    pub feature_receipt: NeuronFeatureReceiptV1,
}

/// Executes drive = x and prediction = round(diag(w) x) in Q24, with ties away
/// from zero. It is neither a general forecast model nor a seven-role scheduler.
/// The host must separately retain artifact CURRENT/selection/withdrawal checks
/// and collect truthful invocation facts through the existing observer contract.
pub struct CellReconstructionWorkerV1<O: CellReadoutHostObserverV1> {
    runtime: NeuronRuntimeConfigV1,
    model: CellReadoutModelPortV1<O>,
}

impl<O: CellReadoutHostObserverV1> CellReconstructionWorkerV1<O> {
    /// Read-only exact-byte loading. This verifies the reconstruction artifact
    /// and full Cell definition; it does not install an inference-control port.
    pub fn from_bytes(
        definition: &CellDefinitionV1,
        bytes: &[u8],
        expected: Digest32,
        observer: O,
    ) -> Result<Self, NeuronModelError> {
        Ok(Self {
            runtime: definition.runtime.clone(),
            model: CellReadoutModelPortV1::from_bytes(definition, bytes, expected, observer)?,
        })
    }

    /// The plan must contain exactly this reconstruction head. Its source digest
    /// is the complete input identity used by the feature contract, not merely a
    /// digest of the feature vector. The independent grant binds that source,
    /// the full frozen snapshot, request/reservation identities and deadline.
    /// Source authenticity remains the host producer/issuer's responsibility.
    ///
    /// No numerical result escapes on grant, observer, kernel or terminal-fsync
    /// failure. The existing worker retains its durable unresolved intent and
    /// poison/replay state; this adapter creates no second recovery ledger.
    pub fn execute_authorized(
        &mut self,
        worker: &mut NeuronMicrobatchWorkerV1,
        now_unix_ms: u64,
        plan: &NeuronMicrobatchPlanV1,
        signed: &SignedFinalUseGrant,
        resources: NeuronHostResourceSampleV1,
    ) -> Result<CellReconstructionExecutionV1, NeuronMicrobatchErrorV1> {
        self.execute_with_evidence_checked(
            worker,
            now_unix_ms,
            plan,
            NeuronFinalUseEvidenceV1::IssuerOnly(signed),
            resources,
            || Ok(()),
        )
    }

    /// Execute this exact reconstruction through an explicitly controlled
    /// FinalUse owner. All three roles are verified by that same durable owner;
    /// this adapter never pre-claims or fabricates a feature receipt.
    pub fn execute_controlled(
        &mut self,
        worker: &mut NeuronMicrobatchWorkerV1,
        now_unix_ms: u64,
        plan: &NeuronMicrobatchPlanV1,
        envelope: &FinalUseControlEnvelopeV1,
        resources: NeuronHostResourceSampleV1,
    ) -> Result<CellReconstructionExecutionV1, NeuronMicrobatchErrorV1> {
        self.execute_with_evidence_checked(
            worker,
            now_unix_ms,
            plan,
            NeuronFinalUseEvidenceV1::Controlled(envelope),
            resources,
            || Ok(()),
        )
    }

    // This crate-private check runs after the original FinalUse fence and durable
    // intent, immediately before invoking the model. It cannot issue a receipt.
    pub(super) fn execute_with_evidence_checked<F>(
        &mut self,
        worker: &mut NeuronMicrobatchWorkerV1,
        now_unix_ms: u64,
        plan: &NeuronMicrobatchPlanV1,
        evidence: NeuronFinalUseEvidenceV1<'_>,
        resources: NeuronHostResourceSampleV1,
        before_model: F,
    ) -> Result<CellReconstructionExecutionV1, NeuronMicrobatchErrorV1>
    where
        F: FnMut() -> Result<(), NeuronMicrobatchErrorV1>,
    {
        let [head] = plan.heads.as_slice() else {
            return Err(NeuronMicrobatchErrorV1::InvalidPlan);
        };
        let identity = plan.snapshot.identity();
        let runtime = &self.runtime;
        if identity.generation != runtime.generation
            || identity.encoder_digest != runtime.encoder_digest
            || identity.tokenizer_digest != runtime.tokenizer_digest
            || identity.normalizer_digest != runtime.normalization_digest
            || head.head_digest != runtime.head_digest
            || head.expected_width != runtime.state_width
            || plan.snapshot.features_q24().len() != runtime.input_feature_dimension
        {
            return Err(NeuronMicrobatchErrorV1::InvalidPlan);
        }
        let request = NeuronModelRequestV1 {
            request_id: head.request_id.clone(),
            config_id: runtime.config_id.clone(),
            generation: runtime.generation,
            model_id: runtime.model_id.clone(),
            encoder_digest: runtime.encoder_digest,
            head_digest: runtime.head_digest,
            weights_digest: runtime.weights_digest,
            input_digest: identity.source_digest,
            feature_vector_q24: plan.snapshot.features_q24().to_vec(),
            expected_output_width: runtime.state_width,
        };
        let mut invocation = ReconstructionInvocation {
            model: &mut self.model,
            snapshot_digest: plan.snapshot.semantic_digest(),
            head: head.clone(),
            request,
            before_model,
            receipt: None,
        };
        let execution = match evidence {
            NeuronFinalUseEvidenceV1::IssuerOnly(signed) => {
                worker.run_authorized(now_unix_ms, plan, signed, &mut invocation, resources)
            }
            NeuronFinalUseEvidenceV1::Controlled(envelope) => worker.run_authorized_controlled(
                now_unix_ms,
                plan,
                envelope,
                &mut invocation,
                resources,
            ),
        }?;
        let feature_receipt = invocation
            .receipt
            .take()
            .ok_or(NeuronMicrobatchErrorV1::BackendOutputMismatch)?;
        Ok(CellReconstructionExecutionV1 {
            execution,
            feature_receipt,
        })
    }
}

// Private: callers cannot extract a backend and bypass execute_authorized.
struct ReconstructionInvocation<'a, O: CellReadoutHostObserverV1, F> {
    model: &'a mut CellReadoutModelPortV1<O>,
    snapshot_digest: Digest32,
    head: NeuronBatchHeadV1,
    request: NeuronModelRequestV1,
    before_model: F,
    receipt: Option<NeuronFeatureReceiptV1>,
}

impl<O, F> NeuronMicrobatchBackendV1 for ReconstructionInvocation<'_, O, F>
where
    O: CellReadoutHostObserverV1,
    F: FnMut() -> Result<(), NeuronMicrobatchErrorV1>,
{
    fn execute_batch(
        &mut self,
        snapshot: &NeuronFrozenFeatureV1,
        heads: &[NeuronBatchHeadV1],
    ) -> Result<Vec<NeuronBatchHeadResultV1>, NeuronMicrobatchErrorV1> {
        if snapshot.semantic_digest() != self.snapshot_digest
            || heads != std::slice::from_ref(&self.head)
            || self.receipt.is_some()
        {
            return Err(NeuronMicrobatchErrorV1::BackendRejected);
        }
        (self.before_model)()?;
        let output = self
            .model
            .execute(&self.request)
            .map_err(|_| NeuronMicrobatchErrorV1::BackendRejected)?;
        let runtime = output.runtime_receipt;
        let receipt = build_neuron_feature_receipt_v1(
            &NeuronFeatureRequestV1 {
                request_id: self.request.request_id.clone(),
                generation: self.request.generation,
                model_id: self.request.model_id.clone(),
                encoder_digest: self.request.encoder_digest,
                head_digest: self.request.head_digest,
                weights_digest: self.request.weights_digest,
                input_digest: self.request.input_digest,
                feature_vector_q24: self.request.feature_vector_q24.clone(),
                expected_output_width: self.request.expected_output_width,
            },
            NeuronModelRuntimeTupleV1 {
                model_id: runtime.model_id,
                model_manifest_digest: runtime.model_manifest_digest,
                weights_digest: runtime.weights_digest,
                tokenizer_digest: runtime.tokenizer_digest,
                preprocessor_digest: runtime.preprocessor_digest,
                quantization_digest: runtime.quantization_digest,
                runtime_digest: runtime.runtime_digest,
                device_digest: runtime.device_identity_digest,
            },
            NeuronFeatureObservationV1 {
                encoder_digest: output.encoder_digest,
                head_digest: output.head_digest,
                drive_q24: output.drive_q24,
                prediction_q24: output.prediction_q24,
                observed_memory_bytes: runtime.resident_bytes,
                transient_allocation_bytes: output.transient_allocation_bytes,
                queue_age_micros: output.queue_age_micros,
                latency_micros: runtime.latency_micros,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronMicrobatchErrorV1::BackendOutputMismatch)?;
        let result = NeuronBatchHeadResultV1 {
            request_id: self.head.request_id.clone(),
            head_digest: self.head.head_digest,
            drive_q24: receipt.drive_q24.clone(),
            prediction_q24: receipt.prediction_q24.clone(),
            // The existing port measures the numerical forward itself. The
            // outer worker independently measures the entire batch invocation.
            elapsed_micros: receipt.latency_micros,
        };
        self.receipt = Some(receipt);
        Ok(vec![result])
    }
}

#[cfg(test)]
#[path = "neuron_readout_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "neuron_readout_controlled_tests.rs"]
pub(super) mod controlled_tests;
