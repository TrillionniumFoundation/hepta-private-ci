//! Strict research wire types for the real HMCELL3 public API.
//! This packet is content, not model-use or publication authority.

use codex_hepta_neuron::NeuronCalibrationProfileV1;
use codex_hepta_neuron::NeuronResourceEnvelopeV1;
use codex_hepta_neuron::NeuronRuntimeConfigV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

pub const QUERY_PROFILE: &[u8] =
    b"hepta.memory-router.identity-i16le-q12.v1:raw=encoded;order=little;range=[-4096,4096];dimension=artifact";
pub const PROJECTION_PROFILE: &[u8] =
    b"hepta.memory-router.drive.v1:real-heads=[0,1,2,3];clip-raw=[-16777216,16777216];u=word/16777216;bias=[u/8,-u/8];temperature=1";
pub const REQUEST_SCHEMA: &str = "hepta.memory-router.builder.request.v1";
pub const Q24: i64 = 1 << 24;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Scheduler {
    Serial,
    AtomicBatch,
}

impl Scheduler {
    pub fn nu_denominator(&self) -> u64 {
        match self {
            Self::Serial => 12_884_901_888,
            Self::AtomicBatch => 8_589_934_592,
        }
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ComparisonScope {
    UniformSameQuery,
    FixedDrivePair,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    pub schema: String,
    pub execution_id: String,
    pub payload: Payload,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(
    tag = "operation",
    content = "arguments",
    rename_all = "snake_case",
    deny_unknown_fields
)]
pub enum Payload {
    Initial(Initial),
    Compare(Box<Compare>),
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Initial {
    pub endpoint: Endpoint,
    pub scheduler: Scheduler,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Compare {
    pub source: Endpoint,
    pub candidate: Endpoint,
    pub active_origin_identity: String,
    pub active_version_identity: String,
    pub active_drive_q24: [i64; 4],
    pub mode: ComparisonScope,
    pub scheduler: Scheduler,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Endpoint {
    pub artifact_path: String,
    pub manifest_path: String,
    pub selected: Config,
    pub query_bytes: Vec<u8>,
}

impl Endpoint {
    pub fn query_q12(&self) -> Result<Vec<i16>, String> {
        if self.query_bytes.is_empty()
            || self.query_bytes.len() > 1024
            || !self.query_bytes.chunks_exact(2).remainder().is_empty()
        {
            return Err("invalid_query_byte_length".to_owned());
        }
        let words = self
            .query_bytes
            .chunks_exact(2)
            .map(|pair| i16::from_le_bytes([pair[0], pair[1]]))
            .collect::<Vec<_>>();
        if words.iter().any(|word| !(-4096..=4096).contains(word)) {
            return Err("invalid_query_q12_word".to_owned());
        }
        Ok(words)
    }
}

fn digest(value: &str) -> Result<Digest32, String> {
    value
        .parse()
        .map_err(|_| "invalid_digest_encoding".to_owned())
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Config {
    pub config_id: String,
    pub generation: u64,
    pub model_id: String,
    pub model_manifest_digest: String,
    pub encoder_digest: String,
    pub head_digest: String,
    pub weights_digest: String,
    pub tokenizer_digest: String,
    pub preprocessor_digest: String,
    pub quantization_digest: String,
    pub runtime_digest: String,
    pub device_digest: String,
    pub normalization_digest: String,
    pub native_config_digest: String,
    pub input_feature_dimension: usize,
    pub state_width: usize,
    pub modulator_dimension: usize,
    pub calibration: Calibration,
    pub resource_envelope: Envelope,
}

impl Config {
    pub fn native(&self) -> Result<NeuronRuntimeConfigV1, String> {
        let query_profile = Digest32::of_bytes(QUERY_PROFILE);
        if digest(&self.encoder_digest)? != query_profile
            || digest(&self.preprocessor_digest)? != query_profile
        {
            return Err("query_pipeline_profile_mismatch".to_owned());
        }
        Ok(NeuronRuntimeConfigV1 {
            config_id: StableId::new(self.config_id.as_str())
                .map_err(|_| "invalid_config_id".to_owned())?,
            generation: Generation::new(self.generation)
                .map_err(|_| "invalid_generation".to_owned())?,
            model_id: StableId::new(self.model_id.as_str())
                .map_err(|_| "invalid_model_id".to_owned())?,
            model_manifest_digest: digest(&self.model_manifest_digest)?,
            encoder_digest: query_profile,
            head_digest: digest(&self.head_digest)?,
            weights_digest: digest(&self.weights_digest)?,
            tokenizer_digest: digest(&self.tokenizer_digest)?,
            preprocessor_digest: query_profile,
            quantization_digest: digest(&self.quantization_digest)?,
            runtime_digest: digest(&self.runtime_digest)?,
            device_digest: digest(&self.device_digest)?,
            normalization_digest: digest(&self.normalization_digest)?,
            native_config_digest: digest(&self.native_config_digest)?,
            input_feature_dimension: self.input_feature_dimension,
            state_width: self.state_width,
            modulator_dimension: self.modulator_dimension,
            calibration: self.calibration.native()?,
            resource_envelope: NeuronResourceEnvelopeV1 {
                p95_latency_micros: self.resource_envelope.p95_latency_micros,
                p99_latency_micros: self.resource_envelope.p99_latency_micros,
                transient_allocation_bytes: self.resource_envelope.transient_allocation_bytes,
                checkpoint_bytes: self.resource_envelope.checkpoint_bytes,
                write_amplification_ppm: self.resource_envelope.write_amplification_ppm,
            },
        })
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Calibration {
    pub calibration_artifact_digest: String,
    pub ood_artifact_digest: String,
    pub generation: u64,
    pub valid_from_sequence: u64,
    pub expires_after_sequence: u64,
    pub zero_confidence_error_q24: i64,
    pub maximum_in_domain_error_q24: i64,
    pub minimum_confidence_ppm: u32,
    pub maximum_ood_ppm: u32,
    pub minimum_active_ppm: u32,
    pub maximum_active_ppm: u32,
    pub maximum_projection_count: u32,
    pub measured_ece_ppm: u32,
    pub maximum_ece_ppm: u32,
    pub measured_false_acceptance_ppm: u32,
    pub maximum_false_acceptance_ppm: u32,
}

impl Calibration {
    pub fn native(&self) -> Result<NeuronCalibrationProfileV1, String> {
        Ok(NeuronCalibrationProfileV1 {
            calibration_artifact_digest: digest(&self.calibration_artifact_digest)?,
            ood_artifact_digest: digest(&self.ood_artifact_digest)?,
            generation: Generation::new(self.generation)
                .map_err(|_| "invalid_generation".to_owned())?,
            valid_from_sequence: self.valid_from_sequence,
            expires_after_sequence: self.expires_after_sequence,
            zero_confidence_error_q24: self.zero_confidence_error_q24,
            maximum_in_domain_error_q24: self.maximum_in_domain_error_q24,
            minimum_confidence_ppm: self.minimum_confidence_ppm,
            maximum_ood_ppm: self.maximum_ood_ppm,
            minimum_active_ppm: self.minimum_active_ppm,
            maximum_active_ppm: self.maximum_active_ppm,
            maximum_projection_count: self.maximum_projection_count,
            measured_ece_ppm: self.measured_ece_ppm,
            maximum_ece_ppm: self.maximum_ece_ppm,
            measured_false_acceptance_ppm: self.measured_false_acceptance_ppm,
            maximum_false_acceptance_ppm: self.maximum_false_acceptance_ppm,
        })
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Envelope {
    pub p95_latency_micros: u64,
    pub p99_latency_micros: u64,
    pub transient_allocation_bytes: u64,
    pub checkpoint_bytes: u64,
    pub write_amplification_ppm: u32,
}
