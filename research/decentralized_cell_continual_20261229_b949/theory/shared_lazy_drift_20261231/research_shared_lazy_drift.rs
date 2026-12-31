//! Research-only lazy drift arithmetic for one caller-owned fixed bucket.
//!
//! Values are not authority, provenance, a durable registry, or a TV certificate.
//! A caller must supply the same complete edit history and a genuinely valid
//! shared drift bound for every row in this bucket. No crate wiring is implied.

const MAX_SAMPLES: u64 = 1_000_000_000;
const MAX_RADIUS_BITS: u8 = 20;
const MAX_OUTCOMES: u8 = 16;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchSharedDriftBucketV1 {
    pub clock_id: u64,
    pub epoch: u64,
    pub bucket_id: u64,
    pub outcomes: u8,
    pub radius_bits: u8,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchSharedDriftClockV1 {
    pub bucket: ResearchSharedDriftBucketV1,
    pub tick: u64,
    pub cumulative: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchLazyDriftRowV1 {
    pub bucket: ResearchSharedDriftBucketV1,
    pub row_id: u64,
    pub samples: u64,
    pub drift_units: u64,
    pub saved_tick: u64,
    pub saved_cumulative: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchSharedDriftEditV1 {
    pub bucket: ResearchSharedDriftBucketV1,
    pub expected_tick: u64,
    pub expected_cumulative: u64,
    pub drift_numerator: u64,
    pub sampled_row_id: Option<u64>,
}

/// At most one observation, drawn under the pre-edit law of the named row.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResearchLazyDriftObservationV1<'a> {
    NoSample,
    One(&'a ResearchLazyDriftRowV1),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchLazyDriftAdvanceV1 {
    pub clock: ResearchSharedDriftClockV1,
    pub sampled_row: Option<ResearchLazyDriftRowV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResearchLazyDriftErrorV1 {
    InvalidBucket,
    InvalidClock,
    InvalidRow,
    InvalidDrift,
    Binding,
    Rollback,
    StepEnvelope,
    SampleLimit,
    ArithmeticOverflow,
}

type Result<T> = std::result::Result<T, ResearchLazyDriftErrorV1>;

// denominator is Q >= 1. Quotient plus remainder avoids numerator + Q - 1.
fn ceil_div(numerator: u64, denominator: u64) -> u64 {
    numerator / denominator + u64::from(numerator % denominator != 0)
}

fn validate_clock(clock: &ResearchSharedDriftClockV1) -> Result<u64> {
    let bucket = clock.bucket;
    if bucket.outcomes == 0
        || bucket.outcomes > MAX_OUTCOMES
        || bucket.radius_bits > MAX_RADIUS_BITS
    {
        return Err(ResearchLazyDriftErrorV1::InvalidBucket);
    }
    let q = 1_u64 << bucket.radius_bits;
    if ceil_div(clock.cumulative, q) > clock.tick {
        return Err(ResearchLazyDriftErrorV1::InvalidClock);
    }
    Ok(q)
}

/// Starts a new arithmetic clock; callers own the fixed domain and epoch meaning.
pub fn research_shared_drift_clock_v1(
    bucket: ResearchSharedDriftBucketV1,
) -> Result<ResearchSharedDriftClockV1> {
    let clock = ResearchSharedDriftClockV1 {
        bucket,
        tick: 0,
        cumulative: 0,
    };
    validate_clock(&clock)?;
    Ok(clock)
}

/// A newly joined, unsampled row inherits none of the preceding edit history.
pub fn research_new_lazy_drift_row_v1(
    clock: &ResearchSharedDriftClockV1,
    row_id: u64,
) -> Result<ResearchLazyDriftRowV1> {
    validate_clock(clock)?;
    Ok(ResearchLazyDriftRowV1 {
        bucket: clock.bucket,
        row_id,
        samples: 0,
        drift_units: 0,
        saved_tick: clock.tick,
        saved_cumulative: clock.cumulative,
    })
}

/// Returns the current row without changing the input or authenticating history.
///
/// Fixed-N clipped additions form a semigroup. Clip the cumulative difference to
/// Q before multiplying: N * min(Q, delta) < 2^50 under this module's bounds.
pub fn research_lazy_drift_view_v1(
    clock: &ResearchSharedDriftClockV1,
    row: &ResearchLazyDriftRowV1,
) -> Result<ResearchLazyDriftRowV1> {
    let q = validate_clock(clock)?;
    if clock.bucket != row.bucket {
        return Err(ResearchLazyDriftErrorV1::Binding);
    }
    if row.samples > MAX_SAMPLES
        || ceil_div(row.saved_cumulative, q) > row.saved_tick
    {
        return Err(ResearchLazyDriftErrorV1::InvalidRow);
    }
    let capacity = row
        .samples
        .checked_mul(q)
        .ok_or(ResearchLazyDriftErrorV1::ArithmeticOverflow)?;
    if row.drift_units > capacity {
        return Err(ResearchLazyDriftErrorV1::InvalidRow);
    }
    let elapsed = clock
        .tick
        .checked_sub(row.saved_tick)
        .ok_or(ResearchLazyDriftErrorV1::Rollback)?;
    let delta = clock
        .cumulative
        .checked_sub(row.saved_cumulative)
        .ok_or(ResearchLazyDriftErrorV1::Rollback)?;
    if ceil_div(delta, q) > elapsed {
        return Err(ResearchLazyDriftErrorV1::StepEnvelope);
    }
    let increase = row
        .samples
        .checked_mul(delta.min(q))
        .ok_or(ResearchLazyDriftErrorV1::ArithmeticOverflow)?;
    let drift_units = capacity.min(
        row.drift_units
            .checked_add(increase)
            .ok_or(ResearchLazyDriftErrorV1::ArithmeticOverflow)?,
    );
    Ok(ResearchLazyDriftRowV1 {
        drift_units,
        saved_tick: clock.tick,
        saved_cumulative: clock.cumulative,
        ..*row
    })
}

/// Applies one edit, with zero or one pre-edit observation.
///
/// The old sample count is materialized first. The new observation adds zero
/// historical distance, then this edit charges the new count. Every untouched
/// row receives the same edit through the new clock. Inputs are never mutated;
/// an error returns neither a new clock nor a partially updated row.
pub fn research_advance_shared_drift_v1(
    clock: &ResearchSharedDriftClockV1,
    edit: &ResearchSharedDriftEditV1,
    observation: ResearchLazyDriftObservationV1<'_>,
) -> Result<ResearchLazyDriftAdvanceV1> {
    let q = validate_clock(clock)?;
    if edit.drift_numerator > q {
        return Err(ResearchLazyDriftErrorV1::InvalidDrift);
    }
    if edit.bucket != clock.bucket
        || edit.expected_tick != clock.tick
        || edit.expected_cumulative != clock.cumulative
    {
        return Err(ResearchLazyDriftErrorV1::Binding);
    }
    let prepared_row = match (edit.sampled_row_id, observation) {
        (None, ResearchLazyDriftObservationV1::NoSample) => None,
        (Some(expected), ResearchLazyDriftObservationV1::One(row)) => {
            if expected != row.row_id {
                return Err(ResearchLazyDriftErrorV1::Binding);
            }
            let materialized = research_lazy_drift_view_v1(clock, row)?;
            if materialized.samples == MAX_SAMPLES {
                return Err(ResearchLazyDriftErrorV1::SampleLimit);
            }
            Some(ResearchLazyDriftRowV1 {
                samples: materialized.samples + 1,
                ..materialized
            })
        }
        (None, ResearchLazyDriftObservationV1::One(_))
        | (Some(_), ResearchLazyDriftObservationV1::NoSample) => {
            return Err(ResearchLazyDriftErrorV1::Binding);
        }
    };
    let tick = clock
        .tick
        .checked_add(1)
        .ok_or(ResearchLazyDriftErrorV1::ArithmeticOverflow)?;
    let cumulative = clock
        .cumulative
        .checked_add(edit.drift_numerator)
        .ok_or(ResearchLazyDriftErrorV1::ArithmeticOverflow)?;
    let next_clock = ResearchSharedDriftClockV1 {
        tick,
        cumulative,
        ..*clock
    };
    let sampled_row = if let Some(row) = prepared_row {
        let capacity = row
            .samples
            .checked_mul(q)
            .ok_or(ResearchLazyDriftErrorV1::ArithmeticOverflow)?;
        let increase = row
            .samples
            .checked_mul(edit.drift_numerator)
            .ok_or(ResearchLazyDriftErrorV1::ArithmeticOverflow)?;
        let drift_units = capacity.min(
            row.drift_units
                .checked_add(increase)
                .ok_or(ResearchLazyDriftErrorV1::ArithmeticOverflow)?,
        );
        Some(ResearchLazyDriftRowV1 {
            drift_units,
            saved_tick: tick,
            saved_cumulative: cumulative,
            ..row
        })
    } else {
        None
    };
    Ok(ResearchLazyDriftAdvanceV1 {
        clock: next_clock,
        sampled_row,
    })
}

#[cfg(test)]
#[path = "research_shared_lazy_drift_tests.rs"]
mod tests;

