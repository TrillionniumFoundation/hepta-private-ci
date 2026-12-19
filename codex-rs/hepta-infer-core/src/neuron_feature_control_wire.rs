//! Private journal encoding. Validated IDs and generations are reconstructed
//! through their constructors; receipt authority is always DENY_ALL.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::Error;
use super::NeuronFeatureBindingV1;
use super::NeuronFeatureRecordV1;
use crate::NeuronFeatureReceiptV1;
use crate::NeuronFeatureRequestV1;
use crate::NeuronFeatureTerminalStatusV1;
use crate::NeuronModelRuntimeTupleV1;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Admission {
    request: Request,
    runtime: Runtime,
    binding: NeuronFeatureBindingV1,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Request {
    request_id: String,
    generation: u64,
    model_id: String,
    digests: [String; 4],
    features: Vec<i64>,
    output_width: usize,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Runtime {
    model_id: String,
    digests: [String; 7],
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Receipt {
    request_digest: String,
    runtime: Runtime,
    runtime_digest: String,
    encoder_digest: String,
    head_digest: String,
    output_digest: String,
    drive: Vec<i64>,
    prediction: Vec<i64>,
    memory: u64,
    transient: u64,
    queue: u64,
    latency: u64,
    status: u8,
    receipt_digest: String,
}

impl From<&NeuronFeatureRecordV1> for Admission {
    fn from(record: &NeuronFeatureRecordV1) -> Self {
        let request = &record.request;
        Self {
            request: Request {
                request_id: request.request_id.to_string(),
                generation: request.generation.get(),
                model_id: request.model_id.to_string(),
                digests: [request.encoder_digest, request.head_digest, request.weights_digest, request.input_digest].map(|digest| digest.to_string()),
                features: request.feature_vector_q24.clone(),
                output_width: request.expected_output_width,
            },
            runtime: Runtime::from(&record.runtime_tuple),
            binding: record.binding.clone(),
        }
    }
}

impl Admission {
    pub(super) fn decode(self) -> Result<NeuronFeatureRecordV1, Error> {
        let [encoder, head, weights, input] = self.request.digests;
        Ok(NeuronFeatureRecordV1 {
            request: NeuronFeatureRequestV1 {
                request_id: id(self.request.request_id)?,
                generation: Generation::new(self.request.generation)
                    .map_err(|_| Error::CorruptJournal("feature generation"))?,
                model_id: id(self.request.model_id)?,
                encoder_digest: digest(&encoder)?,
                head_digest: digest(&head)?,
                weights_digest: digest(&weights)?,
                input_digest: digest(&input)?,
                feature_vector_q24: self.request.features,
                expected_output_width: self.request.output_width,
            },
            runtime_tuple: self.runtime.decode()?,
            binding: self.binding,
            cancelled: false,
            receipt: None,
        })
    }
}

impl From<&NeuronModelRuntimeTupleV1> for Runtime {
    fn from(runtime: &NeuronModelRuntimeTupleV1) -> Self {
        Self {
            model_id: runtime.model_id.to_string(),
            digests: [runtime.model_manifest_digest, runtime.weights_digest,
                runtime.tokenizer_digest, runtime.preprocessor_digest,
                runtime.quantization_digest, runtime.runtime_digest, runtime.device_digest]
                .map(|digest| digest.to_string()),
        }
    }
}

impl Runtime {
    fn decode(self) -> Result<NeuronModelRuntimeTupleV1, Error> {
        let [manifest, weights, tokenizer, preprocessor, quantization, runtime, device] = self.digests;
        Ok(NeuronModelRuntimeTupleV1 {
            model_id: id(self.model_id)?,
            model_manifest_digest: digest(&manifest)?,
            weights_digest: digest(&weights)?,
            tokenizer_digest: digest(&tokenizer)?,
            preprocessor_digest: digest(&preprocessor)?,
            quantization_digest: digest(&quantization)?,
            runtime_digest: digest(&runtime)?,
            device_digest: digest(&device)?,
        })
    }
}

impl From<&NeuronFeatureReceiptV1> for Receipt {
    fn from(receipt: &NeuronFeatureReceiptV1) -> Self {
        Self {
            request_digest: receipt.request_digest.to_string(),
            runtime: Runtime::from(&receipt.runtime_tuple),
            runtime_digest: receipt.runtime_tuple_digest.to_string(),
            encoder_digest: receipt.encoder_digest.to_string(),
            head_digest: receipt.head_digest.to_string(),
            output_digest: receipt.output_digest.to_string(),
            drive: receipt.drive_q24.clone(),
            prediction: receipt.prediction_q24.clone(),
            memory: receipt.observed_memory_bytes,
            transient: receipt.transient_allocation_bytes,
            queue: receipt.queue_age_micros,
            latency: receipt.latency_micros,
            status: match receipt.status {
                NeuronFeatureTerminalStatusV1::Succeeded => 0,
                NeuronFeatureTerminalStatusV1::Failed => 1,
                NeuronFeatureTerminalStatusV1::Cancelled => 2,
                NeuronFeatureTerminalStatusV1::Indeterminate => 3,
            },
            receipt_digest: receipt.receipt_digest.to_string(),
        }
    }
}

impl Receipt {
    pub(super) fn decode(self) -> Result<NeuronFeatureReceiptV1, Error> {
        Ok(NeuronFeatureReceiptV1 {
            request_digest: digest(&self.request_digest)?,
            runtime_tuple: self.runtime.decode()?,
            runtime_tuple_digest: digest(&self.runtime_digest)?,
            encoder_digest: digest(&self.encoder_digest)?,
            head_digest: digest(&self.head_digest)?,
            output_digest: digest(&self.output_digest)?,
            drive_q24: self.drive,
            prediction_q24: self.prediction,
            observed_memory_bytes: self.memory,
            transient_allocation_bytes: self.transient,
            queue_age_micros: self.queue,
            latency_micros: self.latency,
            status: match self.status {
                0 => NeuronFeatureTerminalStatusV1::Succeeded,
                1 => NeuronFeatureTerminalStatusV1::Failed,
                2 => NeuronFeatureTerminalStatusV1::Cancelled,
                3 => NeuronFeatureTerminalStatusV1::Indeterminate,
                _ => return Err(Error::CorruptJournal("feature status")),
            },
            receipt_digest: digest(&self.receipt_digest)?,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

fn id(value: String) -> Result<StableId, Error> {
    StableId::new(value).map_err(|_| Error::CorruptJournal("feature identity"))
}

fn digest(value: &str) -> Result<Digest32, Error> {
    value.parse().map_err(|_| Error::CorruptJournal("feature digest"))
}
