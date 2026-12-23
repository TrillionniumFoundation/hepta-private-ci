use super::ActiveEngramNodeV1;
use super::EngramErrorV1;

use codex_hepta_types::ProbabilityQ32;

#[cfg(not(feature = "hia-native"))]
pub(super) fn probability(
    active_nodes: &[ActiveEngramNodeV1],
) -> Result<ProbabilityQ32, EngramErrorV1> {
    super::active_confidence(active_nodes)
}

#[cfg(feature = "hia-native")]
pub(super) fn probability(
    active_nodes: &[ActiveEngramNodeV1],
) -> Result<ProbabilityQ32, EngramErrorV1> {
    probability_with(active_nodes, |source, output, workspace| {
        codex_utils_hia_native::memory_engram_confidence(source, output, workspace)
            .map_err(|_| EngramErrorV1::Arithmetic)
    })
}

#[cfg(any(feature = "hia-native", test))]
pub(super) fn probability_with(
    active_nodes: &[ActiveEngramNodeV1],
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, EngramErrorV1>,
) -> Result<ProbabilityQ32, EngramErrorV1> {
    // The receipt validator and settling path already enforce this population
    // bound and unit-interval activations before requesting confidence.
    if active_nodes.len() > super::MAX_ACTIVE_NODES {
        return Err(EngramErrorV1::Arithmetic);
    }
    let mut source = [0_u8; 32 + super::MAX_ACTIVE_NODES * 16];
    source[..8].copy_from_slice(&1_u64.to_le_bytes());
    let count = u64::try_from(active_nodes.len()).map_err(|_| EngramErrorV1::Arithmetic)?;
    source[8..16].copy_from_slice(&count.to_le_bytes());
    let source_len = 32 + active_nodes.len() * 16;
    for (chunk, node) in source[32..source_len]
        .chunks_exact_mut(16)
        .zip(active_nodes)
    {
        let activation =
            u64::try_from(node.activation.raw()).map_err(|_| EngramErrorV1::Arithmetic)?;
        if activation > ProbabilityQ32::ONE.raw() {
            return Err(EngramErrorV1::Arithmetic);
        }
        chunk[..8].copy_from_slice(&activation.to_le_bytes());
        chunk[8..].copy_from_slice(&node.confidence.raw().to_le_bytes());
    }
    let mut output = [0_u8; 24];
    let written = invoke(&source[..source_len], &mut output, &mut [])?;
    if written != 24 || output[..8] != 1_u64.to_le_bytes() {
        return Err(EngramErrorV1::Arithmetic);
    }
    let tag = u64::from_le_bytes(
        output[8..16]
            .try_into()
            .map_err(|_| EngramErrorV1::Arithmetic)?,
    );
    let value = u64::from_le_bytes(
        output[16..]
            .try_into()
            .map_err(|_| EngramErrorV1::Arithmetic)?,
    );
    if tag != 0 {
        return Err(EngramErrorV1::Arithmetic);
    }
    ProbabilityQ32::from_raw(value).map_err(|_| EngramErrorV1::Arithmetic)
}

#[cfg(test)]
#[path = "engram_confidence_tests.rs"]
mod tests;
