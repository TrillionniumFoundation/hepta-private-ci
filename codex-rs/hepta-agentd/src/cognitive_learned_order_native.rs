//! Typed framing for the existing learned ranker's signed prediction values.
//! The complete permutation is checked before the caller changes any item.

const MAX_CANDIDATES: usize = 1024;
const HEADER_BYTES: usize = 16;
const WORD_BYTES: usize = 8;

pub(crate) fn order(scored: &[(usize, i64)]) -> Result<Vec<usize>, String> {
    order_with(scored, codex_utils_hia_native::cognitive_learned_order)
}

#[cfg(all(test, feature = "hia-native"))]
pub(super) type TestOrderingInvoker = std::sync::Arc<
    dyn Fn(&[u8], &mut [u8], &mut [u8]) -> Result<u32, codex_utils_hia_native::NativeAbiError>
        + Send
        + Sync,
>;

#[cfg(all(test, feature = "hia-native"))]
pub(super) fn order_with_test_invoker(
    scored: &[(usize, i64)],
    invoke: &TestOrderingInvoker,
) -> Result<Vec<usize>, String> {
    order_with(scored, |source, output, workspace| {
        invoke(source, output, workspace)
    })
}

fn order_with(
    scored: &[(usize, i64)],
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<Vec<usize>, String> {
    if scored.len() > MAX_CANDIDATES {
        return Err("native learned ordering exceeds the cognitive read bound".to_string());
    }
    let count = scored.len();
    let frame_bytes = HEADER_BYTES + count * WORD_BYTES;
    let mut source = Vec::with_capacity(frame_bytes);
    source.extend_from_slice(&1_u64.to_le_bytes());
    source.extend_from_slice(&(count as u64).to_le_bytes());
    for (position, &(index, value)) in scored.iter().enumerate() {
        if index != position {
            return Err("native learned ordering requires original candidate indices".to_string());
        }
        source.extend_from_slice(&value.to_le_bytes());
    }
    let mut output = vec![0xa5; frame_bytes];
    let mut workspace = vec![0; count * WORD_BYTES];
    let written = invoke(&source, &mut output, &mut workspace)
        .map_err(|error| format!("native learned ordering failed: {error}"))?;
    if written as usize != frame_bytes {
        return Err("native learned ordering returned an invalid reply length".to_string());
    }
    let order = decode_order(&output, count)?;
    if order.windows(2).any(|pair| {
        let left = scored[pair[0]];
        let right = scored[pair[1]];
        left.1 < right.1 || (left.1 == right.1 && left.0 >= right.0)
    }) {
        return Err("native learned ordering violated signed score or stable tie order".to_owned());
    }
    Ok(order)
}

fn decode_order(output: &[u8], count: usize) -> Result<Vec<usize>, String> {
    if count > MAX_CANDIDATES || output.len() != HEADER_BYTES + count * WORD_BYTES {
        return Err("native learned ordering returned an invalid reply extent".to_string());
    }
    let word = |offset: usize| {
        let mut bytes = [0_u8; WORD_BYTES];
        bytes.copy_from_slice(&output[offset..offset + WORD_BYTES]);
        u64::from_le_bytes(bytes)
    };
    if word(0) != 1 || word(WORD_BYTES) != count as u64 {
        return Err("native learned ordering returned an invalid reply header".to_string());
    }
    let mut seen = [false; MAX_CANDIDATES];
    let mut order = Vec::with_capacity(count);
    for offset in (HEADER_BYTES..output.len()).step_by(WORD_BYTES) {
        let value = word(offset);
        if value >= count as u64 {
            return Err("native learned ordering returned an out-of-range index".to_string());
        }
        let index = value as usize;
        if seen[index] {
            return Err("native learned ordering returned a duplicate index".to_string());
        }
        seen[index] = true;
        order.push(index);
    }
    Ok(order)
}

#[cfg(test)]
#[path = "cognitive_learned_order_native_tests.rs"]
mod tests;
