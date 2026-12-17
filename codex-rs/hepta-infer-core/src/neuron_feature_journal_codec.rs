//! Private V1 journal wire types. Digests retain their canonical lowercase form.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::super::Error;
use crate::NeuronFeatureReceiptV1;
use crate::NeuronFeatureRequestV1;
use crate::NeuronFeatureTerminalStatusV1;
use crate::NeuronModelRuntimeTupleV1;

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct RequestWire {
    request_id: String,
    generation: u64,
    model_id: String,
    // encoder, head, weights, input
    digests: [String; 4],
    features_q24: Vec<i64>,
    output_width: usize,
}

impl From<&NeuronFeatureRequestV1> for RequestWire {
    fn from(value: &NeuronFeatureRequestV1) -> Self {
        Self {
            request_id: value.request_id.as_str().to_string(),
            generation: value.generation.get(),
            model_id: value.model_id.as_str().to_string(),
            digests: [
                value.encoder_digest,
                value.head_digest,
                value.weights_digest,
                value.input_digest,
            ]
            .map(|digest| digest.to_string()),
            features_q24: value.feature_vector_q24.clone(),
            output_width: value.expected_output_width,
        }
    }
}

impl RequestWire {
    pub(super) fn decode(self) -> Result<NeuronFeatureRequestV1, Error> {
        let [encoder_digest, head_digest, weights_digest, input_digest] = digests(self.digests)?;
        Ok(NeuronFeatureRequestV1 {
            request_id: id(self.request_id)?,
            generation: Generation::new(self.generation).map_err(|_| invalid())?,
            model_id: id(self.model_id)?,
            encoder_digest,
            head_digest,
            weights_digest,
            input_digest,
            feature_vector_q24: self.features_q24,
            expected_output_width: self.output_width,
        })
    }
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct RuntimeWire {
    model_id: String,
    // manifest, weights, tokenizer, preprocessor, quantization, runtime, device
    digests: [String; 7],
}

impl From<&NeuronModelRuntimeTupleV1> for RuntimeWire {
    fn from(value: &NeuronModelRuntimeTupleV1) -> Self {
        Self {
            model_id: value.model_id.as_str().to_string(),
            digests: [
                value.model_manifest_digest,
                value.weights_digest,
                value.tokenizer_digest,
                value.preprocessor_digest,
                value.quantization_digest,
                value.runtime_digest,
                value.device_digest,
            ]
            .map(|digest| digest.to_string()),
        }
    }
}

impl RuntimeWire {
    pub(super) fn decode(self) -> Result<NeuronModelRuntimeTupleV1, Error> {
        let [
            model_manifest_digest,
            weights_digest,
            tokenizer_digest,
            preprocessor_digest,
            quantization_digest,
            runtime_digest,
            device_digest,
        ] = digests(self.digests)?;
        Ok(NeuronModelRuntimeTupleV1 {
            model_id: id(self.model_id)?,
            model_manifest_digest,
            weights_digest,
            tokenizer_digest,
            preprocessor_digest,
            quantization_digest,
            runtime_digest,
            device_digest,
        })
    }
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ReceiptWire {
    runtime: RuntimeWire,
    // request, runtime tuple, encoder, head, output, receipt
    digests: [String; 6],
    drive_q24: Vec<i64>,
    prediction_q24: Vec<i64>,
    // resident bytes, transient bytes, queue micros, latency micros
    costs: [u64; 4],
    status: u8,
    authority: u8,
}

impl From<&NeuronFeatureReceiptV1> for ReceiptWire {
    fn from(value: &NeuronFeatureReceiptV1) -> Self {
        Self {
            runtime: RuntimeWire::from(&value.runtime_tuple),
            digests: [
                value.request_digest,
                value.runtime_tuple_digest,
                value.encoder_digest,
                value.head_digest,
                value.output_digest,
                value.receipt_digest,
            ]
            .map(|digest| digest.to_string()),
            drive_q24: value.drive_q24.clone(),
            prediction_q24: value.prediction_q24.clone(),
            costs: [
                value.observed_memory_bytes,
                value.transient_allocation_bytes,
                value.queue_age_micros,
                value.latency_micros,
            ],
            status: match value.status {
                NeuronFeatureTerminalStatusV1::Succeeded => 0,
                NeuronFeatureTerminalStatusV1::Failed => 1,
                NeuronFeatureTerminalStatusV1::Cancelled => 2,
                NeuronFeatureTerminalStatusV1::Indeterminate => 3,
            },
            authority: value.authority.flags().wire_mask(),
        }
    }
}

impl ReceiptWire {
    pub(super) fn decode(self) -> Result<NeuronFeatureReceiptV1, Error> {
        let [
            request_digest,
            runtime_tuple_digest,
            encoder_digest,
            head_digest,
            output_digest,
            receipt_digest,
        ] = digests(self.digests)?;
        let [
            observed_memory_bytes,
            transient_allocation_bytes,
            queue_age_micros,
            latency_micros,
        ] = self.costs;
        Ok(NeuronFeatureReceiptV1 {
            request_digest,
            runtime_tuple: self.runtime.decode()?,
            runtime_tuple_digest,
            encoder_digest,
            head_digest,
            output_digest,
            drive_q24: self.drive_q24,
            prediction_q24: self.prediction_q24,
            observed_memory_bytes,
            transient_allocation_bytes,
            queue_age_micros,
            latency_micros,
            status: match self.status {
                0 => NeuronFeatureTerminalStatusV1::Succeeded,
                1 => NeuronFeatureTerminalStatusV1::Failed,
                2 => NeuronFeatureTerminalStatusV1::Cancelled,
                3 => NeuronFeatureTerminalStatusV1::Indeterminate,
                _ => return Err(invalid()),
            },
            receipt_digest,
            authority: AuthorityPosture::try_from_wire_bytes(&[self.authority])
                .map_err(|_| invalid())?,
        })
    }
}

fn digests<const N: usize>(raw: [String; N]) -> Result<[Digest32; N], Error> {
    let mut parsed = [Digest32::ZERO; N];
    for (out, value) in parsed.iter_mut().zip(raw) {
        *out = value.parse().map_err(|_| invalid())?;
    }
    Ok(parsed)
}

fn id(value: String) -> Result<StableId, Error> {
    StableId::new(value).map_err(|_| invalid())
}

fn invalid() -> Error {
    Error::CorruptJournal("neuron feature wire")
}
