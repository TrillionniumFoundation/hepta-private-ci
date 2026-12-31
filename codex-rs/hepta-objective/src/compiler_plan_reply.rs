use std::cmp::Ordering;

use crate::CompileDisposition;
use crate::model::ObjectiveSourceEnvelope;

use super::CompilePlan;
use super::codec::Layout;
use super::codec::word;
use super::key;

pub(super) struct Admitted {
    pub(super) permutations: [Vec<usize>; 5],
    pub(super) keep_forbidden: Vec<bool>,
    pub(super) plan: CompilePlan,
}

pub(super) fn decode(
    source: &ObjectiveSourceEnvelope,
    layout: &Layout,
    output: &[u8],
    written: u32,
) -> Result<Admitted, ()> {
    if usize::try_from(written).map_err(|_| ())? != layout.output_bytes
        || output.len() != layout.output_bytes
        || word(output, /*at*/ 0)? != 1
        || output.get(96..128).ok_or(())?.iter().any(|&byte| byte != 0)
    {
        return Err(());
    }
    let mut permutations: [Vec<usize>; 5] = std::array::from_fn(|_| Vec::new());
    for (group, indices) in permutations.iter_mut().enumerate() {
        let count = layout.counts[group];
        if word(output, 8 * (group + 1))? != u64::try_from(count).map_err(|_| ())? {
            return Err(());
        }
        let mut seen = vec![false; count];
        for position in 0..count {
            let index = index(output, layout.permutations[group], position)?;
            if index >= count || std::mem::replace(&mut seen[index], true) {
                return Err(());
            }
            if let Some(&previous) = indices.last() {
                let order = adjacent_order(source, group, previous, index);
                if order == Ordering::Greater || order == Ordering::Equal && previous > index {
                    return Err(());
                }
            }
            indices.push(index);
        }
    }

    let forbidden = &permutations[3];
    let mut keep_forbidden = Vec::with_capacity(forbidden.len());
    for (position, &input_index) in forbidden.iter().enumerate() {
        let keep = bit(output, layout.forbidden_flags, position)?;
        let distinct = position == 0
            || source.forbidden_actions[forbidden[position - 1]]
                != source.forbidden_actions[input_index];
        if keep != distinct {
            return Err(());
        }
        keep_forbidden.push(keep);
    }
    let unique = keep_forbidden.iter().filter(|&&keep| keep).count();
    if word(output, /*at*/ 48)? != u64::try_from(unique).map_err(|_| ())? {
        return Err(());
    }

    let allowed = &permutations[2];
    let mut overlap_positions = Vec::new();
    for (position, &input_index) in allowed.iter().enumerate() {
        let lower = index(output, layout.lower_bounds, position)?;
        if lower > forbidden.len() {
            return Err(());
        }
        let id = &source.allowed_actions[input_index].id;
        // The returned predecessor/successor prove the exact lower bound.
        // No host search, sorting or alternative membership algorithm runs.
        if lower > 0 && &source.forbidden_actions[forbidden[lower - 1]] >= id {
            return Err(());
        }
        let successor = forbidden.get(lower).map(|&i| &source.forbidden_actions[i]);
        if successor.is_some_and(|candidate| candidate < id) {
            return Err(());
        }
        let overlaps = bit(output, layout.overlap_flags, position)?;
        if overlaps != (successor == Some(id)) {
            return Err(());
        }
        if overlaps {
            overlap_positions.push(position);
        }
    }
    if word(output, /*at*/ 56)? != u64::try_from(overlap_positions.len()).map_err(|_| ())? {
        return Err(());
    }

    let insert_abstain = bit(output, /*start*/ 72, /*position*/ 0)?;
    let abstain_position = index(output, /*start*/ 80, /*position*/ 0)?;
    if abstain_position > allowed.len() {
        return Err(());
    }
    let at = |position: usize| {
        allowed
            .get(position)
            .map(|&i| source.allowed_actions[i].id.as_str())
    };
    if abstain_position > 0 && at(abstain_position - 1).is_none_or(|id| id >= "abstain") {
        return Err(());
    }
    match (insert_abstain, at(abstain_position)) {
        (true, Some(id)) if id <= "abstain" => return Err(()),
        (false, Some("abstain")) | (true, None) | (true, Some(_)) => {}
        (false, None | Some(_)) => return Err(()),
    }
    let legal_count = allowed.len() + usize::from(insert_abstain);
    if legal_count > 128
        || word(output, /*at*/ 64)? != u64::try_from(legal_count).map_err(|_| ())?
    {
        return Err(());
    }
    let disposition = match (legal_count, word(output, /*at*/ 88)?) {
        (1, 1) => CompileDisposition::ExplicitAbstain,
        (2..=128, 0) => CompileDisposition::Compiled,
        _ => return Err(()),
    };
    Ok(Admitted {
        permutations,
        keep_forbidden,
        plan: CompilePlan {
            overlap_positions,
            insert_abstain,
            abstain_position,
            disposition,
        },
    })
}

fn index(output: &[u8], start: usize, position: usize) -> Result<usize, ()> {
    usize::try_from(word(output, start + 8 * position)?).map_err(|_| ())
}

fn bit(output: &[u8], start: usize, position: usize) -> Result<bool, ()> {
    match word(output, start + 8 * position)? {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(()),
    }
}

// Check only adjacent keys from the returned permutation; never construct an
// ordering or replace the HIA result with a host result.
fn adjacent_order(
    source: &ObjectiveSourceEnvelope,
    group: usize,
    left: usize,
    right: usize,
) -> Ordering {
    match group {
        0 => {
            let left = &source.constraints[left];
            let right = &source.constraints[right];
            (left.class, &left.axis, &left.id).cmp(&(right.class, &right.axis, &right.id))
        }
        1 => {
            let left = &source.success_predicates[left];
            let right = &source.success_predicates[right];
            (&left.axis, &left.id).cmp(&(&right.axis, &right.id))
        }
        2..=4 => key(source, group, left).cmp(key(source, group, right)),
        _ => unreachable!("closed compile-plan group"),
    }
}
