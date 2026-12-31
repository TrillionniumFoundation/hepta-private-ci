//! Only the budget/limit decision moves across the native boundary. The caller
//! still owns admission, ordering, serialization, revalidation and publication.

use codex_utils_hia_native::NativeAbiError;

use super::CognitiveContextError;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum DeliveryDecision {
    DropOversized,
    Keep,
    KeepAndFinish,
}

pub(super) fn decide(
    encoded_bytes: usize,
    item_count: usize,
    limit: u16,
    maximum_context_bytes: usize,
) -> Result<DeliveryDecision, CognitiveContextError> {
    decide_with(
        encoded_bytes,
        item_count,
        limit,
        maximum_context_bytes,
        codex_utils_hia_native::cognitive_context_delivery,
    )
}

fn decide_with(
    encoded_bytes: usize,
    item_count: usize,
    limit: u16,
    maximum_context_bytes: usize,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<DeliveryDecision, CognitiveContextError> {
    let unavailable = |error: NativeAbiError| {
        // A native computation refusal is local to this read. It must not be
        // classified as a storage failure that invalidates the canonical owner.
        CognitiveContextError::ReadUnavailable(format!(
            "native cognitive context delivery failed: {error}"
        ))
    };
    let mut source = [0_u8; 40];
    for (chunk, value) in source.chunks_exact_mut(8).zip([
        1_u64,
        encoded_bytes as u64,
        item_count as u64,
        u64::from(limit),
        maximum_context_bytes as u64,
    ]) {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    let mut output = [0xa5_u8; 16];
    let written = invoke(&source, &mut output, &mut []).map_err(unavailable)?;
    if written != 16 {
        return Err(unavailable(NativeAbiError::InvalidResult(u64::from(
            written,
        ))));
    }
    let mut word = [0_u8; 8];
    word.copy_from_slice(&output[..8]);
    let version = u64::from_le_bytes(word);
    word.copy_from_slice(&output[8..]);
    let action = u64::from_le_bytes(word);
    if version != 1 {
        return Err(unavailable(NativeAbiError::InvalidResult(version)));
    }
    match action {
        0 => Ok(DeliveryDecision::DropOversized),
        1 => Ok(DeliveryDecision::Keep),
        2 => Ok(DeliveryDecision::KeepAndFinish),
        value => Err(unavailable(NativeAbiError::InvalidResult(value))),
    }
}

#[cfg(test)]
#[path = "cognitive_context_delivery_native_tests.rs"]
mod tests;
