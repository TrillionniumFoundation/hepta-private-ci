//! Byte-bound two-context floor control; the existing HCSNO002 model is reused.
use crate::HcsnQviBoundaryOutputModelV2;
use crate::hcsn_qvi_floor400_contract::*;
use codex_hepta_types::Digest32;

/// Immutable owner of the physical model and the original synthetic innovation
/// law. The old learned actor words are retained for identity only, never run.
pub struct HcsnQviFloor400ModelV1 {
    pub(crate) output: HcsnQviBoundaryOutputModelV2,
    pub(crate) digest: Digest32,
    pub(crate) native: Digest32,
    pub(crate) driver: [[f64; 5]; 2],
    pub(crate) signal_weight: [[f64; 2]; 15],
    pub(crate) signal_bias: [f64; 2],
    pub(crate) observed: [[f64; 64]; 2],
}

fn extend_words<'a>(bytes: &mut Vec<u8>, values: impl Iterator<Item = &'a f64>) {
    for value in values {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
}

impl HcsnQviFloor400ModelV1 {
    pub fn decode(
        output: HcsnQviBoundaryOutputModelV2,
        bytes: &[u8],
    ) -> Result<Self, HcsnQviFloor400ErrorV1> {
        if bytes.len() != HCSN_QVI_FLOOR400_MODEL_BYTES_V1
            || &bytes[..8] != b"HCSNF001"
            || bytes[8..12] != 1_u32.to_be_bytes()
            || bytes[12..16] != 40_u32.to_be_bytes()
        {
            return Err(HcsnQviFloor400ErrorV1::Envelope);
        }
        let ids: [Digest32; 6] =
            std::array::from_fn(|i| digest_word(&bytes[16 + 32 * i..48 + 32 * i]));
        if ids[0] != output.digest()
            || ids[1].to_string() != ORIGINAL_ARRAYS
            || ids[2].to_string() != SELECTED_MODEL
            || ids[3].to_string() != SELECTED_POLICY
            || ids[5].to_string() != HCSN_QVI_FLOOR400_NATIVE_SHA256_V1
            || output.parameters().checkpoint_digest != ids[1]
            || output.parameters().source_checkpoint_digest != ids[1]
        {
            return Err(HcsnQviFloor400ErrorV1::Binding);
        }
        let mut offset = 208;
        let mut next = || {
            let value = float_word(&bytes[offset..offset + 8]);
            offset += 8;
            value
        };
        let driver: [[f64; 5]; 2] = std::array::from_fn(|_| std::array::from_fn(|_| next()));
        let signal_weight: [[f64; 2]; 15] =
            std::array::from_fn(|_| std::array::from_fn(|_| next()));
        let signal_bias: [f64; 2] = std::array::from_fn(|_| next());
        let actor_weight: [[f64; 3]; 15] = std::array::from_fn(|_| std::array::from_fn(|_| next()));
        let actor_bias: [f64; 3] = std::array::from_fn(|_| next());
        let observed: [[f64; 64]; 2] = std::array::from_fn(|_| std::array::from_fn(|_| next()));
        if bytes[208..]
            .chunks_exact(/*chunk_size*/ 8)
            .map(float_word)
            .any(|x| !x.is_finite() || x.abs() > 16.0)
        {
            return Err(HcsnQviFloor400ErrorV1::Numerical);
        }
        let mut observed_bytes = Vec::new();
        extend_words(&mut observed_bytes, observed.iter().flatten());
        if Digest32::of_bytes(&observed_bytes).to_string() != OBSERVED_WORDS {
            return Err(HcsnQviFloor400ErrorV1::Binding);
        }
        let mut signal = b"hepta.weighted.visible.kernel.v1".to_vec();
        extend_words(&mut signal, signal_weight.iter().flatten());
        extend_words(&mut signal, signal_bias.iter());
        if Digest32::of_bytes(&signal) != ids[4] {
            return Err(HcsnQviFloor400ErrorV1::Binding);
        }
        let p = output.parameters();
        let mut model = b"hepta.fixed-runtime-model.v1".to_vec();
        for (key, values) in [
            (
                "encoder_w",
                p.encoder_weights
                    .iter()
                    .flatten()
                    .copied()
                    .collect::<Vec<_>>(),
            ),
            ("encoder_b", p.encoder_bias.to_vec()),
            ("body", p.body.to_vec()),
            (
                "adapter",
                p.initial_boundary.iter().flatten().copied().collect(),
            ),
            ("driver_raw", driver.iter().flatten().copied().collect()),
            ("actor_w", actor_weight.iter().flatten().copied().collect()),
            ("actor_b", actor_bias.to_vec()),
            ("head_w", p.head_weights.iter().flatten().copied().collect()),
            ("head_b", p.head_bias.to_vec()),
        ] {
            model.extend_from_slice(key.as_bytes());
            extend_words(&mut model, values.iter());
        }
        extend_words(&mut model, p.observed_fit_mean.iter());
        model.extend_from_slice(ids[4].to_string().as_bytes());
        if Digest32::of_bytes(&model) != ids[2] {
            return Err(HcsnQviFloor400ErrorV1::Binding);
        }
        Ok(Self {
            output,
            digest: Digest32::of_bytes(bytes),
            native: ids[5],
            driver,
            signal_weight,
            signal_bias,
            observed,
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn output_digest(&self) -> Digest32 {
        self.output.digest()
    }
    pub fn native_digest(&self) -> Digest32 {
        self.native
    }
}
