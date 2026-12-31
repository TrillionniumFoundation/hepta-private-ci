//! Exact finite arithmetic for controlled-drift calibration.
//!
//! Each supplied row has fixed outcome semantics and a fixed dyadic precision.
//! The caller supplies a valid upper bound on each true conditional-law change,
//! including changes to rows that were not sampled. This module neither derives
//! those bounds nor grants deployment, persistence or statistical coverage.

use std::collections::BTreeSet;

const MAX_SAMPLES: u64 = 1_000_000_000;
const MAX_ROWS: usize = 4096;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResearchDriftErrorV1 {
    RowWidth,
    DuplicateRow,
    RowIdentity,
    OutcomeWidth,
    RadiusBits,
    SampleCount,
    LedgerBound,
    CountStep,
    MultipleSamples,
    DriftBound,
    StatisticalScope,
    ComparisonBound,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchDriftRowV1 {
    pub row_id: u64,
    pub outcomes: u8,
    pub samples: u64,
    pub radius_bits: u8,
    /// U is represented as drift_units / 2^radius_bits.
    pub drift_units: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchDriftUpdateV1 {
    pub row_id: u64,
    pub next_samples: u64,
    pub radius_bits: u8,
    /// Upper bound on this update's TV change, with the row's fixed denominator.
    pub drift_numerator: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchDriftComparisonV1 {
    pub row_id: u64,
    pub outcomes: u8,
    pub samples: u64,
    pub radius_bits: u8,
    pub statistical_numerator: u64,
    pub candidate_numerator: u64,
    pub proxy_numerator: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchDriftRadiusV1 {
    pub row_id: u64,
    pub samples: u64,
    pub numerator: u64,
    pub denominator: u64,
    pub informative: bool,
}

fn validate(row: &ResearchDriftRowV1) -> Result<u64, ResearchDriftErrorV1> {
    use ResearchDriftErrorV1 as Error;
    if !(1..=16).contains(&row.outcomes) {
        return Err(Error::OutcomeWidth);
    }
    if row.radius_bits > 20 {
        return Err(Error::RadiusBits);
    }
    if row.samples > MAX_SAMPLES {
        return Err(Error::SampleCount);
    }
    let denominator = 1_u64 << row.radius_bits;
    if row.drift_units > row.samples * denominator {
        return Err(Error::LedgerBound);
    }
    Ok(denominator)
}

/// Advance every supplied row after one global sample/update clock tick.
///
/// Updates must cover exactly the supplied row registry in the same order.
/// At most one row may gain one observation. An unsampled row still receives
/// its declared drift bound. Validation finishes before a result is built.
/// The input is immutable; this value-level operation is not a durable commit.
/// Completeness of this registry against the true model remains caller-owned.
pub fn research_drift_update_v1(
    rows: &[ResearchDriftRowV1],
    updates: &[ResearchDriftUpdateV1],
) -> Result<Vec<ResearchDriftRowV1>, ResearchDriftErrorV1> {
    use ResearchDriftErrorV1 as Error;
    if rows.is_empty() || rows.len() > MAX_ROWS || rows.len() != updates.len() {
        return Err(Error::RowWidth);
    }
    let mut seen = BTreeSet::new();
    let mut increments = 0_u64;
    for (row, update) in rows.iter().zip(updates) {
        let denominator = validate(row)?;
        if !seen.insert(row.row_id) {
            return Err(Error::DuplicateRow);
        }
        if row.row_id != update.row_id {
            return Err(Error::RowIdentity);
        }
        if row.radius_bits != update.radius_bits {
            return Err(Error::RadiusBits);
        }
        if update.next_samples > MAX_SAMPLES {
            return Err(Error::SampleCount);
        }
        if update.next_samples < row.samples || update.next_samples - row.samples > 1 {
            return Err(Error::CountStep);
        }
        if update.drift_numerator > denominator {
            return Err(Error::DriftBound);
        }
        increments += update.next_samples - row.samples;
    }
    if increments > 1 {
        return Err(Error::MultipleSamples);
    }
    // Each product is < 2^50 and each sum is < 2^51 on the admitted domain.
    Ok(rows
        .iter()
        .zip(updates)
        .map(|(row, update)| ResearchDriftRowV1 {
            samples: update.next_samples,
            drift_units: (row.drift_units + update.next_samples * update.drift_numerator)
                .min(update.next_samples * (1_u64 << row.radius_bits)),
            ..*row
        })
        .collect())
}

/// Combine a matched statistical radius with history, candidate and proxy gaps.
///
/// All bounds are explicit nonnegative numerators at the same dyadic precision.
/// Candidate/proxy gaps affect only this comparison, never the stored history.
/// The statistical coverage and true-law drift assumptions are external.
/// A singleton's complete outcome law is fixed even before the first sample.
pub fn research_drift_radius_v1(
    row: &ResearchDriftRowV1,
    comparison: &ResearchDriftComparisonV1,
) -> Result<ResearchDriftRadiusV1, ResearchDriftErrorV1> {
    use ResearchDriftErrorV1 as Error;
    let denominator = validate(row)?;
    if comparison.row_id != row.row_id
        || comparison.outcomes != row.outcomes
        || comparison.samples != row.samples
        || comparison.radius_bits != row.radius_bits
    {
        return Err(Error::StatisticalScope);
    }
    if comparison.statistical_numerator > denominator
        || comparison.candidate_numerator > denominator
        || comparison.proxy_numerator > denominator
    {
        return Err(Error::ComparisonBound);
    }
    let numerator = if row.outcomes == 1 {
        0
    } else if row.samples == 0 {
        denominator
    } else {
        let drift_ceiling =
            row.drift_units / row.samples + u64::from(row.drift_units % row.samples != 0);
        (comparison.statistical_numerator
            + drift_ceiling
            + comparison.candidate_numerator
            + comparison.proxy_numerator)
            .min(denominator)
    };
    Ok(ResearchDriftRadiusV1 {
        row_id: row.row_id,
        samples: row.samples,
        numerator,
        denominator,
        informative: numerator < denominator,
    })
}

#[cfg(test)]
#[path = "research_drift_ledger_tests.rs"]
mod tests;

