use super::EngramActivationPathV1;
use super::EngramErrorV1;
#[cfg(any(feature = "hia-native", test))]
use crate::RecallErrorV1;

pub(super) fn before(
    left: &EngramActivationPathV1,
    right: &EngramActivationPathV1,
) -> Result<bool, EngramErrorV1> {
    #[cfg(feature = "hia-native")]
    {
        before_with(left, right, |source, output, workspace| {
            codex_utils_hia_native::memory_engram_path_compare(source, output, workspace)
                .map_err(|_| EngramErrorV1::Recall(RecallErrorV1::NativeBoundary))
        })
    }
    #[cfg(not(feature = "hia-native"))]
    {
        Ok(super::activation_path_before(left, right))
    }
}

#[cfg(any(feature = "hia-native", test))]
pub(super) fn before_with(
    left: &EngramActivationPathV1,
    right: &EngramActivationPathV1,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, EngramErrorV1>,
) -> Result<bool, EngramErrorV1> {
    let ids = [
        left.source_node_id.as_str().as_bytes(),
        left.target_node_id.as_str().as_bytes(),
        right.source_node_id.as_str().as_bytes(),
        right.target_node_id.as_str().as_bytes(),
    ];
    if ids.iter().any(|id| id.is_empty() || id.len() > 128) {
        return Err(EngramErrorV1::Arithmetic);
    }
    let mut source = Vec::with_capacity(72 + ids.iter().map(|id| id.len()).sum::<usize>());
    for word in [
        1,
        left.contribution.raw() as u64,
        right.contribution.raw() as u64,
        u64::from(super::relation_code(left.relation)),
        u64::from(super::relation_code(right.relation)),
    ] {
        source.extend_from_slice(&word.to_le_bytes());
    }
    for id in ids {
        let length = u64::try_from(id.len()).map_err(|_| EngramErrorV1::Arithmetic)?;
        source.extend_from_slice(&length.to_le_bytes());
    }
    for id in ids {
        source.extend_from_slice(id);
    }
    let mut output = [0_u8; 16];
    let written = invoke(&source, &mut output, &mut [])?;
    if written != 16 || output[..8] != 1_u64.to_le_bytes() {
        return Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary));
    }
    let decision = u64::from_le_bytes(
        output[8..]
            .try_into()
            .map_err(|_| EngramErrorV1::Recall(RecallErrorV1::NativeBoundary))?,
    );
    match decision {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(EngramErrorV1::Recall(RecallErrorV1::NativeBoundary)),
    }
}
