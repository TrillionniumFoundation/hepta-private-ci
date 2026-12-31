use crate::MomentContinuationAtomV1;
use crate::MomentNduProfileV1;
use crate::moment_ndu;
use crate::moment_ndu_enclosure;
use super::Budget;
use super::E;

const TICK_SCALE: u64 = 10_000_000_000;

/// Exact comparison of ticks/1e10 to an admitted nonnegative binary64 bound.
/// All integer products fit u128; shifts too wide prove positive ticks exceed the bound.
pub(super) fn validate_loss(ticks: u64, bound: f64) -> Result<(), E> {
    let outside = E::InvalidInput("history exact rational loss outside bound");
    if ticks > 40_000_000_000 || !bound.is_finite() || !(0.0..=1e6).contains(&bound) {
        return Err(outside);
    }
    if ticks == 0 {
        return Ok(());
    }
    let bits = bound.to_bits();
    let exponent = ((bits >> 52) & 0x7ff) as i32;
    let fraction = bits & ((1_u64 << 52) - 1);
    let (mantissa, power) = if exponent == 0 {
        (fraction, -1074)
    } else {
        (fraction | (1_u64 << 52), exponent - 1075)
    };
    if power >= 0 {
        return Err(outside);
    }
    let shift = power.unsigned_abs();
    let left = u128::from(ticks);
    let right = u128::from(mantissa) * u128::from(TICK_SCALE);
    if shift >= 128 || 128 - left.leading_zeros() + shift > 128
        || (left << shift) > right
    {
        return Err(outside);
    }
    Ok(())
}

pub(super) fn clip(value: [f64; 2], bound: f64) -> Result<[f64; 2], E> {
    if !value[0].is_finite() || !value[1].is_finite() || value[0] > value[1] {
        return Err(E::InvalidInput("history invalid interval"));
    }
    let clipped = [value[0].max(-bound), value[1].min(0.0)];
    if clipped[0] > clipped[1] {
        return Err(E::InvalidInput("history empty closed-box intersection"));
    }
    Ok(clipped)
}

pub(super) fn loss_interval(ticks: u64, bound: f64) -> Result<[f64; 2], E> {
    validate_loss(ticks, bound)?;
    if ticks == 0 {
        return Ok([0.0, 0.0]);
    }
    // Both integers are exactly representable; one rounded division is enclosed.
    let value = -(ticks as f64) / TICK_SCALE as f64;
    clip([value.next_down(), value.next_up()], bound)
}

pub(super) fn backup(
    profile: &MomentNduProfileV1,
    counts: &[u32],
    values: &[[f64; 2]],
    reward: [f64; 2],
    budget: &mut Budget<'_>,
) -> Result<[f64; 2], E> {
    budget.step()?;
    budget.work.mathematical_backups_started += 1;
    if counts.is_empty() || counts.len() > 4 || counts.len() != values.len() {
        return Err(E::InvalidInput("history endpoint law shape"));
    }
    let reward = clip(reward, profile.parameters.reward_bound)?;
    let mut legal = Vec::with_capacity(values.len());
    for value in values {
        budget.step()?;
        legal.push(clip(*value, profile.parameters.bound)?);
    }
    let mut result = [0.0; 2];
    for endpoint in 0..2 {
        let mut atoms = Vec::with_capacity(counts.len());
        for (count, value) in counts.iter().zip(&legal) {
            budget.step()?;
            atoms.push(MomentContinuationAtomV1 { count: *count, value: value[endpoint] });
        }
        // These in-crate functions use the SAME cumulative counter, not fresh public counters.
        budget.work.point_calls_started += 1;
        let point = moment_ndu::evaluate(
            profile, &atoms, reward[endpoint], budget.control,
            &mut budget.work.budgeted_operations,
        ).map_err(E::Backup)?;
        budget.work.point_calls_completed += 1;
        budget.work.enclosure_calls_started += 1;
        let enclosed = moment_ndu_enclosure::enclose(
            profile, &atoms, reward[endpoint], point.value_f64, budget.control,
            &mut budget.work.budgeted_operations,
        ).map_err(E::Backup)?;
        budget.work.enclosure_calls_completed += 1;
        let interval = clip(enclosed.root_interval_f64, profile.parameters.bound)?;
        result[endpoint] = interval[endpoint];
    }
    let result = clip(result, profile.parameters.bound)?;
    budget.work.mathematical_backups_completed += 1;
    Ok(result)
}

fn add_up(a: f64, b: f64) -> f64 {
    if a == 0.0 { b } else if b == 0.0 { a } else { (a + b).next_up() }
}
fn mul_up(a: f64, b: f64) -> f64 {
    if a == 0.0 || b == 0.0 { 0.0 } else { (a * b).next_up() }
}

/// Upward bound for 2 L_2, with the same Delta/profile as every model backup.
pub(super) fn twice_lipschitz_upper(profile: &MomentNduProfileV1) -> Result<f64, E> {
    let p = profile.parameters;
    let c = profile.contraction_f64();
    let a = mul_up(c, add_up(/*a*/ 1.0, mul_up(p.beta, p.bound)));
    let b = add_up(p.bound, mul_up(c, mul_up(p.beta, mul_up(p.bound, p.bound))));
    let l2 = add_up(mul_up(p.bound, mul_up(a, a)), mul_up(b, add_up(/*a*/ 1.0, a)));
    let result = mul_up(/*a*/ 2.0, l2);
    if !result.is_finite() || result < 0.0 {
        return Err(E::Arithmetic);
    }
    Ok(result)
}

/// Gamma already includes initial-law error. It is NOT added a second time.
pub(super) fn conditional_interval(
    value: [f64; 2],
    gamma: [u64; 2],
    twice_lipschitz: f64,
    extra: f64,
    bound: f64,
) -> Result<([f64; 2], f64), E> {
    let value = clip(value, bound)?;
    let [numerator, denominator] = gamma;
    if denominator == 0 || !denominator.is_power_of_two() || numerator > denominator {
        return Err(E::Arithmetic);
    }
    let radius = if numerator == 0 {
        0.0
    } else if numerator == denominator {
        1.0
    } else {
        ((numerator as f64).next_up() / denominator as f64).next_up().min(1.0)
    };
    let error = add_up(mul_up(twice_lipschitz, radius), extra).min(bound);
    if !error.is_finite() || error < 0.0 {
        return Err(E::Arithmetic);
    }
    if error == 0.0 {
        return Ok((value, error));
    }
    Ok((clip([(value[0] - error).next_down(), (value[1] + error).next_up()], bound)?, error))
}

pub(super) fn gap(lower: f64, upper: f64, bound: f64) -> Result<f64, E> {
    if !lower.is_finite() || !upper.is_finite() || lower > upper {
        return Err(E::Arithmetic);
    }
    Ok(if lower == upper { 0.0 } else { (upper - lower).next_up().min(bound) })
}
