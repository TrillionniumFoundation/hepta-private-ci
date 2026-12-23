//! Preserve native failure identity while retaining the original Q32 policy.

use codex_hepta_types::FixedQ32;
use codex_hepta_types::FixedQ32Error;

use super::EngramErrorV1;
use crate::RecallErrorV1;

pub(super) fn error(error: FixedQ32Error) -> EngramErrorV1 {
    match error {
        FixedQ32Error::NativeBoundary => EngramErrorV1::Recall(RecallErrorV1::NativeBoundary),
        FixedQ32Error::Overflow
        | FixedQ32Error::DivisionByZero
        | FixedQ32Error::InvalidRange
        | FixedQ32Error::ProbabilityOutOfRange(_) => EngramErrorV1::Arithmetic,
    }
}

pub(super) fn inhibit(value: FixedQ32, inhibition: FixedQ32) -> Result<FixedQ32, EngramErrorV1> {
    inhibit_with(value, inhibition, FixedQ32::checked_sub)
}

pub(super) fn inhibit_with(
    value: FixedQ32,
    inhibition: FixedQ32,
    subtract: impl FnOnce(FixedQ32, FixedQ32) -> Result<FixedQ32, FixedQ32Error>,
) -> Result<FixedQ32, EngramErrorV1> {
    let difference = match subtract(value, inhibition) {
        Ok(value) => value,
        // The original sparse selector saturates a numeric overflow to zero.
        // A refused native computation provides no activation to saturate.
        Err(FixedQ32Error::Overflow) => FixedQ32::ZERO,
        Err(failure) => return Err(error(failure)),
    };
    difference
        .clamp(FixedQ32::ZERO, FixedQ32::ONE)
        .map_err(error)
}
