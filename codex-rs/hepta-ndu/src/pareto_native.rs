//! Native tolerant Pareto selection over the evaluator's admitted candidates.
//! The owner retains validation, aggregation, scalarization and receipt bytes.

use std::collections::BTreeMap;

use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

use crate::AxisDirection;
use crate::CandidateUtility;
use crate::NduError;

fn boundary(message: &str) -> NduError {
    NduError::NativeBoundary(message.to_owned())
}

pub(crate) fn frontier(
    candidates: &[CandidateUtility],
    dimensions: &[(StableId, AxisDirection)],
    tolerances: &BTreeMap<StableId, FixedQ32>,
) -> Result<Vec<CandidateUtility>, NduError> {
    frontier_with(
        candidates,
        dimensions,
        tolerances,
        codex_utils_hia_native::ndu_pareto,
    )
}

fn frontier_with(
    candidates: &[CandidateUtility],
    dimensions: &[(StableId, AxisDirection)],
    tolerances: &BTreeMap<StableId, FixedQ32>,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Vec<CandidateUtility>, NduError> {
    if candidates.len() > 128 || dimensions.is_empty() || dimensions.len() > 8 {
        return Err(boundary("NDU Pareto input exceeds its admitted shape"));
    }
    let mut source = Vec::with_capacity(24 + dimensions.len() * (16 + candidates.len() * 8));
    for value in [1, candidates.len() as u64, dimensions.len() as u64] {
        source.extend_from_slice(&value.to_le_bytes());
    }
    for (axis, direction) in dimensions {
        let tag = match direction {
            AxisDirection::Maximize => 0_u64,
            AxisDirection::Minimize => 1_u64,
        };
        let tolerance = tolerances
            .get(axis)
            .ok_or_else(|| boundary("NDU Pareto tolerance is absent"))?
            .raw();
        if tolerance < 0 {
            return Err(boundary("NDU Pareto tolerance is negative"));
        }
        source.extend_from_slice(&tag.to_le_bytes());
        source.extend_from_slice(&tolerance.to_le_bytes());
    }
    for candidate in candidates {
        for (axis, _) in dimensions {
            let index = candidate
                .utility
                .binary_search_by(|value| value.axis.cmp(axis))
                .map_err(|_| boundary("NDU Pareto candidate axis is absent"))?;
            source.extend_from_slice(&candidate.utility[index].value.raw().to_le_bytes());
        }
    }
    let mut output = vec![0xa5; 16 + candidates.len() * 8];
    let written = invoke(&source, &mut output, &mut [])
        .map_err(|error| boundary(&format!("native NDU Pareto comparison failed: {error}")))?
        as usize;
    if written != output.len() {
        return Err(boundary("invalid native NDU Pareto reply length"));
    }
    let words = output
        .chunks_exact(8)
        .map(|word| {
            word.try_into()
                .map(u64::from_le_bytes)
                .map_err(|_| boundary("truncated native NDU Pareto reply"))
        })
        .collect::<Result<Vec<_>, _>>()?;
    if words[0] != 1 || words[1] != candidates.len() as u64 {
        return Err(boundary("native NDU Pareto reply binding differs"));
    }
    let mut selected = Vec::new();
    for (candidate, flag) in candidates.iter().zip(&words[2..]) {
        match flag {
            0 => {}
            1 => selected.push(candidate.clone()),
            _ => return Err(boundary("invalid native NDU Pareto selection flag")),
        }
    }
    if !candidates.is_empty() && selected.is_empty() {
        return Err(boundary(
            "native NDU Pareto removed every feasible candidate",
        ));
    }
    Ok(selected)
}

#[cfg(test)]
#[path = "pareto_native_tests.rs"]
mod tests;
