//! A complete axis mapping and exclusion witness bind every native classification.
use super::super::PlanCandidateV1;
use super::super::PlannerError;
use super::PlanResult;
use super::codec;
use super::reply;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

fn mappings(
    candidates: &[PlanCandidateV1],
    available: &[(StableId, FixedQ32)],
    bytes: &[u8],
) -> Result<Vec<Vec<Option<usize>>>, &'static str> {
    let mut all = Vec::with_capacity(candidates.len());
    for index in 0..128 {
        let row = &bytes[index * 256..(index + 1) * 256];
        let Some(candidate) = candidates.get(index) else {
            if !reply::zero(row) {
                return Err("inactive candidate mapping");
            }
            continue;
        };
        let mut mapping = Vec::with_capacity(candidate.resource_costs.len());
        for ordinal in 0..32 {
            let encoded = codec::word(row, ordinal * 8);
            let Some(cost) = candidate.resource_costs.get(ordinal) else {
                if encoded != 0 {
                    return Err("inactive resource mapping");
                }
                continue;
            };
            if encoded == 0 {
                if available.iter().any(|(axis, _)| axis == &cost.axis) {
                    return Err("unknown resource equality witness");
                }
                mapping.push(None);
            } else {
                let axis =
                    usize::try_from(encoded - 1).map_err(|_| "resource mapping conversion")?;
                if available
                    .get(axis)
                    .is_none_or(|(name, _)| name != &cost.axis)
                {
                    return Err("resource mapping identity");
                }
                mapping.push(Some(axis));
            }
        }
        all.push(mapping);
    }
    Ok(all)
}
fn complete_axes(mapping: &[Option<usize>], axes: usize) -> bool {
    (0..axes).all(|axis| mapping.contains(&Some(axis))) && mapping.iter().all(Option::is_some)
}
pub(super) fn decode(
    candidates: &[PlanCandidateV1],
    available: &[(StableId, FixedQ32)],
    source: &[u8],
    output: &[u8],
) -> PlanResult<Vec<bool>> {
    let result = reply::open(source, output)?;
    let status = result.header[2];
    if !matches!(status, 0 | 21 | 22 | 23) {
        return Err("resource status");
    }
    let count = candidates.len();
    let mapping = mappings(candidates, available, &result.body[2_048..])?;
    let processed = usize::try_from(result.header[5]).map_err(|_| "processed count")?;
    if processed > count
        || (matches!(status, 21 | 22)
            && (processed == count || result.header[3] != processed as u64))
        || (matches!(status, 0 | 23) && (processed != count || result.header[3..5] != [0, 0]))
    {
        return Err("resource processed boundary");
    }
    let mut accepted = Vec::with_capacity(processed);
    for index in 0..128 {
        let flag = codec::word(result.body, index * 8);
        let violation = codec::word(result.body, 1_024 + index * 8);
        if index >= processed {
            if flag != 0 || violation != 0 {
                return Err("unprocessed resource classification");
            }
            continue;
        }
        let candidate = &candidates[index];
        let row = &mapping[index];
        if !complete_axes(row, available.len()) {
            return Err("resource first error precedence");
        }
        if flag == 1 {
            if violation != 0 {
                return Err("accepted candidate witness");
            }
            for (ordinal, cost) in candidate.resource_costs.iter().enumerate() {
                let axis = row[ordinal].ok_or("accepted candidate axis")?;
                if cost.value > available[axis].1 {
                    return Err("accepted candidate exceeds resource");
                }
            }
            accepted.push(true);
        } else if flag == 2 {
            let failed = violation
                .checked_sub(1)
                .and_then(|value| usize::try_from(value).ok())
                .filter(|&value| value < candidate.resource_costs.len())
                .ok_or("rejected candidate witness extent")?;
            for ordinal in 0..=failed {
                let axis = row[ordinal].ok_or("rejected candidate axis")?;
                let exceeds = candidate.resource_costs[ordinal].value > available[axis].1;
                if exceeds != (ordinal == failed) {
                    return Err("rejected candidate first excess");
                }
            }
            accepted.push(false);
        } else {
            return Err("resource classification flag");
        }
    }
    if result.header[6] != accepted.iter().filter(|&&value| value).count() as u64 {
        return Err("resource feasible count");
    }
    if matches!(status, 21 | 22) {
        let ordinal = usize::try_from(result.header[4]).map_err(|_| "axis error ordinal")?;
        let row = &mapping[processed];
        let candidate = &candidates[processed];
        let error = if status == 21 {
            if ordinal >= available.len()
                || row.contains(&Some(ordinal))
                || !(0..ordinal).all(|axis| row.contains(&Some(axis)))
            {
                return Err("first missing axis witness");
            }
            PlannerError::MissingResourceAxis {
                candidate: candidate.candidate_id.to_string(),
                axis: available[ordinal].0.to_string(),
            }
        } else {
            if ordinal >= row.len()
                || row[ordinal].is_some()
                || row[..ordinal].iter().any(Option::is_none)
                || !(0..available.len()).all(|axis| row.contains(&Some(axis)))
            {
                return Err("first unknown axis witness");
            }
            PlannerError::UnknownResourceAxis {
                candidate: candidate.candidate_id.to_string(),
                axis: candidate.resource_costs[ordinal].axis.to_string(),
            }
        };
        return Ok(Err(error));
    }
    let has_abstain = candidates
        .iter()
        .zip(&accepted)
        .any(|(candidate, feasible)| *feasible && candidate.candidate_id.as_str() == "abstain");
    if (status == 0) != has_abstain {
        return Err("feasible abstain disposition");
    }
    if status == 23 {
        return Ok(Err(PlannerError::AbstainUnavailable));
    }
    Ok(Ok(accepted))
}

pub(super) fn run(
    candidates: &[PlanCandidateV1],
    available: &[(StableId, FixedQ32)],
) -> PlanResult<Vec<bool>> {
    let source = codec::feasibility(candidates, available);
    let output = codec::invoke(&source)?;
    decode(candidates, available, &source, &output)
}
