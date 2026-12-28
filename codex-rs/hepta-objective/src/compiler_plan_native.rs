use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

use crate::CompileDisposition;
use crate::ObjectiveError;
use crate::model::ObjectiveSourceEnvelope;

#[path = "compiler_plan_codec.rs"]
mod codec;
#[path = "compiler_plan_reply.rs"]
mod reply;

/// Decisions already admitted against the original, still-borrowed objects.
pub(super) struct CompilePlan {
    pub(super) overlap_positions: Vec<usize>,
    pub(super) insert_abstain: bool,
    pub(super) abstain_position: usize,
    pub(super) disposition: CompileDisposition,
}

pub(super) fn canonicalize(
    source: &mut ObjectiveSourceEnvelope,
) -> Result<CompilePlan, ObjectiveError> {
    canonicalize_with(source, codex_utils_hia_native::objective_compile_plan)
}

fn canonicalize_with(
    source: &mut ObjectiveSourceEnvelope,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<CompilePlan, ObjectiveError> {
    let (input, layout) = codec::encode(source).map_err(|()| ObjectiveError::NativeBoundary)?;
    let mut output = vec![0; layout.output_bytes];
    let written = invoke(&input, &mut output, &mut [])
        .map_err(|_| ObjectiveError::NativeBoundary)?;
    let admitted = reply::decode(source, &layout, &output, written)
        .map_err(|()| ObjectiveError::NativeBoundary)?;

    // Every index, adjacent ordering constraint, deduplication bit, membership
    // witness and action decision is checked before any original object moves.
    let [constraints, predicates, actions, forbidden, preferences] = admitted.permutations;
    reorder(&mut source.constraints, constraints);
    reorder(&mut source.success_predicates, predicates);
    reorder(&mut source.allowed_actions, actions);
    reorder(&mut source.forbidden_actions, forbidden);
    source.forbidden_actions = std::mem::take(&mut source.forbidden_actions)
        .into_iter()
        .zip(admitted.keep_forbidden)
        .filter_map(|(id, keep)| keep.then_some(id))
        .collect();
    reorder(&mut source.soft_preferences, preferences);
    Ok(admitted.plan)
}

fn reorder<T>(values: &mut Vec<T>, permutation: Vec<usize>) {
    let mut original: Vec<Option<T>> = std::mem::take(values).into_iter().map(Some).collect();
    values.reserve(permutation.len());
    for index in permutation {
        match original[index].take() {
            Some(value) => values.push(value),
            None => unreachable!("admitted permutation repeated an original object"),
        }
    }
}

// The ABI carries only comparison keys. Object payloads, including every i64
// bound and soft weight, stay in their original Rust objects throughout.
fn key(source: &ObjectiveSourceEnvelope, group: usize, index: usize) -> &StableId {
    match group {
        0 => &source.constraints[index].id,
        1 => &source.success_predicates[index].id,
        2 => &source.allowed_actions[index].id,
        3 => &source.forbidden_actions[index],
        4 => &source.soft_preferences[index].dimension,
        _ => unreachable!("closed compile-plan group"),
    }
}

#[cfg(test)]
#[path = "compiler_plan_tests.rs"]
mod tests;
