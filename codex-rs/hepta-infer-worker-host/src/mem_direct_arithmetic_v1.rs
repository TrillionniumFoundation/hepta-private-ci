//! Exact host arithmetic over already committed native credit.
//! These helpers neither produce eligibility nor authenticate its provenance.

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum MemDirectArithmeticErrorV1 {
    Domain,
    Overflow,
}

/// Project the declared two-stage rounded update to the quarter-writer grid.
/// The owner must supply its actual committed credit sum for this same parent.
pub(crate) fn bias_quarter_candidate_q24(
    theta_q24: i64,
    credit_sum_q24: i128,
    step_q24: i64,
) -> Result<i64, MemDirectArithmeticErrorV1> {
    const Q: i64 = 1 << 24;
    if !(-Q..=Q).contains(&theta_q24) || theta_q24 % 4 != 0 || !(0..=Q).contains(&step_q24) {
        return Err(MemDirectArithmeticErrorV1::Domain);
    }
    let scaled = credit_sum_q24
        .checked_mul(i128::from(step_q24))
        .ok_or(MemDirectArithmeticErrorV1::Overflow)?;
    let step = round_even(scaled, i128::from(Q))?;
    let target = i128::from(theta_q24)
        .checked_sub(step)
        .ok_or(MemDirectArithmeticErrorV1::Overflow)?
        .clamp(-i128::from(Q), i128::from(Q));
    let grid = round_even(target, 4)?
        .checked_mul(4)
        .ok_or(MemDirectArithmeticErrorV1::Overflow)?;
    i64::try_from(grid).map_err(|_| MemDirectArithmeticErrorV1::Overflow)
}

fn round_even(value: i128, divisor: i128) -> Result<i128, MemDirectArithmeticErrorV1> {
    let denominator = u128::try_from(divisor).map_err(|_| MemDirectArithmeticErrorV1::Domain)?;
    if denominator < 2 {
        return Err(MemDirectArithmeticErrorV1::Domain);
    }
    let magnitude = value.unsigned_abs();
    let quotient = magnitude / denominator;
    let remainder = magnitude % denominator;
    let twice = remainder
        .checked_mul(2)
        .ok_or(MemDirectArithmeticErrorV1::Overflow)?;
    let increment =
        u128::from(twice > denominator || (twice == denominator && !quotient.is_multiple_of(2)));
    let rounded = i128::try_from(
        quotient
            .checked_add(increment)
            .ok_or(MemDirectArithmeticErrorV1::Overflow)?,
    )
    .map_err(|_| MemDirectArithmeticErrorV1::Overflow)?;
    Ok(if value < 0 { -rounded } else { rounded })
}

#[cfg(test)]
#[path = "mem_direct_arithmetic_v1_tests.rs"]
mod tests;
