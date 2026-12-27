//! Source-only request contract for a bounded, advisory research worker.
//!
//! This module validates descriptors, not tensor values, numerical results,
//! execution authority, or scientific qualification. No worker is registered
//! by this proposal. In particular, fixed-main Q24 inputs are not F64 inputs.

use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

pub const CONTRACT: &[u8] = b"hepta.ndu.research-worker.request.v1\0";
pub const MAX_REQUEST_BYTES: usize = 65_536;
pub const MAX_ARTIFACT_BYTES: u64 = 64 * 1024 * 1024;

/// The second variant means 23 blocks, with a 24-word routing residual.
/// It is not an assertion that this variant has passed numerical qualification.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ModelVariant {
    Learned22,
    AdaptiveActor23,
}

impl ModelVariant {
    pub fn parameter_words(self) -> u64 {
        match self {
            Self::Learned22 => 829_263,
            Self::AdaptiveActor23 => 829_287,
        }
    }

    pub fn tag(self) -> u8 {
        match self {
            Self::Learned22 => 1,
            Self::AdaptiveActor23 => 2,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum InitialMode {
    LegacyExact,
    TrainableMixture,
}

/// Exact bytes in a separately authorized, immutable artifact store.
/// A digest here provides identity; it does not authenticate the producer.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ArtifactRef {
    pub bytes: u64,
    pub digest: Digest32,
}

impl ArtifactRef {
    pub fn validate(self, cap: u64) -> Result<(), ContractError> {
        if self.bytes == 0 || self.bytes > cap || self.digest.is_zero() {
            return Err(ContractError::Artifact);
        }
        Ok(())
    }

    pub(crate) fn encode(self, out: &mut Vec<u8>) {
        out.extend_from_slice(&self.bytes.to_be_bytes());
        out.extend_from_slice(self.digest.as_array());
    }
}

/// C-contiguous, little-endian IEEE binary64 words. The worker must validate
/// all actual words and boxes before computation; descriptors do not do so.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F64TensorRef {
    pub shape: Vec<u32>,
    pub artifact: ArtifactRef,
}

impl F64TensorRef {
    fn validate_shape(&self, expected: &[u32]) -> Result<u64, ContractError> {
        if self.shape.as_slice() != expected || expected.is_empty() || expected.len() > 4 {
            return Err(ContractError::Shape);
        }
        let mut words = 1_u64;
        for extent in expected {
            if *extent == 0 {
                return Err(ContractError::Shape);
            }
            words = words
                .checked_mul(u64::from(*extent))
                .ok_or(ContractError::Overflow)?;
        }
        let bytes = words.checked_mul(8).ok_or(ContractError::Overflow)?;
        self.artifact.validate(MAX_ARTIFACT_BYTES)?;
        if self.artifact.bytes != bytes {
            return Err(ContractError::Shape);
        }
        Ok(words)
    }

    fn encode(&self, out: &mut Vec<u8>) {
        out.push(self.shape.len() as u8);
        for extent in &self.shape {
            out.extend_from_slice(&extent.to_be_bytes());
        }
        self.artifact.encode(out);
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ParameterRef {
    pub name: String,
    pub tensor: F64TensorRef,
}

/// The order matches walsh_readout_parameters.NAMES, not main's model codec.
const LEARNED_BLOCKS: [(&str, &[u32]); 22] = [
    ("stem_w", &[4, 4, 768]),
    ("stem_b", &[4, 4]),
    ("fusion_w", &[5, 20]),
    ("fusion_b", &[5]),
    ("head_w0", &[16448, 16]),
    ("head_b0", &[16448]),
    ("head_w1", &[3072, 16]),
    ("head_b1", &[3072]),
    ("head_w2", &[16000, 16]),
    ("head_b2", &[16000]),
    ("head_w3", &[12288, 16]),
    ("head_b3", &[12288]),
    ("body", &[76]),
    ("adapter", &[8, 6]),
    ("driver_raw", &[2, 5]),
    ("actor_w", &[15, 3]),
    ("actor_b", &[3]),
    ("initial_gain", &[8, 49]),
    ("initial_bias", &[8, 49]),
    ("initial_mix", &[8]),
    ("readout_potentials", &[8, 8, 49]),
    ("readout_mix", &[8]),
];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResourceLimits {
    pub wall_millis: u64,
    pub cpu_millis: u64,
    pub memory_bytes: u64,
    pub retained_bytes: u64,
}

impl ResourceLimits {
    fn validate(self) -> Result<(), ContractError> {
        // New transport bounds only. A caller may choose stricter limits.
        // These are not execution approval or a calibrated NDU utility fee.
        if self.wall_millis == 0
            || self.wall_millis > 900_000
            || self.cpu_millis == 0
            || self.cpu_millis > self.wall_millis
            || self.memory_bytes == 0
            || self.memory_bytes > 4 * 1024 * 1024 * 1024
            || self.retained_bytes == 0
            || self.retained_bytes > 6 * 1024 * 1024 * 1024
        {
            return Err(ContractError::ResourceBounds);
        }
        Ok(())
    }
}

/// Proposed first operation: the existing full-tree diagnostic lane only.
///
/// A separate frozen profile is needed for actual deployment costs, online
/// action selection, hard outputs, target release, or learning. This request
/// has no target path, credential, execution command, or new-data selector.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchRequest {
    pub variant: ModelVariant,
    pub initial_mode: InitialMode,
    pub batch: u8,
    pub source_manifest: Digest32,
    pub environment_manifest: Digest32,
    pub numerical_profile: Digest32,
    pub prior_qualification: Digest32,
    pub owner_identity: Digest32,
    pub encoder_model: Digest32,
    pub encoder_environment: Digest32,
    pub encoder_return_and_conversion: Digest32,
    pub visible_input_manifest: Digest32,
    pub parameters: Vec<ParameterRef>,
    /// Per-row order is Text, Image, Audio, Video, including observed masks.
    pub visible_packets: Vec<[ArtifactRef; 4]>,
    pub embedding: F64TensorRef,
    pub missing: F64TensorRef,
    pub kernel_weight: F64TensorRef,
    pub kernel_bias: F64TensorRef,
    /// Fixed retained G/M, anchor and extension contract, with its own schema.
    /// The worker must validate the complete descriptor and original words.
    pub retained_leaf_diagnostic: ArtifactRef,
    pub qualification_initial_fee: F64TensorRef,
    pub resources: ResourceLimits,
}

impl ResearchRequest {
    pub fn canonical_bytes(&self) -> Result<Vec<u8>, ContractError> {
        if !(1..=2).contains(&self.batch) {
            return Err(ContractError::Batch);
        }
        self.resources.validate()?;
        let identities = [
            self.source_manifest,
            self.environment_manifest,
            self.numerical_profile,
            self.prior_qualification,
            self.owner_identity,
            self.encoder_model,
            self.encoder_environment,
            self.encoder_return_and_conversion,
            self.visible_input_manifest,
        ];
        if identities.iter().any(|digest| digest.is_zero()) {
            return Err(ContractError::Identity);
        }
        let expected_count = match self.variant {
            ModelVariant::Learned22 => 22,
            ModelVariant::AdaptiveActor23 => 23,
        };
        if self.parameters.len() != expected_count {
            return Err(ContractError::ParameterLayout);
        }
        let mut words = 0_u64;
        for (parameter, (name, shape)) in self.parameters.iter().zip(LEARNED_BLOCKS) {
            if parameter.name != name {
                return Err(ContractError::ParameterLayout);
            }
            words = words
                .checked_add(parameter.tensor.validate_shape(shape)?)
                .ok_or(ContractError::Overflow)?;
        }
        if self.variant == ModelVariant::AdaptiveActor23 {
            let residual = &self.parameters[22];
            if residual.name != "actor_mass" {
                return Err(ContractError::ParameterLayout);
            }
            words += residual.tensor.validate_shape(&[8, 3])?;
        }
        if words != self.variant.parameter_words() {
            return Err(ContractError::ParameterLayout);
        }
        let n = u32::from(self.batch);
        self.embedding.validate_shape(&[n, 4, 768])?;
        self.missing.validate_shape(&[n, 4])?;
        self.kernel_weight.validate_shape(&[15, 2])?;
        self.kernel_bias.validate_shape(&[2])?;
        self.qualification_initial_fee.validate_shape(&[n])?;
        if self.visible_packets.len() != usize::from(self.batch) {
            return Err(ContractError::Batch);
        }
        for row in &self.visible_packets {
            for packet in row {
                packet.validate(MAX_ARTIFACT_BYTES)?;
            }
        }
        self.retained_leaf_diagnostic.validate(MAX_ARTIFACT_BYTES)?;

        let mut out = Vec::with_capacity(4096);
        out.extend_from_slice(CONTRACT);
        out.extend_from_slice(&[self.variant.tag(), self.batch]);
        out.push(match self.initial_mode {
            InitialMode::LegacyExact => 0,
            InitialMode::TrainableMixture => 1,
        });
        // Fixed tags: F64 LE/C-order; state b8/a320/age64/escape8;
        // readout 16; Emit/A/B; depth2/ticks16; legacy reference clock;
        // retained-leaf diagnostic; no product selection authority.
        out.extend_from_slice(b"f64le-c:8-320-64-8:r16:EAB:d2:t16:reference:diagnostic\0");
        for digest in identities {
            out.extend_from_slice(digest.as_array());
        }
        out.push(expected_count as u8);
        for parameter in &self.parameters {
            out.push(parameter.name.len() as u8);
            out.extend_from_slice(parameter.name.as_bytes());
            parameter.tensor.encode(&mut out);
        }
        for row in &self.visible_packets {
            for packet in row {
                packet.encode(&mut out);
            }
        }
        for tensor in [
            &self.embedding,
            &self.missing,
            &self.kernel_weight,
            &self.kernel_bias,
            &self.qualification_initial_fee,
        ] {
            tensor.encode(&mut out);
        }
        self.retained_leaf_diagnostic.encode(&mut out);
        for value in [
            self.resources.wall_millis,
            self.resources.cpu_millis,
            self.resources.memory_bytes,
            self.resources.retained_bytes,
        ] {
            out.extend_from_slice(&value.to_be_bytes());
        }
        if out.len() > MAX_REQUEST_BYTES {
            return Err(ContractError::RequestSize);
        }
        Ok(out)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ContractError {
    Artifact,
    Shape,
    Overflow,
    Batch,
    Identity,
    ParameterLayout,
    ResourceBounds,
    RequestSize,
}

impl fmt::Display for ContractError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl Error for ContractError {}
