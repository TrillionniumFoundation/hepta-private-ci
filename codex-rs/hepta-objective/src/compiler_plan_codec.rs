use crate::model::ObjectiveSourceEnvelope;

const LIMITS: [usize; 5] = [256, 128, 128, 128, 64];
const WIDTHS: [usize; 5] = [280, 272, 136, 136, 136];

pub(super) struct Layout {
    pub(super) counts: [usize; 5],
    pub(super) permutations: [usize; 5],
    pub(super) forbidden_flags: usize,
    pub(super) lower_bounds: usize,
    pub(super) overlap_flags: usize,
    pub(super) input_bytes: usize,
    pub(super) output_bytes: usize,
}

pub(super) fn encode(source: &ObjectiveSourceEnvelope) -> Result<(Vec<u8>, Layout), ()> {
    let counts = [
        source.constraints.len(),
        source.success_predicates.len(),
        source.allowed_actions.len(),
        source.forbidden_actions.len(),
        source.soft_preferences.len(),
    ];
    if counts
        .iter()
        .zip(LIMITS)
        .any(|(&count, limit)| count > limit)
    {
        return Err(());
    }
    let input_bytes = 64 + 136 + counts.iter().zip(WIDTHS).map(|(n, w)| n * w).sum::<usize>();
    let mut position = 128;
    let permutations = std::array::from_fn(|group| {
        let start = position;
        position += 8 * counts[group];
        start
    });
    let forbidden_flags = position;
    let lower_bounds = forbidden_flags + 8 * counts[3];
    let overlap_flags = lower_bounds + 8 * counts[2];
    let output_bytes = overlap_flags + 8 * counts[2];
    let layout = Layout {
        counts,
        permutations,
        forbidden_flags,
        lower_bounds,
        overlap_flags,
        input_bytes,
        output_bytes,
    };
    let mut input = Vec::with_capacity(input_bytes);
    push_word(&mut input, /*value*/ 1);
    for count in counts {
        push_word(&mut input, u64::try_from(count).map_err(|_| ())?);
    }
    push_word(&mut input, /*value*/ 0);
    push_word(&mut input, /*value*/ 0);
    for constraint in &source.constraints {
        push_word(&mut input, u64::from(constraint.class.tag()));
        push_id(&mut input, constraint.id.as_str())?;
        push_id(&mut input, constraint.axis.as_str())?;
    }
    for predicate in &source.success_predicates {
        push_id(&mut input, predicate.id.as_str())?;
        push_id(&mut input, predicate.axis.as_str())?;
    }
    for action in &source.allowed_actions {
        push_id(&mut input, action.id.as_str())?;
    }
    for forbidden in &source.forbidden_actions {
        push_id(&mut input, forbidden.as_str())?;
    }
    for preference in &source.soft_preferences {
        push_id(&mut input, preference.dimension.as_str())?;
    }
    // Fixed transport literal, also required byte-for-byte by the HIA preflight.
    push_id(&mut input, "abstain")?;
    if input.len() != layout.input_bytes {
        return Err(());
    }
    Ok((input, layout))
}

fn push_word(output: &mut Vec<u8>, value: u64) {
    output.extend_from_slice(&value.to_le_bytes());
}

fn push_id(output: &mut Vec<u8>, id: &str) -> Result<(), ()> {
    let padding = 128_usize.checked_sub(id.len()).ok_or(())?;
    push_word(output, u64::try_from(id.len()).map_err(|_| ())?);
    output.extend_from_slice(id.as_bytes());
    output.resize(output.len() + padding, 0);
    Ok(())
}

pub(super) fn word(input: &[u8], at: usize) -> Result<u64, ()> {
    let end = at.checked_add(8).ok_or(())?;
    let bytes: [u8; 8] = input.get(at..end).ok_or(())?.try_into().map_err(|_| ())?;
    Ok(u64::from_le_bytes(bytes))
}
