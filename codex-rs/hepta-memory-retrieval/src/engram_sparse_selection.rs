//! Borrowed-buffer adapter for the native Engram sparse competition kernel.

use super::EngramDynamicsPolicyV1;
use super::EngramErrorV1;
use super::EngramNodeV1;
use super::FixedQ32;
use super::MAX_ACTIVE_NODES;
use super::MAX_ACTIVE_PER_POPULATION;
use super::MAX_ENGRAM_NODES;
use super::population_code;

pub(super) fn select(
    nodes: &[EngramNodeV1],
    raw: &[FixedQ32],
    activation: &mut [FixedQ32],
    policy: &EngramDynamicsPolicyV1,
) -> Result<(), EngramErrorV1> {
    select_with(
        nodes,
        raw,
        activation,
        policy,
        codex_utils_hia_native::memory_engram_sparse_select,
    )
}

pub(super) fn select_with(
    nodes: &[EngramNodeV1],
    raw: &[FixedQ32],
    activation: &mut [FixedQ32],
    policy: &EngramDynamicsPolicyV1,
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<(), EngramErrorV1> {
    let count = nodes.len();
    let per_population = usize::try_from(policy.maximum_active_per_population)
        .map_err(|_| EngramErrorV1::Arithmetic)?;
    let maximum_active =
        usize::try_from(policy.maximum_active_nodes).map_err(|_| EngramErrorV1::Arithmetic)?;
    if count > MAX_ENGRAM_NODES
        || raw.len() != count
        || activation.len() != count
        || !(1..=MAX_ACTIVE_PER_POPULATION).contains(&per_population)
        || !(1..=MAX_ACTIVE_NODES).contains(&maximum_active)
        || !(FixedQ32::ZERO..=FixedQ32::ONE).contains(&policy.lateral_inhibition)
    {
        return Err(EngramErrorV1::Arithmetic);
    }

    let count_word = u64::try_from(count).map_err(|_| EngramErrorV1::Arithmetic)?;
    let mut source = Vec::with_capacity(40 + 16 * count);
    for word in [
        1,
        count_word,
        u64::from(policy.maximum_active_per_population),
        u64::from(policy.maximum_active_nodes),
        u64::try_from(policy.lateral_inhibition.raw()).map_err(|_| EngramErrorV1::Arithmetic)?,
    ] {
        source.extend_from_slice(&word.to_le_bytes());
    }
    for (node, value) in nodes.iter().zip(raw) {
        source.extend_from_slice(&u64::from(population_code(node.population)).to_le_bytes());
        source.extend_from_slice(&value.raw().to_le_bytes());
    }

    let mut output = vec![0_u8; 16 + 8 * count];
    let mut workspace = vec![0_u8; 56 + 16 * count];
    let written =
        invoke(&source, &mut output, &mut workspace).map_err(|_| EngramErrorV1::Arithmetic)?;
    if usize::try_from(written).map_err(|_| EngramErrorV1::Arithmetic)? != output.len()
        || word(&output[..8])? != 1
        || word(&output[8..16])? != count_word
    {
        return Err(EngramErrorV1::Arithmetic);
    }

    // Validate the entire reply before changing any caller-owned activation.
    let mut active_count = 0_usize;
    let mut population_counts = [0_usize; 7];
    for ((node, raw), chunk) in nodes.iter().zip(raw).zip(output[16..].chunks_exact(8)) {
        let value = word(chunk)?;
        if value > (1_u64 << 32) || value > raw.raw().max(0) as u64 {
            return Err(EngramErrorV1::Arithmetic);
        }
        if value != 0 {
            active_count += 1;
            let population = usize::from(population_code(node.population));
            population_counts[population] += 1;
            if active_count > maximum_active || population_counts[population] > per_population {
                return Err(EngramErrorV1::Arithmetic);
            }
        }
    }
    for (target, chunk) in activation.iter_mut().zip(output[16..].chunks_exact(8)) {
        *target =
            FixedQ32::from_raw(i64::try_from(word(chunk)?).map_err(|_| EngramErrorV1::Arithmetic)?);
    }
    Ok(())
}

fn word(bytes: &[u8]) -> Result<u64, EngramErrorV1> {
    Ok(u64::from_le_bytes(
        bytes.try_into().map_err(|_| EngramErrorV1::Arithmetic)?,
    ))
}
