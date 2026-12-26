//! Exact finite-key edit admissibility for a frozen linear readout.
//!
//! This standalone research kernel has no deployment or payment authority.
//! A checked-arithmetic limit is an inconclusive error, never infeasibility.
//! Encoder, feature order, parent identity and data provenance are host duties.

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    Shape,
    Budget,
    NumericalRange,
    DivisionByZero,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Rat {
    pub num: i128,
    pub den: i128,
}

fn gcd(mut a: i128, mut b: i128) -> i128 {
    while b != 0 {
        (a, b) = (b, a % b);
    }
    a
}

impl Rat {
    pub const ZERO: Self = Self { num: 0, den: 1 };
    pub const ONE: Self = Self { num: 1, den: 1 };

    pub fn new(num: i128, den: i128) -> Result<Self, Error> {
        if den == 0 {
            return Err(Error::DivisionByZero);
        }
        let mut num = num;
        let mut den = den;
        if den < 0 {
            num = num.checked_neg().ok_or(Error::NumericalRange)?;
            den = den.checked_neg().ok_or(Error::NumericalRange)?;
        }
        let common = gcd(num.checked_abs().ok_or(Error::NumericalRange)?, den);
        Ok(Self {
            num: num / common,
            den: den / common,
        })
    }

    fn add(self, rhs: Self) -> Result<Self, Error> {
        let common = gcd(self.den, rhs.den);
        let left_scale = rhs.den / common;
        let right_scale = self.den / common;
        let left = self
            .num
            .checked_mul(left_scale)
            .ok_or(Error::NumericalRange)?;
        let right = rhs
            .num
            .checked_mul(right_scale)
            .ok_or(Error::NumericalRange)?;
        let num = left.checked_add(right).ok_or(Error::NumericalRange)?;
        let den = self
            .den
            .checked_mul(left_scale)
            .ok_or(Error::NumericalRange)?;
        Self::new(num, den)
    }

    fn sub(self, rhs: Self) -> Result<Self, Error> {
        self.add(Self::new(
            rhs.num.checked_neg().ok_or(Error::NumericalRange)?,
            rhs.den,
        )?)
    }

    fn mul(self, rhs: Self) -> Result<Self, Error> {
        let left_common = gcd(self.num.abs(), rhs.den);
        let right_common = gcd(rhs.num.abs(), self.den);
        let num = (self.num / left_common)
            .checked_mul(rhs.num / right_common)
            .ok_or(Error::NumericalRange)?;
        let den = (self.den / right_common)
            .checked_mul(rhs.den / left_common)
            .ok_or(Error::NumericalRange)?;
        Self::new(num, den)
    }

    fn div(self, rhs: Self) -> Result<Self, Error> {
        self.mul(Self::new(rhs.den, rhs.num)?)
    }
}

impl std::fmt::Display for Rat {
    fn fmt(&self, out: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(out, "{}/{}", self.num, self.den)
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AdmissibleEdit {
    pub delta: Vec<Vec<Rat>>, // output x feature
    pub guard_rank: usize,
    pub joint_rank: usize,
    pub free_dimensions_per_output: usize,
    pub squared_norm: Rat,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct IncompatibleEdit {
    pub coefficients: Vec<Rat>, // guard keys followed by edit keys
    pub target_contradiction: Vec<Rat>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Outcome {
    Admissible(AdmissibleEdit),
    Incompatible(IncompatibleEdit),
}

struct Reduction {
    a: Vec<Vec<Rat>>,
    b: Vec<Vec<Rat>>,
    transform: Vec<Vec<Rat>>,
    rank: usize,
}

fn rref(mut a: Vec<Vec<Rat>>, mut b: Vec<Vec<Rat>>) -> Result<Reduction, Error> {
    let n = a.len();
    let d = a[0].len();
    let mut transform = vec![vec![Rat::ZERO; n]; n];
    for (i, row) in transform.iter_mut().enumerate() {
        row[i] = Rat::ONE;
    }
    let mut rank = 0;
    for col in 0..d {
        let Some(pivot) = (rank..n).find(|i| a[*i][col] != Rat::ZERO) else {
            continue;
        };
        a.swap(rank, pivot);
        b.swap(rank, pivot);
        transform.swap(rank, pivot);
        let divisor = a[rank][col];
        for matrix in [&mut a, &mut b, &mut transform] {
            for value in &mut matrix[rank] {
                *value = value.div(divisor)?;
            }
        }
        for row in 0..n {
            if row == rank || a[row][col] == Rat::ZERO {
                continue;
            }
            let coefficient = a[row][col];
            for matrix in [&mut a, &mut b, &mut transform] {
                for j in 0..matrix[row].len() {
                    matrix[row][j] = matrix[row][j].sub(coefficient.mul(matrix[rank][j])?)?;
                }
            }
        }
        rank += 1;
        if rank == n {
            break;
        }
    }
    Ok(Reduction {
        a,
        b,
        transform,
        rank,
    })
}

fn dot(a: &[Rat], b: &[Rat]) -> Result<Rat, Error> {
    a.iter()
        .zip(b)
        .try_fold(Rat::ZERO, |sum, (x, y)| sum.add(x.mul(*y)?))
}

fn valid_matrix(matrix: &[Vec<Rat>], width: usize) -> bool {
    matrix
        .iter()
        .all(|row| row.len() == width && row.iter().all(|v| Rat::new(v.num, v.den) == Ok(*v)))
}

/// Solve G Delta^T=0 and K Delta^T=R, minimizing ||Delta||_F exactly.
///
/// Limits bound allocated matrices; i128 intermediates may still exhaust
/// checked arithmetic. NumericalRange is not evidence of incompatible edits.
pub fn solve_edit(
    guards: &[Vec<Rat>],
    keys: &[Vec<Rat>],
    residuals: &[Vec<Rat>],
    features: usize,
) -> Result<Outcome, Error> {
    let rows = guards.len().checked_add(keys.len()).ok_or(Error::Budget)?;
    if features > 32 || rows > 96 || residuals.first().is_some_and(|r| r.len() > 16) {
        return Err(Error::Budget);
    }
    if features == 0 || keys.is_empty() || keys.len() != residuals.len() {
        return Err(Error::Shape);
    }
    let outputs = residuals[0].len();
    if outputs == 0
        || !valid_matrix(guards, features)
        || !valid_matrix(keys, features)
        || !valid_matrix(residuals, outputs)
    {
        return Err(Error::Shape);
    }
    let a = [guards, keys].concat();
    let mut b = vec![vec![Rat::ZERO; outputs]; guards.len()];
    b.extend_from_slice(residuals);
    let reduced = rref(a, b)?;
    for row in reduced.rank..rows {
        if reduced.b[row].iter().any(|v| *v != Rat::ZERO) {
            return Ok(Outcome::Incompatible(IncompatibleEdit {
                coefficients: reduced.transform[row].clone(),
                target_contradiction: reduced.b[row].clone(),
            }));
        }
    }
    let guard_rank = if guards.is_empty() {
        0
    } else {
        rref(guards.to_vec(), vec![vec![Rat::ZERO]; guards.len()])?.rank
    };
    let rank = reduced.rank;
    let independent = &reduced.a[..rank];
    let mut delta = vec![vec![Rat::ZERO; features]; outputs];
    if rank > 0 {
        let gram = independent
            .iter()
            .map(|a| {
                independent
                    .iter()
                    .map(|b| dot(a, b))
                    .collect::<Result<Vec<_>, _>>()
            })
            .collect::<Result<Vec<_>, _>>()?;
        let multipliers = rref(gram, reduced.b[..rank].to_vec())?;
        if multipliers.rank != rank {
            return Err(Error::NumericalRange);
        }
        for (out, row) in delta.iter_mut().enumerate() {
            for (j, value) in row.iter_mut().enumerate() {
                for (i, source) in independent.iter().enumerate() {
                    *value = value.add(source[j].mul(multipliers.b[i][out])?)?;
                }
            }
        }
    }
    let squared_norm = delta
        .iter()
        .try_fold(Rat::ZERO, |sum, row| sum.add(dot(row, row)?))?;
    Ok(Outcome::Admissible(AdmissibleEdit {
        delta,
        guard_rank,
        joint_rank: rank,
        free_dimensions_per_output: features - rank,
        squared_norm,
    }))
}

#[cfg(test)]
#[path = "edit_admissibility_tests.rs"]
mod tests;
