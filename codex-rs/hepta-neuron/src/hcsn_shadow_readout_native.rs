use super::ReadoutError;
use codex_utils_hia_native::NativeAbiError;

const NON_FINITE: u64 = 0xffff_fffc;
const OUTPUT_SENTINEL: [u8; 8] = [0xff; 8];

pub(super) fn affine(bias: f64, weights: [f64; 7], values: [f64; 7]) -> Result<f64, ReadoutError> {
    affine_with(
        bias,
        weights,
        values,
        codex_utils_hia_native::binary64_affine,
    )
}

fn affine_with(
    bias: f64,
    weights: [f64; 7],
    values: [f64; 7],
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<f64, ReadoutError> {
    let mut source = [0u8; 128];
    source[..8].copy_from_slice(&2u64.to_le_bytes());
    for (index, value) in std::iter::once(bias)
        .chain(weights)
        .chain(values)
        .enumerate()
    {
        source[8 + index * 8..16 + index * 8].copy_from_slice(&value.to_bits().to_le_bytes());
    }
    let mut output = OUTPUT_SENTINEL;
    let mut workspace = [0u8; 2176];
    match invoke(&source, &mut output, &mut workspace) {
        Ok(8) => {
            let value = f64::from_bits(u64::from_le_bytes(output));
            if value.is_finite() {
                Ok(value)
            } else {
                Err(ReadoutError::NativeBoundary)
            }
        }
        Err(NativeAbiError::InvalidResult(NON_FINITE)) if output == OUTPUT_SENTINEL => {
            Err(ReadoutError::NonFinite)
        }
        _ => Err(ReadoutError::NativeBoundary),
    }
}

#[cfg(test)]
#[path = "hcsn_shadow_readout_native_tests.rs"]
mod tests;
