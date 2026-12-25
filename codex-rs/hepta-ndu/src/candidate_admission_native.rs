//! Complete per-candidate feasibility at the evaluator's original loop position.
//! Identifiers and maps remain borrowed; no partial candidate or receipt escapes.

use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

use super::CandidateAccumulator;
use super::MAX_REQUIRED_ORGANS;
use super::MAX_RISK_RESOURCE_DIMENSIONS;
use super::MAX_UTILITY_DIMENSIONS;
use crate::CandidateRejectionReason;
use crate::NduError;
use crate::UtilityProfile;

const HEADER_BYTES: usize = 56;
const REPLY_BYTES: usize = 32;

fn boundary(message: &str) -> NduError {
    NduError::NativeBoundary(message.to_owned())
}

pub(super) fn admit(
    candidate: &StableId,
    accumulator: &CandidateAccumulator,
    profile: &UtilityProfile,
) -> Result<Vec<CandidateRejectionReason>, NduError> {
    admit_with(
        candidate,
        accumulator,
        profile,
        codex_utils_hia_native::ndu_candidate_admission,
    )
}

fn admit_with(
    candidate: &StableId,
    accumulator: &CandidateAccumulator,
    profile: &UtilityProfile,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Vec<CandidateRejectionReason>, NduError> {
    let organs = &profile.required_organs.organ_ids;
    let risk = &profile.risk_ceilings;
    let resource = &profile.resource_ceilings;
    let dimensions = &profile.dimensions;
    if organs.len() > MAX_REQUIRED_ORGANS
        || risk.len() > MAX_RISK_RESOURCE_DIMENSIONS
        || resource.len() > MAX_RISK_RESOURCE_DIMENSIONS
        || dimensions.is_empty()
        || dimensions.len() > MAX_UTILITY_DIMENSIONS
        || risk
            .iter()
            .chain(resource)
            .any(|limit| limit.maximum < FixedQ32::ZERO)
    {
        return Err(boundary("NDU candidate exceeds its admitted profile"));
    }
    let mut source = Vec::with_capacity(
        HEADER_BYTES
            + 8 * organs.len()
            + 24 * (risk.len() + resource.len())
            + 16 * dimensions.len(),
    );
    for word in [
        1,
        organs.len() as u64,
        risk.len() as u64,
        resource.len() as u64,
        dimensions.len() as u64,
        u64::from(accumulator.hard_violation),
        0,
    ] {
        source.extend_from_slice(&word.to_le_bytes());
    }
    for organ in organs {
        source.extend_from_slice(&u64::from(accumulator.organs.contains(organ)).to_le_bytes());
    }
    for (ceilings, values) in [(risk, &accumulator.risk), (resource, &accumulator.resource)] {
        for ceiling in ceilings {
            let value = values.get(&ceiling.axis);
            for word in [
                u64::from(value.is_some()),
                value.map_or(0, |value| value.raw() as u64),
                ceiling.maximum.raw() as u64,
            ] {
                source.extend_from_slice(&word.to_le_bytes());
            }
        }
    }
    for (axis, _) in dimensions {
        for present in [
            accumulator.utility.contains_key(axis),
            accumulator.uncertainty.contains_key(axis),
        ] {
            source.extend_from_slice(&u64::from(present).to_le_bytes());
        }
    }
    let mut output = [0xa5; REPLY_BYTES];
    let written = invoke(&source, &mut output, &mut [])
        .map_err(|error| boundary(&format!("native NDU candidate admission failed: {error}")))?;
    if written as usize != REPLY_BYTES {
        return Err(boundary("invalid native NDU candidate reply length"));
    }
    let mut words = [0_u64; 4];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(8)) {
        *word = u64::from_le_bytes(
            bytes
                .try_into()
                .map_err(|_| boundary("truncated native NDU candidate reply"))?,
        );
    }
    decode(candidate, accumulator, profile, words)
}

fn decode(
    candidate: &StableId,
    accumulator: &CandidateAccumulator,
    profile: &UtilityProfile,
    words: [u64; 4],
) -> Result<Vec<CandidateRejectionReason>, NduError> {
    let [version, status, index, mask] = words;
    if version != 1 || status > 6 || mask > 7 {
        return Err(boundary("native NDU candidate reply tags differ"));
    }
    if status <= 1 {
        if index != u64::MAX
            || (status == 0) != (mask == 0)
            || (mask & 1 != 0) != accumulator.hard_violation
            || (mask & 2 != 0 && profile.risk_ceilings.is_empty())
            || (mask & 4 != 0 && profile.resource_ceilings.is_empty())
        {
            return Err(boundary("native NDU candidate disposition is malformed"));
        }
        let mut reasons = Vec::new();
        for (bit, reason) in [
            (1, CandidateRejectionReason::HardConstraintViolation),
            (2, CandidateRejectionReason::RiskCeilingExceeded),
            (4, CandidateRejectionReason::ResourceCeilingExceeded),
        ] {
            if mask & bit != 0 {
                reasons.push(reason);
            }
        }
        return Ok(reasons);
    }
    if mask != 0 {
        return Err(boundary("native NDU candidate error has rejection reasons"));
    }
    let index = usize::try_from(index)
        .map_err(|_| boundary("native NDU candidate error index is unrepresentable"))?;
    if status == 2 {
        let organ = profile
            .required_organs
            .organ_ids
            .get(index)
            .filter(|organ| !accumulator.organs.contains(*organ))
            .ok_or_else(|| boundary("native NDU missing organ does not name an absent organ"))?;
        return Err(NduError::MissingRequiredOrgan {
            candidate: candidate.to_string(),
            organ: organ.to_string(),
        });
    }
    let axis = match status {
        3 | 4 => {
            let (ceilings, values) = if status == 3 {
                (&profile.risk_ceilings, &accumulator.risk)
            } else {
                (&profile.resource_ceilings, &accumulator.resource)
            };
            ceilings
                .get(index)
                .filter(|limit| !values.contains_key(&limit.axis))
                .map(|limit| limit.axis.to_string())
        }
        5 | 6 => profile.dimensions.get(index).and_then(|(axis, _)| {
            if status == 5 {
                (!accumulator.utility.contains_key(axis)).then(|| axis.to_string())
            } else {
                (!accumulator.uncertainty.contains_key(axis)).then(|| format!("uncertainty:{axis}"))
            }
        }),
        _ => None,
    }
    .ok_or_else(|| boundary("native NDU missing axis does not name an absent axis"))?;
    Err(NduError::MissingAxis {
        candidate: candidate.to_string(),
        axis,
    })
}

#[cfg(test)]
#[path = "candidate_admission_native_tests.rs"]
mod tests;
