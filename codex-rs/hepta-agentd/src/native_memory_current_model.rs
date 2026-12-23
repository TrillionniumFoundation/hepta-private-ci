//! Revalidate actual current owners before dispatch through the typed
//! inference-control request and receipt contract. The receipt carries no
//! authority and is built only from the validated native execution result.

use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureRequestViewV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_view_v1;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_neuron::NeuronModelOutputV1;
use codex_hepta_neuron::NeuronModelPort;
use codex_hepta_neuron::NeuronModelRequestV1;
use codex_hepta_neuron::NeuronTickInputV1;

use super::NativeMemoryContextAuthorityV1;
use super::NativeMemoryModelPort;
use crate::NativeMemoryContextBindingV1;

pub(super) struct NativeCurrentModel<'a, C> {
    pub(super) inner: &'a mut NativeMemoryModelPort,
    pub(super) context: &'a mut C,
    pub(super) input: &'a NeuronTickInputV1,
    pub(super) binding: Option<&'a NativeMemoryContextBindingV1>,
}

impl<C: NativeMemoryContextAuthorityV1> NeuronModelPort for NativeCurrentModel<'_, C> {
    fn execute(
        &mut self,
        request: &NeuronModelRequestV1,
    ) -> Result<NeuronModelOutputV1, NeuronModelError> {
        let context = &mut *self.context;
        let input = self.input;
        let binding = self.binding;
        self.inner.execute_with_current_guard(request, |query| {
            context
                .validate_query(query)
                .map_err(|error| error.to_string())?;
            let current = context.current().map_err(|error| error.to_string())?;
            if !current.matches(input) || context.binding() != binding {
                return Err("current owners changed before decoder entry".to_string());
            }
            Ok(())
        })
    }
}

impl<C: NativeMemoryContextAuthorityV1> NeuronInferenceControlPort for NativeCurrentModel<'_, C> {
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
        let expected = self.inner.request();
        if *request.request_id != expected.request_id
            || request.generation != expected.generation
            || *request.model_id != expected.model_id
            || request.encoder_digest != expected.encoder_digest
            || request.head_digest != expected.head_digest
            || request.weights_digest != expected.weights_digest
            || request.input_digest != expected.input_digest
            || request.feature_vector_q24 != expected.feature_vector_q24.as_slice()
            || request.expected_output_width != expected.expected_output_width
        {
            return Err(NeuronModelError::Rejected);
        }
        let output = NeuronModelPort::execute(self, &expected)?;
        let runtime = output.runtime_receipt;
        build_neuron_feature_receipt_view_v1(
            request,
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
        .map_err(|_| NeuronModelError::Rejected)
    }
}

#[cfg(all(test, unix))]
#[path = "native_memory_current_model_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "native_memory_legacy_current_model_tests.rs"]
mod legacy_tests;
