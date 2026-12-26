use super::EngramErrorV1;
use super::EngramResourceReceiptV1;
use crate::RecallErrorV1;

#[cfg(feature = "hia-native")]
pub(super) fn validate(resource: &EngramResourceReceiptV1) -> Result<(), EngramErrorV1> {
    validate_with(resource, |source, output, workspace| {
        codex_utils_hia_native::memory_engram_resource_budget(source, output, workspace)
            .map_err(|_| EngramErrorV1::Recall(RecallErrorV1::NativeBoundary))
    })
}

pub(super) fn validate_with(
    resource: &EngramResourceReceiptV1,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, EngramErrorV1>,
) -> Result<(), EngramErrorV1> {
    let mut source = [0_u8; 48];
    for (chunk, word) in source.chunks_exact_mut(/*chunk_size*/ 8).zip([
        1_u64,
        u64::from(resource.candidate_records),
        u64::from(resource.expanded_nodes),
        u64::from(resource.traversed_synapses),
        u64::from(resource.active_nodes),
        u64::from(resource.settling_steps),
    ]) {
        chunk.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; 16];
    let written = invoke(&source, &mut output, &mut [])?;
    if written != 16 || output[..8] != 1_u64.to_le_bytes() {
        return Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary));
    }
    let tag = u64::from_le_bytes(
        output[8..]
            .try_into()
            .map_err(|_| EngramErrorV1::Recall(RecallErrorV1::NativeBoundary))?,
    );
    match tag {
        0 => Ok(()),
        1 => Err(EngramErrorV1::SettlingStepLimitExceeded),
        2 => Err(EngramErrorV1::PolicyBoundExceeded),
        3 => Err(EngramErrorV1::NodeLimitExceeded),
        4 => Err(EngramErrorV1::ActiveNodeLimitExceeded),
        5 => Err(EngramErrorV1::SynapseLimitExceeded),
        _ => Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary)),
    }
}
