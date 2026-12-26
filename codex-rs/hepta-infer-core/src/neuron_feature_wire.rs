//! Bounded journal encodings for the existing single-feature contract.
//! These encodings preserve complete inputs and observations; they confer no authority.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::super::Error;
use crate::NeuronFeatureObservationV1;
use crate::NeuronFeatureReceiptV1;
use crate::NeuronFeatureRequestV1;
use crate::NeuronFeatureTerminalStatusV1;
use crate::NeuronModelRuntimeTupleV1;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct RequestWire {
    request_id: String,
    generation: u64,
    model_id: String,
    encoder_digest: String,
    head_digest: String,
    weights_digest: String,
    input_digest: String,
    feature_vector_q24: Vec<i64>,
    expected_output_width: usize,
}

impl RequestWire {
    pub(super) fn from_request(request: &NeuronFeatureRequestV1) -> Self {
        Self {
            request_id: request.request_id.to_string(),
            generation: request.generation.get(),
            model_id: request.model_id.to_string(),
            encoder_digest: request.encoder_digest.to_string(),
            head_digest: request.head_digest.to_string(),
            weights_digest: request.weights_digest.to_string(),
            input_digest: request.input_digest.to_string(),
            feature_vector_q24: request.feature_vector_q24.clone(),
            expected_output_width: request.expected_output_width,
        }
    }

    pub(super) fn decode(&self) -> Result<NeuronFeatureRequestV1, Error> {
        // Reject lengths before cloning either vector or identifier.
        if self.feature_vector_q24.is_empty()
            || self.feature_vector_q24.len() > 512
            || self.expected_output_width == 0
            || self.expected_output_width > 512
        {
            return Err(Error::CapacityExceeded);
        }
        Ok(NeuronFeatureRequestV1 {
            request_id: id(&self.request_id)?,
            generation: Generation::new(self.generation).map_err(|_| Error::InvalidTransition)?,
            model_id: id(&self.model_id)?,
            encoder_digest: digest(&self.encoder_digest)?,
            head_digest: digest(&self.head_digest)?,
            weights_digest: digest(&self.weights_digest)?,
            input_digest: digest(&self.input_digest)?,
            feature_vector_q24: self.feature_vector_q24.clone(),
            expected_output_width: self.expected_output_width,
        })
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct RuntimeWire {
    model_id: String,
    model_manifest_digest: String,
    weights_digest: String,
    tokenizer_digest: String,
    preprocessor_digest: String,
    quantization_digest: String,
    runtime_digest: String,
    device_digest: String,
}

impl RuntimeWire {
    pub(super) fn from_runtime(runtime: &NeuronModelRuntimeTupleV1) -> Self {
        Self {
            model_id: runtime.model_id.to_string(),
            model_manifest_digest: runtime.model_manifest_digest.to_string(),
            weights_digest: runtime.weights_digest.to_string(),
            tokenizer_digest: runtime.tokenizer_digest.to_string(),
            preprocessor_digest: runtime.preprocessor_digest.to_string(),
            quantization_digest: runtime.quantization_digest.to_string(),
            runtime_digest: runtime.runtime_digest.to_string(),
            device_digest: runtime.device_digest.to_string(),
        }
    }

    pub(super) fn decode(&self) -> Result<NeuronModelRuntimeTupleV1, Error> {
        Ok(NeuronModelRuntimeTupleV1 {
            model_id: id(&self.model_id)?,
            model_manifest_digest: digest(&self.model_manifest_digest)?,
            weights_digest: digest(&self.weights_digest)?,
            tokenizer_digest: digest(&self.tokenizer_digest)?,
            preprocessor_digest: digest(&self.preprocessor_digest)?,
            quantization_digest: digest(&self.quantization_digest)?,
            runtime_digest: digest(&self.runtime_digest)?,
            device_digest: digest(&self.device_digest)?,
        })
    }
}

/// Full observed output, not an authentication or a fabricated usage estimate.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct TerminalWire {
    request_digest: String,
    runtime_tuple_digest: String,
    output_digest: String,
    receipt_digest: String,
    encoder_digest: String,
    head_digest: String,
    drive_q24: Vec<i64>,
    prediction_q24: Vec<i64>,
    observed_memory_bytes: u64,
    transient_allocation_bytes: u64,
    queue_age_micros: u64,
    latency_micros: u64,
    status: TerminalStatus,
    pub(super) observed_tokens: Option<u32>,
    pub(super) observed_usage_units: Option<u64>,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub(super) enum TerminalStatus {
    Succeeded,
    Failed,
    Cancelled,
}

impl TerminalWire {
    pub(super) fn from_receipt(
        receipt: &NeuronFeatureReceiptV1,
        observed_tokens: Option<u32>,
        observed_usage_units: Option<u64>,
    ) -> Result<Self, Error> {
        let status = match receipt.status {
            NeuronFeatureTerminalStatusV1::Succeeded => TerminalStatus::Succeeded,
            NeuronFeatureTerminalStatusV1::Failed => TerminalStatus::Failed,
            NeuronFeatureTerminalStatusV1::Cancelled => TerminalStatus::Cancelled,
            NeuronFeatureTerminalStatusV1::Indeterminate => {
                return Err(Error::TerminalObservationMissing);
            }
        };
        Ok(Self {
            request_digest: receipt.request_digest.to_string(),
            runtime_tuple_digest: receipt.runtime_tuple_digest.to_string(),
            output_digest: receipt.output_digest.to_string(),
            receipt_digest: receipt.receipt_digest.to_string(),
            encoder_digest: receipt.encoder_digest.to_string(),
            head_digest: receipt.head_digest.to_string(),
            drive_q24: receipt.drive_q24.clone(),
            prediction_q24: receipt.prediction_q24.clone(),
            observed_memory_bytes: receipt.observed_memory_bytes,
            transient_allocation_bytes: receipt.transient_allocation_bytes,
            queue_age_micros: receipt.queue_age_micros,
            latency_micros: receipt.latency_micros,
            status,
            observed_tokens,
            observed_usage_units,
        })
    }

    pub(super) fn receipt(
        &self,
        request: &NeuronFeatureRequestV1,
        runtime: NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureReceiptV1, Error> {
        if self.drive_q24.len() > 512 || self.prediction_q24.len() > 512 {
            return Err(Error::CapacityExceeded);
        }
        let observation = NeuronFeatureObservationV1 {
            encoder_digest: digest_allow_zero(&self.encoder_digest)?,
            head_digest: digest_allow_zero(&self.head_digest)?,
            drive_q24: self.drive_q24.clone(),
            prediction_q24: self.prediction_q24.clone(),
            observed_memory_bytes: self.observed_memory_bytes,
            transient_allocation_bytes: self.transient_allocation_bytes,
            queue_age_micros: self.queue_age_micros,
            latency_micros: self.latency_micros,
            status: match self.status {
                TerminalStatus::Succeeded => NeuronFeatureTerminalStatusV1::Succeeded,
                TerminalStatus::Failed => NeuronFeatureTerminalStatusV1::Failed,
                TerminalStatus::Cancelled => NeuronFeatureTerminalStatusV1::Cancelled,
            },
        };
        let receipt = crate::build_neuron_feature_receipt_v1(request, runtime, observation)
            .map_err(|_| Error::AssignmentMismatch)?;
        if receipt.request_digest != digest(&self.request_digest)?
            || receipt.runtime_tuple_digest != digest(&self.runtime_tuple_digest)?
            || receipt.output_digest != digest(&self.output_digest)?
            || receipt.receipt_digest != digest(&self.receipt_digest)?
        {
            return Err(Error::AssignmentMismatch);
        }
        Ok(receipt)
    }
}

pub(super) fn digest(value: &str) -> Result<Digest32, Error> {
    super::super::validate_digest(value, "neuron feature")?;
    value
        .parse()
        .map_err(|_| Error::InvalidDigest("neuron feature"))
}

fn digest_allow_zero(value: &str) -> Result<Digest32, Error> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(Error::InvalidDigest("neuron observation"));
    }
    value
        .parse()
        .map_err(|_| Error::InvalidDigest("neuron observation"))
}

fn id(value: &str) -> Result<StableId, Error> {
    super::super::validate_identity(value, "neuron feature")?;
    StableId::new(value).map_err(|_| Error::InvalidIdentity("neuron feature"))
}
