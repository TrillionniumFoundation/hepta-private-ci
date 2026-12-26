//! Existing HIA signed ordering applied to the SQLite owner's unsigned RRF scores.
//! Rust retains opaque memory identity/revision ordering and candidate custody.

use codex_hepta_memory::ObservedRetrievalCandidate;

use crate::cognitive_ranker::order_cognitive_scores;

#[derive(Clone, Copy)]
struct CandidateKey<'a> {
    memory_id: &'a str,
    revision: u64,
    score: u64,
}

/// Return the original owner's complete candidates in the original RRF order.
/// The complete native reply is checked before rearranging any candidate.
/// Candidates beyond the final response budget remain part of this permutation.
pub(super) fn order(
    candidates: Vec<ObservedRetrievalCandidate>,
) -> Result<Vec<ObservedRetrievalCandidate>, String> {
    let keys = candidates
        .iter()
        .map(|candidate| CandidateKey {
            memory_id: candidate.revalidation.memory.memory_id.as_str(),
            revision: candidate.revalidation.memory.revision,
            score: candidate.reciprocal_rank_score,
        })
        .collect::<Vec<_>>();
    let order = ordered_indices(&keys)?;
    let mut retained = candidates.into_iter().map(Some).collect::<Vec<_>>();
    order
        .into_iter()
        .map(|index| {
            retained[index]
                .take()
                .ok_or_else(|| "native candidate ordering reused a candidate".to_string())
        })
        .collect()
}

fn ordered_indices(keys: &[CandidateKey<'_>]) -> Result<Vec<usize>, String> {
    // The SQLite owner currently returns at most 7 * 32 candidates. Its complete
    // cut fits the existing 1024-row HIA ABI. That ABI rejects larger inputs;
    // this adapter never truncates them or falls back to a Rust score sort.
    let mut identity_order = (0..keys.len()).collect::<Vec<_>>();
    identity_order.sort_by(|&left, &right| {
        keys[left]
            .memory_id
            .cmp(keys[right].memory_id)
            .then_with(|| keys[left].revision.cmp(&keys[right].revision))
    });
    let scored = identity_order
        .iter()
        .enumerate()
        .map(|(position, &index)| {
            // Flip the sign bit, then preserve its exact bits as i64. This
            // maps the entire u64 order to the kernel's signed order without
            // narrowing, saturation, or a bound on a valid owner's score.
            let signed = i64::from_le_bytes((keys[index].score ^ (1_u64 << 63)).to_le_bytes());
            (position, signed)
        })
        .collect::<Vec<_>>();
    let native_order = order_cognitive_scores(&scored)?;
    validate_order(keys, &identity_order, &native_order)
}

fn validate_order(
    keys: &[CandidateKey<'_>],
    identity_order: &[usize],
    native_order: &[usize],
) -> Result<Vec<usize>, String> {
    if identity_order.len() != keys.len() || native_order.len() != keys.len() {
        return Err("native candidate ordering changed the complete candidate count".to_string());
    }
    let mut seen = vec![false; keys.len()];
    let mut result = Vec::with_capacity(keys.len());
    for &position in native_order {
        let index = *identity_order
            .get(position)
            .ok_or_else(|| "native candidate ordering returned an invalid ordinal".to_string())?;
        let seen = seen
            .get_mut(index)
            .ok_or_else(|| "native candidate ordering lost its identity binding".to_string())?;
        if *seen {
            return Err("native candidate ordering repeated an identity ordinal".to_string());
        }
        *seen = true;
        result.push(index);
    }
    for pair in result.windows(2) {
        let left = keys[pair[0]];
        let right = keys[pair[1]];
        let relation = right
            .score
            .cmp(&left.score)
            .then_with(|| left.memory_id.cmp(right.memory_id))
            .then_with(|| left.revision.cmp(&right.revision))
            .then_with(|| pair[0].cmp(&pair[1]));
        if relation.is_gt() {
            return Err("native candidate ordering violated the original RRF order".to_string());
        }
    }
    Ok(result)
}

#[cfg(test)]
#[path = "cognitive_candidate_order_native_tests.rs"]
mod tests;
