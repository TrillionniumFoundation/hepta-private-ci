//! Actual HMCELL3 computation exposed through the existing Cell control contract.
//!
//! The host still authenticates the selected model, source freshness, runtime
//! and device before installing this port. This conversion grants no serving,
//! mutation or adoption authority and never turns a NeuronRuntime checkpoint
//! into a Cell frame. The original Cell owner performs its own admission and
//! records the resulting request/receipt through its normal journal lifecycle.

use std::mem::size_of;
use std::time::Instant;

use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureRequestViewV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_view_v1;
use codex_hepta_infer_core::neuron_feature_request_view_digest_v1;

use super::MemoryCellModelPortV1;
use crate::NeuronInferenceControlPort;
use crate::NeuronModelError;
use crate::NeuronModelPort;
use crate::NeuronModelRequestV1;

impl NeuronInferenceControlPort for MemoryCellModelPortV1 {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.execute_feature_view(&NeuronFeatureRequestViewV1::from(request))
    }

    fn execute_feature_view(
        &mut self,
        request: &NeuronFeatureRequestViewV1<'_>,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        let started = Instant::now();
        neuron_feature_request_view_digest_v1(request).map_err(|_| NeuronModelError::Rejected)?;
        let local = NeuronModelRequestV1 {
            request_id: (*request.request_id).clone(),
            config_id: self.selected.config_id.clone(),
            generation: request.generation,
            model_id: (*request.model_id).clone(),
            encoder_digest: request.encoder_digest,
            head_digest: request.head_digest,
            weights_digest: request.weights_digest,
            input_digest: request.input_digest,
            feature_vector_q24: request.feature_vector_q24.to_vec(),
            expected_output_width: request.expected_output_width,
        };
        let copied_feature_bytes = local
            .feature_vector_q24
            .capacity()
            .checked_mul(size_of::<i64>())
            .and_then(|value| u64::try_from(value).ok())
            .ok_or(NeuronModelError::Rejected)?;
        // This is the original integer implementation, not a caller-provided
        // numerical observation or a digest-only receipt.
        let output = NeuronModelPort::execute(self, &local)?;
        let runtime = &output.runtime_receipt;
        let runtime_tuple = NeuronModelRuntimeTupleV1 {
            model_id: runtime.model_id.clone(),
            model_manifest_digest: runtime.model_manifest_digest,
            weights_digest: runtime.weights_digest,
            tokenizer_digest: runtime.tokenizer_digest,
            preprocessor_digest: runtime.preprocessor_digest,
            quantization_digest: runtime.quantization_digest,
            runtime_digest: runtime.runtime_digest,
            device_digest: runtime.device_identity_digest,
        };
        let transient_allocation_bytes = output
            .transient_allocation_bytes
            .checked_add(copied_feature_bytes)
            .ok_or(NeuronModelError::Rejected)?;
        let latency_micros = u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX);
        let observation = NeuronFeatureObservationV1 {
            encoder_digest: output.encoder_digest,
            head_digest: output.head_digest,
            drive_q24: output.drive_q24,
            prediction_q24: output.prediction_q24,
            observed_memory_bytes: runtime.resident_bytes,
            transient_allocation_bytes,
            queue_age_micros: output.queue_age_micros,
            latency_micros,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        };
        // The builder validates all V1 fields and always retains DENY_ALL.
        // Storage counts describe numerical arrays and owned model storage;
        // they are not process RSS or an enclosing owner admission measurement.
        build_neuron_feature_receipt_view_v1(request, runtime_tuple, observation)
            .map_err(|_| NeuronModelError::Rejected)
    }
}
