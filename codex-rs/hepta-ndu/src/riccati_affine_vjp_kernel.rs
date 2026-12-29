//! Exact dyadic VJP of the anchored REAL affine extension at its Q24 base.
//! The checked native replay deliberately uses /Q24 (toward zero), not RNE.

use super::ContinuousAffineDyadicQ56V1 as Interval;
use super::ContinuousAffineRowV1;
use super::ContinuousAffineVjpErrorV1 as Error;
use super::ContinuousAffineVjpProgressV1;
use super::RiccatiCotangentQ32V1;
use super::View;
use crate::episode_work::EpisodeCounter;

pub(super) const Q: i128 = 1_i128 << 24;
pub(super) const NATIVE_LIMIT: i64 = 8 * (1_i64 << 24);

fn product(cotangent: RiccatiCotangentQ32V1, point_q24: i64) -> Result<Interval, Error> {
    let point = i128::from(point_q24);
    let left = i128::from(cotangent.lower_raw)
        .checked_mul(point)
        .ok_or(Error::Arithmetic)?;
    let right = i128::from(cotangent.upper_raw)
        .checked_mul(point)
        .ok_or(Error::Arithmetic)?;
    Ok(Interval {
        lower_numerator: left.min(right),
        upper_numerator: left.max(right),
    })
}

fn accumulate(target: &mut Interval, value: Interval) -> Result<(), Error> {
    let lower = target
        .lower_numerator
        .checked_add(value.lower_numerator)
        .ok_or(Error::Arithmetic)?;
    let upper = target
        .upper_numerator
        .checked_add(value.upper_numerator)
        .ok_or(Error::Arithmetic)?;
    *target = Interval {
        lower_numerator: lower,
        upper_numerator: upper,
    };
    Ok(())
}

pub(super) fn pullback(
    view: &View<'_>,
    seeds: &[RiccatiCotangentQ32V1],
    counter: &mut EpisodeCounter,
    output: &mut ContinuousAffineVjpProgressV1,
) -> Result<(), Error> {
    for (row, cotangent) in seeds.iter().copied().enumerate() {
        counter.checkpoint().map_err(Error::Work)?;
        #[cfg(test)]
        super::unwind_tests::after_checkpoint();
        let bias = view.biases[row];
        if bias.unsigned_abs() >= NATIVE_LIMIT as u64 {
            return Err(Error::Boundary);
        }
        let mut numerator = i128::from(bias).checked_mul(Q).ok_or(Error::Arithmetic)?;
        let start = row * view.width;
        for (offset, feature) in view.input.iter().copied().enumerate() {
            let weight = view.weights[start + offset];
            if weight.unsigned_abs() >= NATIVE_LIMIT as u64 {
                return Err(Error::Boundary);
            }
            numerator = numerator
                .checked_add(
                    i128::from(weight)
                        .checked_mul(i128::from(feature))
                        .ok_or(Error::Arithmetic)?,
                )
                .ok_or(Error::Arithmetic)?;
        }
        let native = i64::try_from(numerator / Q).map_err(|_| Error::Arithmetic)?;
        if native.unsigned_abs() > NATIVE_LIMIT as u64 {
            return Err(Error::NativeOutputRange);
        }
        if native.unsigned_abs() == NATIVE_LIMIT as u64 {
            return Err(Error::Boundary);
        }
        if let Some((uncertainty_row, threshold)) = view.head_uncertainty
            && row == uncertainty_row
        {
            if native < 0 {
                return Err(Error::NativeOutputRange);
            }
            if native == 0 || native == threshold {
                return Err(Error::Boundary);
            }
            output.native_abstain = Some(native > threshold);
        }
        let native_numerator = i128::from(native).checked_mul(Q).ok_or(Error::Arithmetic)?;
        let residual = native_numerator
            .checked_sub(numerator)
            .ok_or(Error::Arithmetic)?;
        output.rows.push(ContinuousAffineRowV1 {
            native_q24: native,
            affine_numerator_q48: numerator,
            frozen_residual_numerator_q48: residual,
            cotangent,
        });
        output.biases.push(product(cotangent, Q as i64)?);
        for (offset, feature) in view.input.iter().copied().enumerate() {
            output.weights.push(product(cotangent, feature)?);
            accumulate(
                &mut output.inputs[offset],
                product(cotangent, view.weights[start + offset])?,
            )?;
        }
    }
    // A late failure retains the complete computed arrays but not completion.
    counter.checkpoint().map_err(Error::Work)?;
    #[cfg(test)]
    super::unwind_tests::after_checkpoint();
    Ok(())
}
