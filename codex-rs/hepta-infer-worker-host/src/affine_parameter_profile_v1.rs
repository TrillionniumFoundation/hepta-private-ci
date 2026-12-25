//! Single-owner affine parameter admission. No execution, selection or state write.
//! The native image pins describe a host-selected runtime; this module does not
//! load or attest an executable. Existing SequenceReader V1 remains unchanged.

use std::str::FromStr;
use std::sync::Arc;

use codex_hepta_agentd::AgentdCellParameterErrorV1;
use codex_hepta_agentd::AgentdCellParameterReaderV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;

const Q: u64 = 1 << 24;
type Error = AgentdCellParameterErrorV1;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum AffineReadoutKindV1 {
    /// Independent [0, 1] scores; no distribution or calibration guarantee.
    UnitInterval,
    SignedWire,
    /// Joint Q24 probabilities, rounded by largest remainder with ascending
    /// parameter-head index ties; legal mass does not imply calibration.
    Simplex,
}

impl AffineReadoutKindV1 {
    pub fn export_name(self) -> &'static str {
        match self {
            Self::UnitInterval => "readout",
            Self::SignedWire => "readout_signed",
            Self::Simplex => "readout_simplex",
        }
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Document {
    schema: String,
    profile: AffineReadoutKindV1,
    encoding: String,
    cell_id: String,
    features: usize,
    heads: usize,
    state_width: usize,
    coordinates: Vec<usize>,
    units: Vec<String>,
    source_encodings: [String; 6],
    image_digest: String,
    compiler_digest: String,
    device_digest: String,
    weights: Vec<u64>,
}

/// Integrity-checked, immutable proposal data, not an artifact selection grant.
/// Weights are head-major u64 words, signed Q24 + 8Q; bias is the last word.
/// Each head declares its drive coordinate and unit; unused drive/prediction
/// coordinates are zero. Input is exactly one valid, already normalized row.
pub struct AffineParameterProfileV1 {
    document: Document,
    artifact: Digest32,
    cell_id: StableId,
    encodings: [Digest32; 6],
    outputs: Vec<(usize, Digest32)>,
    runtime_digest: Digest32,
    device_digest: Digest32,
}

impl AffineParameterProfileV1 {
    pub fn decode(bytes: &[u8], selected: Digest32) -> Result<Self, Error> {
        if bytes.len() > 64 * 1024 || selected.is_zero() || Digest32::of_bytes(bytes) != selected {
            return Err(Error::Binding);
        }
        let d: Document = serde_json::from_slice(bytes).map_err(|_| Error::Binding)?;
        if d.schema != "hepta.affine-parameters.v1"
            || d.encoding != "u64le-q24-offset-weight8-input1"
            || !(1..=64).contains(&d.features)
            || !(1..=16).contains(&d.heads)
            || !(5..=256).contains(&d.state_width)
            || d.coordinates.len() != d.heads
            || d.units.len() != d.heads
            || d.weights.len() != d.heads * (d.features + 1)
            || d.weights.iter().any(|w| *w > 16 * Q)
            || d.cell_id.len() > 256
        {
            return Err(Error::Binding);
        }
        if d.profile == AffineReadoutKindV1::SignedWire
            && d.weights
                .chunks_exact(d.features + 1)
                .any(|head| head.iter().map(|w| w.abs_diff(8 * Q)).sum::<u64>() > 8 * Q)
        {
            return Err(Error::Binding);
        }
        if d.profile == AffineReadoutKindV1::Simplex {
            let stride = d.features + 1;
            let offset = 8 * Q;
            let encoded_zero_sum = offset * d.heads as u64;
            let mut encoded_bias_sum = 0;
            // The shared word/shape checks above bound each row L1 by 512Q
            // and each encoded column sum by 256Q, before any arithmetic here.
            for head in d.weights.chunks_exact(stride) {
                let bias = head[d.features];
                let l1 = head[..d.features]
                    .iter()
                    .map(|word| word.abs_diff(offset))
                    .sum::<u64>();
                if bias < offset || bias - offset < l1 {
                    return Err(Error::Binding);
                }
                encoded_bias_sum += bias;
            }
            if encoded_bias_sum != encoded_zero_sum + Q
                || (0..d.features).any(|column| {
                    d.weights
                        .chunks_exact(stride)
                        .map(|head| head[column])
                        .sum::<u64>()
                        != encoded_zero_sum
                })
            {
                return Err(Error::Binding);
            }
        }
        let cell_id = StableId::new(d.cell_id.clone()).map_err(|_| Error::Binding)?;
        let mut encodings = [Digest32::ZERO; 6];
        for (out, value) in encodings.iter_mut().zip(&d.source_encodings) {
            *out = parse_digest(value)?;
        }
        let mut outputs = Vec::with_capacity(d.heads);
        for (&coordinate, unit) in d.coordinates.iter().zip(&d.units) {
            if coordinate >= d.state_width || outputs.iter().any(|(old, _)| *old == coordinate) {
                return Err(Error::Binding);
            }
            outputs.push((coordinate, parse_digest(unit)?));
        }
        let runtime_contract: &[u8] = match d.profile {
            AffineReadoutKindV1::UnitInterval | AffineReadoutKindV1::SignedWire => {
                b"corev9;x64;u64le;q24;ties-even;extent=1048576;rows=1;zero-prediction"
            }
            AffineReadoutKindV1::Simplex => {
                b"corev9;x64;u64le;q24;largest-remainder;head-index-tie=ascending;extent=1048576;rows=1;zero-prediction"
            }
        };
        let runtime_digest = Digest32::of_parts(&[
            b"hepta.affine-native-runtime.v1\0",
            parse_digest(&d.image_digest)?.as_array(),
            parse_digest(&d.compiler_digest)?.as_array(),
            d.profile.export_name().as_bytes(),
            runtime_contract,
        ]);
        let device_digest = parse_digest(&d.device_digest)?;
        Ok(Self {
            document: d,
            artifact: selected,
            cell_id,
            encodings,
            outputs,
            runtime_digest,
            device_digest,
        })
    }

    pub fn shape(&self) -> (usize, usize) {
        (self.document.features, self.document.heads)
    }

    pub fn kind(&self) -> AffineReadoutKindV1 {
        self.document.profile
    }

    pub fn outputs(&self) -> &[(usize, Digest32)] {
        &self.outputs
    }

    pub fn native_weights(&self) -> Vec<u8> {
        self.document
            .weights
            .iter()
            .flat_map(|w| w.to_le_bytes())
            .collect()
    }

    pub fn output_schema_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.affine-output.v1;zero-unmapped;zero-prediction\0".to_vec();
        bytes.extend_from_slice(self.document.profile.export_name().as_bytes());
        bytes.extend_from_slice(&(self.document.state_width as u64).to_be_bytes());
        for (coordinate, unit) in &self.outputs {
            bytes.extend_from_slice(&(*coordinate as u64).to_be_bytes());
            bytes.extend_from_slice(unit.as_array());
        }
        Digest32::of_bytes(&bytes)
    }

    /// Pure proposal identity; the actual selected host tuple is checked at bind.
    pub fn runtime(&self, model_id: StableId) -> NeuronModelRuntimeTupleV1 {
        NeuronModelRuntimeTupleV1 {
            model_manifest_digest: Digest32::of_parts(&[
                b"hepta.affine-manifest.v1\0",
                self.artifact.as_array(),
                self.runtime_digest.as_array(),
                self.device_digest.as_array(),
                model_id.as_str().as_bytes(),
            ]),
            model_id,
            weights_digest: self.artifact,
            tokenizer_digest: self.encodings[1],
            preprocessor_digest: self.encodings[4],
            quantization_digest: self.encodings[3],
            runtime_digest: self.runtime_digest,
            device_digest: self.device_digest,
        }
    }

    /// The validated bundle digest already binds all three exact CAS references.
    pub fn composition_digest(&self, bundle: Digest32, state_schema: Digest32) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.affine-owned-composition.v1;one-valid-row\0",
            bundle.as_array(),
            self.artifact.as_array(),
            self.output_schema_digest().as_array(),
            state_schema.as_array(),
        ])
    }
}

/// Holds the original owners and immutable source. Admission is not permission
/// to dispatch; source freshness, RunStart/FinalUse and WAL remain host duties.
pub struct OwnedAffineParametersV1 {
    parameters: AgentdCellParameterReaderV1,
    profile: AffineParameterProfileV1,
    sequence: Arc<ImmutableFeatureSequenceV3>,
}

impl OwnedAffineParametersV1 {
    pub fn bind(
        mut parameters: AgentdCellParameterReaderV1,
        sequence: Arc<ImmutableFeatureSequenceV3>,
        selected_runtime: NeuronModelRuntimeTupleV1,
    ) -> Result<Self, Error> {
        let profile = AffineParameterProfileV1::decode(
            parameters.head_bytes(),
            parameters.bundle().head.artifact.content_digest,
        )?;
        let source = sequence.identity();
        let d = parameters.definition();
        let c = &parameters.compatibility().components;
        let runtime = &d.runtime;
        let expected = NeuronModelRuntimeTupleV1 {
            model_id: runtime.model_id.clone(),
            model_manifest_digest: runtime.model_manifest_digest,
            weights_digest: runtime.weights_digest,
            tokenizer_digest: runtime.tokenizer_digest,
            preprocessor_digest: runtime.preprocessor_digest,
            quantization_digest: runtime.quantization_digest,
            runtime_digest: runtime.runtime_digest,
            device_digest: runtime.device_digest,
        };
        if profile.cell_id != d.cell_id
            || profile.runtime(runtime.model_id.clone()) != selected_runtime
            || selected_runtime != expected
            || runtime.head_digest != profile.artifact
            || runtime.state_width != profile.document.state_width
            || runtime.input_feature_dimension != profile.document.features
            || source.base.generation != runtime.generation
            || source.base.encoder_digest != runtime.encoder_digest
            || sequence.shape() != (1, profile.document.features)
            || sequence.mask() != [1]
            || sequence
                .values_q24()
                .iter()
                .any(|x| !(-(Q as i64)..=Q as i64).contains(x))
            || profile.encodings
                != [
                    source.base.encoder_digest,
                    source.base.tokenizer_digest,
                    source.base.normalizer_digest,
                    source.base.quantization_digest,
                    source.preprocessing_digest,
                    source.adapter_digest,
                ]
            || [c.encoder, c.tokenizer, c.normalizer, c.numeric_profile] != profile.encodings[..4]
            || c.output_schema != profile.output_schema_digest()
            || c.composition
                != profile.composition_digest(parameters.bundle().bundle_digest, c.state_schema)
        {
            return Err(Error::Binding);
        }
        parameters.require_current()?;
        Ok(Self {
            parameters,
            profile,
            sequence,
        })
    }

    /// Refresh the original CURRENT/clock before exposing held numerical material.
    /// No reload, owner replacement, source expiry renewal or authority is issued.
    /// Returned references do not retain owner locks; use the callback for that.
    pub fn current_material(
        &mut self,
    ) -> Result<(&AffineParameterProfileV1, &ImmutableFeatureSequenceV3), Error> {
        self.parameters.require_current()?;
        Ok((&self.profile, &self.sequence))
    }

    /// Borrow the same profile/source while the original parameter owners stay
    /// locked. The callback inherits the original Reader's synchronous-use rules.
    /// This grants no source access or FinalUse and does not load or call a model.
    pub fn with_current_material<T>(
        &mut self,
        use_material: impl for<'a> FnOnce(
            &'a AffineParameterProfileV1,
            &'a ImmutableFeatureSequenceV3,
        ) -> T,
    ) -> Result<T, Error> {
        let profile = &self.profile;
        let sequence = self.sequence.as_ref();
        self.parameters
            .with_current_material(|_, _| use_material(profile, sequence))
    }
}

fn parse_digest(value: &str) -> Result<Digest32, Error> {
    let digest = Digest32::from_str(value).map_err(|_| Error::Binding)?;
    if digest.is_zero() {
        return Err(Error::Binding);
    }
    Ok(digest)
}
