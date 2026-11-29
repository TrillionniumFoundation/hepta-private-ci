//! Narrow stateless Q24 feature protocol over the original generation owner.
//! The profile meters Linux process RSS samples and cumulative requested bytes
//! of the numerical heap buffers. These are distinct observations, not peak RSS,
//! allocator usable size, energy, or the complete host/control cost envelope.

use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_types::Digest32;
use std::mem::size_of;

use crate::CellBackendManifestV2;
use crate::CellGenerationErrorV2;
use crate::NeuronFeatureRequestV1;
use crate::NeuronRuntimeConfigV1;

pub const CELL_Q24_FEATURE_PROFILE_V1: &str = "cell-q24-feature-linux-rss-v1";
const INPUT: &[u8; 8] = b"HQ24F001";
const OUTPUT: &[u8; 8] = b"HQ24R001";

/// Limits of this named numerical-worker profile, retained in the exact input.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellFeatureBudgetV1 {
    pub maximum_process_resident_bytes: u64,
    pub maximum_numerical_heap_allocation_bytes: u64,
}

/// Cumulative Vec capacity requested by this numerical invocation. Process RSS
/// is sampled independently while the output is live. Neither is a peak meter.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellFeatureResultV1 {
    pub drive_q24: Vec<i64>,
    pub prediction_q24: Vec<i64>,
    pub process_resident_bytes: u64,
    pub numerical_heap_allocation_bytes: u64,
    pub latency_micros: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellFeatureInputV1 {
    pub request_digest: Digest32,
    pub generation: u64,
    pub model_id_digest: Digest32,
    pub encoder_digest: Digest32,
    pub head_digest: Digest32,
    pub weights_digest: Digest32,
    pub input_digest: Digest32,
    pub tokenizer_digest: Digest32,
    pub preprocessor_digest: Digest32,
    pub quantization_digest: Digest32,
    pub features_q24: Vec<i64>,
    pub output_width: usize,
    pub budget: CellFeatureBudgetV1,
}

impl CellFeatureInputV1 {
    pub(crate) fn encode(
        request: &NeuronFeatureRequestV1,
        budget: CellFeatureBudgetV1,
        runtime: &NeuronRuntimeConfigV1,
    ) -> Result<Vec<u8>, CellGenerationErrorV2> {
        let request_digest = neuron_feature_request_digest_v1(request)
            .map_err(|_| CellGenerationErrorV2::InvalidBinding)?;
        let mut bytes = INPUT.to_vec();
        bytes.extend_from_slice(&request.generation.get().to_le_bytes());
        for digest in [
            request_digest,
            Digest32::of_bytes(request.model_id.as_str().as_bytes()),
            request.encoder_digest,
            request.head_digest,
            request.weights_digest,
            request.input_digest,
            runtime.tokenizer_digest,
            runtime.preprocessor_digest,
            runtime.quantization_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&(request.feature_vector_q24.len() as u16).to_le_bytes());
        bytes.extend_from_slice(&(request.expected_output_width as u16).to_le_bytes());
        bytes.extend_from_slice(&budget.maximum_process_resident_bytes.to_le_bytes());
        bytes.extend_from_slice(&budget.maximum_numerical_heap_allocation_bytes.to_le_bytes());
        for value in &request.feature_vector_q24 {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        Self::decode(&bytes)?;
        Ok(bytes)
    }

    pub fn decode(bytes: &[u8]) -> Result<Self, CellGenerationErrorV2> {
        let mut read = Read(bytes);
        if &read.take::<8>()? != INPUT {
            return Err(CellGenerationErrorV2::InvalidBinding);
        }
        let generation = u64::from_le_bytes(read.take()?);
        let request_digest = read.digest()?;
        let model_id_digest = read.digest()?;
        let encoder_digest = read.digest()?;
        let head_digest = read.digest()?;
        let weights_digest = read.digest()?;
        let input_digest = read.digest()?;
        let tokenizer_digest = read.digest()?;
        let preprocessor_digest = read.digest()?;
        let quantization_digest = read.digest()?;
        let input_width = usize::from(u16::from_le_bytes(read.take()?));
        let output_width = usize::from(u16::from_le_bytes(read.take()?));
        let budget = CellFeatureBudgetV1 {
            maximum_process_resident_bytes: u64::from_le_bytes(read.take()?),
            maximum_numerical_heap_allocation_bytes: u64::from_le_bytes(read.take()?),
        };
        if generation == 0
            || !(1..=64).contains(&input_width)
            || !(1..=32).contains(&output_width)
            || budget.maximum_process_resident_bytes == 0
            || budget.maximum_numerical_heap_allocation_bytes
                < (input_width * size_of::<i64>()) as u64
        {
            return Err(CellGenerationErrorV2::Capacity);
        }
        let features_q24 = read.vector(input_width)?;
        read.finish()?;
        Ok(Self {
            request_digest,
            generation,
            model_id_digest,
            encoder_digest,
            head_digest,
            weights_digest,
            input_digest,
            tokenizer_digest,
            preprocessor_digest,
            quantization_digest,
            features_q24,
            output_width,
            budget,
        })
    }
}

impl CellFeatureResultV1 {
    pub fn encode(&self) -> Result<Vec<u8>, CellGenerationErrorV2> {
        if !(1..=32).contains(&self.drive_q24.len())
            || self.drive_q24.len() != self.prediction_q24.len()
            || self.process_resident_bytes == 0
            || self.numerical_heap_allocation_bytes == 0
            || self
                .drive_q24
                .iter()
                .chain(&self.prediction_q24)
                .any(|value| !(-8 * (1 << 24)..=8 * (1 << 24)).contains(value))
        {
            return Err(CellGenerationErrorV2::InvalidBinding);
        }
        let mut bytes = Vec::with_capacity(34 + 16 * self.drive_q24.len());
        bytes.extend_from_slice(OUTPUT);
        bytes.extend_from_slice(&(self.drive_q24.len() as u16).to_le_bytes());
        for value in [
            self.process_resident_bytes,
            self.numerical_heap_allocation_bytes,
            self.latency_micros,
        ] {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        for value in self.drive_q24.iter().chain(&self.prediction_q24) {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        Ok(bytes)
    }

    pub fn decode(bytes: &[u8]) -> Result<Self, CellGenerationErrorV2> {
        let mut read = Read(bytes);
        if &read.take::<8>()? != OUTPUT {
            return Err(CellGenerationErrorV2::InvalidBinding);
        }
        let width = usize::from(u16::from_le_bytes(read.take()?));
        if !(1..=32).contains(&width) {
            return Err(CellGenerationErrorV2::Capacity);
        }
        let process_resident_bytes = u64::from_le_bytes(read.take()?);
        let numerical_heap_allocation_bytes = u64::from_le_bytes(read.take()?);
        let latency_micros = u64::from_le_bytes(read.take()?);
        if process_resident_bytes == 0 || numerical_heap_allocation_bytes == 0 {
            return Err(CellGenerationErrorV2::InvalidBinding);
        }
        let drive_q24 = read.vector(width)?;
        let prediction_q24 = read.vector(width)?;
        read.finish()?;
        Ok(Self {
            drive_q24,
            prediction_q24,
            process_resident_bytes,
            numerical_heap_allocation_bytes,
            latency_micros,
        })
    }
}

pub fn cell_q24_feature_manifest_v1(mut manifest: CellBackendManifestV2) -> CellBackendManifestV2 {
    manifest.profile = CELL_Q24_FEATURE_PROFILE_V1.into();
    manifest.input_schema =
        Digest32::of_bytes(b"HQ24F001;full-feature-digest;pins;budget;q24-i64le").into_array();
    manifest.output_schema = Digest32::of_bytes(
        b"HQ24R001;linux-rss-sample;numerical-heap-requested-bytes;drive-prediction",
    )
    .into_array();
    manifest.max_input_bytes = 1024;
    manifest.max_delta_bytes = 1024;
    manifest.max_prefix_bytes = 1024;
    manifest
}

struct Read<'a>(&'a [u8]);
impl Read<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], CellGenerationErrorV2> {
        let (head, tail) = self
            .0
            .split_at_checked(N)
            .ok_or(CellGenerationErrorV2::InvalidBinding)?;
        self.0 = tail;
        head.try_into()
            .map_err(|_| CellGenerationErrorV2::InvalidBinding)
    }
    fn digest(&mut self) -> Result<Digest32, CellGenerationErrorV2> {
        let digest = Digest32::from_array(self.take()?);
        if digest.is_zero() {
            return Err(CellGenerationErrorV2::InvalidBinding);
        }
        Ok(digest)
    }
    fn vector(&mut self, width: usize) -> Result<Vec<i64>, CellGenerationErrorV2> {
        // Result<Vec<_>>::collect may reserve a minimum capacity larger than
        // small input widths. Request the declared capacity before decoding.
        let mut values = Vec::with_capacity(width);
        for _ in 0..width {
            let value = i64::from_le_bytes(self.take()?);
            if !(-8 * (1 << 24)..=8 * (1 << 24)).contains(&value) {
                return Err(CellGenerationErrorV2::InvalidBinding);
            }
            values.push(value);
        }
        Ok(values)
    }
    fn finish(self) -> Result<(), CellGenerationErrorV2> {
        if self.0.is_empty() {
            Ok(())
        } else {
            Err(CellGenerationErrorV2::InvalidBinding)
        }
    }
}
