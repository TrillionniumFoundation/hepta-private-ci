//! Private versioned journal DTOs. These bytes never represent permission.

use super::Error;
use super::NeuronFeatureJournalRecordV1;
use crate::NeuronFeatureObservationV1;
use crate::NeuronFeatureReceiptV1;
use crate::NeuronFeatureRequestV1;
use crate::NeuronFeatureTerminalStatusV1;
use crate::NeuronModelRuntimeTupleV1;
use crate::build_neuron_feature_receipt_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use std::str::FromStr;

#[derive(Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub(super) enum Event {
    Begin {
        frozen: Frozen,
    },
    Observation {
        request_id: String,
        observed: Observed,
    },
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Frozen {
    request_id: String,
    generation: u64,
    model_id: String,
    // Encoder, head, effective weights, semantic input.
    request_digests: [String; 4],
    features_q24: Vec<i64>,
    output_width: usize,
    // Manifest, effective weights, tokenizer, preprocessor, quantization,
    // runtime, device. The runtime model id must equal the request model id.
    runtime_digests: [String; 7],
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Observed {
    encoder_digest: String,
    head_digest: String,
    drive_q24: Vec<i64>,
    prediction_q24: Vec<i64>,
    // Resident bytes, transient bytes, queue micros, model latency micros.
    measurements: [u64; 4],
    status: u8,
    receipt_digest: String,
}

impl Event {
    pub(super) fn request_id(&self) -> &str {
        match self {
            Self::Begin { frozen } => &frozen.request_id,
            Self::Observation { request_id, .. } => request_id,
        }
    }

    pub(super) fn begin(record: &NeuronFeatureJournalRecordV1) -> Self {
        let r = &record.request;
        let t = &record.runtime;
        Self::Begin {
            frozen: Frozen {
                request_id: r.request_id.to_string(),
                generation: r.generation.get(),
                model_id: r.model_id.to_string(),
                request_digests: [
                    r.encoder_digest,
                    r.head_digest,
                    r.weights_digest,
                    r.input_digest,
                ]
                .map(|d| d.to_string()),
                features_q24: r.feature_vector_q24.clone(),
                output_width: r.expected_output_width,
                runtime_digests: [
                    t.model_manifest_digest,
                    t.weights_digest,
                    t.tokenizer_digest,
                    t.preprocessor_digest,
                    t.quantization_digest,
                    t.runtime_digest,
                    t.device_digest,
                ]
                .map(|d| d.to_string()),
            },
        }
    }

    pub(super) fn observation(request_id: &str, receipt: &NeuronFeatureReceiptV1) -> Self {
        Self::Observation {
            request_id: request_id.to_string(),
            observed: Observed {
                encoder_digest: receipt.encoder_digest.to_string(),
                head_digest: receipt.head_digest.to_string(),
                drive_q24: receipt.drive_q24.clone(),
                prediction_q24: receipt.prediction_q24.clone(),
                measurements: [
                    receipt.observed_memory_bytes,
                    receipt.transient_allocation_bytes,
                    receipt.queue_age_micros,
                    receipt.latency_micros,
                ],
                status: match receipt.status {
                    NeuronFeatureTerminalStatusV1::Succeeded => 0,
                    NeuronFeatureTerminalStatusV1::Failed => 1,
                    NeuronFeatureTerminalStatusV1::Cancelled => 2,
                    NeuronFeatureTerminalStatusV1::Indeterminate => 3,
                },
                receipt_digest: receipt.receipt_digest.to_string(),
            },
        }
    }
}

impl Frozen {
    pub(super) fn decode(self) -> Result<NeuronFeatureJournalRecordV1, Error> {
        let request = NeuronFeatureRequestV1 {
            request_id: StableId::new(self.request_id).map_err(|_| invalid())?,
            generation: Generation::new(self.generation).map_err(|_| invalid())?,
            model_id: StableId::new(self.model_id).map_err(|_| invalid())?,
            encoder_digest: digest(&self.request_digests[0])?,
            head_digest: digest(&self.request_digests[1])?,
            weights_digest: digest(&self.request_digests[2])?,
            input_digest: digest(&self.request_digests[3])?,
            feature_vector_q24: self.features_q24,
            expected_output_width: self.output_width,
        };
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: request.model_id.clone(),
            model_manifest_digest: digest(&self.runtime_digests[0])?,
            weights_digest: digest(&self.runtime_digests[1])?,
            tokenizer_digest: digest(&self.runtime_digests[2])?,
            preprocessor_digest: digest(&self.runtime_digests[3])?,
            quantization_digest: digest(&self.runtime_digests[4])?,
            runtime_digest: digest(&self.runtime_digests[5])?,
            device_digest: digest(&self.runtime_digests[6])?,
        };
        Ok(NeuronFeatureJournalRecordV1 {
            request,
            runtime,
            receipt: None,
        })
    }
}

impl Observed {
    pub(super) fn decode(
        self,
        record: &NeuronFeatureJournalRecordV1,
    ) -> Result<NeuronFeatureReceiptV1, Error> {
        let status = match self.status {
            0 => NeuronFeatureTerminalStatusV1::Succeeded,
            1 => NeuronFeatureTerminalStatusV1::Failed,
            2 => NeuronFeatureTerminalStatusV1::Cancelled,
            _ => return Err(invalid()),
        };
        let receipt = build_neuron_feature_receipt_v1(
            &record.request,
            record.runtime.clone(),
            NeuronFeatureObservationV1 {
                encoder_digest: digest(&self.encoder_digest)?,
                head_digest: digest(&self.head_digest)?,
                drive_q24: self.drive_q24,
                prediction_q24: self.prediction_q24,
                observed_memory_bytes: self.measurements[0],
                transient_allocation_bytes: self.measurements[1],
                queue_age_micros: self.measurements[2],
                latency_micros: self.measurements[3],
                status,
            },
        )
        .map_err(|_| invalid())?;
        if receipt.receipt_digest != digest(&self.receipt_digest)? {
            return Err(invalid());
        }
        Ok(receipt)
    }
}

fn digest(value: &str) -> Result<Digest32, Error> {
    Digest32::from_str(value).map_err(|_| invalid())
}

fn invalid() -> Error {
    Error::CorruptJournal("neuron feature codec")
}
