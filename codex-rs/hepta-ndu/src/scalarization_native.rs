//! Native scalarization over the evaluator's admitted, ordered frontier.
//! The typed owner retains normalization, receipt construction and every writer.

use std::collections::BTreeMap;

use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

use crate::AxisDirection;
use crate::CandidateUtility;
use crate::EvaluationDisposition;
use crate::NduError;
use crate::ScalarizationProfile;
use crate::UtilityProfile;
use crate::evaluator::normalize_axis_values;

type Recommendation = (EvaluationDisposition, Option<StableId>);

struct Decoded {
    completed: usize,
    result: Result<Recommendation, NduError>,
}

fn boundary(message: &str) -> NduError {
    NduError::NativeBoundary(message.to_owned())
}

pub(crate) fn score_frontier(
    frontier: &mut [CandidateUtility],
    profile: &UtilityProfile,
    scalarization: ScalarizationProfile,
) -> Result<Recommendation, NduError> {
    score_frontier_with(
        frontier,
        profile,
        scalarization,
        codex_utils_hia_native::ndu_scalarization,
    )
}

fn score_frontier_with(
    frontier: &mut [CandidateUtility],
    profile: &UtilityProfile,
    mut scalarization: ScalarizationProfile,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Recommendation, NduError> {
    normalize_axis_values(&mut scalarization.weights)?;
    if scalarization.weights.len() != profile.dimensions.len() {
        return Err(NduError::IncompleteScalarization);
    }
    let n = frontier.len();
    let d = profile.dimensions.len();
    if n > 128 || d == 0 || d > 8 {
        return Err(boundary("NDU scalarization exceeds its admitted shape"));
    }
    let weights: BTreeMap<_, _> = scalarization
        .weights
        .into_iter()
        .map(|value| (value.axis, value.value))
        .collect();
    let mut source = Vec::with_capacity(24 + 24 * d + 16 * n * d);
    for value in [1, n as u64, d as u64] {
        source.extend_from_slice(&value.to_le_bytes());
    }
    for (axis, direction) in &profile.dimensions {
        let direction = match direction {
            AxisDirection::Maximize => 0_u64,
            AxisDirection::Minimize => 1_u64,
        };
        let weight = weights.get(axis);
        for value in [
            direction,
            u64::from(weight.is_some()),
            weight.map_or(0, |value| value.raw() as u64),
        ] {
            source.extend_from_slice(&value.to_le_bytes());
        }
    }
    for candidate in frontier.iter() {
        for (axis, _) in &profile.dimensions {
            let value = candidate
                .utility
                .binary_search_by(|value| value.axis.cmp(axis))
                .ok()
                .map(|index| candidate.utility[index].value);
            for word in [
                u64::from(value.is_some()),
                value.map_or(0, |value| value.raw() as u64),
            ] {
                source.extend_from_slice(&word.to_le_bytes());
            }
        }
    }
    let mut output = vec![0xa5; 72 + n * 8];
    let written = invoke(&source, &mut output, &mut [])
        .map_err(|error| boundary(&format!("native NDU scalarization failed: {error}")))?
        as usize;
    if written != output.len() {
        return Err(boundary("invalid native NDU scalarization reply length"));
    }
    let words = output
        .chunks_exact(8)
        .map(|word| {
            word.try_into()
                .map(u64::from_le_bytes)
                .map_err(|_| boundary("truncated native NDU scalarization reply"))
        })
        .collect::<Result<Vec<_>, _>>()?;
    let decoded = decode_reply(frontier, profile, &weights, &words)?;
    // A valid domain error commits only the original completed prefix. The
    // failing candidate and its successors retain their previous score values.
    for (candidate, score) in frontier.iter_mut().zip(&words[9..]).take(decoded.completed) {
        candidate.scalar_score = Some(FixedQ32::from_raw(*score as i64));
    }
    decoded.result
}

fn decode_reply(
    frontier: &[CandidateUtility],
    profile: &UtilityProfile,
    weights: &BTreeMap<StableId, FixedQ32>,
    words: &[u64],
) -> Result<Decoded, NduError> {
    let n = frontier.len();
    let d = profile.dimensions.len();
    if words.len() != 9 + n || words[0] != 1 || words[1] != n as u64 || words[2] != d as u64 {
        return Err(boundary("native NDU scalarization reply binding differs"));
    }
    let status = words[3];
    if words[4] > n as u64 {
        return Err(boundary(
            "native NDU scalarization completed prefix is invalid",
        ));
    }
    let completed = words[4] as usize;
    if words[9 + completed..].iter().any(|word| *word != 0) {
        return Err(boundary(
            "native NDU scalarization has uncompleted score bytes",
        ));
    }
    let ci = words[5];
    let ai = words[6];
    if status != 0 && (words[7] != 0 || words[8] != 0) {
        return Err(boundary("native NDU scalarization error has a winner"));
    }
    let result = match status {
        0 => {
            if n == 0 || completed != n || ci != n as u64 || ai != d as u64 {
                return Err(boundary(
                    "native NDU scalarization success shape is invalid",
                ));
            }
            let maximum = words[9..]
                .iter()
                .map(|word| *word as i64)
                .max()
                .ok_or_else(|| boundary("native NDU scalarization maximum is absent"))?;
            let winners: Vec<_> = words[9..]
                .iter()
                .enumerate()
                .filter(|(_, score)| **score as i64 == maximum)
                .map(|(index, _)| index)
                .collect();
            let winner = if winners.len() == 1 {
                winners[0] as u64 + 1
            } else {
                0
            };
            if words[7] != winner || words[8] != winners.len() as u64 {
                return Err(boundary("native NDU scalarization winner binding differs"));
            }
            if winner == 0 {
                Ok((
                    EvaluationDisposition::ScalarizationTieRequiresSlowPath,
                    None,
                ))
            } else {
                Ok((
                    EvaluationDisposition::ScalarizedRecommendation,
                    Some(frontier[winners[0]].candidate_id.clone()),
                ))
            }
        }
        1 | 2 => {
            if completed != 0 || ci != n as u64 || ai >= d as u64 {
                return Err(boundary(
                    "native NDU scalarization weight error shape is invalid",
                ));
            }
            let axis = &profile.dimensions[ai as usize].0;
            let weight = weights.get(axis);
            if status == 1 {
                if weight.is_some() {
                    return Err(boundary(
                        "native NDU scalarization missing weight is present",
                    ));
                }
                Err(NduError::IncompleteScalarization)
            } else {
                if weight.is_none_or(|weight| (FixedQ32::ZERO..=FixedQ32::ONE).contains(weight)) {
                    return Err(boundary(
                        "native NDU scalarization invalid weight is not invalid",
                    ));
                }
                Err(NduError::InvalidWeight(axis.to_string()))
            }
        }
        3 | 6 => {
            if completed != 0 || ci != n as u64 || ai != d as u64 || (status == 6 && n != 0) {
                return Err(boundary(
                    "native NDU scalarization incomplete shape is invalid",
                ));
            }
            Err(NduError::IncompleteScalarization)
        }
        4 | 5 => {
            if completed >= n || ci != completed as u64 || ai >= d as u64 {
                return Err(boundary(
                    "native NDU scalarization row error shape is invalid",
                ));
            }
            if status == 4 {
                let candidate = &frontier[completed];
                let axis = &profile.dimensions[ai as usize].0;
                if candidate
                    .utility
                    .binary_search_by(|value| value.axis.cmp(axis))
                    .is_ok()
                {
                    return Err(boundary("native NDU scalarization missing axis is present"));
                }
                Err(NduError::MissingAxis {
                    candidate: candidate.candidate_id.to_string(),
                    axis: axis.to_string(),
                })
            } else {
                Err(NduError::Arithmetic)
            }
        }
        _ => return Err(boundary("unknown native NDU scalarization status")),
    };
    Ok(Decoded { completed, result })
}

#[cfg(test)]
#[path = "scalarization_native_tests.rs"]
mod tests;
