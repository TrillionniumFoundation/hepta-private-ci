//! Exact N=1 ridge proposal; this does not authenticate a numerical sample.
//! The proposal is O(d). Recovering and checking the existing private Gram is
//! O(d^2), as are the existing statistics construction and residual diagnostic.

use super::Error;
use super::MAX_CELL_HEAD_Q24_V1;
use super::Q24;
use super::add_product;

pub(super) struct SingleRowProposal {
    pub(super) deployed: Vec<i64>,
    pub(super) parameter_error_bound_q24: u64,
}

pub(super) fn propose(
    gram: &[i128], rhs: &[i128], target_square: i128, prior: &[i64],
    count: u32, lambda_q24: u32,
) -> Result<SingleRowProposal, Error> {
    let n = prior.len();
    if count != 1 || !(2..=65).contains(&n)
        || gram.len() != n.checked_mul(n).ok_or(Error::Arithmetic)? || rhs.len() != n
    { return Err(Error::InvalidRow); }
    let q = i128::from(Q24);
    let limit = i128::from(MAX_CELL_HEAD_Q24_V1);
    if lambda_q24 == 0 || i128::from(lambda_q24) > limit { return Err(Error::InvalidConfig); }
    if prior.iter().any(|p| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(p)) {
        return Err(Error::ParameterRange);
    }
    let bias = n - 1;
    let q2 = q.checked_mul(q).ok_or(Error::Arithmetic)?;
    if gram[bias * n + bias] != q2 || rhs[bias] % q != 0 { return Err(Error::InvalidRow); }
    let target = rhs[bias].checked_div(q).ok_or(Error::Arithmetic)?;
    if !(-limit..=limit).contains(&target) { return Err(Error::InvalidRow); }
    let mut features = Vec::with_capacity(n);
    for i in 0..n {
        let cross = gram[i * n + bias];
        if cross % q != 0 { return Err(Error::InvalidRow); }
        let value = cross.checked_div(q).ok_or(Error::Arithmetic)?;
        if !(-limit..=limit).contains(&value) { return Err(Error::InvalidRow); }
        features.push(value);
    }
    if features[bias] != q || target_square != target.checked_mul(target).ok_or(Error::Arithmetic)? {
        return Err(Error::InvalidRow);
    }
    // Recover signs from the bias column, then check every entry. A nominal
    // N=1 flag alone is insufficient for the direct-error proof.
    for (i, a) in features.iter().copied().enumerate() {
        if rhs[i] != a.checked_mul(target).ok_or(Error::Arithmetic)? { return Err(Error::InvalidRow); }
        for (j, b) in features.iter().copied().enumerate() {
            if gram[i * n + j] != a.checked_mul(b).ok_or(Error::Arithmetic)? { return Err(Error::InvalidRow); }
        }
    }
    let mut denominator = i128::from(lambda_q24).checked_mul(q).ok_or(Error::Arithmetic)?;
    let mut prior_dot = 0_i128;
    for (a, p) in features.iter().copied().zip(prior.iter().copied()) {
        add_product(&mut denominator, a, a)?;
        add_product(&mut prior_dot, a, i128::from(p))?;
    }
    let correction = q.checked_mul(target).and_then(|b| b.checked_sub(prior_dot)).ok_or(Error::Arithmetic)?;
    if denominator <= 0 { return Err(Error::InvalidConfig); }
    let mut deployed = Vec::with_capacity(n);
    let mut error_square_sum = 0_i128;
    for (a, p) in features.iter().copied().zip(prior.iter().copied()) {
        let mut numerator = i128::from(p).checked_mul(denominator).ok_or(Error::Arithmetic)?;
        add_product(&mut numerator, a, correction)?;
        let rounded = round_even_ratio(numerator, denominator)?;
        if !(-limit..=limit).contains(&rounded) { return Err(Error::ParameterRange); }
        let error = denominator.checked_mul(rounded).and_then(|product| numerator.checked_sub(product))
            .ok_or(Error::Arithmetic)?;
        add_product(&mut error_square_sum, error, error)?;
        deployed.push(i64::try_from(rounded).map_err(|_| Error::Arithmetic)?);
    }
    // The checked recovered domain gives D <= 4105 Q^2, |N_i| < 2^89.
    // Square only N_i - D*t_i (magnitude <= D/2), never the original numerator.
    // d <= 65 implies the exact raw L2 error is <= sqrt(65)/2 < 5.
    let denominator_square = denominator.checked_mul(denominator).ok_or(Error::Arithmetic)?;
    for bound in 0_u64..=5 {
        let bound_square = i128::from(bound).checked_mul(i128::from(bound)).ok_or(Error::Arithmetic)?;
        let maximum = bound_square.checked_mul(denominator_square).ok_or(Error::Arithmetic)?;
        if error_square_sum <= maximum {
            return Ok(SingleRowProposal { deployed, parameter_error_bound_q24: bound });
        }
    }
    Err(Error::Numerical)
}

fn round_even_ratio(numerator: i128, denominator: i128) -> Result<i128, Error> {
    if denominator <= 0 { return Err(Error::InvalidConfig); }
    let quotient = numerator.checked_div_euclid(denominator).ok_or(Error::Arithmetic)?;
    let remainder = numerator.checked_rem_euclid(denominator).ok_or(Error::Arithmetic)?;
    let doubled = remainder.checked_mul(2).ok_or(Error::Arithmetic)?;
    if doubled > denominator || (doubled == denominator && quotient % 2 != 0) {
        quotient.checked_add(1).ok_or(Error::Arithmetic)
    } else { Ok(quotient) }
}

#[cfg(test)]
#[path = "masked_head_single_row_tests.rs"]
mod tests;
