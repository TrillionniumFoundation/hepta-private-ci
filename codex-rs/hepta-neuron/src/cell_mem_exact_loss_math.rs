//! Checked numerical reference for the fixed exact-loss wire, not authority.
use super::CellMemExactLossErrorV1 as Error;

const Q: i64 = 1 << 24;

/// Range checks precede arithmetic on caller values, including i128::MIN.
/// No rounding: both biases are already on the writer's four-LSB grid.
pub(super) fn delta(n: u64, k: i64, next: i64, sum: i128) -> Result<i64, Error> {
    if !(1..=256).contains(&n)
        || !(-Q..=Q).contains(&k)
        || !(-Q..=Q).contains(&next)
        || k % 4 != 0
        || next % 4 != 0
    {
        return Err(Error::Domain);
    }
    let n = i128::from(n);
    let bound = n.checked_mul(i128::from(Q / 4)).ok_or(Error::Overflow)?;
    if !(-bound..=bound).contains(&sum) {
        return Err(Error::Domain);
    }
    let old = i128::from(k / 4);
    let new = i128::from(next / 4);
    let change = new.checked_sub(old).ok_or(Error::Overflow)?;
    let total = new.checked_add(old).ok_or(Error::Overflow)?;
    let targets = sum.checked_mul(2).ok_or(Error::Overflow)?;
    let factor = n
        .checked_mul(total)
        .and_then(|value| value.checked_sub(targets))
        .ok_or(Error::Overflow)?;
    let value = change.checked_mul(factor).ok_or(Error::Overflow)?;
    i64::try_from(value).map_err(|_| Error::Overflow)
}

pub(super) fn relation(value: i64) -> u64 {
    match value.cmp(&0) {
        std::cmp::Ordering::Equal => 0,
        std::cmp::Ordering::Less => 1,
        std::cmp::Ordering::Greater => 2,
    }
}
