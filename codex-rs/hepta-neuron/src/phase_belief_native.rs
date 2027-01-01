//! One admitted static HIA invocation per Phase kernel step. The host owns the
//! integer clock and checkpoint bindings; HIA owns the full numerical update.
use super::NumericPhase;
use super::NumericalBackend;
use super::PhaseBeliefConfigV1;
use crate::CellExecutionError;
use codex_hepta_types::Digest32;
use codex_utils_hia_native::NEURON_PHASE_BELIEF_ARCHIVE_SHA256;
use codex_utils_hia_native::NativeAbiError;

#[cfg(test)]
#[path = "phase_belief_native_test_calls.rs"]
pub(crate) mod test_calls;

pub(super) fn build_seal() -> Digest32 {
    let mut bytes = b"hepta.phase.hia-p32-b3.f0-borrowed3.input200-output72.v1".to_vec();
    bytes.extend_from_slice(NEURON_PHASE_BELIEF_ARCHIVE_SHA256.as_bytes());
    Digest32::of_bytes(&bytes)
}

pub(super) fn validate_backend(config: &PhaseBeliefConfigV1) -> Result<(), CellExecutionError> {
    if let NumericalBackend::HiaP32B3 { build_seal: seal } = config.numerical_backend
        && seal != build_seal()
    {
        return Err(CellExecutionError::InvalidDefinition);
    }
    Ok(())
}

pub(super) fn evaluate(
    numeric: &NumericPhase,
    prior: [f64; 4],
    observations: [i64; 2],
    elapsed_micros: u64,
) -> Result<[f64; 9], CellExecutionError> {
    let mut words = [0_u64; 25];
    words[..4].copy_from_slice(&prior.map(f64::to_bits));
    words[4] = u64::from(numeric.rate_bits);
    for (index, &bits) in numeric.emission_bits.iter().flatten().flatten().enumerate() {
        words[5 + index] = u64::from(bits);
    }
    for (index, &observation) in observations.iter().enumerate() {
        words[21 + index] = if observation < 0 {
            0
        } else if observation == 0 {
            1
        } else {
            2
        };
    }
    // Absolute timestamps never cross the ABI. The owner validates u64 delta
    // first; elapsed and horizon remain exact integers in the admitted domain.
    words[23] = elapsed_micros;
    words[24] = numeric.forecast_horizon_micros;
    let mut source = [0_u8; 200];
    for (chunk, value) in source.chunks_exact_mut(8).zip(words) {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    let mut output = [0_u8; 72];
    #[cfg(test)]
    test_calls::record();
    let result = codex_utils_hia_native::neuron_phase_belief(&source, &mut output, &mut []);
    decode(result, &output)
}

fn decode(
    result: Result<u32, NativeAbiError>,
    output: &[u8; 72],
) -> Result<[f64; 9], CellExecutionError> {
    match result {
        Ok(72) => {}
        // Numerical rejection never requests a fallback.
        Err(NativeAbiError::InvalidResult(0xffff_fffc)) => {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        _ => return Err(CellExecutionError::StateTransitionRejected),
    }
    let values: [f64; 9] = std::array::from_fn(|index| {
        let mut bytes = [0_u8; 8];
        bytes.copy_from_slice(&output[index * 8..(index + 1) * 8]);
        f64::from_le_bytes(bytes)
    });
    let evidence = values[4];
    if !evidence.is_finite() || evidence <= 0.0 || evidence > 1.0 + 1.0e-12 {
        return Err(CellExecutionError::StateTransitionRejected);
    }
    for p in [&values[..4], &values[5..]] {
        if p.iter()
            .any(|v| !v.is_finite() || v.is_sign_negative() || *v > 1.0)
            || (p.iter().sum::<f64>() - 1.0).abs() > 1.0e-12
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
    }
    Ok(values)
}

#[cfg(test)]
#[path = "phase_belief_native_tests.rs"]
mod tests;
