//! Jets of the DECLARED finite erf branches and real softmax, with enclosures.
//! Native f32 values are separate anchors. sigma'(t) uses sigma(t), not the
//! rounded native gate plus its frozen residual.

use super::TaskHeadPullbackBranchV1 as Branch;
use super::TaskHeadPullbackErrorV1 as Error;
use super::TaskHeadPullbackIntervalV1 as Interval;
use super::interval::exp_nonpositive;

#[derive(Clone, Copy, Debug)]
pub(super) struct Jet {
    pub value: Interval,
    pub derivative: Interval,
    pub branch: Branch,
}

pub(super) fn sigmoid(x: f32) -> Result<Jet, Error> {
    let x = f64::from(x);
    let (value, derivative) = if x == 0.0 {
        (Interval::point(0.5)?, Interval::point(0.25)?)
    } else {
        let exponential = exp_nonpositive(Interval::point(-x.abs())?)?;
        let denominator = Interval::one().add(exponential)?;
        let value = if x > 0.0 {
            Interval::one().div(denominator)?
        } else {
            exponential.div(denominator)?
        };
        let value = Interval::checked(value.lower.max(0.0), value.upper.min(1.0))?;
        let derivative = value.mul(Interval::one().sub(value)?)?;
        (
            value,
            Interval::checked(derivative.lower.max(0.0), derivative.upper.min(0.25))?,
        )
    };
    Ok(Jet {
        value,
        derivative,
        branch: Branch::Sigmoid,
    })
}

fn series(s: Interval) -> Result<(Interval, Interval), Error> {
    let square = s.square()?;
    let mut term = Interval::one();
    let mut value = s;
    let mut derivative = Interval::one();
    let tiny = f64::from_bits(953_u64 << 52);
    for n in 1..80 {
        term = term
            .mul(square.neg())?
            .div(Interval::point(f64::from(n))?)?;
        value = value.add(s.mul(term)?.div(Interval::point(f64::from(2 * n + 1))?)?)?;
        derivative = derivative.add(term)?;
        // Bound the remaining finite polynomial terms, not a different function.
        if n < 79
            && term.max_abs() <= tiny
            && square.div(Interval::point(f64::from(n + 1))?)?.upper <= 0.5
        {
            let tail = Interval::checked(-term.max_abs(), term.max_abs())?;
            value = value.add(s.mul(tail)?)?;
            derivative = derivative.add(tail)?;
            break;
        }
    }
    let c = std::f64::consts::FRAC_2_SQRT_PI;
    Ok((value.scale(c)?, derivative.scale(c)?))
}

fn fraction(x: Interval) -> Result<(Interval, Interval), Error> {
    let mut r = Interval::zero();
    let mut dr = Interval::zero();
    for n in (1..=64).rev() {
        let denominator = x.add(r)?;
        let numerator = Interval::point(0.5 * f64::from(n))?;
        let next_dr = numerator
            .mul(Interval::one().add(dr)?)?
            .div(denominator.square()?)?
            .neg();
        r = numerator.div(denominator)?;
        dr = next_dr;
    }
    let denominator = x.add(r)?;
    let exponential = exp_nonpositive(x.square()?.neg())?;
    let half_c = 0.5 * std::f64::consts::FRAC_2_SQRT_PI;
    let value = Interval::one().sub(exponential.scale(half_c)?.div(denominator)?)?;
    let slope = x
        .scale(2.0)?
        .div(denominator)?
        .add(Interval::one().add(dr)?.div(denominator.square()?)?)?;
    Ok((value, exponential.scale(half_c)?.mul(slope)?))
}

pub(super) fn erf_jet(s: Interval) -> Result<Jet, Error> {
    if s.max_abs() < 3.0 {
        let (value, derivative) = series(s)?;
        return Ok(Jet {
            value,
            derivative,
            branch: Branch::ErfSeries80,
        });
    }
    let negative = s.upper < 0.0;
    let x = if negative { s.neg() } else { s };
    if x.lower > 3.0 && x.upper < 6.0 {
        let (value, derivative) = fraction(x)?;
        return Ok(Jet {
            value: if negative { value.neg() } else { value },
            derivative,
            branch: Branch::ErfFraction64,
        });
    }
    if x.lower > 6.0 {
        return Ok(Jet {
            value: Interval::point(if negative { -1.0 } else { 1.0 })?,
            derivative: Interval::zero(),
            branch: Branch::ErfConstantTail,
        });
    }
    Err(Error::UnresolvedBranch)
}

pub(super) fn gelu(z: f32) -> Result<Jet, Error> {
    let z = Interval::point(f64::from(z))?;
    if z.lower == 0.0 && z.upper == 0.0 {
        return Ok(Jet {
            value: Interval::zero(),
            derivative: Interval::point(0.5)?,
            branch: Branch::ErfSeries80,
        });
    }
    let kappa = std::f64::consts::FRAC_1_SQRT_2;
    let erf = erf_jet(z.scale(kappa)?)?;
    if erf.branch == Branch::ErfConstantTail {
        return Ok(Jet {
            value: if z.lower > 0.0 { z } else { Interval::zero() },
            derivative: if z.lower > 0.0 {
                Interval::one()
            } else {
                Interval::zero()
            },
            branch: erf.branch,
        });
    }
    let half_one_plus = Interval::one().add(erf.value)?.scale(0.5)?;
    let value = z.mul(half_one_plus)?;
    let derivative = half_one_plus.add(z.scale(0.5 * kappa)?.mul(erf.derivative)?)?;
    Ok(Jet {
        value,
        derivative,
        branch: erf.branch,
    })
}

pub(super) fn probabilities(logits: &[f32], temperature: f64) -> Result<Vec<Interval>, Error> {
    let temperature = Interval::point(temperature)?;
    if temperature.lower <= 0.0 || logits.is_empty() {
        return Err(Error::UnresolvedArithmetic);
    }
    // An exact f32 maximum before division gives one exact-zero numerator.
    let maximum = logits.iter().copied().fold(f32::NEG_INFINITY, f32::max);
    let maximum = Interval::point(f64::from(maximum))?;
    let mut values = Vec::with_capacity(logits.len());
    let mut total = Interval::zero();
    for value in logits {
        let difference = Interval::point(f64::from(*value))?.sub(maximum)?;
        let exponent = difference.div(temperature)?;
        let value = exp_nonpositive(exponent)?;
        total = total.add(value)?;
        values.push(value);
    }
    for value in &mut values {
        let probability = value.div(total)?;
        *value = Interval::checked(probability.lower.max(0.0), probability.upper.min(1.0))?;
    }
    Ok(values)
}

pub(super) fn combine_seeds(
    probabilities: &[Interval],
    temperature: f64,
    logits: &[Interval],
    probability_seeds: &[Interval],
) -> Result<Vec<Interval>, Error> {
    if probabilities.len() != logits.len() || logits.len() != probability_seeds.len() {
        return Err(Error::Shape);
    }
    let mut average = Interval::zero();
    for (p, seed) in probabilities.iter().zip(probability_seeds) {
        average = average.add(p.mul(*seed)?)?;
    }
    let temperature = Interval::point(temperature)?;
    probabilities
        .iter()
        .zip(probability_seeds)
        .zip(logits)
        .map(|((p, seed), logit)| logit.add(p.mul(seed.sub(average)?)?.div(temperature)?))
        .collect()
}
