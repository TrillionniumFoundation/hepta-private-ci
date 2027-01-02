//! Framing and complete-reply admission for the existing Q24 stem projector.

use super::MAX_MULTIMODAL_Q24_V1;
use super::ModalityProjectorV1;
use super::MultimodalStemError;
use codex_utils_hia_native::NativeAbiError;

const HEADER_BYTES: usize = 24;
const REPLY_BYTES: usize = 32;

pub(super) fn project(
    projector: &ModalityProjectorV1,
    features_q24: &[i64],
) -> Result<Vec<i64>, MultimodalStemError> {
    project_with(
        projector,
        features_q24,
        codex_utils_hia_native::neuron_multimodal_affine,
    )
}

fn project_with<F>(
    projector: &ModalityProjectorV1,
    features_q24: &[i64],
    mut invoke: F,
) -> Result<Vec<i64>, MultimodalStemError>
where
    F: FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
{
    let width = projector.input_width;
    assert_eq!(features_q24.len(), width, "native affine admitted width");
    let weight_at = HEADER_BYTES + width * 8;
    let mut source = Vec::with_capacity(HEADER_BYTES + width * 16);
    source.extend_from_slice(&1_u64.to_le_bytes());
    source.extend_from_slice(&(width as u64).to_le_bytes());
    source.extend_from_slice(&0_i64.to_le_bytes());
    for feature in features_q24 {
        source.extend_from_slice(&feature.to_le_bytes());
    }
    source.resize(HEADER_BYTES + width * 16, 0);
    let mut output = Vec::with_capacity(projector.output_width);
    for (row, weights) in projector.weights_q24.chunks_exact(width).enumerate() {
        source[16..HEADER_BYTES].copy_from_slice(&projector.bias_q24[row].to_le_bytes());
        for (slot, weight) in source[weight_at..].chunks_exact_mut(8).zip(weights) {
            slot.copy_from_slice(&weight.to_le_bytes());
        }
        let mut reply = [0xA5; REPLY_BYTES];
        let written = invoke(&source, &mut reply, &mut [])
            .unwrap_or_else(|error| panic!("native Q24 affine failed: {error:?}"));
        assert_eq!(written as usize, REPLY_BYTES, "native affine reply extent");
        assert_eq!(word(&reply, 0), 1, "native affine schema");
        assert_eq!(word(&reply, 8), width as u64, "native affine count");
        let value = i64::from_le_bytes(word_bytes(&reply, 24));
        match word(&reply, 16) {
            0 => {
                assert!(
                    (-MAX_MULTIMODAL_Q24_V1..=MAX_MULTIMODAL_Q24_V1).contains(&value),
                    "native affine result range"
                );
                output.push(value);
            }
            1 => {
                assert_eq!(value, 0, "native affine error payload");
                return Err(MultimodalStemError::OutputRangeViolation {
                    modality: projector.modality_id.to_string(),
                });
            }
            _ => panic!("native affine semantic status"),
        }
    }
    assert_eq!(
        output.len(),
        projector.output_width,
        "native affine row count"
    );
    Ok(output)
}

fn word(reply: &[u8; REPLY_BYTES], at: usize) -> u64 {
    u64::from_le_bytes(word_bytes(reply, at))
}

fn word_bytes(reply: &[u8; REPLY_BYTES], at: usize) -> [u8; 8] {
    let mut bytes = [0_u8; 8];
    bytes.copy_from_slice(&reply[at..at + 8]);
    bytes
}

#[cfg(test)]
#[path = "multimodal_stem_native_tests.rs"]
mod tests;
